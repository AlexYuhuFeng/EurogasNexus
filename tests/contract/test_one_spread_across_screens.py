"""Finding 1 (acceptance 2026-12-03): one spread, one answer on every screen.

The tester read NBP against TTF, Jan-27, three ways at one moment: Operations (Today, "My
market") NBP-TTF -0.549 EUR/MWh, net -1.701, out of the money; Analysis > Spreads NBP-TTF
-3.089, net +0.839, NBP -> TTF; Opportunities TTF-NBP +7.738 p/th (+3.089 EUR/MWh), net
+2.101 p/th. Today priced each leg at the one price for the month now (the simulated feed's
live tick, NBP 105.8 p/th); the spread board priced both legs at the 2 Dec settlement closes
(NBP 99.48 p/th) and only attached the live price beside them; the scan's record was priced
at the closes because it was evaluated before the feed ticked. The transport cost (2.25
EUR/MWh, the monthly BBL route) and the forward FX were the same on all three.

``spreads_board.locational_spread`` is now the one definition: the legs at the one price,
hub minus reference, the route from the cheaper hub to the dearer one, net its absolute value
less the marginal route cost. Today and the spread board call it; the scan's locational
record states the same pair at the mids (``gross_mid``, sell minus buy) beside its
executable gross. This test reads the three for the same pair, tenor and instant.
"""

from __future__ import annotations

import importlib.util
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

import eurogas_nexus.db.models  # noqa: F401  (registers every table)
from eurogas_nexus.api.app import create_app
from eurogas_nexus.application.caller import Caller
from eurogas_nexus.application.valuation_snapshot import open_valuation_snapshot
from eurogas_nexus.db.base import Base
from eurogas_nexus.db.repositories.identity import (
    create_identity_api_key,
    create_identity_principal,
)
from eurogas_nexus.domain.valuation.periods import DeliveryPeriod
from eurogas_nexus.security.identity import legacy_public_token_principal

SEED = Path(__file__).resolve().parents[2] / "scripts" / "demo" / "seed_demo_desk.py"


@pytest.fixture
def desk(tmp_path, monkeypatch):
    url = f"sqlite+pysqlite:///{(tmp_path / 'desk.sqlite').as_posix()}"
    monkeypatch.setenv("RUNTIME_STORE_DATABASE_URL", url)
    monkeypatch.setenv("EUROGAS_NEXUS_DEMO_MARKS", "true")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("EUROGAS_NEXUS_DB_DSN", raising=False)
    engine = create_engine(url)
    Base.metadata.create_all(engine)
    spec = importlib.util.spec_from_file_location("seed_demo_desk", SEED)
    seed = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(seed)
    with Session(engine) as session:
        seed.seed(session, datetime.now(UTC), history_days=40)
        owner = create_identity_principal(
            session, name="desk-trader", display_name="Trader", role="ANALYST",
            data_scopes=["*"],
        )
        _, bearer = create_identity_api_key(
            session, owner.principal_id, display_name="desk", scopes=["*"]
        )
        session.commit()
    client = TestClient(
        create_app(),
        headers={"X-Eurogas-Identity": bearer, "X-Eurogas-Api-Key": "test-public-api-token"},
    )
    return engine, client


def _ok(response):
    assert response.status_code == 200, response.text
    return response.json()["data"]


def test_today_spreads_board_and_scan_agree_for_nbp_ttf_front_month(desk):
    engine, client = desk
    today = _ok(client.get("/api/desk/today"))
    spread = next(item for item in today["rows"][0]["market"]["spreads"]
                  if item.get("pair") == "NBP–TTF")
    assert spread.get("empty") is None, spread
    assert spread["sign"] == "NBP minus TTF" and spread["price_basis"] == "one_price"
    route = spread["route_cost"]

    board = _ok(client.get("/api/research/spreads/board?pairs=NBP-TTF"))
    [row] = board["locational"]
    month = next(t for t in row["tenors"] if t["tenor"] == "MA")
    assert month["delivery"] == spread["product"]
    assert month["sign"] == "NBP minus TTF" and month["price_basis"] == "one_price"
    # One gross, one direction, one cost, one net.
    assert month["gross"] == pytest.approx(spread["value"], abs=1e-3)
    assert month["cost"] == pytest.approx(route["value"], abs=1e-3)
    assert month["net"] == pytest.approx(route["net"], abs=1e-3)
    assert month["direction"] == f"{route['from']} → {route['to']}"
    # Each leg is the one price the key figures show for the month.
    for leg in month["legs"]:
        assert leg["native_value"] == pytest.approx(leg["resolved_price"]["value"], abs=1e-3)

    # The opportunity scan reads the same snapshot prices: its mid for TTF minus NBP, at the
    # snapshot's FX for the month, is the same spread with the opposite sign.
    first = datetime.fromisoformat(month["legs"][0]["resolved_price"]["period_start"]).date()
    period = DeliveryPeriod.month(first.year, first.month)
    with Session(engine) as session:
        reader = open_valuation_snapshot(
            session, caller=Caller(legacy_public_token_principal()), demo_desk=True
        )
        ttf = reader.price("TTF", period, "mid")
        nbp = reader.price("NBP", period, "mid")
        fx = reader.fx(nbp.currency, "EUR", period)
    mid = Decimal(ttf.value) - Decimal(nbp.value) * Decimal(fx.value)
    assert float(mid) == pytest.approx(-spread["value"], abs=0.01)
