"""National Gas seed rows: each gas year's figure holds for that gas year only.

The seed once built ``effective_from`` from the first two digits of the gas-year label
("2025/26" -> 2020-10-01) and left ``effective_to`` open, so every year's row covered every
date: a by-period route leg on 1 Nov 2027 took the 2025/26 FINAL rate (0.1086 p/kWh/d)
instead of the 2027/28 one (0.1227).
"""

from __future__ import annotations

from datetime import date

import pytest

from eurogas_nexus.domain.route_cost.enums import CapacityProduct, Firmness, TariffDirection
from eurogas_nexus.domain.route_cost.tariff_selection import (
    TARIFF_GAS_YEAR_BY_PERIOD,
    TARIFF_NOT_EFFECTIVE_ON_DATE,
    select_latest_tariff,
)
from eurogas_nexus.domain.route_cost.uk_public_tariffs import (
    GAS_YEARS,
    published_uk_capacity_tariffs,
)


def _select(gas_year: str, on: date):
    return select_latest_tariff(
        published_uk_capacity_tariffs(),
        country="UK",
        tso="National Gas NTS",
        point_name="Bacton Beach Terminal",
        direction=TariffDirection.ENTRY,
        gas_year=gas_year,
        capacity_product=CapacityProduct.DAILY,
        firmness=Firmness.FIRM,
        applicability_date=on,
    )


def test_every_row_runs_from_1_october_to_30_september_of_its_gas_year() -> None:
    for row in published_uk_capacity_tariffs():
        start = int(row.gas_year[:4])
        assert row.effective_from == date(start, 10, 1)
        assert row.effective_to == date(start + 1, 9, 30)
    assert GAS_YEARS[0] == "2025/26"


@pytest.mark.parametrize(
    ("on", "gas_year", "value"),
    [
        (date(2025, 10, 1), "2025/26", 0.1086),
        (date(2026, 9, 30), "2025/26", 0.1086),
        (date(2026, 10, 1), "2026/27", 0.1157),
        (date(2027, 11, 1), "2027/28", 0.1227),
        (date(2030, 9, 30), "2029/30", 0.1176),
    ],
)
def test_by_period_selection_takes_the_gas_year_covering_the_day(on, gas_year, value) -> None:
    selection = _select(TARIFF_GAS_YEAR_BY_PERIOD, on)
    assert selection.status == "SELECTED"
    assert selection.selected_tariff.gas_year == gas_year
    assert selection.selected_tariff.tariff_value == value


def test_a_named_gas_year_does_not_cover_a_day_outside_it() -> None:
    selection = _select("2026/27", date(2025, 12, 1))
    assert selection.status == "MISSING"
    assert selection.missing_inputs == [TARIFF_NOT_EFFECTIVE_ON_DATE]
    # Past the last published year nothing is in force.
    assert _select(TARIFF_GAS_YEAR_BY_PERIOD, date(2030, 10, 1)).status == "MISSING"
