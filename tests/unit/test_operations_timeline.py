"""Operations' rolling timeline (web client stage 2): every flow per hub and gas day, no sums.

The read composes the gas-day lines, the hub balances and the checklist; it stores nothing and
sends nothing. These tests run it on the seeded demo desk.
"""

from __future__ import annotations

import importlib.util
import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

import eurogas_nexus.db.models  # noqa: F401  (registers every table)
from eurogas_nexus.application.caller import Caller
from eurogas_nexus.application.operations_timeline import (
    DEFAULT_DAYS,
    MAX_DAYS,
    TRACKED_DAYS,
    operations_timeline,
)
from eurogas_nexus.db.base import Base
from eurogas_nexus.security import portfolio_scope
from eurogas_nexus.security.identity import AuthenticatedPrincipal

SEED = Path(__file__).resolve().parents[2] / "scripts" / "demo" / "seed_demo_desk.py"
NOW = datetime(2026, 11, 7, 7, tzinfo=UTC)


def _caller(*scopes: str) -> Caller:
    return Caller(
        AuthenticatedPrincipal(
            principal_id="p-analyst",
            name="analyst",
            principal_type="USER",
            role="ANALYST",
            status="ACTIVE",
            data_scopes=scopes,
            roles=("ANALYST",),
        )
    )


@pytest.fixture
def desk(tmp_path, monkeypatch):
    url = f"sqlite+pysqlite:///{tmp_path / 'desk.sqlite'}"
    monkeypatch.setenv("RUNTIME_STORE_DATABASE_URL", url)
    monkeypatch.setenv("EUROGAS_NEXUS_DEMO_MARKS", "true")
    engine = create_engine(url)
    Base.metadata.create_all(engine)
    spec = importlib.util.spec_from_file_location("seed_demo_desk", SEED)
    seed = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(seed)
    with Session(engine) as session:
        seed.seed(session, NOW)
        session.commit()
    return engine


def _timeline(engine, caller, days=DEFAULT_DAYS):
    with Session(engine) as session:
        return operations_timeline(session, caller, now=NOW, days=days)


def test_every_flow_per_hub_and_day_in_the_hubs_unit_with_statuses_on_tracked_days(desk):
    data = _timeline(desk, _caller("DEMO", "BOOKS:*"))
    assert [day["gas_day"] for day in data["days"]][:2] == ["2026-11-07", "2026-11-08"]
    assert len(data["days"]) == DEFAULT_DAYS
    assert [day["tracked"] for day in data["days"]] == [True] * TRACKED_DAYS + [False] * (
        DEFAULT_DAYS - TRACKED_DAYS)
    assert data["populated"] is True
    hubs = {hub["hub"]: hub for hub in data["hubs"]}
    # NBP first, in therms a day; the continent in MWh a day.
    assert data["hubs"][0]["hub"] == "NBP"
    assert hubs["NBP"]["unit"] == "th/d"
    assert all(hub["unit"] == "MWh/d" for name, hub in hubs.items() if name != "NBP")
    tracked = {day["gas_day"] for day in data["days"] if day["tracked"]}
    statuses = 0
    for hub in data["hubs"]:
        assert hub["rows"], hub["hub"]
        for row in hub["rows"]:
            assert row["group"] in {"entry", "send_out", "storage", "other", "trades"}
            for day, cell in row["days"].items():
                assert cell["quantity"]["unit"] == hub["unit"], (hub["hub"], row["key"])
                # Signed into the hub: in is positive, out negative.
                if row["direction"] == "in":
                    assert cell["quantity"]["mwh"] >= 0
                else:
                    assert cell["quantity"]["mwh"] <= 0
                if cell["status"] is not None:
                    statuses += 1
                    assert day in tracked
                    assert cell["status"]["status"] in data["statuses"]
        # One balance per hub and gas day; never a total across hubs or days.
        assert len({day["gas_day"] for day in hub["days"]}) == len(hub["days"])
    assert statuses > 0
    text = json.dumps(data)
    assert '"total' not in text
    assert data["execution"].startswith("none")


def test_days_are_bounded_and_a_caller_without_books_reads_an_empty_timeline(desk, monkeypatch):
    assert len(_timeline(desk, _caller("DEMO", "BOOKS:*"), days=99)["days"]) == MAX_DAYS
    assert len(_timeline(desk, _caller("DEMO", "BOOKS:*"), days=1)["days"]) == TRACKED_DAYS
    monkeypatch.setenv(portfolio_scope.ISOLATION_ENV, "true")
    portfolio_scope.set_request_scope(("DEMO", "BOOKS:BOOK:SOMEONE-ELSES"))
    try:
        empty = _timeline(desk, _caller("DEMO", "BOOKS:BOOK:SOMEONE-ELSES"))
    finally:
        portfolio_scope._current.set(None)
    assert empty["populated"] is False
    assert empty["empty"]["code"] == "no_flows"
    assert all(not hub["rows"] for hub in empty["hubs"])


def test_the_route_serves_the_read_and_refuses_an_out_of_range_window(desk):
    from eurogas_nexus.api.app import create_app

    client = TestClient(create_app())
    response = client.get("/api/desk/operations/timeline", params={"days": 3})
    assert response.status_code == 200, response.text
    body = response.json()
    assert len(body["data"]["days"]) == 3
    assert body["meta"]["source_references"] == ["runtime-postgresql:desk-operations-timeline"]
    assert client.get("/api/desk/operations/timeline", params={"days": 1}).status_code == 422
    assert client.get("/api/desk/operations/timeline", params={"days": 15}).status_code == 422
