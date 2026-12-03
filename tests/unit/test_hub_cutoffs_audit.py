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
    # Gas day 28 March 2026 is 23 hours (05:00 UTC to 04:00 UTC on 29 March); gas day
    # 24 October is 25 hours (04:00 UTC to 05:00 UTC on 25 October).
    assert last_renomination(date(2026, 3, 28)) == datetime(2026, 3, 29, 1, 0, tzinfo=UTC)
    assert last_renomination(date(2026, 10, 24)) == datetime(2026, 10, 25, 2, 0, tzinfo=UTC)


def test_default_cutoffs_are_in_time_order_on_both_clock_changes() -> None:
    for day in (date(2026, 3, 28), date(2026, 3, 29), date(2026, 10, 24), date(2026, 10, 25)):
        instants = [cut.at_utc for cut in default_cutoffs(day)]
        assert instants == sorted(instants)
