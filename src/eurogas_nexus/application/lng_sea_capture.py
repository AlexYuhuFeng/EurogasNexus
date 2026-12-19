"""Capture the wind and wave forecast at every LNG terminal's approach point (rules 5, 18, 19).

One run of the ECMWF IFS open data (00z or 12z reach ten days; 06z and 18z reach 90 hours) is
read field by field for the five stored parameters (10u, 10v, swh, mwd, mwp) at the position of
every terminal the product can place, decoded in native units and appended through
``ecmwf_scalar_forecasts`` (idempotent: re-running a run adds only what is new). The 2 m
temperature capture (``scripts/ops/ingest_ecmwf_forecasts.py``) is unchanged.

**Which cell.** The position is the terminal's reviewed marine-rules berth position, else its
ENTSOG map position (``lng_sea_conditions.terminal_position``). The wave fields are read at the
nearest ocean cell (``ingestion.ecmwf_sea_cell``: the nearest cell when it has a value, else the
nearest one with a value within 3 cells and 90 km) and the wind at that same cell; each stored
row records the position and its source, the cell, its distance and bearing, and the basis.

A field the provider has not published yet, or that fails to decode, is reported and skipped:
the days it would have covered stay "not forecast" until a later run captures them, never
calm. The caller owns the transaction.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import Any

from eurogas_nexus.application.lng_sea_conditions import capture_points
from eurogas_nexus.db.repositories.ecmwf_scalar_forecasts import (
    STORED_UNITS,
    append_ecmwf_scalar_forecast,
    binding_for,
    ensure_sea_approach_identities,
    point_id_for,
)
from eurogas_nexus.ingestion.ecmwf_grib import EcmwfGribError
from eurogas_nexus.ingestion.ecmwf_open_data import (
    EcmwfLocation,
    EcmwfOpenDataError,
    EcmwfOpenDataRequest,
)
from eurogas_nexus.ingestion.ecmwf_sea_cell import FOUND, MAX_DISTANCE_KM, MAX_RINGS, SeaCellSearch

#: Hours after issue by which a run is normally fully published.
PUBLICATION_LAG_HOURS = 9


def steps_for_cycle(cycle_hour: int) -> tuple[int, ...]:
    """The forecast steps captured: 3-hourly to 144 h then 6-hourly to 240 h from 00z/12z; the
    shorter 06z/18z runs end at 90 h."""

    if cycle_hour in (0, 12):
        return (*range(0, 145, 3), *range(150, 241, 6))
    return tuple(range(0, 91, 3))


def candidate_runs(now: datetime, count: int = 4) -> list[tuple[date, int]]:
    """The newest runs likely published by ``now``, newest first."""

    latest = (now - timedelta(hours=PUBLICATION_LAG_HOURS)).astimezone(UTC)
    latest = latest.replace(hour=latest.hour - latest.hour % 6, minute=0, second=0, microsecond=0)
    return [
        ((issued := latest - timedelta(hours=6 * n)).date(), issued.hour) for n in range(count)
    ]


def approach_record(point: dict[str, Any], search: SeaCellSearch) -> dict[str, Any]:
    """How a terminal's cell was chosen, stored on every row read at it: the position and where
    it came from, the cell, its distance and bearing from the position, and the basis."""

    found = search.found
    cell_lat = search.cell_latitude if found else search.nearest_latitude
    cell_lon = search.cell_longitude if found else search.nearest_longitude
    return {
        "position": {
            "latitude": point["latitude"],
            "longitude": point["longitude"],
            "source": point["source"],
            "origin": point.get("origin"),
        },
        "state": search.state,
        "cell": {"latitude": cell_lat, "longitude": cell_lon},
        "distance_km": round(
            search.distance_km if found and search.distance_km is not None
            else search.nearest_distance_km, 2
        ),
        "bearing_deg": None if search.bearing_deg is None else round(search.bearing_deg, 1),
        "ring": search.ring,
        "max_rings": MAX_RINGS,
        "max_distance_km": MAX_DISTANCE_KM,
        "basis": (
            f"nearest sea cell to {point['source']}"
            if found
            else f"no sea cell within {MAX_RINGS} cells ({MAX_DISTANCE_KM:.0f} km) of "
            f"{point['source']}; wind read at the nearest cell"
        ),
        "search": search.to_json(),
    }


def _signed_longitude(value: float) -> float:
    """A grid longitude (0..360) as a request longitude (-180..180)."""

    return value - 360.0 if value > 180.0 else value


def capture_sea_run(
    session: Any,
    *,
    client: Any,
    decoder: Any,
    run_date: date,
    cycle_hour: int,
    now: datetime,
    steps: tuple[int, ...] | None = None,
) -> dict[str, Any]:
    """Capture one run for every placeable terminal; returns the accounting and the problems.

    Each step reads the wave height first: its nearest-ocean-cell search (``ecmwf_sea_cell``)
    fixes the cell that stands for each terminal, and the wind is then read at that same cell.
    """

    points = capture_points(session, as_of=now)
    report: dict[str, Any] = {
        "run_date": run_date.isoformat(),
        "cycle_hour": cycle_hour,
        "terminals": len(points),
        "fields_stored": 0,
        "rows_inserted": 0,
        "rows_duplicate": 0,
        "land_cells": {},
        "approach": {},
        "failed": [],
    }
    if not points:
        return report
    for point in points:
        ensure_sea_approach_identities(
            session,
            terminal_key=point["terminal_key"],
            display_name=point["name"],
            latitude=point["latitude"],
            longitude=point["longitude"],
            position_source=point["source"],
            now=now,
        )
    by_point = {point_id_for(p["terminal_key"]): p for p in points}
    #: point id -> how its cell was chosen; set by the first wave field decoded in this run.
    approach: dict[str, dict[str, Any]] = {}
    own_cell: dict[str, tuple[float, float]] = {}

    def locations_for(parameter: str) -> tuple[EcmwfLocation, ...]:
        out = []
        for point_id, p in by_point.items():
            lat, lon = p["latitude"], p["longitude"]
            if parameter in ("10u", "10v") and point_id in own_cell:
                lat, lon = own_cell[point_id]  # the wind at the sea cell the wave was read at
            out.append(EcmwfLocation(point_id, lat, lon))
        return tuple(out)

    def fetch(parameter: str, step: int) -> tuple[Any, Any]:
        request = EcmwfOpenDataRequest(
            run_date=run_date,
            cycle_hour=cycle_hour,
            step_hours=step,
            locations=locations_for(parameter),
            parameter=parameter,
        )
        field = client.retrieve(request)
        return field, decoder.decode_scalar(field)

    def failed(parameter: str, step: int, exc: Exception) -> bool:
        report["failed"].append(
            {"parameter": parameter, "step_hours": step, "error": type(exc).__name__}
        )
        return not report["fields_stored"] and len(report["failed"]) >= 2

    for step in steps if steps is not None else steps_for_cycle(cycle_hour):
        waves: tuple[Any, Any] | None = None
        try:
            waves = fetch("swh", step)
        except (EcmwfOpenDataError, EcmwfGribError) as exc:
            if failed("swh", step, exc):
                report["not_published"] = True  # the run is not out yet: try an older one
                return report
        if waves is not None:
            for decoded_point in waves[1].points:
                search = getattr(decoded_point, "sea_search", None)
                if search is None or decoded_point.point_id in approach:
                    continue  # the land mask does not change: the first answer stands
                approach[decoded_point.point_id] = approach_record(
                    by_point[decoded_point.point_id], search
                )
                if search.state == FOUND:
                    own_cell[decoded_point.point_id] = (
                        search.cell_latitude,
                        _signed_longitude(search.cell_longitude),
                    )
                report["approach"][by_point[decoded_point.point_id]["terminal_key"]] = search.state
        for parameter in STORED_UNITS:
            try:
                if parameter == "swh":
                    if waves is None:
                        continue  # failed above, already reported
                    field, decoded = waves
                else:
                    field, decoded = fetch(parameter, step)
                with session.begin_nested():
                    summary = append_ecmwf_scalar_forecast(
                        session,
                        bindings=[binding_for(p["terminal_key"], parameter) for p in points],
                        transport=field,
                        decoded=decoded,
                        ingested_at_utc=max(now, field.run.receipt_completed_at_utc),
                        approach=approach,
                    )
            except (EcmwfOpenDataError, EcmwfGribError) as exc:
                if failed(parameter, step, exc):
                    report["not_published"] = True
                    return report
                continue
            report["fields_stored"] += 1
            report["rows_inserted"] += summary.inserted
            report["rows_duplicate"] += summary.duplicates
            for point_id in summary.missing_points:
                report["land_cells"].setdefault(parameter, set()).add(point_id)
    report["land_cells"] = {k: sorted(v) for k, v in report["land_cells"].items()}
    return report
