"""Route cost per boe and unit mixing; nowcast degree-day signs and stated sensitivities."""

import pytest

from eurogas_nexus.domain.research.nowcast import NowcastInput, compute_nowcast
from eurogas_nexus.domain.research.route_cost import (
    CostComponent,
    RouteCostInput,
    compute_route_cost,
)


def _route(*components: CostComponent):
    return compute_route_cost(
        RouteCostInput(route_name="A-B", from_node_id="a", to_node_id="b",
                       components=list(components))
    )


def test_cost_per_boe_uses_mwh_per_boe() -> None:
    """10 EUR/MWh x (5.8 MMBtu/boe / 3.41214163 MMBtu/MWh) = 16.9981 EUR/boe (was 1.706)."""

    result = _route(CostComponent(component_type="tariff", amount=10.0))
    assert result.total_cost_boe == pytest.approx(16.9981, abs=1e-4)


def test_component_in_another_unit_is_not_added_to_eur_per_mwh() -> None:
    result = _route(
        CostComponent(component_type="tariff", amount=1.5),
        CostComponent(component_type="fuel", amount=4.0, unit="p/th", currency="GBP"),
    )
    assert result.total_cost_eur_mwh == 1.5  # was 5.5
    assert any("p/th" in item for item in result.missing_inputs)
    assert result.is_partial and result.human_review_required


def test_unit_match_ignores_case() -> None:
    result = _route(CostComponent(component_type="tariff", amount=2.0, unit="eur/mwh",
                                  currency="eur"))
    assert result.total_cost_eur_mwh == 2.0 and not result.missing_inputs


def test_nowcast_states_the_sensitivities_it_used() -> None:
    result = compute_nowcast(NowcastInput(market="NBP", base_demand_boe_d=1000.0, hdd=2.0,
                                          hdd_sensitivity_boe_per_deg=10.0))
    assert result.adjusted_demand_boe_d == 1020.0
    assert any("HDD sensitivity: 10 boe/d" in a for a in result.assumptions)


def test_nowcast_refuses_negative_degree_days() -> None:
    result = compute_nowcast(NowcastInput(market="NBP", base_demand_boe_d=1000.0, hdd=-3.0))
    assert any("non-negative" in item for item in result.missing_inputs)
