"""The nearest valid ocean grid cell to a berth or approach position (rules 17, 19).

ECMWF's wave fields (significant wave height, mean direction and period) have no value on land.
A terminal's position often falls in a cell the wave model treats as land, and the product has
no surveyed offshore approach point. Best practice with public information is the nearest
ocean grid point: when the nearest 0.25 degree cell has no value, search the cells around it,
**ring by ring**, and take the nearest one that has a value, recording which cell, how far and in
which direction from the position, and on what basis.

* **Bounded radius: 3 cells, at most 90 km.** One 0.25 degree cell is about 28 km north-south.
  Three cells (about 83 km) reach the nearest open water from a coastal or estuary position and
  from a cell the model masks as land, while a cell further out lies in another sea state (a
  different basin, shelf or exposure) than the approach and would only look like a reading
  there. Past the radius the value is missing, with the reason; nothing is invented.
* **Deterministic.** The search is a pure function of the position and the grid: every ring cell
  is looked up, the nearest by great-circle distance wins, and ties (equal to the metre) go to
  the more southern, then the more western cell.
* The search runs at capture, so every stored row carries the cell it came from, and the reader
  only reads it back.

Pure of any I/O: the caller passes ``lookup(latitude, longitude) -> (cell latitude, cell
longitude, value or None)``, the grid's own nearest-cell answer.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

#: The search stops after this many rings of cells around the nearest one (3 x 0.25 degrees).
MAX_RINGS = 3
#: A cell further than this from the position (great circle) is never chosen.
MAX_DISTANCE_KM = 90.0
EARTH_RADIUS_KM = 6371.0
#: The wave fields; their cells are missing over land (the wind fields never are).
WAVE_SHORT_NAMES = frozenset({"swh", "mwd", "mwp"})

NEAREST = "nearest"  # the nearest cell has a value: it is the cell
FOUND = "found"  # the nearest cell has none; a sea cell lies within the radius
NONE_WITHIN_RADIUS = "none_within_radius"

Lookup = Callable[[float, float], "tuple[float, float, float | None]"]


@dataclass(frozen=True, slots=True)
class SeaCellSearch:
    """Which cell stands for a position, and how it was chosen."""

    state: str
    #: The nearest cell to the position, whether or not it has a value.
    nearest_latitude: float
    nearest_longitude: float
    nearest_distance_km: float
    #: The chosen cell (``None`` when none lies within the radius).
    cell_latitude: float | None
    cell_longitude: float | None
    distance_km: float | None
    bearing_deg: float | None
    #: 0 for the nearest cell itself, else the ring (1..MAX_RINGS) the chosen cell lies on.
    ring: int
    rings_searched: int
    #: The chosen cell's value (not part of the stored record, which carries the value as a row).
    value: float | None = None
    max_distance_km: float = MAX_DISTANCE_KM

    @property
    def found(self) -> bool:
        return self.cell_latitude is not None

    def to_json(self) -> dict[str, Any]:
        return {
            "state": self.state,
            "nearest_cell": {
                "latitude": self.nearest_latitude,
                "longitude": self.nearest_longitude,
                "distance_km": round(self.nearest_distance_km, 2),
            },
            "cell": None
            if not self.found
            else {"latitude": self.cell_latitude, "longitude": self.cell_longitude},
            "distance_km": None if self.distance_km is None else round(self.distance_km, 2),
            "bearing_deg": None if self.bearing_deg is None else round(self.bearing_deg, 1),
            "ring": self.ring,
            "rings_searched": self.rings_searched,
            "max_rings": MAX_RINGS,
            "max_distance_km": self.max_distance_km,
        }

    def reason(self) -> str:
        """The sentence a reader shows when no value can be given."""

        return (
            f"no cell with a value within {MAX_RINGS} cells (at most {MAX_DISTANCE_KM:.0f} km) "
            "of the position: the nearest cell has none (land) and the open sea is further away"
        )


def distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in km (haversine)."""

    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi, dlam = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlam / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(min(1.0, math.sqrt(a)))


def bearing_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Initial bearing from point 1 to point 2, degrees true in [0, 360)."""

    p1, p2 = math.radians(lat1), math.radians(lat2)
    dlam = math.radians(lon2 - lon1)
    y = math.sin(dlam) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dlam)
    return math.degrees(math.atan2(y, x)) % 360.0


def _wrap_longitude(value: float) -> float:
    """A longitude in [0, 360), the convention of the IFS open-data grid."""

    return value % 360.0


def _signed_longitude(value: float) -> float:
    """A longitude in (-180, 180]: west is lower, whatever convention the grid uses."""

    value = value % 360.0
    return value - 360.0 if value > 180.0 else value


def ring_cells(
    centre_lat: float, centre_lon: float, ring: int, dlat: float, dlon: float
) -> list[tuple[float, float]]:
    """The grid cell centres on one ring (Chebyshev distance ``ring``) around a cell, south to
    north then west to east; cells beyond a pole are left out."""

    out: list[tuple[float, float]] = []
    for i in range(-ring, ring + 1):
        lat = centre_lat + i * dlat
        if not -90.0 <= lat <= 90.0:
            continue
        for j in range(-ring, ring + 1):
            if max(abs(i), abs(j)) == ring:
                out.append((lat, _wrap_longitude(centre_lon + j * dlon)))
    return out


def search_sea_cell(
    position_lat: float,
    position_lon: float,
    lookup: Lookup,
    *,
    dlat: float = 0.25,
    dlon: float = 0.25,
    nearest: tuple[float, float, float | None] | None = None,
) -> SeaCellSearch:
    """The cell that stands for a position: its nearest cell when that has a value, else the
    nearest cell with a value within ``MAX_RINGS`` rings and ``MAX_DISTANCE_KM``.  A caller that
    already holds the position's nearest cell passes it as ``nearest``."""

    near_lat, near_lon, near_value = nearest or lookup(position_lat, position_lon)
    near_distance = distance_km(position_lat, position_lon, near_lat, near_lon)
    near_bearing = bearing_deg(position_lat, position_lon, near_lat, near_lon)
    if near_value is not None:
        return SeaCellSearch(
            state=NEAREST,
            nearest_latitude=near_lat,
            nearest_longitude=near_lon,
            nearest_distance_km=near_distance,
            cell_latitude=near_lat,
            cell_longitude=near_lon,
            distance_km=near_distance,
            bearing_deg=near_bearing if near_distance > 0 else None,
            ring=0,
            rings_searched=0,
            value=near_value,
        )
    best: tuple[tuple[float, float, float], int, float, float, float, float, float] | None = None
    for ring in range(1, MAX_RINGS + 1):
        for lat, lon in ring_cells(near_lat, near_lon, ring, dlat, dlon):
            cell_lat, cell_lon, value = lookup(lat, lon)
            if value is None:
                continue
            km = distance_km(position_lat, position_lon, cell_lat, cell_lon)
            if km > MAX_DISTANCE_KM:
                continue
            # Nearest wins; equal to the metre, the southern then the western cell.
            key = (round(km, 3), cell_lat, _signed_longitude(cell_lon))
            if best is None or key < best[0]:
                best = (
                    key,
                    ring,
                    cell_lat,
                    cell_lon,
                    km,
                    bearing_deg(position_lat, position_lon, cell_lat, cell_lon),
                    value,
                )
    if best is None:
        return SeaCellSearch(
            state=NONE_WITHIN_RADIUS,
            nearest_latitude=near_lat,
            nearest_longitude=near_lon,
            nearest_distance_km=near_distance,
            cell_latitude=None,
            cell_longitude=None,
            distance_km=None,
            bearing_deg=None,
            ring=0,
            rings_searched=MAX_RINGS,
        )
    _, ring, cell_lat, cell_lon, km, bearing, chosen_value = best
    return SeaCellSearch(
        state=FOUND,
        nearest_latitude=near_lat,
        nearest_longitude=near_lon,
        nearest_distance_km=near_distance,
        cell_latitude=cell_lat,
        cell_longitude=cell_lon,
        distance_km=km,
        bearing_deg=bearing,
        ring=ring,
        rings_searched=MAX_RINGS,
        value=chosen_value,
    )
