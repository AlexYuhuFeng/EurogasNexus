"""The plausibility checks refuse a price that is not a finite number.

NaN compares false with every bound, so a band test alone lets it through; the tick intake
guards it today, but the domain check is what a mark or a new intake relies on.
"""

from __future__ import annotations

import math

import pytest

from eurogas_nexus.domain.market.feed import FeedError, check_jump, check_plausible_price


@pytest.mark.parametrize("value", [math.nan, math.inf, -math.inf])
@pytest.mark.parametrize("unit", ["EUR/MWh", "GBp/th", "USD/MMBtu"])
def test_a_non_finite_price_is_refused_in_any_unit(value: float, unit: str) -> None:
    with pytest.raises(FeedError):
        check_plausible_price(value, unit, product_kind="month", label="TTF Jan-27")


def test_a_non_finite_mid_is_not_a_jump_test_pass() -> None:
    with pytest.raises(FeedError):
        check_jump(math.nan, 30.0, label="TTF Jan-27")


def test_the_bands_hold_their_edges() -> None:
    check_plausible_price(-50.0, "EUR/MWh", product_kind="within_day", label="TTF WD")
    check_plausible_price(0.0, "EUR/MWh", product_kind="month", label="TTF Jan-27")
    with pytest.raises(FeedError):
        check_plausible_price(-0.01, "EUR/MWh", product_kind="month", label="TTF Jan-27")
    with pytest.raises(FeedError):
        check_plausible_price(1_500.01, "GBp/th", product_kind="day_ahead", label="NBP DA")
