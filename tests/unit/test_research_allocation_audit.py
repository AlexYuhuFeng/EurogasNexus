"""A negative capacity never takes a negative allocation that overloads the next route."""

from eurogas_nexus.domain.research.allocation import (
    AllocationCandidate,
    AllocationInput,
    compute_allocation,
)


def _candidate(candidate_id: str, capacity: float, rank: int) -> AllocationCandidate:
    return AllocationCandidate(candidate_id=candidate_id, route_name="r", from_node_id="x",
                               to_node_id="y", capacity_available_boe_d=capacity,
                               cost_eur_mwh=1.0, rank=rank)


def test_negative_capacity_is_refused_not_allocated() -> None:
    result = compute_allocation(AllocationInput(
        scenario_name="s", total_demand_boe_d=100.0,
        candidates=[_candidate("a", -50.0, 1), _candidate("b", 200.0, 2)],
    ))
    # Was [("a", -50.0), ("b", 150.0)]: b received 150 against a demand of 100.
    assert [(r.candidate_id, r.allocated_boe_d) for r in result.results] == [("b", 100.0)]
    assert result.unallocated_boe_d == 0.0
    assert any("non-negative" in item for item in result.missing_inputs)
    assert result.human_review_required is True


def test_shortfall_is_reported() -> None:
    result = compute_allocation(AllocationInput(
        scenario_name="s", total_demand_boe_d=100.0, candidates=[_candidate("a", 60.0, 1)],
    ))
    assert result.unallocated_boe_d == 40.0
    assert any("40.0%" in w for w in result.warnings)
