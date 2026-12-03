"""Black-76 at its edges: put-call parity, zero volatility, expiry and bad inputs.

Invented values. Parity on a future: ``C - P = DF (F - K)`` for any volatility and tenor.
"""

from __future__ import annotations

import math

import pytest

from eurogas_nexus.domain.market.options import (
    CALL,
    PUT,
    OptionMathError,
    black76_price,
    implied_vol,
)


@pytest.mark.parametrize("vol", [0.0, 0.05, 0.6, 2.5])
@pytest.mark.parametrize("strike", [20.0, 30.0, 45.0])
@pytest.mark.parametrize("df", [1.0, math.exp(-0.03 * 0.5)])
def test_put_call_parity(vol: float, strike: float, df: float) -> None:
    call = black76_price(CALL, 30.0, strike, vol, 0.5, df)
    put = black76_price(PUT, 30.0, strike, vol, 0.5, df)
    assert call - put == pytest.approx(df * (30.0 - strike), abs=1e-10)


def test_zero_volatility_and_expiry_give_the_discounted_intrinsic_value() -> None:
    assert black76_price(CALL, 32.0, 30.0, 0.0, 0.5, 0.99) == pytest.approx(0.99 * 2.0)
    assert black76_price(PUT, 32.0, 30.0, 0.0, 0.5) == 0.0
    assert black76_price(CALL, 32.0, 30.0, 0.5, 0.0) == pytest.approx(2.0)
    assert black76_price(PUT, 28.0, 30.0, 0.5, 0.0) == pytest.approx(2.0)


def test_the_premium_tends_to_intrinsic_as_expiry_nears() -> None:
    near = black76_price(CALL, 32.0, 30.0, 0.5, 1e-8)
    assert near == pytest.approx(2.0, abs=1e-6)


@pytest.mark.parametrize("vol", [math.nan, -0.1, math.inf])
def test_a_volatility_that_is_not_a_number_is_refused(vol: float) -> None:
    with pytest.raises(OptionMathError):
        black76_price(CALL, 30.0, 30.0, vol, 0.5)


def test_an_unknown_option_type_is_refused_at_zero_volatility_too() -> None:
    with pytest.raises(OptionMathError):
        black76_price("X", 30.0, 25.0, 0.0, 0.5)


def test_a_negative_tenor_is_refused() -> None:
    with pytest.raises(OptionMathError):
        black76_price(CALL, 30.0, 25.0, 0.3, -0.01)


def test_implied_vol_round_trips_the_price() -> None:
    price = black76_price(PUT, 30.0, 27.0, 0.55, 0.25)
    assert implied_vol(PUT, price, 30.0, 27.0, 0.25).vol == pytest.approx(0.55, abs=1e-8)
