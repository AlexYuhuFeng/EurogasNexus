"""``hub_paths`` returns only the shortest sequences of market areas.

Breadth-first search kept expanding paths as long as the found path, so with A-B-D and
A-C-E-D both proven it returned both; ``route`` then fell through to the longer one whenever
the shorter could not be crossed, against its "shortest route" contract.
"""

from __future__ import annotations

from eurogas_nexus.domain.route_cost.market_area_graph import MarketAreaGraph


def _graph(links: dict[str, tuple[str, str]]) -> MarketAreaGraph:
    graph = MarketAreaGraph()
    for point, (a, b) in links.items():
        graph.point_hubs[point] = {a: (), b: ()}
    return graph


def test_only_the_shortest_paths_are_returned() -> None:
    graph = _graph({"pAB": ("A", "B"), "pBD": ("B", "D"), "pAC": ("A", "C"),
                    "pCE": ("C", "E"), "pED": ("E", "D")})
    assert graph.hub_paths("A", "D") == [["A", "B", "D"]]


def test_every_shortest_path_is_returned_in_order() -> None:
    graph = _graph({"pAB": ("A", "B"), "pBD": ("B", "D"), "pAC": ("A", "C"),
                    "pCD": ("C", "D")})
    assert graph.hub_paths("A", "D") == [["A", "B", "D"], ["A", "C", "D"]]
    assert graph.route("A", "D")[0].points == ("pAB",)


def test_a_direct_neighbour_is_one_crossing() -> None:
    graph = _graph({"pAB": ("A", "B"), "pBC": ("B", "C"), "pAC": ("A", "C")})
    assert graph.hub_paths("A", "C") == [["A", "C"]]
    assert graph.hub_paths("A", "A") == [["A"]]
