from dataclasses import replace

import pytest

from eurogas_nexus.optimization.storage import (
    StorageFacility,
    StoragePeriod,
    optimize_storage_dispatch,
)
from scripts.research.compare_storage_highs import solve

pytest.importorskip("scipy.optimize")

FACILITY = StorageFacility(0, 0, 800, 3, 3, terminal_inventory_mwh=6)
PERIODS = [StoragePeriod("day1", 20), StoragePeriod("day2", 30)]


def test_continuous_inventory_recovers_feasible_irregular_dispatch():
    assert optimize_storage_dispatch(FACILITY, PERIODS).status == "infeasible"
    finer_grid = optimize_storage_dispatch(FACILITY, PERIODS, inventory_step_mwh=1)
    result = solve(FACILITY, PERIODS)
    assert result.status == 0
    assert result.x[0::4] == pytest.approx([3, 3])
    assert result.x[1::4] == pytest.approx([0, 0])
    assert result.x[2::4] == pytest.approx([3, 6])
    assert -result.fun == pytest.approx(-150)
    assert -result.fun == pytest.approx(finer_grid.objective_value_gbp)


def test_true_infeasibility():
    result = solve(replace(FACILITY, terminal_inventory_mwh=7), PERIODS)
    assert result.status == 2


def test_no_simultaneous_cycling_at_negative_price():
    facility = StorageFacility(2, 0, 8, 2, 2, 0.5, 0.5, terminal_inventory_mwh=2)
    result = solve(facility, [StoragePeriod("negative", -100)])
    assert result.status == 0
    assert result.x[:3] == pytest.approx([0, 0, 2])
    assert result.fun == pytest.approx(0)
