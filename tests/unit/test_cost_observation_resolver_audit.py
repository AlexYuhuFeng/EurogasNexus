"""The cost resolver's answer does not depend on input order, and a superseded value gives way.

Invented values.
"""

from __future__ import annotations

from eurogas_nexus.domain.economics.cost_observation import CostObservation
from eurogas_nexus.domain.economics.resolver import resolve_cost_observations

AS_OF = "2026-12-03T00:00:00+00:00"


def _obs(observation_id: str, value: float, *, kind: str = "MANUAL_OVERRIDE",
         status: str = "ACTIVE", superseded_by: str | None = None,
         effective_from: str = "2026-10-01T00:00:00+00:00") -> CostObservation:
    return CostObservation(
        observation_id, "ROUTE", "R1", kind, value, "EUR", "EUR/MWh",
        effective_from_utc=effective_from, status=status, superseded_by=superseded_by,
    )


def _selected(observations: list[CostObservation], as_of: str = AS_OF) -> str | None:
    result = resolve_cost_observations(
        observations, scope_type="ROUTE", scope_id="R1", as_of_utc=as_of
    )
    return None if result.selected is None else result.selected.observation_id


def test_a_superseded_value_gives_way_to_its_replacement_in_any_order() -> None:
    old = _obs("old", 1.10, status="SUPERSEDED", superseded_by="new")
    new = _obs("new", 1.25)
    assert _selected([old, new]) == "new"
    assert _selected([new, old]) == "new"


def test_a_superseded_override_does_not_outrank_its_lower_priority_replacement() -> None:
    old = _obs("old", 1.10, status="SUPERSEDED", superseded_by="bid")
    bid = _obs("bid", 0.95, kind="AUCTION_BID")
    assert _selected([old, bid]) == "bid"


def test_before_the_replacement_applies_the_superseded_value_stands() -> None:
    old = _obs("old", 1.10, status="SUPERSEDED", superseded_by="new")
    new = _obs("new", 1.25, effective_from="2026-11-01T00:00:00+00:00")
    assert _selected([new, old], as_of="2026-10-15T00:00:00+00:00") == "old"


def test_a_full_tie_is_decided_by_id_not_by_input_order() -> None:
    first, second = _obs("a", 1.0), _obs("b", 2.0)
    assert _selected([first, second]) == _selected([second, first])
