"""Conditional reads (api/middleware/conditional.py): an ETag on JSON reads, 304 when unchanged."""

from __future__ import annotations

import json

import pytest
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient
from starlette.types import Message, Receive, Scope, Send

from eurogas_nexus.api.middleware.compression import ApiReadCompressionMiddleware
from eurogas_nexus.api.middleware.conditional import ConditionalReadMiddleware


def _vary_set(headers) -> list[str]:
    raw = headers.get("vary", "")
    return [token.strip() for token in raw.split(",") if token.strip()]


def _app(state: dict, *, existing_vary: str | None = None) -> TestClient:
    app = FastAPI()

    @app.get("/api/read")
    def read() -> JSONResponse:
        headers = {"Vary": existing_vary} if existing_vary else None
        return JSONResponse({"data": {"value": state["value"], "pad": "x" * 4000}}, headers=headers)

    @app.get("/api/small")
    def small() -> JSONResponse:
        headers = {"Vary": existing_vary} if existing_vary else None
        return JSONResponse({"ok": True}, headers=headers)

    @app.get("/api/me")
    def me() -> dict:
        return {"data": {"csrf": "secret", "pad": "x" * 4000}}

    @app.get("/api/auth/session")
    def auth_session() -> dict:
        return {"data": {"ok": True, "pad": "x" * 4000}}

    @app.get("/api/dev/login")
    def dev_login() -> dict:
        return {"data": {"ok": True, "pad": "x" * 4000}}

    @app.get("/api/stream/events")
    def stream_events() -> dict:
        return {"data": {"ok": True, "pad": "x" * 4000}}

    @app.get("/api/credentials")
    def credentials() -> dict:
        return {"data": {"ok": True, "pad": "x" * 4000}}

    @app.get("/api/report")
    def report() -> JSONResponse:
        return JSONResponse(
            {"data": 1, "pad": "x" * 4000}, headers={"Cache-Control": "private, no-store"}
        )

    app.add_middleware(ConditionalReadMiddleware)
    app.add_middleware(ApiReadCompressionMiddleware)
    return TestClient(app)


def test_an_unchanged_read_answers_304_and_a_changed_one_its_new_body():
    state = {"value": 1}
    client = _app(state)
    first = client.get("/api/read", headers={"Accept-Encoding": "gzip"})
    assert first.status_code == 200
    etag = first.headers["etag"]
    assert etag.startswith('W/"')
    assert first.headers["cache-control"] == "private, no-cache"
    # Hashed before compression: the compressed answer carries the same tag.
    assert first.headers["content-encoding"] == "gzip"
    assert _vary_set(first.headers) == ["Cookie", "Authorization", "Accept-Encoding"]

    again = client.get("/api/read", headers={"If-None-Match": etag, "Accept-Encoding": "gzip"})
    assert again.status_code == 304
    assert again.content == b""
    assert again.headers["etag"] == etag
    assert _vary_set(again.headers) == _vary_set(first.headers)
    assert "content-encoding" not in again.headers
    assert "content-length" not in again.headers
    assert "content-type" not in again.headers

    state["value"] = 2
    changed = client.get("/api/read", headers={"If-None-Match": etag})
    assert changed.status_code == 200
    assert changed.json()["data"]["value"] == 2
    assert changed.headers["etag"] != etag


def test_identity_large_response_matches_vary_between_200_and_304():
    client = _app({"value": 1})
    first = client.get("/api/read", headers={"Accept-Encoding": "identity"})
    assert first.status_code == 200
    assert "content-encoding" not in first.headers
    etag = first.headers["etag"]
    assert _vary_set(first.headers) == ["Cookie", "Authorization", "Accept-Encoding"]

    again = client.get("/api/read", headers={"If-None-Match": etag, "Accept-Encoding": "identity"})
    assert again.status_code == 304
    assert again.content == b""
    assert again.headers["etag"] == etag
    assert _vary_set(again.headers) == _vary_set(first.headers)
    assert "content-encoding" not in again.headers
    assert "content-length" not in again.headers
    assert "content-type" not in again.headers


@pytest.mark.parametrize("accept_encoding", ["gzip", "identity"])
def test_small_response_below_minimum_size_matches_vary_between_200_and_304(accept_encoding: str):
    client = _app({"value": 1})
    first = client.get("/api/small", headers={"Accept-Encoding": accept_encoding})
    assert first.status_code == 200
    assert "content-encoding" not in first.headers
    assert _vary_set(first.headers) == ["Cookie", "Authorization"]

    again = client.get(
        "/api/small",
        headers={"If-None-Match": first.headers["etag"], "Accept-Encoding": accept_encoding},
    )
    assert again.status_code == 304
    assert again.content == b""
    assert again.headers["etag"] == first.headers["etag"]
    assert _vary_set(again.headers) == _vary_set(first.headers)
    assert "content-encoding" not in again.headers
    assert "content-length" not in again.headers
    assert "content-type" not in again.headers


def test_existing_cookie_and_authorization_vary_dimensions_preserved_without_duplicates():
    client = _app({"value": 1}, existing_vary="Cookie, Authorization, Origin")
    first = client.get("/api/read", headers={"Accept-Encoding": "gzip"})
    assert first.status_code == 200
    assert _vary_set(first.headers) == ["Cookie", "Authorization", "Origin", "Accept-Encoding"]

    again = client.get(
        "/api/read",
        headers={"If-None-Match": first.headers["etag"], "Accept-Encoding": "gzip"},
    )
    assert again.status_code == 304
    assert _vary_set(again.headers) == ["Cookie", "Authorization", "Origin", "Accept-Encoding"]


def test_secret_carrying_and_no_store_reads_get_no_tag_and_no_gzip():
    client = _app({"value": 1})
    for path in (
        "/api/me",
        "/api/auth/session",
        "/api/dev/login",
        "/api/stream/events",
        "/api/credentials",
    ):
        resp = client.get(path, headers={"Accept-Encoding": "gzip"})
        assert resp.status_code == 200
        assert "etag" not in resp.headers
        assert "content-encoding" not in resp.headers

    report = client.get("/api/report", headers={"Accept-Encoding": "gzip"})
    assert "etag" not in report.headers
    assert report.headers["cache-control"] == "private, no-store"


def test_an_answer_that_differs_only_by_when_it_was_computed_is_unchanged():
    from datetime import UTC, datetime

    app = FastAPI()

    @app.get("/api/projection")
    def projection() -> dict:
        now = datetime.now(UTC).isoformat()
        return {"data": {"as_of_utc": now, "rows": [{"value": 1, "evaluated_at_utc": now}]}}

    app.add_middleware(ConditionalReadMiddleware)
    client = TestClient(app)
    first = client.get("/api/projection")
    etag = first.headers["etag"]
    assert _vary_set(first.headers) == ["Cookie", "Authorization"]
    again = client.get("/api/projection", headers={"If-None-Match": etag})
    assert again.status_code == 304
    assert _vary_set(again.headers) == ["Cookie", "Authorization"]


@pytest.mark.anyio
async def test_direct_asgi_composition_matches_vary_and_304_semantics():
    async def inner_app(scope: Scope, receive: Receive, send: Send) -> None:
        path = scope["path"]
        payload = (
            {"data": {"pad": "x" * 3000}}
            if path == "/api/large"
            else {"data": {"pad": "y" * 200}}
            if path == "/api/custom"
            else {"data": {"ok": True}}
        )
        body = json.dumps(payload).encode()
        await send(
            {
                "type": "http.response.start",
                "status": 200,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(body)).encode()),
                    (b"vary", b"Cookie"),
                ],
            }
        )
        await send({"type": "http.response.body", "body": body, "more_body": False})

    # Exact composition order from api/app.py:
    # ApiReadCompressionMiddleware outer to ConditionalReadMiddleware.
    app = ApiReadCompressionMiddleware(ConditionalReadMiddleware(inner_app), minimum_size=2048)

    async def call_asgi(
        asgi_app,
        path: str,
        req_headers: list[tuple[bytes, bytes]],
    ) -> tuple[int, dict[str, str], bytes]:
        scope: Scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "GET",
            "scheme": "http",
            "path": path,
            "raw_path": path.encode(),
            "query_string": b"",
            "headers": req_headers,
            "client": ("127.0.0.1", 12345),
            "server": ("testserver", 80),
        }
        messages: list[Message] = []

        async def receive() -> Message:
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(message: Message) -> None:
            messages.append(message)

        await asgi_app(scope, receive, send)
        start = next(m for m in messages if m["type"] == "http.response.start")
        body = b"".join(m.get("body", b"") for m in messages if m["type"] == "http.response.body")
        headers = {k.decode("latin1").lower(): v.decode("latin1") for k, v in start["headers"]}
        return start["status"], headers, body

    for accept_encoding in (b"gzip", None):
        base_headers = [(b"accept-encoding", accept_encoding)] if accept_encoding else []
        s200, h200, b200 = await call_asgi(app, "/api/large", base_headers)
        assert s200 == 200
        assert len(b200) > 0
        vary_200 = [t.strip() for t in h200["vary"].split(",") if t.strip()]
        assert vary_200 == ["Cookie", "Authorization", "Accept-Encoding"]

        s304, h304, b304 = await call_asgi(
            app,
            "/api/large",
            [*base_headers, (b"if-none-match", h200["etag"].encode())],
        )
        assert s304 == 304
        assert b304 == b""
        assert h304["etag"] == h200["etag"]
        vary_304 = [t.strip() for t in h304["vary"].split(",") if t.strip()]
        assert vary_304 == vary_200
        assert "content-encoding" not in h304
        assert "content-length" not in h304
        assert "content-type" not in h304

        small_200, sh200, _ = await call_asgi(app, "/api/small", base_headers)
        assert small_200 == 200
        small_vary_200 = [t.strip() for t in sh200["vary"].split(",") if t.strip()]
        assert small_vary_200 == ["Cookie", "Authorization"]

        small_304, sh304, sb304 = await call_asgi(
            app,
            "/api/small",
            [*base_headers, (b"if-none-match", sh200["etag"].encode())],
        )
        assert small_304 == 304
        assert sb304 == b""
        assert [t.strip() for t in sh304["vary"].split(",") if t.strip()] == small_vary_200

    # Custom minimum_size is respected on both 200 and 304.
    custom_app = ApiReadCompressionMiddleware(
        ConditionalReadMiddleware(inner_app), minimum_size=128
    )
    m200, mh200, _ = await call_asgi(custom_app, "/api/custom", [(b"accept-encoding", b"gzip")])
    assert m200 == 200
    assert mh200["content-encoding"] == "gzip"
    m_vary_200 = [t.strip() for t in mh200["vary"].split(",") if t.strip()]
    assert m_vary_200 == ["Cookie", "Authorization", "Accept-Encoding"]
    m304, mh304, mb304 = await call_asgi(
        custom_app,
        "/api/custom",
        [(b"accept-encoding", b"gzip"), (b"if-none-match", mh200["etag"].encode())],
    )
    assert m304 == 304
    assert mb304 == b""
    assert [t.strip() for t in mh304["vary"].split(",") if t.strip()] == m_vary_200
