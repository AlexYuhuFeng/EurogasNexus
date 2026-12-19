"""The licensed EUA forward reaches the cargo netback through the valuation snapshot: read in
EUR/t through the caller's entitlement, labelled indicative, frozen and replayed like any input.
Names invented."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

import eurogas_nexus.db.models  # noqa: F401  (registers every table)
from eurogas_nexus.application import lng_cargo_netback as netback
from eurogas_nexus.application.caller import Caller
from eurogas_nexus.application.valuation_snapshot import (
    freeze_snapshot,
    open_valuation_snapshot,
    replay_snapshot,
)
from eurogas_nexus.db.base import Base
from eurogas_nexus.db.models import CarbonMarkRecord, MarketObservationRecord
from eurogas_nexus.domain.valuation.periods import DeliveryPeriod
from eurogas_nexus.domain.valuation.snapshot import InputKind, carbon_price_key
from eurogas_nexus.security.identity import AuthenticatedPrincipal
from eurogas_quant.valuation.quality import InputClass

NOW = datetime(2026, 12, 19, 12, 0, tzinfo=UTC)
JAN_2027 = DeliveryPeriod.month(2027, 1)


@pytest.fixture
def session(tmp_path):
    engine = create_engine(f"sqlite+pysqlite:///{(tmp_path / 'c.sqlite').as_posix()}")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


def _caller(*scopes: str) -> Caller:
    return Caller(
        AuthenticatedPrincipal(
            principal_id="p-test", name="test", principal_type="user", role="TRADER",
            status="active", data_scopes=scopes,
        )
    )  # fmt: skip


def _settlement(session, *, source="ICE_ENDEX", product="EUA Dec-27", price=74.5, unit="EUR/t"):
    session.add(
        MarketObservationRecord(
            observation_id=f"o-{source}-{product}", market_venue="ICE Endex", product=product,
            price=price, unit=unit, currency=unit[:3], period_start_utc=NOW, period_end_utc=NOW,
            observed_at_utc=datetime(2026, 12, 18, 18, tzinfo=UTC), source_system=source,
            source_reference="ref", freshness="end_of_day", quality_score=1.0,
            research_only=True, metadata_json={"hub": "EUA"},
        )
    )  # fmt: skip
    session.flush()


def _reader(session, caller, *, demo=False):
    return open_valuation_snapshot(session, caller=caller, as_of_utc=NOW, demo_desk=demo)


def test_a_held_settlement_reaches_the_netback_in_eur_per_tonne_labelled_indicative(session):
    _settlement(session)
    value = netback.eua(_reader(session, _caller("ICE_ENDEX")), {}, JAN_2027, session)
    assert value.value == Decimal("74.5")  # EUR/t as settled, never converted to per MWh
    assert value.input_class is InputClass.INDICATIVE
    assert "licensed forward, indicative" in value.source and "2026-12-18" in value.source
    assert value.source != netback.eua(_reader(session, _caller()), {}, JAN_2027, session).source


def test_entitlement_denied_falls_through_to_the_desk_standard(session):
    _settlement(session)
    value = netback.eua(_reader(session, _caller("EEX")), {}, JAN_2027, session)
    assert value.value == netback.EUA_STANDARD_EUR_T
    assert "desk standard" in value.source


def test_the_input_is_recorded_as_a_carbon_input_in_the_allowances_own_unit(session):
    _settlement(session)
    reader = _reader(session, _caller("ICE_ENDEX"))
    item = reader.carbon_price("EUA", 2027)
    assert item.key == carbon_price_key("EUA", 2027) == "carbon:EUA:Dec-27"
    assert (item.kind, item.unit, item.currency) == (InputKind.CARBON, "EUR/t", "EUR")
    assert item.source_family == "ICE_ENDEX" and item.source_ref == "o-ICE_ENDEX-EUA Dec-27"
    assert reader.carbon_price("EUA", 2027) is item  # read once per key
    gone = reader.carbon_price("EUA", 2031)
    assert not gone.held and gone.kind is InputKind.CARBON
    assert not reader.carbon_price("XYZ", 2027).held


def test_a_wrong_unit_is_not_used(session):
    _settlement(session, unit="USD/t")
    assert not _reader(session, _caller("*")).carbon_price("EUA", 2027).held


def test_simulated_rows_are_read_only_on_the_demo_desk_and_a_real_one_wins(session):
    _settlement(session, source="DEMO_Sim", price=11.0)
    assert not _reader(session, _caller("*")).carbon_price("EUA", 2027).held
    demo = _reader(session, _caller("*"), demo=True).carbon_price("EUA", 2027)
    assert demo.input_class is InputClass.SIMULATED and demo.value == Decimal("11")
    _settlement(session, source="ICE_ENDEX", price=74.5)
    real = _reader(session, _caller("*"), demo=True).carbon_price("EUA", 2027)
    assert real.input_class is InputClass.INDICATIVE and real.value == Decimal("74.5")


def test_a_frozen_snapshot_replays_the_same_value_and_label(session):
    _settlement(session)
    live = _reader(session, _caller("ICE_ENDEX"))
    first = netback.eua(live, {}, JAN_2027)
    manifest = freeze_snapshot(session, live, purpose="test", created_by="t")
    session.flush()
    replay = replay_snapshot(session, manifest.snapshot_id)
    again = netback.eua(replay, {}, JAN_2027)
    assert (again.value, again.input_class, again.source) == (
        first.value, first.input_class, first.source,
    )  # fmt: skip
    assert replay.replay_misses == []
    # A key the original never read is reported, and falls to the standard.
    later = netback.eua(replay, {}, DeliveryPeriod.month(2029, 1))
    assert later.value == netback.EUA_STANDARD_EUR_T
    assert replay.replay_misses == [carbon_price_key("EUA", 2029)]


def test_the_firms_mark_still_wins_over_the_licensed_forward(session):
    _settlement(session)
    session.add(
        CarbonMarkRecord(
            mark_key="E:EUA:Dec-27:2026-12-18", system="E", allowance="EUA", contract="Dec-27",
            mark_date=NOW.date(), price=Decimal("85"), price_unit="EUR/t", source="Invented curve",
            content_digest="d", file_name="f.csv", first_read_at_utc=NOW, changed_at_utc=NOW,
        )
    )  # fmt: skip
    session.flush()
    value = netback.eua(_reader(session, _caller("ICE_ENDEX")), {}, JAN_2027, session)
    assert value.value == Decimal("85") and value.input_class is InputClass.FIRM_MARK
