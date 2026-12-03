"""The default nomination deadline follows the season of D-1, not a fixed lead before gas day D.

Regulation (EU) 312/2014: nominations for gas day D by 13:00 UTC on D-1 in winter and 12:00 UTC
in summer (14:00 CET/CEST). On the two weekends of a clock change D-1 and D are in different
seasons, so "16 hours before D starts" is an hour off: early in spring, late in autumn.
"""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest

from eurogas_nexus.domain.market.hub_cutoffs import (
    default_cutoffs,
    last_renomination,
    nomination_deadline,
)


@pytest.mark.parametrize(
    ("gas_day", "expected"),
    [
        (date(2026, 1, 15), datetime(2026, 1, 14, 13, 0, tzinfo=UTC)),
        (date(2026, 7, 15), datetime(2026, 7, 14, 12, 0, tzinfo=UTC)),
        # Spring: D = Sunday 29 March (CEST), D-1 = Saturday 28 March is still winter.
        (date(2026, 3, 29), datetime(2026, 3, 28, 13, 0, tzinfo=UTC)),
        (date(2026, 3, 30), datetime(2026, 3, 29, 12, 0, tzinfo=UTC)),
        # Autumn: D = Sunday 25 October (CET), D-1 = Saturday 24 October is still summer.
        (date(2026, 10, 25), datetime(2026, 10, 24, 12, 0, tzinfo=UTC)),
        (date(2026, 10, 26), datetime(2026, 10, 25, 13, 0, tzinfo=UTC)),
    ],
)
def test_nomination_deadline_is_the_d_minus_1_season(gas_day: date, expected: datetime) -> None:
    assert nomination_deadline(gas_day) == expected


def test_last_renomination_is_three_hours_before_a_short_and_a_long_day_ends() -> None:
    # 23-hour day 29 March 2026 ends 30 March 04:00 UTC; 25-hour day 25 October ends 26 October
    # 05:00 UTC.
    assert last_renomination(date(2026, 3, 29)) == datetime(2026, 3, 30, 1, 0, tzinfo=UTC)
    assert last_renomination(date(2026, 10, 25)) == datetime(2026, 10, 26, 2, 0, tzinfo=UTC)


def test_default_cutoffs_are_in_time_order_on_both_clock_changes() -> None:
    for day in (date(2026, 3, 29), date(2026, 10, 25)):
        instants = [cut.at_utc for cut in default_cutoffs(day)]
        assert instants == sorted(instants)
