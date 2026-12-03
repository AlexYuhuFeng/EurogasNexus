"""The full-curve close read does each piece of per-contract work once, with the same rows.

The position ladder's full-curve VaR reads every held hub-month's own contract closes
(``position_inputs.tenor_close_history`` through ``daily_rows(delivery_months=)``): on a
heavy book some 57 000 rows, where one contract's 270 closes repeat one metadata text and one
delivery window. Decoding that text and classifying that window row by row was most of the
read (audit 2026-12-03: 952 -> 627 ms on a 6-hub, 36-month fixture). These tests pin that each
is done once per distinct value, and that the rows are exactly what they were.
"""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta

import pytest

from eurogas_nexus.application import position_inputs
from eurogas_nexus.application.projections import daily_closes
from eurogas_nexus.security.identity import AuthenticatedPrincipal

OBSERVED = datetime(2026, 11, 17, 16, tzinfo=UTC)
JAN, FEB, MAR = (datetime(2027, m, 1, 5, tzinfo=UTC) for m in (1, 2, 3))


def _caller():
    from eurogas_nexus.application.caller import Caller

    return Caller(
        AuthenticatedPrincipal(
            principal_id="trader", name="trader", principal_type="USER", role="ANALYST",
            status="ACTIVE", data_scopes=("*",), roles=("ANALYST",),
        )
    )


@pytest.fixture
def store(tmp_path, monkeypatch):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    import eurogas_nexus.db.models  # noqa: F401
    from eurogas_nexus.db.base import Base
    from eurogas_nexus.db.models import MarketObservationRecord

    url = f"sqlite+pysqlite:///{(tmp_path / 'curve.sqlite').as_posix()}"
    engine = create_engine(url)
    Base.metadata.create_all(engine)
    jan = {"hub": "TTF", "tenor": "jan-27", "settlement": True}
    rows = [
        # Two closes of one contract: one metadata text, one window.
        ("jan-1", "TTF Jan-27", jan, "ICE", 0, 30.0, JAN, FEB),
        ("jan-2", "TTF Jan-27", jan, "ICE", 1, 31.0, JAN, FEB),
        # The same metadata text without a hub under two products: each product its own row.
        ("x-1", "TTF Feb-27", {"tenor": "feb-27"}, "ICE", 0, 32.0, FEB, MAR),
        ("x-2", "THE Feb-27", {"tenor": "feb-27"}, "ICE", 0, 33.0, FEB, MAR),
        # No metadata at all, a simulated flag, and a simulated source.
        ("none", "TTF Feb-27", None, "ICE", 1, 34.0, FEB, MAR),
        ("sim", "TTF Jan-27", {"hub": "TTF", "simulated": True}, "ICE", 2, 35.0, JAN, FEB),
        ("simsrc", "TTF Jan-27", jan, "DEMO_Sim", 2, 36.0, JAN, FEB),
    ]
    with Session(engine) as session:
        for oid, product, metadata, source, offset, price, start, end in rows:
            session.add(MarketObservationRecord(
                observation_id=oid, market_venue="ICE", product=product, price=price,
                unit="EUR/MWh", currency="EUR", period_start_utc=start, period_end_utc=end,
                observed_at_utc=OBSERVED + timedelta(days=offset, minutes=len(oid)),
                source_system=source, source_reference=oid, freshness="end_of_day",
                quality_score=1.0, research_only=True, metadata_json=metadata,
            ))
        session.commit()
    monkeypatch.setenv("RUNTIME_STORE_DATABASE_URL", url)
    return url


def _read():
    months = (date(2027, 1, 1), date(2027, 2, 1))
    return daily_closes.daily_rows(
        _caller(), date(2026, 11, 1), date(2026, 11, 30), delivery_months=months
    )


def test_each_row_reads_its_own_metadata_hub_tenor_and_flags(store):
    rows = {row["price"]: row for row in _read()}
    assert len(rows) == 7
    described = {
        price: (row["hub"], row["hub_resolved"], row["tenor"], row["settlement"],
                row["simulated"], row["price_mwh"], row["unit_mwh"])
        for price, row in rows.items()
    }
    assert described == {
        30.0: ("TTF", True, "jan-27", True, False, 30.0, "EUR/MWh"),
        31.0: ("TTF", True, "jan-27", True, False, 31.0, "EUR/MWh"),
        # No hub in the metadata: the product names it; the same text, two products.
        32.0: ("TTF", True, "feb-27", False, False, 32.0, "EUR/MWh"),
        33.0: ("THE", True, "feb-27", False, False, 33.0, "EUR/MWh"),
        # No metadata: hub from the product, the product as the tenor.
        34.0: ("TTF", True, "ttf feb-27", False, False, 34.0, "EUR/MWh"),
        35.0: ("TTF", True, "ttf jan-27", False, True, 35.0, "EUR/MWh"),
        36.0: ("TTF", True, "jan-27", True, True, 36.0, "EUR/MWh"),
    }
    assert rows[30.0]["period_start_utc"].replace(tzinfo=UTC) == JAN
    assert rows[30.0]["day"] == OBSERVED.date()


def test_metadata_text_is_decoded_once_per_distinct_text(store, monkeypatch):
    decoded: list[str] = []
    real = json.loads

    def counting(text, *args, **kwargs):
        decoded.append(text)
        return real(text, *args, **kwargs)

    monkeypatch.setattr(json, "loads", counting)
    rows = _read()
    assert len(rows) == 7
    # Five distinct (text, product) pairs among seven rows; the two Jan-27 closes share one.
    assert len(decoded) <= 5


def test_a_delivery_window_is_classified_once_per_contract(monkeypatch):
    seen: list[tuple] = []
    real = position_inputs.delivery_month

    def counting(start, end):
        seen.append((start, end))
        return real(start, end)

    monkeypatch.setattr(position_inputs, "delivery_month", counting)
    rows = [
        {"hub": "TTF", "source_system": "ICE", "day": date(2026, 11, d), "price_mwh": 30.0 + d,
         "observed_at_utc": OBSERVED + timedelta(days=d), "period_start_utc": start,
         "period_end_utc": end, "simulated": False}
        for d in range(1, 21)
        for start, end in ((JAN, FEB), (FEB, MAR), (JAN, MAR))  # the last is no month
    ]
    series = position_inputs.tenor_close_series(rows)
    assert len(seen) == 3
    assert set(series) == {("TTF", "2027-01"), ("TTF", "2027-02")}
    assert series[("TTF", "2027-02")].closes[date(2026, 11, 20)] == 50.0
    assert len(series[("TTF", "2027-01")].closes) == 20
