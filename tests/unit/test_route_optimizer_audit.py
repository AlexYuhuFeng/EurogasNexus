"""Route recommendation: the cheapest is chosen only among numbers stated alike.

Ranking sorted netbacks (and, without sale prices, route costs) as bare numbers, so a cost of
0.9 GBP/MWh was "cheaper" than 1.0 EUR/MWh (at 1 GBP = 1.15 EUR it is 1.035 EUR) and a netback
of 29.5 EUR/MWh beat 29.0 GBP/MWh (33.35 EUR). Mixed bases are now excluded, not ordered.
"""

from __future__ import annotations

from eurogas_nexus.domain.route_cost.enums import CapacityProduct, Firmness
from eurogas_nexus.domain.route_cost.route_optimizer import (
    RouteOptionCandidate,
    RouteRecommendationRequest,
    recommend_route_allocation,
)


def _run(*candidates: RouteOptionCandidate, quantity: float = 50.0):
    request = RouteRecommendationRequest(
        request_id="audit",
        source_point_id="SOURCE",
        required_quantity_mwh_per_day=quantity,
        gas_year="2026/27",
        capacity_product=CapacityProduct.DAILY,
        firmness=Firmness.FIRM,
        candidates=list(candidates),
    )
    return recommend_route_allocation(request, [])


def _cost(route_id: str, cost: float, ccy: str, capacity: float = 100.0, **sale):
    return RouteOptionCandidate(
        route_id=route_id,
        route_name=route_id,
        manual_cost=cost,
        cost_currency=ccy,
        cost_unit=f"{ccy}/MWh",
        available_capacity_mwh_per_day=capacity,
        **sale,
    )


def test_cheapest_of_one_currency_is_chosen_first() -> None:
    result = _run(_cost("dear", 1.2, "EUR"), _cost("cheap", 1.0, "EUR"))
    assert [a.route_id for a in result.allocations] == ["cheap"]
    assert result.allocations[0].allocated_mwh_per_day == 50.0
    assert result.status == "SUCCESS"


def test_costs_in_two_currencies_are_not_ranked_against_each_other() -> None:
    result = _run(_cost("gbp", 0.9, "GBP"), _cost("eur", 1.0, "EUR"))
    assert result.allocations == []
    assert result.status == "BLOCKED"
    blockers = {item.route_id: item.blockers for item in result.excluded_routes}
    assert blockers == {
        "gbp": ["RANKING_BASIS_MIXED:cost in GBP GBP/MWh vs EUR EUR/MWh"],
        "eur": ["RANKING_BASIS_MIXED:cost in EUR EUR/MWh vs GBP GBP/MWh"],
    }


def test_netbacks_in_two_currencies_are_not_ranked_against_each_other() -> None:
    eur = _cost("eur", 1.0, "EUR", 50.0, sale_price=30.5, price_currency="EUR",
                price_unit="EUR/MWh")
    gbp = _cost("gbp", 0.5, "GBP", 50.0, sale_price=29.5, price_currency="GBP",
                price_unit="GBP/MWh")
    result = _run(eur, gbp)
    assert result.allocations == []
    assert {item.route_id for item in result.excluded_routes} == {"eur", "gbp"}


def test_netbacks_rank_first_and_a_mixed_cost_group_does_not_block_them() -> None:
    sale = _cost("sale", 1.0, "GBP", 50.0, sale_price=30.0, price_currency="GBP",
                 price_unit="GBP/MWh")
    result = _run(sale, _cost("gbp", 0.9, "GBP"), _cost("eur", 1.0, "EUR"), quantity=50.0)
    assert [a.route_id for a in result.allocations] == ["sale"]
    assert result.allocations[0].netback == 29.0
    assert result.status == "SUCCESS"


def test_spellings_of_one_unit_are_one_basis() -> None:
    """EUR/MWh and EUR/MWH (and eur) are one unit: they rank against each other and the
    cheaper is chosen; neither is excluded as a mixed basis."""

    upper = RouteOptionCandidate(route_id="upper", route_name="upper", manual_cost=1.0,
                                 cost_currency="eur", cost_unit="EUR/MWH",
                                 available_capacity_mwh_per_day=100.0)
    result = _run(_cost("dear", 1.2, "EUR"), upper)
    assert [a.route_id for a in result.allocations] == ["upper"]
    assert {i.route_id: i.blockers for i in result.excluded_routes} == {
        "dear": ["ECONOMICALLY_INFERIOR_TO_SELECTED_OPTIONS"]}
    sale = dict(sale_price=30.0, price_currency="EUR")
    a = _cost("a", 1.0, "EUR", 50.0, price_unit="EUR/MWH", **sale)
    b = _cost("b", 2.0, "EUR", 50.0, price_unit="EUR/MWh", **sale)
    netbacks = _run(a, b, quantity=100.0)
    assert [(x.route_id, x.netback) for x in netbacks.allocations] == [("a", 29.0), ("b", 28.0)]
    assert netbacks.excluded_routes == []


def test_different_units_are_still_refused_naming_both() -> None:
    """GBP/MWh and GBp/MWh (pence) differ only in case and are a hundredfold apart."""

    pence = RouteOptionCandidate(route_id="pence", route_name="pence", manual_cost=90.0,
                                 cost_currency="GBP", cost_unit="GBp/MWh",
                                 available_capacity_mwh_per_day=50.0)
    result = _run(_cost("pounds", 1.0, "GBP", 50.0), pence, quantity=100.0)
    assert result.allocations == []
    blockers = {item.route_id: item.blockers for item in result.excluded_routes}
    assert blockers == {
        "pounds": ["RANKING_BASIS_MIXED:cost in GBP GBP/MWh vs GBP GBp/MWh"],
        "pence": ["RANKING_BASIS_MIXED:cost in GBP GBp/MWh vs GBP GBP/MWh"],
    }
