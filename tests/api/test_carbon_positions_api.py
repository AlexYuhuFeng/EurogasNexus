"""The carbon position and what it is worth: the firm's mark, else the licensed forward the
caller may read, else missing with the reason. A read copy of the ETRM's files; names invented."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

import eurogas_nexus.db.models  # noqa: F401  (registers every table)
from eurogas_nexus.api.app import create_app
from eurogas_nexus.application.caller import Caller
from eurogas_nexus.application.carbon_positions import (
    carbon_positions,
    firm_mark,
    firm_mark_for_year,
)
from eurogas_nexus.application.import_contracts import run_import
from eurogas_nexus.db.base import Base
from eurogas_nexus.db.models import MarketObservationRecord, TradingBookRecord
from eurogas_nexus.db.repositories.identity import (
    create_identity_api_key,
    create_identity_principal,
)
from eurogas_nexus.security.identity import AuthenticatedPrincipal

NOW = datetime(2026, 12, 19, 12, 0, tzinfo=UTC)
TODAY = date(2026, 12, 19)
HEADER = (
    "trade_id,book_id,allowance,instrument,side,quantity_t,price,price_unit,trade_date,"
    "delivery_date,trade_time,strike,option_type,premium,venue,counterparty,status,booked_at"
)
DEALS = HEADER + """
C-1,CARB-A,EUA,future,BUY,50000,71.40,EUR/t,2026-11-24,2026-12-14,,,,,ICE,Heron,,
C-2,CARB-A,EUA,future,SELL,20000,71.90,EUR/t,2026-11-25,2026-12-14,,,,,ICE,Heron,,
C-3,CARB-A,EUA,future,BUY,8000,73.00,EUR/t,2026-11-25,2027-12-13,,,,,ICE,Heron,,
C-4,CARB-A,EUA,auction,BUY,25000,72.10,EUR/t,2026-11-26,2026-12-30,,,,,AUCTION,,,
C-5,CARB-A,EUA,option,BUY,100000,,EUR/t,2026-11-27,2026-12-10,,80,call,2.35,ICE,,,
C-6,CARB-A,EUA,future,SELL,9999,71.00,EUR/t,2026-11-23,2026-12-14,,,,,ICE,,cancelled,
C-7,CARB-A,UKA,future,BUY,20000,48.60,GBP/t,2026-11-24,2026-12-16,,,,,ICE,,,
C-8,CARB-B,EUA,spot,BUY,3000,70.00,EUR/t,2026-12-01,2026-12-03,,,,,EEX,,,
"""
MARKS = """allowance,contract,mark_date,price,price_unit,source
EUA,Dec-26,2026-12-17,71.00,EUR/t,Invented curve
EUA,Dec-26,2026-12-18,71.55,EUR/t,Invented curve
EUA,spot,2026-12-18,71.20,EUR/t,Invented curve
"""


@pytest.fixture
def engine(tmp_path, monkeypatch):
    url = f"sqlite+pysqlite:///{(tmp_path / 'carbon.sqlite').as_posix()}"
    monkeypatch.setenv("RUNTIME_STORE_DATABASE_URL", url)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("EUROGAS_NEXUS_DB_DSN", raising=False)
    engine = create_engine(url)
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        for book, entity in (("CARB-A", "LE1"), ("CARB-B", "LE2")):
            session.add(
                TradingBookRecord(
                    book_id=book, name=book, legal_entity=entity, region="NWE",
                    business="Carbon", base_currency="EUR", commodities=["carbon"],
                    active=True, updated_by="test", updated_at_utc=NOW,
                )
            )
        session.commit()
    return engine


def _import(engine, contract, text) -> None:
    with Session(engine) as session:
        report = run_import(
            contract, text, system="Etrm", session=session, commit=True, now=NOW
        )
        assert not report.file_refused, report.as_dict()
        session.commit()


def _caller(*scopes: str) -> Caller:
    return Caller(
        AuthenticatedPrincipal(
            principal_id="p-test", name="test", principal_type="user", role="TRADER",
            status="active", data_scopes=scopes,
        )
    )


def _forward(engine, *, source="ICE_ENDEX", product="EUA Dec-27", price=74.5, unit="EUR/t"):
    with Session(engine) as session:
        session.add(
            MarketObservationRecord(
                observation_id=f"o-{source}-{product}", market_venue="ICE Endex", product=product,
                price=price, unit=unit, currency=unit[:3], period_start_utc=NOW,
                period_end_utc=NOW, observed_at_utc=datetime(2026, 12, 18, 18, tzinfo=UTC),
                source_system=source, source_reference="ref", freshness="end_of_day",
                quality_score=1.0, research_only=True, metadata_json={"hub": "EUA"},
            )
        )
        session.commit()


def _rows(payload):
    return {(r["book_id"], r["allowance"], r["contract"]): r for r in payload["rows"]}


def test_positions_net_per_book_allowance_and_contract_and_leave_out_a_cancelled_deal(engine):
    _import(engine, "etrm.carbon_deals.v1", DEALS)
    with Session(engine) as session:
        payload = carbon_positions(session, caller=_caller("*"), as_of=TODAY)
    rows = _rows(payload)
    assert set(rows) == {
        ("CARB-A", "EUA", "Dec-26"), ("CARB-A", "EUA", "Dec-27"), ("CARB-A", "EUA", "spot"),
        ("CARB-A", "UKA", "Dec-26"), ("CARB-B", "EUA", "spot"),
    }  # fmt: skip
    dec26 = rows[("CARB-A", "EUA", "Dec-26")]
    assert dec26["net_t"] == 30000.0 and dec26["expired"] is True  # C-6 cancelled: not counted
    assert rows[("CARB-A", "EUA", "spot")]["pending_delivery_t"] == 25000.0  # the auction
    assert [d["trade_id"] for d in dec26["provenance"]["deals"]] == ["C-1", "C-2"]
    assert dec26["provenance"]["deals"][0]["counterparty"] == "Heron"
    (option,) = payload["options"]
    assert (option["long_notional_t"], option["delta"]) == (100000.0, None)
    assert option["delta_note"] == "delta not computed"
    assert "ETRM is the record" in payload["statement"]
    with Session(engine) as session:
        only_b = carbon_positions(session, caller=_caller("*"), as_of=TODAY, book_id="CARB-B")
    assert {r["book_id"] for r in only_b["rows"]} == {"CARB-B"}


def test_a_deal_dated_after_the_day_asked_is_not_in_that_days_position(engine):
    _import(engine, "etrm.carbon_deals.v1", DEALS)
    with Session(engine) as session:
        payload = carbon_positions(session, caller=_caller("*"), as_of=date(2026, 11, 24))
    assert _rows(payload)[("CARB-A", "EUA", "Dec-26")]["net_t"] == 50000.0
    assert ("CARB-B", "EUA", "spot") not in _rows(payload)


def test_a_position_is_valued_at_the_firms_latest_mark_and_says_so(engine):
    _import(engine, "etrm.carbon_deals.v1", DEALS)
    _import(engine, "etrm.carbon_marks.v1", MARKS)
    with Session(engine) as session:
        payload = carbon_positions(session, caller=_caller(), as_of=TODAY)  # no licence needed
    rows = _rows(payload)
    expired = rows[("CARB-A", "EUA", "Dec-26")]  # expired: priced at spot, said so
    assert expired["valuation"]["state"] == "held"
    assert expired["valuation"]["basis"] == "firm_mark"
    assert expired["valuation"]["contract_priced"] == "spot"
    assert expired["valuation"]["price"] == 71.2 and expired["value"] == 2136000.0
    assert expired["valuation"]["label"].startswith("firm's mark, 2026-12-18")
    assert expired["valuation"]["source"] == "Invented curve"
    spot = rows[("CARB-A", "EUA", "spot")]
    assert spot["value"] == round(25000 * 71.2, 2) and spot["valuation"]["age_days"] == 1
    # The firm's own mark is the newest on or before the day: an older day reads the older one.
    with Session(engine) as session:
        assert firm_mark(session, "EUA", "Dec-26", date(2026, 12, 17)).price == Decimal("71.00")
        assert firm_mark(session, "EUA", "Dec-26", date(2026, 12, 16)) is None
        assert firm_mark_for_year(session, 2026, as_of=TODAY).label.startswith(
            "firm's mark, 2026-12-18 (EUA Dec-26; Invented curve)"
        )
        assert firm_mark_for_year(session, 2027, as_of=TODAY) is None


def test_without_a_mark_the_licensed_forward_values_it_for_a_caller_who_may_read_it(engine):
    _import(engine, "etrm.carbon_deals.v1", DEALS)
    _forward(engine)
    with Session(engine) as session:
        entitled = _rows(carbon_positions(session, caller=_caller("ICE_ENDEX"), as_of=TODAY))
        unlicensed = _rows(carbon_positions(session, caller=_caller("EEX"), as_of=TODAY))
    dec27 = entitled[("CARB-A", "EUA", "Dec-27")]
    assert dec27["valuation"]["state"] == "indicative"
    assert dec27["valuation"]["basis"] == "licensed_forward"
    assert dec27["valuation"]["price"] == 74.5 and dec27["value"] == 596000.0
    assert "indicative" in dec27["valuation"]["label"]
    missing = unlicensed[("CARB-A", "EUA", "Dec-27")]
    assert missing["valuation"]["state"] == "missing" and missing["value"] is None
    assert "no firm mark and no licensed forward you may read" in missing["valuation"]["reason"]


def test_the_firms_mark_wins_over_a_licensed_forward_and_a_simulated_row_is_never_read(engine):
    _import(engine, "etrm.carbon_deals.v1", DEALS)
    _import(engine, "etrm.carbon_marks.v1", MARKS)
    _forward(engine, product="EUA Dec-26", price=99.0)
    _forward(engine, source="DEMO_Sim", product="EUA Dec-27", price=11.0)
    with Session(engine) as session:
        rows = _rows(carbon_positions(session, caller=_caller("*"), as_of=TODAY))
    assert rows[("CARB-A", "EUA", "spot")]["valuation"]["basis"] == "firm_mark"
    assert rows[("CARB-A", "EUA", "Dec-27")]["valuation"]["state"] == "missing"  # demo: skipped
    uka = rows[("CARB-A", "UKA", "Dec-26")]
    assert uka["valuation"]["state"] == "missing" and uka["valuation"]["unit"] == "GBP/t"


def test_a_licensed_forward_in_the_wrong_unit_is_not_used(engine):
    _import(engine, "etrm.carbon_deals.v1", DEALS)
    _forward(engine, product="EUA Dec-27", unit="USD/t")
    with Session(engine) as session:
        rows = _rows(carbon_positions(session, caller=_caller("*"), as_of=TODAY))
    assert rows[("CARB-A", "EUA", "Dec-27")]["valuation"]["state"] == "missing"


def test_totals_are_per_allowance_in_its_own_currency_and_name_what_is_unvalued(engine):
    _import(engine, "etrm.carbon_deals.v1", DEALS)
    _import(engine, "etrm.carbon_marks.v1", MARKS)
    with Session(engine) as session:
        payload = carbon_positions(session, caller=_caller(), as_of=TODAY)
    totals = {t["allowance"]: t for t in payload["totals"]}
    assert totals["EUA"]["currency"] == "EUR" and totals["EUA"]["unit"] == "EUR/t"
    assert totals["EUA"]["net_t"] == 30000.0 + 8000.0 + 25000.0 + 3000.0
    assert totals["EUA"]["unvalued_t"] == 8000.0  # Dec-27 has no mark
    assert totals["UKA"]["currency"] == "GBP" and totals["UKA"]["unvalued_t"] == 20000.0


def _clients(engine):
    clients = {}
    with Session(engine) as session:
        for name, scopes in (
            ("head", ["*", "BOOKS:*"]),
            ("carb_b", ["BOOKS:BOOK:CARB-B"]),
        ):
            principal = create_identity_principal(
                session, name=name, display_name=name, role="ANALYST", data_scopes=scopes
            )
            _, bearer = create_identity_api_key(session, principal.principal_id, scopes=["*"])
            clients[name] = bearer
        session.commit()
    app = create_app()
    return {
        name: TestClient(
            app,
            headers={"X-Eurogas-Api-Key": "test-public-api-token", "X-Eurogas-Identity": bearer},
        )
        for name, bearer in clients.items()
    }


def test_the_route_serves_the_positions_and_only_the_books_the_caller_may_see(engine):
    _import(engine, "etrm.carbon_deals.v1", DEALS)
    _import(engine, "etrm.carbon_marks.v1", MARKS)
    clients = _clients(engine)
    head = clients["head"].get("/api/portfolio/carbon-positions", params={"as_of": "2026-12-19"})
    assert head.status_code == 200, head.text
    data = head.json()["data"]
    assert {r["book_id"] for r in data["rows"]} == {"CARB-A", "CARB-B"}
    assert data["contract_ids"] == ["etrm.carbon_deals.v1", "etrm.carbon_marks.v1"]
    assert head.json()["meta"]["research_only"] is True
    narrow = clients["carb_b"].get(
        "/api/portfolio/carbon-positions", params={"as_of": "2026-12-19"}
    )
    assert narrow.status_code == 200, narrow.text
    assert {r["book_id"] for r in narrow.json()["data"]["rows"]} == {"CARB-B"}
    assert narrow.json()["data"]["options"] == []
