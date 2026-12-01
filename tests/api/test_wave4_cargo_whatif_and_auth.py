"""Wave 4 backend fixes: browser login CSRF tokens, spreads board READ permission,
cargo plan voyage_terms, and real-time arrival what-if on LNG disruption options.
"""

from __future__ import annotations

import importlib.util
import secrets
import sys
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from eurogas_nexus.api.app import create_app
from eurogas_nexus.api.middleware.origin_csrf import csrf_for_session
from eurogas_nexus.application import lng_disruption as disruption_service
from eurogas_nexus.application import local_accounts
from eurogas_nexus.core.config import (
    DEV_LOGIN_PASSWORD_ENV,
    DEV_LOGIN_USERNAME_ENV,
    Settings,
)
from eurogas_nexus.db.base import Base
from eurogas_nexus.db.models import (
    FirmMarkRecord,
    FxObservationRecord,
    LngCargoRecord,
    MarketObservationRecord,
)
from eurogas_nexus.db.repositories import identity as identity_repository
from eurogas_nexus.security import passwords
from eurogas_nexus.security import rate_limit as rate_limit_module
from eurogas_nexus.security.permissions import Permission, permission_for_path
from tests.support.clock import freeze_module_clock

PUBLIC_TOKEN = "test-public-api-token"
DEMO = Path(__file__).resolve().parents[2] / "scripts" / "demo"
NOW = datetime(2026, 11, 26, 12, 0, tzinfo=UTC)
PRICES = {"ZTP": 30.0, "TTF": 30.4, "PEG": 29.9, "PVB": 31.0}


def _seed_module():
    spec = importlib.util.spec_from_file_location(
        "seed_demo_desk_wave4", DEMO / "seed_demo_desk.py"
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


SEED = _seed_module()


def _setup_lng(tmp_path, monkeypatch, now: datetime = NOW):
    url = f"sqlite+pysqlite:///{(tmp_path / 'wave4_lng.sqlite').as_posix()}"
    engine = create_engine(url, future=True)
    Base.metadata.create_all(engine)
    freeze_module_clock(monkeypatch, disruption_service, now)
    who = {}
    with Session(engine) as session:
        for name, role in (("viewer", "VIEWER"), ("reviewer", "REVIEWER"), ("analyst", "ANALYST")):
            row = identity_repository.create_identity_principal(
                session, name=name, display_name=name, role=role, data_scopes=["*"]
            )
            _key, bearer = identity_repository.create_identity_api_key(
                session, row.principal_id, display_name="t", scopes=["*"]
            )
            who[name] = {"X-Eurogas-Api-Key": PUBLIC_TOKEN, "X-Eurogas-Identity": bearer}
        SEED.seed_lng_disruption_case(session, now)
        first = now.date().replace(day=1)
        for step in range(4):
            year, month = divmod(first.month - 1 + step, 12)
            start = date(first.year + year, month + 1, 1)
            end = (start.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
            for hub, price in PRICES.items():
                session.add(
                    FirmMarkRecord(
                        mark_id=f"m-{hub}-{start:%Y%m}",
                        hub=hub,
                        period_label=f"{start:%Y-%m}",
                        period_start=start,
                        period_end=end,
                        value=Decimal(str(price)),
                        unit="MWh",
                        currency="EUR",
                        note="test mark",
                        entered_by="test",
                        entered_at_utc=now - timedelta(hours=1),
                    )
                )
        session.add(
            FxObservationRecord(
                observation_id="fx-test-eurusd",
                pair="EURUSD",
                base_currency="EUR",
                quote_currency="USD",
                rate=1.0857,
                rate_type="reference",
                value_date=(now.date() - timedelta(days=1)).isoformat(),
                observed_at_utc=now - timedelta(days=1),
                source_system="ECB",
                source_reference="test:ecb-eurusd",
                freshness="fresh",
                research_only=False,
            )
        )
        session.commit()
    monkeypatch.setenv("RUNTIME_STORE_DATABASE_URL", url)
    monkeypatch.setenv("EUROGAS_NEXUS_PUBLIC_API_TOKEN", PUBLIC_TOKEN)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("EUROGAS_NEXUS_DB_DSN", raising=False)
    return engine, who, now


def test_browser_login_returns_csrf_token_matching_me(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(passwords, "DEFAULT_KDF_PARAMS", {"n": 2**10, "r": 8, "p": 1, "dklen": 32})
    monkeypatch.setattr(passwords, "_DUMMY", None)
    monkeypatch.delenv("EUROGAS_NEXUS_OIDC_ISSUER", raising=False)
    monkeypatch.delenv("EUROGAS_NEXUS_OIDC_CLIENT_ID", raising=False)
    monkeypatch.delenv(local_accounts.LOCAL_ACCOUNTS_ENV, raising=False)
    rate_limit_module._WINDOWS.clear()
    local_accounts.reset_address_throttle()

    url = f"sqlite+pysqlite:///{(tmp_path / 'auth.sqlite').as_posix()}"
    engine = create_engine(url, future=True)
    Base.metadata.create_all(engine)
    monkeypatch.setenv("RUNTIME_STORE_DATABASE_URL", url)
    monkeypatch.setenv("EUROGAS_NEXUS_PUBLIC_API_TOKEN", PUBLIC_TOKEN)
    monkeypatch.delenv("DATABASE_URL", raising=False)

    with Session(engine) as session:
        admin = identity_repository.create_identity_principal(
            session, name="wave4-admin", display_name="Wave4 Admin", role="ADMIN"
        )
        admin.roles = ["ADMIN"]
        _key, admin_bearer = identity_repository.create_identity_api_key(
            session, admin.principal_id
        )
        session.commit()

    client = TestClient(create_app(Settings(api_profile="release")), base_url="https://testserver")
    created = client.post(
        "/api/access/users",
        headers={"X-Eurogas-Api-Key": PUBLIC_TOKEN, "X-Eurogas-Identity": admin_bearer},
        json={
            "kind": "local",
            "username": "wave4.trader",
            "display_name": "Wave4 Trader",
            "roles": ["ANALYST"],
        },
    )
    assert created.status_code == 200, created.text
    temp_password = created.json()["data"]["one_time_password"]
    chosen_password = "a calm wave4 pass phrase"

    first = client.post(
        "/api/auth/login", json={"username": "wave4.trader", "password": temp_password}
    )
    assert first.status_code == 200
    change_token = first.json()["data"]["change_token"]
    changed = client.post(
        "/api/auth/password-change",
        json={"change_token": change_token, "new_password": chosen_password},
    )
    assert changed.status_code == 200
    assert changed.json()["data"]["csrf_token"]

    browser_client = TestClient(
        create_app(Settings(api_profile="release")), base_url="https://testserver"
    )
    login = browser_client.post(
        "/api/auth/login", json={"username": "wave4.trader", "password": chosen_password}
    )
    assert login.status_code == 200, login.text
    login_data = login.json()["data"]
    assert isinstance(login_data["csrf_token"], str) and login_data["csrf_token"]
    me = browser_client.get("/api/me")
    assert me.status_code == 200
    assert login_data["csrf_token"] == me.json()["data"]["csrf_token"]

    # Immediate cookie-authenticated mutation succeeds using login's csrf_token without /api/me.
    pref = browser_client.put(
        "/api/me/preferences",
        headers={
            "Origin": "https://testserver",
            "X-Forwarded-Proto": "https",
            "X-Eurogas-CSRF": login_data["csrf_token"],
        },
        json={"reporting_currency": "EUR"},
    )
    assert pref.status_code == 200, pref.text

    # Dev browser login also returns csrf_token matching the cookie session.
    dev_password = secrets.token_urlsafe(18)
    monkeypatch.setenv(DEV_LOGIN_USERNAME_ENV, "wave4.trader")
    monkeypatch.setenv(DEV_LOGIN_PASSWORD_ENV, dev_password)
    dev_client = TestClient(create_app(Settings(api_profile="development")))
    dev_login = dev_client.post(
        "/api/dev/auth/login",
        json={"username": "wave4.trader", "password": dev_password, "client": "browser"},
    )
    assert dev_login.status_code == 200, dev_login.text
    dev_csrf = dev_login.json()["data"]["csrf_token"]
    assert dev_csrf == csrf_for_session(dev_login.cookies.get("eurogas_session"))

    # Desktop login does not include csrf_token (uses X-Eurogas-Session, no cookie).
    desktop_login = browser_client.post(
        "/api/auth/login",
        json={"username": "wave4.trader", "password": chosen_password, "client": "desktop"},
    )
    assert desktop_login.status_code == 200
    assert "csrf_token" not in desktop_login.json()["data"]


def test_spreads_board_is_read_permission_for_viewer_and_reviewer(tmp_path, monkeypatch) -> None:
    assert permission_for_path("/api/research/spreads/board", "GET") is Permission.READ
    assert permission_for_path("/api/research/spreads/evaluate", "POST") is Permission.GOVERNED
    assert permission_for_path("/api/research/spreads/interpret", "POST") is Permission.GOVERNED

    url = f"sqlite+pysqlite:///{(tmp_path / 'spreads_perm.sqlite').as_posix()}"
    engine = create_engine(url, future=True)
    Base.metadata.create_all(engine)
    monkeypatch.setenv("RUNTIME_STORE_DATABASE_URL", url)
    monkeypatch.setenv("EUROGAS_NEXUS_PUBLIC_API_TOKEN", PUBLIC_TOKEN)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("EUROGAS_NEXUS_DB_DSN", raising=False)

    who = {}
    with Session(engine) as session:
        session.add(
            MarketObservationRecord(
                observation_id="obs-ttf",
                market_venue="EEX",
                product="TTF Jan-27",
                price=30.0,
                unit="EUR/MWh",
                currency="EUR",
                period_start_utc=datetime(2027, 1, 1, 5, tzinfo=UTC),
                period_end_utc=datetime(2027, 2, 1, 5, tzinfo=UTC),
                observed_at_utc=datetime(2026, 11, 16, 18, tzinfo=UTC),
                source_system="Settlement_Import",
                source_reference="t",
                freshness="end_of_day",
                quality_score=1.0,
                research_only=True,
                metadata_json={"hub": "TTF", "tenor": "jan-27", "settlement": True},
            )
        )
        for name, role in (("viewer", "VIEWER"), ("reviewer", "REVIEWER")):
            row = identity_repository.create_identity_principal(
                session, name=name, display_name=name, role=role, data_scopes=["*"]
            )
            _key, bearer = identity_repository.create_identity_api_key(
                session, row.principal_id, scopes=["*"]
            )
            who[name] = {"X-Eurogas-Api-Key": PUBLIC_TOKEN, "X-Eurogas-Identity": bearer}
        session.commit()

    client = TestClient(create_app(Settings(api_profile="release")))
    for role_name in ("viewer", "reviewer"):
        board = client.get("/api/research/spreads/board", headers=who[role_name])
        assert board.status_code == 200, board.text
        evaluate = client.post(
            "/api/research/spreads/evaluate", headers=who[role_name], json={}
        )
        assert evaluate.status_code == 403


def test_cargo_plan_includes_voyage_terms(tmp_path, monkeypatch) -> None:
    _engine, who, _now = _setup_lng(tmp_path, monkeypatch)
    client = TestClient(create_app())

    resp = client.get("/api/lng/cargoes/demo-lng-a/plan", headers=who["viewer"])
    assert resp.status_code == 200, resp.text
    terms = resp.json()["data"]["voyage_terms"]
    assert terms is not None
    assert terms["laytime_hours"] == 36.0
    assert terms["demurrage_rate_per_day"] == 76_000.0
    assert terms["demurrage_currency"] == "USD"
    assert terms["charter_reference"] == "charter Meridian"
    assert terms["boil_off_pct_per_day"] == 0.10


def test_cargo_disruption_what_if_shifts_halcyon_without_storing(tmp_path, monkeypatch) -> None:
    engine, who, now = _setup_lng(tmp_path, monkeypatch)
    client = TestClient(create_app())

    with Session(engine) as session:
        halcyon = session.get(LngCargoRecord, "demo-lng-b")
        stored_eta = halcyon.eta_utc.replace(tzinfo=UTC)

    baseline = client.get("/api/lng/cargoes/demo-lng-b/disruption-options", headers=who["viewer"])
    assert baseline.status_code == 200, baseline.text
    base_data = baseline.json()["data"]
    assert base_data["status"] == "affected"
    assert base_data["what_if"] is None
    assert base_data["as_of_utc"] == now.isoformat()

    # Shift Halcyon by +72h past its slot start (t+2d -> t+5d, since stored ETA is t).
    shifted_eta = (stored_eta + timedelta(hours=24)).isoformat()
    what_if = client.get(
        "/api/lng/cargoes/demo-lng-b/disruption-options",
        params={"eta_utc": shifted_eta, "berth_delay_hours": 48},
        headers=who["viewer"],
    )
    assert what_if.status_code == 200, what_if.text
    data = what_if.json()["data"]
    assert data["status"] == "disrupted"
    assert {s["supply_id"] for s in data["disrupted"]} == {"demo-lng-a", "demo-lng-b"}
    assert data["options"]
    assert all(o["rank"] is not None for o in data["options"] if o["possible"])
    assert data["as_of_utc"] == now.isoformat()
    assert data["what_if"]["stored"] is False
    assert data["what_if"]["berth_delay_hours"] == 48.0
    assert data["cargo"]["arrival_gas_day"] == data["what_if"]["effective_arrival_gas_day"]

    # option_detail also honours the what-if arrival shift and exposes what_if + as_of_utc.
    first_opt_id = data["options"][0]["option_id"]
    detail = client.get(
        f"/api/lng/cargoes/demo-lng-b/disruption-options/{first_opt_id}",
        params={"eta_utc": shifted_eta, "berth_delay_hours": 48},
        headers=who["viewer"],
    )
    assert detail.status_code == 200, detail.text
    detail_data = detail.json()["data"]
    assert detail_data["as_of_utc"] == now.isoformat()
    assert detail_data["what_if"]["stored"] is False

    # Stored LngCargoRecord.eta_utc is completely untouched.
    with Session(engine) as session:
        after = session.get(LngCargoRecord, "demo-lng-b")
        assert after.eta_utc.replace(tzinfo=UTC) == stored_eta
