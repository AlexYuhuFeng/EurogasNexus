"""Live mark: the day's PnL comes from the unrounded margin.

The margin was rounded to 4 decimals before it was multiplied by the volume: 30.0 bid -
25.12345 - 1.0 = 3.87655 GBP/MWh rounded to 3.8766, times 100,000 MWh/d = 387,660 GBP a day
instead of 387,655, which also tips the review signal against a static PnL of 387,655.
"""

from __future__ import annotations

import pytest

from eurogas_nexus.domain.route_cost.live_markets import (
    LiveMarketMark,
    RouteOptionPnl,
    mark_option_to_live_market,
)


def _mark(bid: float | None) -> LiveMarketMark:
    return LiveMarketMark(venue="TEST", hub="NBP", product="DA", bid_gbp_mwh=bid,
                          mark_time_utc="2026-12-01T10:00:00Z", source_system="test")


OPTION = RouteOptionPnl(
    option_id="opt",
    label="test option",
    business_model="VIRTUAL_HUB_SALE",
    sale_price_gbp_mwh=30.0,
    contract_cost_gbp_mwh=25.12345,
    total_charges_gbp_mwh=1.0,
    net_margin_gbp_mwh=3.87655,
    net_pnl_gbp_per_day=387_655.5,
)


def test_pnl_is_volume_times_the_unrounded_margin() -> None:
    result = mark_option_to_live_market(OPTION, _mark(30.0), delivery_quantity_mwh_per_day=100_000)
    assert result.live_net_margin_gbp_mwh == 3.8766  # shown to 4 decimals
    assert result.live_net_pnl_gbp_per_day == pytest.approx(387_655.0)
    # Below the static day's PnL (387,655.5): review the alternatives.
    assert result.signal.suggested_action == "REVIEW_ALTERNATIVES"


def test_a_sale_is_marked_on_the_bid_and_without_one_waits() -> None:
    result = mark_option_to_live_market(OPTION, _mark(None), delivery_quantity_mwh_per_day=1.0)
    assert result.status == "PARTIAL"
    assert result.missing_inputs == ["LIVE_BID_PRICE_MISSING"]
