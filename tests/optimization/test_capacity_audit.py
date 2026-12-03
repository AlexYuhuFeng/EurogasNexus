"""Capacity booking: what the selected products cost and which capacity covers the requirement.

Hand calculations sit beside each expectation. The products are invented.
"""

from __future__ import annotations

from eurogas_nexus.optimization import CapacityProduct, optimize_capacity_bookings


def test_variable_cost_is_charged_once_on_the_throughput_not_once_per_product() -> None:
    # 100 MWh flows over two 50 MWh bookings at 1 GBP/MWh each: 100 x 1 = 100 GBP, not 200.
    result = optimize_capacity_bookings(
        [CapacityProduct("a", 50.0, 0.0, 1.0), CapacityProduct("b", 50.0, 0.0, 1.0)],
        100.0,
    )

    assert result.selected_product_ids == ("a", "b")
    assert result.total_cost_gbp == 100.0


def test_throughput_fills_the_cheapest_variable_rate_first() -> None:
    # 60 MWh: 50 MWh at 1 GBP/MWh on "cheap", the other 10 MWh at 3 GBP/MWh on "dear".
    # 50 x 1 + 10 x 3 = 80 GBP.
    result = optimize_capacity_bookings(
        [CapacityProduct("dear", 50.0, 0.0, 3.0), CapacityProduct("cheap", 50.0, 0.0, 1.0)],
        60.0,
    )

    assert result.selected_product_ids == ("cheap", "dear")
    assert result.total_cost_gbp == 80.0


def test_double_charging_no_longer_steers_the_choice_to_one_large_product() -> None:
    # Two small bookings: fixed 10 + 10, throughput 100 at 1 GBP/MWh -> 120 GBP.
    # One large booking: fixed 130, no variable charge -> 130 GBP. The pair is cheaper.
    # (Charging the full 100 MWh on each small booking made the pair 220 and chose "large".)
    result = optimize_capacity_bookings(
        [
            CapacityProduct("small-1", 50.0, 10.0, 1.0),
            CapacityProduct("small-2", 50.0, 10.0, 1.0),
            CapacityProduct("large", 100.0, 130.0),
        ],
        100.0,
    )

    assert result.selected_product_ids == ("small-1", "small-2")
    assert result.total_cost_gbp == 120.0


def test_throughput_above_the_selected_capacity_is_flagged() -> None:
    # 50 MWh booked, 80 MWh expected: 50 MWh can flow at 2 GBP/MWh = 100 GBP, and the rest is
    # not carried by the booking, which the result says.
    result = optimize_capacity_bookings(
        [CapacityProduct("p", 50.0, 0.0, 2.0)],
        50.0,
        expected_throughput_mwh=80.0,
    )

    assert result.total_cost_gbp == 100.0
    assert any("exceeds the selected capacity" in warning for warning in result.warnings)


def test_capacity_is_summed_as_typed_decimals() -> None:
    # 100.1 + 0.3 = 100.4 MWh covers a 100.4 MWh requirement (binary floats give
    # 100.39999999999999, which reported "infeasible").
    result = optimize_capacity_bookings(
        [CapacityProduct("a", 100.1, 10.0), CapacityProduct("b", 0.3, 1.0)],
        100.4,
    )

    assert result.status == "optimal"
    assert result.selected_product_ids == ("a", "b")
    assert result.total_capacity_mwh == 100.4
    assert result.excess_capacity_mwh == 0.0


def test_held_capacity_leaves_the_exact_remainder() -> None:
    # Held 100.1 of 100.4 MWh leaves 0.3 MWh, which the 0.3 MWh product covers:
    # held cost 5 + product 1 = 6 GBP.
    result = optimize_capacity_bookings(
        [CapacityProduct("b", 0.3, 1.0)],
        100.4,
        held_capacity_mwh=100.1,
        held_cost_gbp=5.0,
    )

    assert result.status == "optimal"
    assert result.total_capacity_mwh == 100.4
    assert result.total_cost_gbp == 6.0


def test_costs_are_summed_as_typed_decimals() -> None:
    # Fixed 0.1 + 0.2 = 0.3 GBP, not 0.30000000000000004.
    result = optimize_capacity_bookings(
        [CapacityProduct("a", 10.0, 0.1), CapacityProduct("b", 10.0, 0.2)],
        20.0,
    )

    assert result.total_cost_gbp == 0.3
