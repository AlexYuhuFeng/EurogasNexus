"""The storage target is met when the fill reached it on any day of the window.

Regulation (EU) 2022/1032 as amended in 2025: 90 % to be met at any point between 1 October and
1 December. A fill that touched the target inside the window and was drawn below it since has
met that year's target; the trajectory must not report it as behind or ask for injections.
Invented values.
"""

from __future__ import annotations

from datetime import date, timedelta

from eurogas_nexus.domain.market.storage_targets import StorageDay, storage_trajectory


def _series(peak_day: date, last_day: date) -> list[StorageDay]:
    days, inventory, day = [], 89.0, date(2026, 10, 1)
    while day <= last_day:
        inventory = min(inventory + 0.15, 91.0) if day <= peak_day else inventory - 0.1
        days.append(StorageDay(day, round(inventory, 3), 100.0))
        day += timedelta(days=1)
    return days


def test_target_reached_in_window_then_drawn_below_is_met() -> None:
    # 89.0 + 0.15 a day first reaches 90 % on 7 October; the peak is 91 % on 15 October.
    result = storage_trajectory("EU", _series(date(2026, 10, 15), date(2026, 11, 15)))

    assert result.fill_pct < 90.0
    assert result.status == "target_met"
    assert result.required_net_injection_to_deadline_twh_d == 0.0
    assert any("reached on 2026-10-07" in text for text in result.limitations)


def test_target_never_reached_in_window_is_still_behind() -> None:
    days = [
        StorageDay(date(2026, 10, 1) + timedelta(days=n), 85.0 - 0.05 * n, 100.0)
        for n in range(30)
    ]
    result = storage_trajectory("EU", days)

    assert result.status == "behind"
    # Gap 90 - 83.55 = 6.45 TWh over the 32 days from 30 October to 1 December.
    assert result.required_net_injection_to_deadline_twh_d == round(6.45 / 32, 6)


def test_a_fill_above_target_before_the_window_does_not_count() -> None:
    days = [StorageDay(date(2026, 9, 20), 92.0, 100.0)] + [
        StorageDay(date(2026, 10, 1) + timedelta(days=n), 88.0, 100.0) for n in range(5)
    ]
    result = storage_trajectory("EU", days)

    assert result.status != "target_met"
