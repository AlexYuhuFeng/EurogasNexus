"""The nearest valid ocean cell to a position, on a synthetic grid (rules 17, 19).

The grid, coast and positions below are invented: a 0.25 degree grid whose cells are sea unless
the test lists them as land.
"""

from __future__ import annotations

import pytest

from eurogas_nexus.ingestion import ecmwf_sea_cell as cells

STEP = 0.25


class Grid:
    """``lookup`` as the GRIB's nearest-cell answer: land cells (by index) have no value."""

    def __init__(self, land) -> None:
        cells_on_land = frozenset(() if callable(land) else land)
        self.land = land if callable(land) else (lambda i, j: (i, j) in cells_on_land)
        self.calls = 0

    def lookup(self, lat: float, lon: float):
        self.calls += 1
        i, j = round(lat / STEP), round(lon / STEP)
        j = j - 1440 if j > 720 else j  # the grid wraps at the dateline
        value = None if self.land(i, j) else 1.5
        return i * STEP, (j * STEP) % 360.0, value


def _block(radius: int):
    """Every cell within ``radius`` cells (Chebyshev) of the origin is land."""

    return lambda i, j: max(abs(i), abs(j)) <= radius


def test_a_position_whose_nearest_cell_has_a_value_uses_it_without_searching() -> None:
    grid = Grid(land=[])
    found = cells.search_sea_cell(51.3, 3.2, grid.lookup)
    assert (found.state, found.ring, found.found) == (cells.NEAREST, 0, True)
    assert (found.cell_latitude, found.cell_longitude) == (51.25, 3.25)
    assert grid.calls == 1  # the nearest cell only; no ring is looked up


def test_a_land_cell_takes_the_nearest_sea_cell_and_names_distance_and_bearing() -> None:
    # Land at the origin and everything west of it: the sea is east, one cell away.
    grid = Grid(land=lambda i, j: j <= 0)
    found = cells.search_sea_cell(0.0, 0.0, grid.lookup)
    assert found.state == cells.FOUND and found.ring == 1
    assert (found.cell_latitude, found.cell_longitude) == (0.0, 0.25)
    assert found.distance_km == pytest.approx(27.8, abs=0.2)
    assert found.bearing_deg == pytest.approx(90.0, abs=0.1)
    assert found.nearest_distance_km == 0.0
    assert found.value == 1.5


def test_the_nearest_by_distance_wins_even_when_a_nearer_ring_cell_is_further_away() -> None:
    # Position off the cell centre towards the south-west corner of its cell; the cell is land,
    # as is its whole eastern/northern side: the sea lies south-west, one cell away diagonally,
    # but a ring-2 cell straight south is nearer to the position than that diagonal.
    land = {(0, 0), (1, 1), (1, 0), (1, -1), (0, 1), (0, -1), (-1, 1), (-1, -1)}
    grid = Grid(land=land)
    found = cells.search_sea_cell(-0.1, 0.0, grid.lookup)
    assert (found.cell_latitude, found.cell_longitude) == (-0.25, 0.0)  # straight south, ring 1
    assert found.ring == 1 and found.bearing_deg == pytest.approx(180.0, abs=0.1)
    # With the whole of ring 1 land, ring 2 is the nearest sea.
    blocked = Grid(land=_block(1))
    deeper = cells.search_sea_cell(-0.1, 0.0, blocked.lookup)
    assert deeper.ring == 2 and deeper.distance_km < 90.0


def test_equal_distances_break_towards_the_south_then_the_west_and_the_choice_is_stable() -> None:
    # On a cell centre at the equator with only that cell land, the four cells one step north,
    # south, east and west are all 27.8 km away, equal to the metre: the southern one wins.
    first = cells.search_sea_cell(0.0, 0.0, Grid(land=[(0, 0)]).lookup)
    assert (first.cell_latitude, first.cell_longitude) == (-0.25, 0.0)
    for _ in range(3):
        assert cells.search_sea_cell(0.0, 0.0, Grid(land=[(0, 0)]).lookup) == first
    # With the whole southern row land, north is further (higher latitude) than east and west,
    # which share the position's latitude; of those two the western one (359.75, i.e. -0.25)
    # wins over the eastern (0.25).
    land = [(0, 0), (-1, -1), (-1, 0), (-1, 1)]
    second = cells.search_sea_cell(0.0, 0.0, Grid(land=land).lookup)
    assert (second.cell_latitude, second.cell_longitude) == (0.0, 359.75)
    assert second.bearing_deg == pytest.approx(270.0, abs=0.1)


def test_no_sea_within_three_cells_is_none_with_the_reason() -> None:
    grid = Grid(land=_block(3))
    found = cells.search_sea_cell(0.0, 0.0, grid.lookup)
    assert found.state == cells.NONE_WITHIN_RADIUS and not found.found
    assert found.cell_latitude is None and found.distance_km is None
    assert "within 3 cells" in found.reason() and "90 km" in found.reason()
    assert found.to_json()["cell"] is None


def test_a_cell_beyond_ninety_kilometres_is_never_chosen_even_inside_three_rings() -> None:
    # Only the far corner of ring 3 is sea: 3 cells east and 3 north = about 118 km.
    grid = Grid(land=lambda i, j: (i, j) != (3, 3))
    found = cells.search_sea_cell(0.0, 0.0, grid.lookup)
    assert found.state == cells.NONE_WITHIN_RADIUS
    # The straight edge of ring 3 (83 km) is inside the radius.
    edge = cells.search_sea_cell(0.0, 0.0, Grid(land=lambda i, j: (i, j) != (0, 3)).lookup)
    assert edge.state == cells.FOUND and edge.ring == 3 and edge.distance_km < 90.0


def test_rings_wrap_the_dateline_and_stop_at_the_poles() -> None:
    at_pole = cells.ring_cells(90.0, 10.0, 1, STEP, STEP)
    assert max(lat for lat, _ in at_pole) == 90.0 and len(at_pole) == 5  # no row beyond the pole
    wrapped = cells.ring_cells(0.0, 359.875, 1, STEP, STEP)
    assert {lon for _, lon in wrapped} == {359.625, 359.875, 0.125}


def test_distance_and_bearing_are_great_circle_values() -> None:
    assert cells.distance_km(0.0, 0.0, 0.0, 1.0) == pytest.approx(111.19, abs=0.05)
    assert cells.bearing_deg(0.0, 0.0, 1.0, 0.0) == pytest.approx(0.0)
    assert cells.bearing_deg(0.0, 0.0, 0.0, -1.0) == pytest.approx(270.0)
    # Across the 0/360 seam the distance is the short way round.
    assert cells.distance_km(0.0, 359.9, 0.0, 0.1) == pytest.approx(22.2, abs=0.1)


def test_a_given_nearest_cell_is_not_looked_up_again() -> None:
    grid = Grid(land=_block(0))
    found = cells.search_sea_cell(0.0, 0.0, grid.lookup, nearest=(0.0, 0.0, None))
    assert found.state == cells.FOUND
    assert grid.calls == 8 + 16 + 24  # the three rings, never the centre again
