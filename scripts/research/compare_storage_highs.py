"""Compare storage grid dispatch with a continuous-inventory HiGHS model."""

from dataclasses import replace
from time import perf_counter

from eurogas_nexus.optimization.storage import (
    StorageFacility,
    StoragePeriod,
    _validate_facility,
    _validate_periods,
    optimize_storage_dispatch,
)


def solve(facility: StorageFacility, periods: list[StoragePeriod]):
    """Research MILP. A binary mode prevents simultaneous injection and withdrawal."""
    import numpy as np
    from scipy.optimize import Bounds, LinearConstraint, milp
    from scipy.sparse import lil_matrix

    _validate_facility(facility)
    _validate_periods(periods)
    count = len(periods)
    if not 1 <= count <= 400:
        raise ValueError("expected 1 to 400 periods")
    objective = np.zeros(4 * count)
    lower = np.zeros(4 * count)
    upper = np.empty(4 * count)
    integrality = np.zeros(4 * count)
    matrix = lil_matrix((3 * count, 4 * count))
    row_lower = np.full(3 * count, -np.inf)
    row_upper = np.zeros(3 * count)
    for day, period in enumerate(periods):
        injection, withdrawal, inventory, mode = range(4 * day, 4 * day + 4)
        price = period.market_price_gbp_mwh
        objective[injection] = price + facility.injection_cost_gbp_mwh
        objective[withdrawal] = facility.withdrawal_cost_gbp_mwh - price
        lower[inventory] = facility.minimum_inventory_mwh
        upper[injection : mode + 1] = [
            facility.maximum_injection_mwh,
            facility.maximum_withdrawal_mwh,
            facility.maximum_inventory_mwh,
            1,
        ]
        integrality[mode] = 1
        matrix[day, injection] = -facility.injection_efficiency
        matrix[day, withdrawal] = 1 / facility.withdrawal_efficiency
        matrix[day, inventory] = 1
        if day:
            matrix[day, inventory - 4] = -1
        row_lower[day] = row_upper[day] = facility.initial_inventory_mwh if day == 0 else 0
        matrix[count + day, injection] = 1
        matrix[count + day, mode] = -facility.maximum_injection_mwh
        matrix[2 * count + day, withdrawal] = 1
        matrix[2 * count + day, mode] = facility.maximum_withdrawal_mwh
        row_upper[2 * count + day] = facility.maximum_withdrawal_mwh
    if facility.terminal_inventory_mwh is not None:
        lower[-2] = upper[-2] = facility.terminal_inventory_mwh
    return milp(
        objective,
        integrality=integrality,
        bounds=Bounds(lower, upper),
        constraints=LinearConstraint(matrix.tocsr(), row_lower, row_upper),
        options={"time_limit": 10, "mip_rel_gap": 0},
    )


def main():
    facility = StorageFacility(0, 0, 800, 3, 3, terminal_inventory_mwh=6)
    periods = [StoragePeriod("day1", 20), StoragePeriod("day2", 30)]
    # Load native libraries once so the measured calls do not include imports.
    solve(facility, periods)
    for label, current in (
        ("coarse grid false infeasibility", facility),
        ("physically unreachable", replace(facility, terminal_inventory_mwh=7)),
        ("grid-aligned", replace(facility, maximum_inventory_mwh=200)),
    ):
        started = perf_counter()
        grid = optimize_storage_dispatch(current, periods)
        grid_ms = (perf_counter() - started) * 1_000
        started = perf_counter()
        highs = solve(current, periods)
        highs_ms = (perf_counter() - started) * 1_000
        value = -highs.fun if highs.status == 0 else None
        print(
            f"{label}: grid={grid.status} ({grid_ms:.2f} ms), "
            f"HiGHS status={highs.status}, GBP={value} ({highs_ms:.2f} ms)"
        )


if __name__ == "__main__":
    main()
