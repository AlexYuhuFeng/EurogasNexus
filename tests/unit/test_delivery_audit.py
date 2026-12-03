"""Contract delivery: the daily table and the summary classify a day the same way (audit
2026-12-03). The daily table judged the 0.1 MWh-rounded deviation, the summary the exact one,
so a 10.04 MWh shortfall against a 10 MWh band (1 % of 1,000) was a short day in the summary
and inside tolerance on its row."""

from __future__ import annotations

from datetime import date

import pytest

from eurogas_nexus.domain.risk.delivery import (
    DeliveryDay,
    DeliveryTerms,
    daily_series,
    delivery_performance,
)

TERMS = DeliveryTerms("c1", "Upstream A", "NBP", dcq_mwh=1_000.0, nomination_tolerance_pct=1.0,
                      delivery_tolerance_pct=10.0)


@pytest.mark.parametrize(
    ("allocated", "outside", "short", "long"),
    [
        (989.96, "short", 1, 0),  # -10.04 against a 10.00 band; shows as -10.0
        (990.00, None, 0, 0),  # exactly on the band: inside
        (1_010.04, "long", 0, 1),
        (1_010.00, None, 0, 0),
    ],
)
def test_a_day_is_outside_in_the_table_exactly_when_the_summary_counts_it(
    allocated, outside, short, long
):
    days = [DeliveryDay(date(2026, 11, 1), 1_000.0, allocated)]
    row = daily_series(TERMS, days)[0]
    summary = delivery_performance(TERMS, days)
    assert row["outside_tolerance"] == outside
    assert (summary["short_days"], summary["long_days"]) == (short, long)
    assert row["deviation_mwh"] == round(allocated - 1_000.0, 1)


def test_a_missing_side_is_not_classified():
    days = [DeliveryDay(date(2026, 11, 1), None, 950.0)]
    assert daily_series(TERMS, days)[0]["outside_tolerance"] is None
    assert delivery_performance(TERMS, days)["missing_days"] == 1
