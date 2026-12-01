from datetime import UTC, datetime, timedelta

import pytest

from scripts.research.replay_quote_prefill import Quote, Request
from scripts.research.trayport_draft import JouleInstrument, prepare

NOW = datetime(2026, 11, 30, 15, tzinfo=UTC)
STREAM = dict(
    instrument="fixture-TTF-Jan27", source="synthetic", price_unit="EUR/MWh", size_unit="lot"
)
REQUEST = Request(**STREAM, side="buy", as_of=NOW, quantity="4", max_age_seconds=5)
QUOTE = Quote(
    **STREAM,
    sequence=1,
    snapshot=True,
    observed_at=NOW,
    available_at=NOW,
    bid="31.25",
    ask="31.30",
    bid_size="10",
    ask_size="10",
)
MAPPING = JouleInstrument(
    nexus_instrument=REQUEST.instrument,
    joule_instrument_id="synthetic-listing",
    price_unit="EUR/MWh",
    tick_size="0.05",
)


def test_prepare_research_draft():
    result = prepare(REQUEST, [QUOTE], MAPPING, NOW + timedelta(seconds=5))
    assert result["draft"]["instrument_id"] == "synthetic-listing"
    assert result["draft"]["limit_price"] == "31.30"
    assert result["draft"]["lots"] == 4
    assert result["assessment"]["sequence"] == 1


def test_missing_quote_withholds_draft():
    assert prepare(REQUEST, [], MAPPING, NOW + timedelta(seconds=5))["draft"] is None


def test_off_tick_draft_refused():
    mapping = JouleInstrument(
        nexus_instrument=REQUEST.instrument,
        joule_instrument_id="synthetic-listing",
        price_unit="EUR/MWh",
        tick_size="0.07",
    )
    with pytest.raises(ValueError, match="tick size"):
        prepare(REQUEST, [QUOTE], mapping, NOW + timedelta(seconds=5))


def test_expired_draft_refused():
    with pytest.raises(ValueError, match="expiry"):
        prepare(REQUEST, [QUOTE], MAPPING, NOW)
