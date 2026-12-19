"""``etrm.carbon_deals.v1`` and ``etrm.carbon_marks.v1``: the carbon desk's deals and marks.

Each file is checked row by row (a refused row names its line and reason), a re-sent row changes
nothing, a cancelled deal keeps its row, and nothing is written to the ETRM (AGENTS.md rule 8).
Every name in the files is invented.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

import eurogas_nexus.db.models  # noqa: F401  (registers every table)
from eurogas_nexus.application.import_contracts import (
    CONTRACTS,
    SKIP_ROWS,
    ImportContractError,
    run_import,
)
from eurogas_nexus.db.base import Base
from eurogas_nexus.db.models import CarbonDealRecord, CarbonMarkRecord, TradingBookRecord

NOW = datetime(2026, 12, 19, 12, 0, tzinfo=UTC)
DEALS_HEADER = (
    "trade_id,book_id,allowance,instrument,side,quantity_t,price,price_unit,trade_date,"
    "delivery_date,trade_time,strike,option_type,premium,venue,counterparty,status,booked_at"
)
DEALS = DEALS_HEADER + """
C-1,CARB-A,EUA,future,BUY,50000,71.40,EUR/t,2026-11-24,2026-12-14,2026-11-24T09:12:00Z,,,,ice,Heron,,
C-2,CARB-A,UKA,spot,SELL,"10,000",48.10,GBP/t,2026-11-25,2026-11-27,,,,,EEX,,,
C-3,CARB-A,EUA,option,BUY,100000,,EUR/t,2026-11-27,2026-12-10,,80,CALL,2.35,ICE,,,
C-4,CARB-A,EUA,auction,buy,25000,72.1,EUR/t,2026-11-26,2026-11-30,,,,,AUCTION,,,
"""
MARKS_HEADER = "allowance,contract,mark_date,price,price_unit,source"
MARKS = MARKS_HEADER + """
EUA,Dec-26,2026-12-18,71.55,EUR/t,Invented end-of-day curve
EUA,spot,2026-12-18,71.2,EUR/t,Invented end-of-day curve
UKA,DEC 2027,2026-12-18,49.9,GBP/t,Invented end-of-day curve
"""


@pytest.fixture
def store(tmp_path):
    url = f"sqlite+pysqlite:///{(tmp_path / 'carbon.sqlite').as_posix()}"
    engine = create_engine(url)
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        for book in ("CARB-A", "CARB-B"):
            session.add(
                TradingBookRecord(
                    book_id=book, name=book, legal_entity="LE1", region="NWE", business="Carbon",
                    base_currency="EUR", commodities=["carbon"], active=True,
                    updated_by="test", updated_at_utc=NOW,
                )
            )
        session.commit()
    return engine


def _run(engine, contract, text, *, commit=False, on_error="reject_file"):
    with Session(engine) as session:
        report = run_import(
            contract, text, system="Etrm", file_name="carbon.csv", session=session,
            on_error=on_error, commit=commit, now=NOW,
        )
        session.commit() if commit else session.rollback()
    return report


def _one(header: str, row: str) -> str:
    return f"{header}\n{row}\n"


def _refusal(contract: str, header: str, row: str, engine=None) -> str:
    report = _run(engine, contract, _one(header, row)) if engine is not None else run_import(
        contract, _one(header, row), system="Etrm", now=NOW
    )
    assert report.file_refused and len(report.refused) == 1, report.as_dict()
    return report.refused[0].reason_code


def test_both_contracts_are_versioned_and_listed() -> None:
    assert {"etrm.carbon_deals.v1", "etrm.carbon_marks.v1"} <= set(CONTRACTS)
    deals = CONTRACTS["etrm.carbon_deals.v1"]
    assert deals.key == "(system, trade_id)"
    assert set(deals.required) == {
        "trade_id", "book_id", "allowance", "instrument", "side", "quantity_t", "price",
        "price_unit", "trade_date", "delivery_date",
    }  # fmt: skip
    marks = CONTRACTS["etrm.carbon_marks.v1"]
    assert marks.required == (
        "allowance", "contract", "mark_date", "price", "price_unit", "source",
    )  # fmt: skip
    for contract in (deals, marks):
        assert "2026-12-19" in contract.notes and "UK ETS maritime" in contract.notes


def test_deals_are_stored_as_the_etrm_sent_them_and_a_re_import_changes_nothing(store) -> None:
    dry = _run(store, "etrm.carbon_deals.v1", DEALS)
    assert (dry.created, dry.committed) == (4, False)
    with Session(store) as session:
        assert session.query(CarbonDealRecord).count() == 0
    first = _run(store, "etrm.carbon_deals.v1", DEALS, commit=True)
    assert (first.created, first.updated, first.unchanged, first.refused) == (4, 0, 0, [])
    with Session(store) as session:
        future = session.get(CarbonDealRecord, "ETRM:C-1")
        assert (future.allowance, future.instrument, future.side) == ("EUA", "future", "BUY")
        assert future.quantity_t == Decimal("50000") and future.contract_year == 2026
        assert future.price_unit == "EUR/t" and future.price_currency == "EUR"
        assert future.venue == "ICE" and future.counterparty == "Heron"
        uka = session.get(CarbonDealRecord, "ETRM:C-2")
        assert uka.quantity_t == Decimal("10000") and uka.price_currency == "GBP"
        option = session.get(CarbonDealRecord, "ETRM:C-3")
        assert option.price is None and option.option_type == "call"
        assert (option.strike, option.premium) == (Decimal("80"), Decimal("2.35"))
        auction = session.get(CarbonDealRecord, "ETRM:C-4")
        assert auction.side == "BUY" and auction.delivery_date == date(2026, 11, 30)
        changed_at = future.changed_at_utc
    again = _run(store, "etrm.carbon_deals.v1", DEALS, commit=True)
    assert (again.created, again.updated, again.unchanged) == (0, 0, 4)
    with Session(store) as session:  # an equal row is not written again
        assert session.get(CarbonDealRecord, "ETRM:C-1").changed_at_utc == changed_at
    # The same number written another way is the same row.
    same = DEALS.replace("71.40", "71.4").replace("50000", "50000.0")
    assert _run(store, "etrm.carbon_deals.v1", same, commit=True).unchanged == 4


def test_an_amended_deal_replaces_its_values_and_a_cancelled_one_keeps_its_row(store) -> None:
    _run(store, "etrm.carbon_deals.v1", DEALS, commit=True)
    amended = DEALS.replace("50000,71.40", "60000,71.40")
    report = _run(store, "etrm.carbon_deals.v1", amended, commit=True)
    assert (report.updated, report.unchanged, report.removed) == (1, 3, 0)
    cancelled = amended.replace(",ice,Heron,,", ",ice,Heron,Cancelled,")
    report = _run(store, "etrm.carbon_deals.v1", cancelled, commit=True)
    assert (report.removed, report.updated) == (1, 0)
    with Session(store) as session:
        held = session.get(CarbonDealRecord, "ETRM:C-1")
        assert held.status == "cancelled" and held.quantity_t == Decimal("60000")
        assert session.query(CarbonDealRecord).count() == 4
    assert _run(store, "etrm.carbon_deals.v1", cancelled, commit=True).unchanged == 4


_GOOD = {
    "trade_id": "C-9", "book_id": "CARB-A", "allowance": "EUA", "instrument": "spot",
    "side": "BUY", "quantity_t": "1", "price": "70", "price_unit": "EUR/t",
    "trade_date": "2026-11-24", "delivery_date": "2026-11-26", "trade_time": "", "strike": "",
    "option_type": "", "premium": "", "venue": "", "counterparty": "", "status": "",
    "booked_at": "",
}  # fmt: skip
_OPTION = {
    "instrument": "option", "price": "", "strike": "80", "option_type": "call", "premium": "2",
    "delivery_date": "2026-12-10",
}  # fmt: skip
_FUTURE = {"instrument": "future", "delivery_date": "2026-12-14"}


def _deal_row(base: dict[str, str], **changes: str) -> str:
    return ",".join({**_GOOD, **base, **changes}[name] for name in DEALS_HEADER.split(","))


@pytest.mark.parametrize(
    ("row", "code"),
    [
        (_deal_row({}, book_id="NOPE"), "book_unknown"),
        (_deal_row({}, allowance="EUAA"), "allowance_unknown"),
        (_deal_row({}, instrument="swap"), "instrument_unknown"),
        (_deal_row({}, side="HOLD"), "side_invalid"),
        (_deal_row({}, quantity_t="0"), "quantity_not_positive"),
        (_deal_row({}, quantity_t="-5"), "quantity_not_positive"),
        (_deal_row({}, quantity_t="ten"), "number_invalid"),
        (_deal_row({}, price_unit="GBP/t"), "price_unit_mismatch"),
        (_deal_row({}, allowance="UKA"), "price_unit_mismatch"),
        (_deal_row({}, price_unit="EUR/MWh"), "price_unit_mismatch"),
        (_deal_row({}, price=""), "value_required"),
        (_deal_row({}, price="0"), "quantity_not_positive"),
        (_deal_row({}, trade_date="2026-13-24"), "date_invalid"),
        (_deal_row({}, delivery_date="2026-11-20"), "period_reversed"),
        (_deal_row(_FUTURE, delivery_date="2027-03-15"), "contract_not_december"),
        (_deal_row(_FUTURE, strike="80"), "option_fields_on_non_option"),
        (_deal_row(_OPTION, option_type="straddle"), "option_type_invalid"),
        (_deal_row(_OPTION, strike=""), "value_required"),
        (_deal_row(_OPTION, premium=""), "value_required"),
        (_deal_row({}, status="pending"), "status_invalid"),
        (_deal_row({}, trade_time="noon"), "time_invalid"),
        (_deal_row({}, trade_id=""), "value_required"),
    ],
)
def test_each_bad_deal_row_is_refused_with_its_reason(store, row, code) -> None:
    assert _refusal("etrm.carbon_deals.v1", DEALS_HEADER, row, store) == code


def test_skip_rows_stores_the_good_rows_and_names_the_bad_ones(store) -> None:
    text = DEALS + "C-5,CARB-A,EUA,future,BUY,1,70,EUR/t,2026-11-24,2027-06-15,,,,,,,,\n"
    refused = _run(store, "etrm.carbon_deals.v1", text, commit=True)
    assert refused.file_refused and refused.accepted == 4
    with Session(store) as session:
        assert session.query(CarbonDealRecord).count() == 0
    kept = _run(store, "etrm.carbon_deals.v1", text, commit=True, on_error=SKIP_ROWS)
    assert (kept.created, [(r.line, r.reason_code) for r in kept.refused]) == (
        4, [(6, "contract_not_december")]
    )


def test_a_duplicate_trade_id_in_one_file_is_refused(store) -> None:
    text = DEALS + DEALS.splitlines()[1] + "\n"
    report = _run(store, "etrm.carbon_deals.v1", text)
    assert [r.reason_code for r in report.refused] == ["duplicate_key"]


def test_a_file_with_a_bank_account_or_a_secret_column_is_refused_whole() -> None:
    for column in ("iban", "api_key"):
        text = DEALS.replace("counterparty,", f"{column},", 1)
        with pytest.raises(ImportContractError) as raised:
            run_import("etrm.carbon_deals.v1", text, system="Etrm", now=NOW)
        assert raised.value.code == "column_forbidden"
    with pytest.raises(ImportContractError) as raised:
        run_import("etrm.carbon_deals.v1", DEALS.replace("quantity_t,", "qty,"), system="Etrm")
    assert raised.value.code == "column_missing"


def test_marks_are_read_as_the_firms_own_and_a_re_import_changes_nothing(store) -> None:
    first = _run(store, "etrm.carbon_marks.v1", MARKS, commit=True)
    assert (first.created, first.refused) == (3, [])
    with Session(store) as session:
        dec = session.get(CarbonMarkRecord, "ETRM:EUA:Dec-26:2026-12-18")
        assert dec.price == Decimal("71.55") and dec.source == "Invented end-of-day curve"
        assert session.get(CarbonMarkRecord, "ETRM:UKA:Dec-27:2026-12-18") is not None
    again = _run(store, "etrm.carbon_marks.v1", MARKS, commit=True)
    assert (again.created, again.updated, again.unchanged) == (0, 0, 3)
    moved = _run(store, "etrm.carbon_marks.v1", MARKS.replace("71.55", "71.6"), commit=True)
    assert (moved.updated, moved.unchanged) == (1, 2)
    with Session(store) as session:
        assert session.get(CarbonMarkRecord, "ETRM:EUA:Dec-26:2026-12-18").price == Decimal("71.6")


@pytest.mark.parametrize(
    ("row", "code"),
    [
        ("CO2,spot,2026-12-18,71,EUR/t,x", "allowance_unknown"),
        ("EUA,Mar-27,2026-12-18,71,EUR/t,x", "contract_invalid"),
        ("EUA,Dec-1999,2026-12-18,71,EUR/t,x", "contract_invalid"),
        ("EUA,spot,2026-12-18,71,GBP/t,x", "price_unit_mismatch"),
        ("EUA,spot,2026-12-18,-1,EUR/t,x", "quantity_not_positive"),
        ("EUA,spot,2026-12-18,abc,EUR/t,x", "number_invalid"),
        ("EUA,spot,2026-12-18,71,EUR/t,", "value_required"),
        ("EUA,spot,2026-12-20,71,EUR/t,x", "date_in_future"),
        ("EUA,Dec-25,2026-01-05,71,EUR/t,x", "contract_expired"),
        ("EUA,spot,18-12-2026,71,EUR/t,x", "date_invalid"),
    ],
)
def test_each_bad_mark_row_is_refused_with_its_reason(row, code) -> None:
    assert _refusal("etrm.carbon_marks.v1", MARKS_HEADER, row) == code


def test_the_contract_spellings_of_a_december_are_one_contract(store) -> None:
    text = MARKS_HEADER + "\n" + "\n".join(
        f"EUA,{name},2026-12-18,71,EUR/t,x" for name in ("Dec-27", "DEC27", "december 2027")
    )
    report = _run(store, "etrm.carbon_marks.v1", text)
    assert [r.reason_code for r in report.refused] == ["duplicate_key", "duplicate_key"]
