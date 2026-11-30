"""Tests for Cache-Control: no-store and security headers on sensitive API routes."""

from __future__ import annotations

import secrets

import pytest
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from eurogas_nexus.api.app import create_app
from eurogas_nexus.api.web_client import (
    API_CONTENT_SECURITY_POLICY,
    API_SECURITY_HEADERS,
    SecurityHeadersMiddleware,
)
from eurogas_nexus.core.config import (
    DEV_LOGIN_PASSWORD_ENV,
    DEV_LOGIN_USERNAME_ENV,
    Settings,
)
from eurogas_nexus.db.base import Base
from eurogas_nexus.db.repositories import identity as identity_repository
from eurogas_nexus.db.repositories.security import create_session
from eurogas_nexus.security import rate_limit as rate_limit_module


@pytest.fixture(autouse=True)
def _reset_auth_rate_limit():
    rate_limit_module._WINDOWS.clear()
    yield
    rate_limit_module._WINDOWS.clear()


def _assert_api_security_headers(headers) -> None:
    expected = {key.decode("ascii"): value.decode("ascii") for key, value in API_SECURITY_HEADERS}
    assert expected["content-security-policy"] == API_CONTENT_SECURITY_POLICY
    for name, value in expected.items():
        assert headers.get(name) == value


def _setup_auth_db(tmp_path, monkeypatch) -> str:
    db_path = tmp_path / "sensitive_cache.sqlite"
    database_url = f"sqlite+pysqlite:///{db_path.as_posix()}"
    engine = create_engine(database_url, future=True)
    Base.metadata.create_all(engine)
    monkeypatch.setenv("RUNTIME_STORE_DATABASE_URL", database_url)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("EUROGAS_NEXUS_DB_DSN", raising=False)
    token = "sensitive-cache-session-token"
    with Session(engine) as session:
        principal = identity_repository.create_identity_principal(
            session,
            name="cache-user",
            display_name="Cache User",
            role="OPERATOR",
            data_scopes=[],
        )
        create_session(session, principal_id=principal.principal_id, token=token)
        session.commit()
    return token


def test_me_authenticated_and_unauthenticated_send_no_store_and_security_headers(
    tmp_path, monkeypatch
) -> None:
    session_token = _setup_auth_db(tmp_path, monkeypatch)
    monkeypatch.setenv("EUROGAS_NEXUS_PUBLIC_API_TOKEN", "test-public-token")
    client = TestClient(create_app(Settings(api_profile="release")))

    unauthenticated = client.get("/api/me")
    assert unauthenticated.status_code == 401
    assert unauthenticated.headers.get("cache-control") == "no-store"
    _assert_api_security_headers(unauthenticated.headers)

    authenticated = client.get(
        "/api/me",
        headers={"Cookie": f"eurogas_session={session_token}"},
    )
    assert authenticated.status_code == 200
    assert authenticated.json()["data"]["csrf_token"]
    assert authenticated.headers.get("cache-control") == "no-store"
    _assert_api_security_headers(authenticated.headers)


def test_auth_and_credentials_routes_send_no_store_and_security_headers(
    tmp_path, monkeypatch
) -> None:
    _setup_auth_db(tmp_path, monkeypatch)
    monkeypatch.setenv("EUROGAS_NEXUS_PUBLIC_API_TOKEN", "test-public-token")
    client = TestClient(create_app(Settings(api_profile="release")))

    auth_status = client.get("/api/auth/status")
    assert auth_status.status_code == 200
    assert auth_status.headers.get("cache-control") == "no-store"
    _assert_api_security_headers(auth_status.headers)

    creds_unauth = client.get("/api/credentials/providers")
    assert creds_unauth.status_code == 401
    assert creds_unauth.headers.get("cache-control") == "no-store"
    _assert_api_security_headers(creds_unauth.headers)

    dev_client = TestClient(
        create_app(Settings(api_profile="development")),
        headers={"X-Eurogas-Principal": "cache-user"},
    )
    creds_authed = dev_client.get("/api/credentials/providers")
    assert creds_authed.status_code == 200
    assert creds_authed.headers.get("cache-control") == "no-store"
    _assert_api_security_headers(creds_authed.headers)


def test_dev_auth_routes_send_no_store_and_security_headers(tmp_path, monkeypatch) -> None:
    _setup_auth_db(tmp_path, monkeypatch)
    username = "cache-user"
    password = secrets.token_urlsafe(24)
    monkeypatch.setenv(DEV_LOGIN_USERNAME_ENV, username)
    monkeypatch.setenv(DEV_LOGIN_PASSWORD_ENV, password)
    client = TestClient(create_app(Settings(api_profile="development")))

    login = client.post(
        "/api/dev/auth/login",
        json={"username": username, "password": password, "client": "browser"},
    )
    assert login.status_code == 200
    assert login.headers.get("cache-control") == "no-store"
    _assert_api_security_headers(login.headers)

    bad_login = client.post(
        "/api/dev/auth/login",
        json={"username": username, "password": "wrong-password"},
    )
    assert bad_login.status_code == 401
    assert bad_login.headers.get("cache-control") == "no-store"
    _assert_api_security_headers(bad_login.headers)


def test_explicit_cache_control_is_preserved_without_duplication() -> None:
    mini = FastAPI()
    mini.add_middleware(SecurityHeadersMiddleware, serves_pages=False)

    @mini.get("/api/me/custom")
    def me_custom() -> JSONResponse:
        return JSONResponse({"ok": True}, headers={"Cache-Control": "private, no-store"})

    @mini.get("/api/credentials/custom")
    def creds_custom() -> JSONResponse:
        return JSONResponse({"ok": True})

    @mini.get("/api/read")
    def non_sensitive_read() -> JSONResponse:
        return JSONResponse({"ok": True})

    @mini.get("/api/me-unrelated")
    def prefix_boundary_read() -> JSONResponse:
        return JSONResponse({"ok": True})

    client = TestClient(mini)

    custom = client.get("/api/me/custom")
    assert custom.status_code == 200
    assert custom.headers.get_list("cache-control") == ["private, no-store"]
    _assert_api_security_headers(custom.headers)

    default_sensitive = client.get("/api/credentials/custom")
    assert default_sensitive.status_code == 200
    assert default_sensitive.headers.get_list("cache-control") == ["no-store"]
    _assert_api_security_headers(default_sensitive.headers)

    non_sensitive = client.get("/api/read")
    assert non_sensitive.status_code == 200
    assert "cache-control" not in non_sensitive.headers
    _assert_api_security_headers(non_sensitive.headers)

    prefix_boundary = client.get("/api/me-unrelated")
    assert prefix_boundary.status_code == 200
    assert "cache-control" not in prefix_boundary.headers


def test_non_sensitive_api_health_is_not_forced_to_no_store(monkeypatch) -> None:
    monkeypatch.setenv("EUROGAS_NEXUS_PUBLIC_API_TOKEN", "test-public-token")
    client = TestClient(create_app(Settings(api_profile="release")))

    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.headers.get("cache-control") != "no-store"
    _assert_api_security_headers(health.headers)
