"""Tests for Wave 13B unified NexusClient / AsyncNexusClient, ETag 304 caching,
jittered retries with Retry-After, lazy iter_pages, SdkResult.to_records, and Wave 11 quant DTOs.
"""

from __future__ import annotations

import asyncio
import json

import httpx
import pytest
from eurogas_nexus_sdk import (
    AsyncNexusClient,
    EtagCache,
    NexusClient,
    RetryPolicy,
    SdkResult,
)
from eurogas_nexus_sdk._transport import ResponseMeta
from eurogas_nexus_sdk.lng import LngMilpResultDTO, optimize_lng_fleet_milp
from eurogas_nexus_sdk.optimization import (
    StorageExtrinsicResultDTO,
    optimize_storage_extrinsic,
)


def _envelope(data: object, *, continuation: dict | None = None) -> dict:
    meta: dict = {
        "as_of_utc": "2026-12-02T08:00:00Z",
        "source_references": ["demo:test"],
        "warnings": [],
        "research_only": True,
        "human_review_required": True,
    }
    if continuation is not None:
        meta["continuation"] = continuation
    return {"data": data, "meta": meta}


def test_nexus_client_per_instance_auth_isolation_and_etag_304_cache() -> None:
    seen_headers: list[dict[str, str]] = []
    call_count = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal call_count
        call_count += 1
        seen_headers.append(dict(request.headers))
        auth = request.headers.get("authorization", "")
        etag = '"quotes-v1-a"' if "tok-a" in auth else '"quotes-v1-b"'
        if request.headers.get("if-none-match") == etag:
            return httpx.Response(304, headers={"ETag": etag}, request=request)
        payload = _envelope([{"hub": "TTF", "mid": 42.5 if "tok-a" in auth else 99.0}])
        return httpx.Response(200, json=payload, headers={"ETag": etag}, request=request)

    transport = httpx.MockTransport(handler)
    with (
        NexusClient(
            "https://nexus.test",
            api_token="tok-a",
            identity_bearer="id-a",
            fallback_to_env=False,
            transport=transport,
        ) as client_a,
        NexusClient(
            "https://nexus.test",
            api_token="tok-b",
            identity_bearer="id-b",
            fallback_to_env=False,
            transport=transport,
        ) as client_b,
    ):
        r1 = client_a.market.quotes(hub="TTF")
        r2 = client_a.market.quotes(hub="TTF")  # triggers If-None-Match -> 304 -> cached 200 body
        r3 = client_b.market.quotes(hub="TTF")

    assert r1.data == [{"hub": "TTF", "mid": 42.5}]
    assert r2.data == [{"hub": "TTF", "mid": 42.5}]
    assert r3.data == [{"hub": "TTF", "mid": 99.0}]
    assert call_count == 3
    assert seen_headers[0]["authorization"] == "Bearer tok-a"
    assert seen_headers[0]["x-eurogas-identity"] == "id-a"
    assert seen_headers[1].get("if-none-match") == '"quotes-v1-a"'
    assert seen_headers[2]["authorization"] == "Bearer tok-b"
    assert "if-none-match" not in seen_headers[2]


def test_etag_cache_isolates_principals_in_shared_cache() -> None:
    cache = EtagCache(max_entries=16)
    url = "https://nexus.test/api/market/quotes"
    k1 = cache.make_key(url, {"hub": "TTF"}, {"Authorization": "Bearer a"})
    k2 = cache.make_key(url, {"hub": "TTF"}, {"Authorization": "Bearer b"})
    assert k1 != k2


def test_nexus_client_retries_429_and_503_on_get_but_never_retries_post() -> None:
    get_attempts = 0
    post_attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal get_attempts, post_attempts
        if request.method == "GET":
            get_attempts += 1
            if get_attempts == 1:
                return httpx.Response(429, headers={"Retry-After": "0"}, request=request)
            if get_attempts == 2:
                return httpx.Response(503, request=request)
            return httpx.Response(200, json=_envelope({"status": "ok"}), request=request)
        post_attempts += 1
        return httpx.Response(503, json={"detail": "overloaded"}, request=request)

    policy = RetryPolicy(max_retries=2, base_delay_seconds=0.001, max_delay_seconds=0.005)
    with NexusClient(
        "https://nexus.test",
        api_token="tok",
        fallback_to_env=False,
        retry_policy=policy,
        transport=httpx.MockTransport(handler),
    ) as client:
        data, _meta = client.get_envelope("monitoring/summary")
        assert data == {"status": "ok"}
        assert get_attempts == 3

        with pytest.raises(httpx.HTTPStatusError):
            client.post_envelope("optimization/storage-dispatch", {"facility": {}})
        assert post_attempts == 1


def test_nexus_client_lazy_iter_pages_and_to_records() -> None:
    seen_cursors: list[str | None] = []

    def handler(request: httpx.Request) -> httpx.Response:
        cursor = request.url.params.get("cursor")
        seen_cursors.append(cursor)
        if cursor is None:
            body = _envelope(
                [{"id": 1}, {"id": 2}],
                continuation={"has_more": True, "cursor": "c2"},
            )
        else:
            body = _envelope(
                [{"id": 3}],
                continuation={"has_more": False, "cursor": None},
            )
        return httpx.Response(200, json=body, request=request)

    with NexusClient(
        "https://nexus.test",
        api_token="tok",
        fallback_to_env=False,
        transport=httpx.MockTransport(handler),
    ) as client:
        pages = list(client.iter_pages("market/observations", params={"hub": "TTF"}))

    assert seen_cursors == [None, "c2"]
    assert [row["id"] for rows, _ in pages for row in rows] == [1, 2, 3]

    # SdkResult.to_records() handles list[dict], single model, and dict payloads
    meta = ResponseMeta.model_validate(_envelope([])["meta"])
    list_res = SdkResult(data=[{"hub": "TTF", "mid": 41.2}], meta=meta)
    assert list_res.to_records() == [{"hub": "TTF", "mid": 41.2}]
    dict_res = SdkResult(data={"hub": "TTF", "mid": 41.2}, meta=meta)
    assert dict_res.to_records() == [{"hub": "TTF", "mid": 41.2}]


def test_async_nexus_client_concurrent_reads_and_etag_304() -> None:
    calls = 0

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if request.url.path.endswith("/market/quotes"):
            if request.headers.get("if-none-match") == '"async-v1"':
                return httpx.Response(304, headers={"ETag": '"async-v1"'}, request=request)
            return httpx.Response(
                200,
                json=_envelope([{"hub": "TTF", "mid": 40.5}]),
                headers={"ETag": '"async-v1"'},
                request=request,
            )
        return httpx.Response(
            200,
            json=_envelope(
                {
                    "status": "ok",
                    "service": "eurogas-nexus",
                    "version": "1.0.0-beta",
                    "profile": "release",
                }
            ),
            request=request,
        )

    async def _run() -> tuple[list[dict], list[dict], str]:
        async with AsyncNexusClient(
            "https://nexus.test",
            api_token="tok",
            fallback_to_env=False,
            transport=httpx.MockTransport(handler),
        ) as client:
            q1 = await client.market.quotes(hub="TTF")
            q2, health = await asyncio.gather(
                client.market.quotes(hub="TTF"),
                client.health.live(),
            )
            return q1.data, q2.data, health.status

    d1, d2, status = asyncio.run(_run())
    assert d1 == [{"hub": "TTF", "mid": 40.5}]
    assert d2 == [{"hub": "TTF", "mid": 40.5}]
    assert status == "ok"
    assert calls == 3


def test_wave11_quant_sdk_wrappers_storage_extrinsic_and_lng_milp(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    extrinsic_body = _envelope(
        {
            "intrinsic_value_gbp": 120_000.0,
            "rolling_intrinsic_value_gbp": 145_000.0,
            "lsmc_total_value_gbp": 152_000.0,
            "extrinsic_rolling_intrinsic_gbp": 25_000.0,
            "extrinsic_lsmc_gbp": 32_000.0,
            "extrinsic_value_gbp": 32_000.0,
            "total_value_gbp": 152_000.0,
            "extrinsic_share_pct": 21.05,
            "delta_hedge_mwh": [{"period_id": "2026-07", "net_sell_mwh": -10_000.0}],
            "path_value_p10_gbp": 110_000.0,
            "path_value_p50_gbp": 150_000.0,
            "path_value_p90_gbp": 195_000.0,
            "lsmc_paths": 256,
            "rolling_intrinsic_paths": 32,
            "inventory_grid_points": 11,
            "solve_ms": 14.2,
            "method": "highs_rolling_intrinsic_and_lsmc_v1",
        }
    )
    milp_body = _envelope(
        {
            "feasible": True,
            "status": "optimal",
            "total_portfolio_margin_eur": 3_250_000.0,
            "total_loaded_mwh": 950_000.0,
            "total_delivered_mwh": 935_000.0,
            "total_boil_off_lost_mwh": 15_000.0,
            "assignments": [
                {
                    "cargo_id": "C1",
                    "terminal_id": "GATE",
                    "hub": "TTF",
                    "speed_mode": "eco",
                    "voyage_days": 14,
                    "berth_day": 15,
                    "anchorage_wait_days": 1,
                    "loaded_energy_mwh": 950_000.0,
                    "delivered_energy_mwh": 935_000.0,
                    "boil_off_lost_mwh": 15_000.0,
                    "voyage_cost_eur": 820_000.0,
                    "demurrage_cost_eur": 85_000.0,
                    "regas_cost_eur": 410_000.0,
                    "gross_revenue_eur": 4_565_000.0,
                    "net_margin_eur": 3_250_000.0,
                    "netback_eur_mwh": 3.48,
                }
            ],
            "terminal_schedules": [
                {
                    "terminal_id": "GATE",
                    "hub": "TTF",
                    "daily_unload_mwh": [0.0, 935_000.0],
                    "daily_sendout_mwh": [400_000.0, 400_000.0],
                    "daily_ending_tank_mwh": [1_000_000.0, 1_535_000.0],
                    "peak_tank_utilization_pct": 62.5,
                }
            ],
            "switching_prices": [
                {
                    "cargo_id": "C1",
                    "base_terminal_id": "GATE",
                    "base_hub": "TTF",
                    "base_hub_price_eur_mwh": 41.0,
                    "alternative_terminal_id": "ISLE_OF_GRAIN",
                    "alternative_hub": "NBP",
                    "alternative_hub_price_eur_mwh": 40.5,
                    "alternative_speed_mode": "eco",
                    "switching_price_eur_mwh": 41.35,
                    "switching_price_usd_mmbtu": 13.09,
                    "switching_spread_eur_mwh": 0.35,
                    "distance_to_switch_eur_mwh": 0.85,
                    "delivered_energy_alt_mwh": 933_000.0,
                    "boil_off_delta_mwh": 2_000.0,
                }
            ],
            "solve_ms": 6.4,
            "solver_backend": "highs_milp",
        }
    )

    def fake_post(url: str, **kwargs: object) -> httpx.Response:
        req = httpx.Request("POST", url, content=json.dumps(kwargs.get("json", {})).encode())
        if url.endswith("/api/optimization/storage-extrinsic"):
            return httpx.Response(200, json=extrinsic_body, request=req)
        if url.endswith("/api/lng/milp/optimize"):
            return httpx.Response(200, json=milp_body, request=req)
        raise AssertionError(f"unexpected url: {url}")

    monkeypatch.setattr(httpx, "post", fake_post)

    ext = optimize_storage_extrinsic(
        "https://nexus.test",
        facility={"facility_id": "S1"},
        periods=[{"period_id": "2026-07", "forward_price_gbp_mwh": 35.0}],
    )
    assert isinstance(ext.data, StorageExtrinsicResultDTO)
    assert ext.data.extrinsic_value_gbp == pytest.approx(32_000.0)
    assert ext.data.delta_hedge_mwh[0].period_id == "2026-07"

    milp = optimize_lng_fleet_milp(
        "https://nexus.test",
        cargoes=[{"cargo_id": "C1"}],
        terminals=[{"terminal_id": "GATE"}],
        voyage_options=[{"cargo_id": "C1", "terminal_id": "GATE"}],
    )
    assert isinstance(milp.data, LngMilpResultDTO)
    assert milp.data.feasible is True
    assert milp.data.switching_prices[0].alternative_hub == "NBP"
