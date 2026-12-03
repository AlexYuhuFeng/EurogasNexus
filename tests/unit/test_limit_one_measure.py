"""Finding 5a (acceptance 2026-12-03): one limit, one kind, one figure.

The tester read the Rhinmark line at 118.3 % on Limits, 121 % in Today's banner and 119 % in
the alert, and could not tell whether the banner's limit was a credit line or a mandate. The
three read the same calculation (``credit_exposure_rows``) at three instants of the simulated
feed: the replacement exposure was marked at the live tick. Credit usage is now valued at the
settlement closes (``valued_at``: "settlement"), so a tick between two reads does not move it,
and every limit row states its kind (``limit_kind``: credit_line | mandate).
"""

from __future__ import annotations

import importlib.util
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

import eurogas_nexus.db.models  # noqa: F401  (registers every table)
from eurogas_nexus.application.caller import firm_caller
from eurogas_nexus.application.limits_service import credit_exposure_rows, mandate_usage_rows
from eurogas_nexus.db.base import Base
from eurogas_nexus.db.models import MarketQuoteRecord

SEED = Path(__file__).resolve().parents[2] / "scripts" / "demo" / "seed_demo_desk.py"


@pytest.fixture
def desk(tmp_path, monkeypatch):
    url = f"sqlite+pysqlite:///{tmp_path / 'desk.sqlite'}"
    monkeypatch.setenv("RUNTIME_STORE_DATABASE_URL", url)
    monkeypatch.setenv("EUROGAS_NEXUS_DEMO_MARKS", "true")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("EUROGAS_NEXUS_DB_DSN", raising=False)
    engine = create_engine(url)
    Base.metadata.create_all(engine)
    spec = importlib.util.spec_from_file_location("seed_demo_desk", SEED)
    seed = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(seed)
    now = datetime.now(UTC)
    with Session(engine) as session:
        seed.seed(session, now, history_days=40)
        session.commit()
    return engine, now


def _ticks(now: datetime, months: int = 14) -> list[MarketQuoteRecord]:
    rows = []
    later = now + timedelta(seconds=1)  # newer than the board the seed wrote
    first = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    for k in range(months):
        start = (first + timedelta(days=32 * k)).replace(day=1)
        end = (start + timedelta(days=32)).replace(day=1)
        rows.append(MarketQuoteRecord(
            quote_id=f"tick-ttf-{start:%Y%m}", source_system="DEMO_Sim", venue="Demo",
            instrument_id=f"EEX-TTF-{start:%Y%m}", hub="TTF", product="month",
            delivery_start_utc=start.replace(hour=5), delivery_end_utc=end.replace(hour=5),
            bid_price=59.9, ask_price=60.1,
            last_price=None, currency="EUR", unit="MWh", observed_at_utc=later,
            received_at_utc=later, source_reference="test:tick", freshness="simulated",
            quality_score=0.0, simulated=True,
        ))
    return rows


def test_a_live_tick_between_two_reads_does_not_move_credit_usage(desk):
    engine, now = desk
    before = {row["counterparty_id"]: row for row in credit_exposure_rows(
        firm_caller(), now.date()).rows}
    with Session(engine) as session:
        session.add_all(_ticks(now))
        session.commit()
    after = {row["counterparty_id"]: row for row in credit_exposure_rows(
        firm_caller(), now.date()).rows}
    assert set(before) == set(after) and before
    for cpty, row in after.items():
        assert row["utilisation_pct"] == before[cpty]["utilisation_pct"], cpty
        assert row["limit_kind"] == "credit_line"
        assert row["valued_at"] == "settlement"


def test_every_mandate_row_states_its_kind(desk):
    _engine, now = desk
    rows = mandate_usage_rows(firm_caller(), now.date()).rows
    assert rows and all(row["limit_kind"] == "mandate" for row in rows)


def test_one_composed_read_builds_the_limit_inputs_once(desk, monkeypatch):
    # 2026-12-03 speed pass: Today built the position ladder seven times, five of them for the
    # same credit and mandate inputs (its tightest limit, the discoveries twice).
    from eurogas_nexus.application import position_inputs
    from eurogas_nexus.application.limits_service import credit_inputs, shared_limit_reads

    _engine, now = desk
    real = position_inputs.ladder_inputs
    calls = {"n": 0}

    def counted(*args, **kwargs):
        calls["n"] += 1
        return real(*args, **kwargs)

    monkeypatch.setattr(position_inputs, "ladder_inputs", counted)
    caller, today = firm_caller(), now.date()
    with shared_limit_reads():
        first = credit_exposure_rows(caller, today).rows
        assert credit_exposure_rows(caller, today).rows == first
        credit_inputs(caller, today)
        mandates = mandate_usage_rows(caller, today).rows
        mandates[0]["annotated"] = True  # a reader's own copy
        assert "annotated" not in mandate_usage_rows(caller, today).rows[0]
    assert calls["n"] == 2  # once for credit, once for the mandates
    credit_exposure_rows(caller, today)  # outside the block every call computes
    assert calls["n"] == 3
