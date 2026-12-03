"""The monthly backtest's HDD normal for a month uses only earlier years."""

from datetime import date, timedelta

import pytest

from eurogas_nexus.domain.fundamentals.balance import BalanceHistoryDay
from eurogas_nexus.domain.fundamentals.forward_balance import HddReference, backtest_monthly


def test_normal_before_excludes_the_month_and_later_years() -> None:
    ref = HddReference(per_day={"2023-01": 10.0, "2024-01": 12.0, "2025-01": 20.0},
                       first_month="2023-01", last_month="2025-01")
    assert ref.normal(1)[0] == pytest.approx(14.0)
    assert ref.normal(1, before="2025-01")[0] == pytest.approx(11.0)


def test_backtest_month_does_not_see_its_own_hdd_outturn() -> None:
    """Demand = 100 + 10 x HDD exactly. January 2026 is unusually cold (HDD 30, normal from
    2024-2025 = 15): the prediction at the earlier normal is 250, not 100 + 10 x 20 = 300."""

    per_day: dict[str, float] = {}
    for year in (2024, 2025, 2026):
        for month in range(1, 13):
            per_day[f"{year}-{month:02d}"] = float(month % 7) + (year - 2024)
    per_day["2026-01"] = 30.0
    per_day["2024-01"], per_day["2025-01"] = 14.0, 16.0
    ref = HddReference(per_day=per_day, first_month="2024-01", last_month="2026-12")
    history = []
    day = date(2024, 1, 1)
    while day < date(2026, 2, 1):
        hdd = per_day[f"{day:%Y-%m}"]
        history.append(BalanceHistoryDay(day=day, norway_gwh=100.0 + 10.0 * hdd, lng_gwh=0.0,
                                         storage_net_withdrawal_gwh=0.0))
        day += timedelta(days=1)

    rows = {row["month"]: row for row in backtest_monthly(history, ref)["months"]}
    assert rows["2026-01"]["predicted_gwh_d"] == pytest.approx(250.0)
    assert rows["2026-01"]["actual_gwh_d"] == pytest.approx(400.0)
