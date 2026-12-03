"""Forward curve: product averages are kept, and only whole months and quarters shape it.

Invented values. Averages are energy-weighted by delivery hours (a flat MW product), so March
(743 h) and October (745 h) weigh by their real hours.
"""

from __future__ import annotations

from datetime import date

import pytest

from eurogas_nexus.domain.market.forward_curve import (
    CurveQuote,
    _months_in,
    build_forward_curve,
    implied_shape,
)


def _q(first: date, end: date, price: float, label: str) -> CurveQuote:
    return CurveQuote("TTF", first, end, price, label)


def _average(marks: dict, first: date, end: date) -> float:
    hours = _months_in(first, end)
    return sum(marks[("TTF", month)] * h for month, h in hours.items()) / sum(hours.values())


def test_every_quoted_product_averages_to_its_price_over_its_hours() -> None:
    quotes = [
        _q(date(2026, 12, 1), date(2027, 1, 1), 41.0, "Dec-26"),
        _q(date(2027, 1, 1), date(2027, 2, 1), 40.0, "Jan-27"),
        _q(date(2027, 1, 1), date(2027, 4, 1), 38.0, "Q1-27"),
        _q(date(2026, 10, 1), date(2027, 4, 1), 37.5, "Win-26"),
        _q(date(2027, 4, 1), date(2027, 10, 1), 33.0, "Sum-27"),
    ]
    curve = build_forward_curve(quotes, first_month=date(2026, 10, 1))
    marks = curve.marks()

    assert _average(marks, date(2027, 1, 1), date(2027, 4, 1)) == pytest.approx(38.0)
    assert _average(marks, date(2026, 10, 1), date(2027, 4, 1)) == pytest.approx(37.5)
    assert _average(marks, date(2027, 4, 1), date(2027, 10, 1)) == pytest.approx(33.0)
    # Feb and Mar share Q1's residual flat: (38 x 2159 - 40 x 744) / (672 + 743).
    assert marks[("TTF", "2027-02")] == pytest.approx((38.0 * 2159 - 40.0 * 744) / 1415)
    assert curve.warnings == []


def test_a_balance_of_month_quote_does_not_shape_the_curve() -> None:
    months = [
        _q(date(2027, 1, 1), date(2027, 2, 1), 32.0, "Jan-27"),
        _q(date(2027, 12, 1), date(2028, 1, 1), 30.0, "Dec-27"),
        _q(date(2028, 1, 1), date(2028, 2, 1), 30.0, "Jan-28"),
    ]
    # A 28-day balance of December at a prompt spike.
    bom = _q(date(2026, 12, 4), date(2027, 1, 1), 60.0, "BOM Dec-26")

    assert implied_shape([bom, *months]) == implied_shape(months)
    assert implied_shape(months)[12] == pytest.approx(30.0 / ((30.0 + 31.0) / 2))


def test_quarters_shape_the_months_they_cover() -> None:
    shape = implied_shape([
        _q(date(2027, 1, 1), date(2027, 4, 1), 40.0, "Q1-27"),
        _q(date(2027, 4, 1), date(2027, 7, 1), 30.0, "Q2-27"),
    ])
    assert shape[1] == shape[2] == shape[3] == pytest.approx(40.0 / 35.0)
    assert shape[6] == pytest.approx(30.0 / 35.0)
