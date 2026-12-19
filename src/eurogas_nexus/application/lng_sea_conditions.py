"""The ECMWF wind and wave forecast at a terminal's approach, per gas day (rules 17, 18, 19).

Reads the stored ECMWF Open Data forecast at the terminal's approach point
(``ecmwf_scalar_forecasts``) and says, per gas day of the horizon, the highest 10 m wind (knots)
and significant wave height the newest stored run forecasts, with the run, steps and grid cell.

A forecast closes a day only against a limit **the terminal itself states** (its recorded marine
rules, ``lng_terminal_marine_rules``): without a stated limit the numbers are information and
close nothing; there is no default limit. What is read, and how far it can be trusted:

* **Position.** The terminal's berth position from its reviewed marine rules (entered by hand
  from a public operator or port publication) when one is held, else the position ENTSOG's map
  gives its LNG entry point in the reference network (a display approximation, never surveyed);
  which one was used is recorded. No surveyed offshore approach point exists: the cell read is
  the nearest valid ocean cell of the 0.25 degree grid (about 28 km). If the nearest cell has no
  wave value (land) capture searches the rings of cells around it, up to 3 cells and 90 km
  (``ingestion.ecmwf_sea_cell``), and takes the nearest cell with a value; the wind is read at
  the same cell. Each day names the cell, its distance and bearing and the basis "nearest sea
  cell to <position source>". Beyond the radius the wave is missing (``land_cell``) with the
  reason; a cell is never chosen silently.
* **Forecast.** Per gas day, the newest stored run with a wind value in that day. A day is over
  a limit when *any* step in it exceeds it. A day no stored run reaches is ``not_forecast``: it
  stays open and is labelled so, never "calm".

Pure of the clock: ``as_of`` is passed in.
"""

from __future__ import annotations

import math
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import Any

from eurogas_nexus.db.repositories.ecmwf_scalar_forecasts import (
    QUALITY_FORECAST,
    series_id_for,
)

#: m/s to knots (1 kn = 1852 m / 3600 s).
KNOTS_PER_MS = 3600.0 / 1852.0

MODIFICATION_NOTICE = (
    "Wind in knots, daily maxima and the open/closed judgement are derived by Eurogas Nexus from "
    "ECMWF forecast values; ECMWF does not endorse them."
)

#: Runs newer than this many days before ``as_of`` are considered; older ones add nothing a
#: newer run does not say better.
RUN_LOOKBACK_DAYS = 4
_PARAMS = ("10u", "10v", "swh")


def terminal_key(terminal_id: str) -> str:
    """The key a terminal's approach point is stored under: the id before a ``:product``
    suffix (two FSRU slots at one site share one point)."""

    return terminal_id.split(":")[0]


def terminal_position(
    session: Any, terminal_id: str, *, as_of: datetime | None = None
) -> dict[str, Any] | None:
    """Where the forecast is read for a terminal: a **reviewed** marine-rules berth position
    (entered by hand from a public publication, with its source) before the ENTSOG map position.

    ``origin`` says which was used (``marine_rules`` or ``entsog``). ``None`` when neither
    exists: nothing is guessed from the name.
    """

    from eurogas_nexus.application.lng_terminal_marine_rules import berth_position

    moment = as_of or datetime.now(UTC)
    return berth_position(session, terminal_id, as_of=moment) or entsog_position(
        session, terminal_id
    )


def entsog_position(session: Any, terminal_id: str) -> dict[str, Any] | None:
    """Where the terminal is, from its ENTSOG LNG entry point in the reference network.

    ``None`` when no entry point is recorded for the terminal or none has a position: nothing
    is guessed from the name. Several points (Mukran, Fos): the first by id, and which one is
    recorded.
    """

    from eurogas_nexus.application.lng_milp_inputs import _reference_nodes, terminal_point_ids

    nodes = sorted(
        _reference_nodes(session, terminal_point_ids(terminal_key(terminal_id))),
        key=lambda node: str(node.id),
    )
    for node in nodes:
        if node.lat is None or node.lon is None:
            continue
        quality = str((node.metadata_json or {}).get("coordinate_quality") or "map approximation")
        return {
            "latitude": float(node.lat),
            "longitude": float(node.lon),
            "source": f"ENTSOG reference network, {node.name} ({node.id}), {quality}",
            "origin": "entsog",
            "node_id": str(node.id),
        }
    return None


def capture_points(session: Any, *, as_of: datetime | None = None) -> list[dict[str, Any]]:
    """Every choosable terminal that has a position, once per approach point: what the capture
    requests."""

    from eurogas_nexus.application.lng_cargo_economics import terminal_choices

    seen: dict[str, dict[str, Any]] = {}
    for choice in terminal_choices(session):
        key = terminal_key(choice["terminal_id"])
        if key in seen:
            continue
        position = terminal_position(session, key, as_of=as_of)
        if position is not None:
            seen[key] = {"terminal_key": key, "name": choice["name"], **position}
    return list(seen.values())


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def _stored_steps(session: Any, key: str, as_of: datetime) -> dict[datetime, dict[datetime, dict]]:
    """``{run issue time: {valid time: {param: (value, quality, row)}}}`` known at ``as_of``."""

    from sqlalchemy import select

    from eurogas_nexus.db.models.research import ForecastObservationRecord as Row

    series = {series_id_for(key, name): name for name in _PARAMS}
    rows = session.scalars(
        select(Row).where(
            Row.series_id.in_(tuple(series)),
            Row.available_at_utc <= as_of,
            Row.forecast_issued_at <= as_of,
            Row.forecast_issued_at >= as_of - timedelta(days=RUN_LOOKBACK_DAYS),
        )
        # Where two rows share a run, step and field (the cell moved between captures), the
        # one stored last is read.
        .order_by(Row.ingested_at_utc, Row.forecast_observation_id)
    )
    runs: dict[datetime, dict[datetime, dict]] = defaultdict(lambda: defaultdict(dict))
    for row in rows:
        step = runs[_utc(row.forecast_issued_at)][_utc(row.forecast_valid_start)]
        step[series[row.series_id]] = (row.value, row.quality_state, row)
    return runs


def _wind_kn(entry: dict) -> float | None:
    u, v = entry.get("10u"), entry.get("10v")
    if not u or not v or u[1] != QUALITY_FORECAST or v[1] != QUALITY_FORECAST:
        return None
    return math.hypot(u[0], v[0]) * KNOTS_PER_MS


def _gas_day_windows(as_of: datetime, horizon_days: int) -> list[tuple[str, datetime, datetime]]:
    from eurogas_quant.market.gas_day import gas_day_label, gas_day_start_for_date

    first = datetime.fromisoformat(gas_day_label(as_of)).date()
    return [
        (
            (first + timedelta(days=d)).isoformat(),
            gas_day_start_for_date(first + timedelta(days=d)),
            gas_day_start_for_date(first + timedelta(days=d + 1)),
        )
        for d in range(horizon_days)
    ]


def _day(
    offset: int,
    label: str,
    start: datetime,
    end: datetime,
    runs: dict[datetime, dict[datetime, dict]],
    as_of: datetime,
    limits: dict[str, Any],
) -> dict[str, Any]:
    """One gas day: judged on the newest stored run with a wind value in it."""

    base = {"day": offset, "gas_day": label}
    for issued in sorted(runs, reverse=True):
        winds = {
            valid: speed
            for valid, entry in runs[issued].items()
            if max(start, as_of) <= valid < end and (speed := _wind_kn(entry)) is not None
        }
        if not winds:
            continue
        steps = {valid: runs[issued][valid] for valid in winds}
        wind = max(winds.values())
        waves = [
            entry["swh"][0]
            for entry in steps.values()
            if "swh" in entry and entry["swh"][1] == QUALITY_FORECAST
        ]
        wave_missing = any(
            (entry["10u"][2].provenance or {}).get("wave_cells", {}).get("swh", {}).get("state")
            == "land"
            for entry in steps.values()
        )
        wave = max(waves) if waves else None
        marks = [
            ((entry["10u"][2].provenance or {}).get("wave_cells") or {}).get("swh")
            for entry in steps.values()
        ]
        wave_missing_reason = next((m.get("reason") for m in marks if m), None)
        reasons: list[str] = []
        judged: list[str] = []
        wind_limit, wave_limit = limits.get("wind_kn"), limits.get("wave_hs_m")
        if wind_limit is not None:
            judged.append("wind")
            if wind > wind_limit:
                reasons.append(f"wind {wind:.0f} kn above the terminal's {wind_limit:.0f} kn limit")
        if wave_limit is not None and wave is not None:
            judged.append("wave")
            if wave > wave_limit:
                reasons.append(f"waves {wave:.1f} m above the terminal's {wave_limit:.1f} m limit")
        if wave is not None:
            wave_state = "assessed"
        elif wave_missing:
            wave_state = "land_cell"
        else:
            wave_state = "not_stored"
        any_step = next(iter(steps.values()))
        provenance = any_step["10u"][2].provenance or {}
        cell = provenance.get("grid_cell", {})
        approach = provenance.get("approach")
        run_hours = sorted(
            round((valid - issued).total_seconds() / 3600) for valid in steps
        )
        return {
            **base,
            "status": "closed" if reasons else "open",
            "closed": bool(reasons),
            "wind_max_kn": round(wind, 1),
            "wave_max_m": None if wave is None else round(wave, 2),
            "wave_state": wave_state,
            "wave_missing_reason": wave_missing_reason if wave is None else None,
            "reason": "; ".join(reasons) if reasons else None,
            #: Which stated limits the day was held to; none: the forecast is information only.
            "judged_against": judged,
            "run_issued_at_utc": issued.isoformat(),
            "steps_h": [run_hours[0], run_hours[-1]],
            "steps_used": len(steps),
            "grid_cell": {
                "latitude": cell.get("latitude"),
                "longitude": cell.get("longitude"),
                "distance_km": cell.get("distance_km"),
            },
            #: How the cell was chosen (position and its source, cell, distance, bearing,
            #: basis); ``None`` for a run stored before the sea-cell search existed.
            "approach": approach,
        }
    return {
        **base,
        "status": "not_forecast",
        "closed": False,
        "wind_max_kn": None,
        "wave_max_m": None,
        "wave_state": None,
        "wave_missing_reason": None,
        "reason": "No stored forecast reaches this day: open, not assessed.",
        "judged_against": [],
        "run_issued_at_utc": None,
        "steps_h": None,
        "steps_used": 0,
        "grid_cell": None,
        "approach": None,
    }




def forecast_days(
    session: Any,
    terminal_id: str,
    *,
    as_of: datetime,
    horizon_days: int,
    limits: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Per gas day of the horizon: the forecast wind and waves, and whether they exceed the
    terminal's own stated ``limits`` (``{"wind_kn": .., "wave_hs_m": ..}``, either may be
    ``None``; none at all means information only and no day is closed). ``None`` when no stored
    forecast is held for the terminal's approach point at ``as_of``."""

    as_of = _utc(as_of)
    runs = _stored_steps(session, terminal_key(terminal_id), as_of)
    if not runs:
        return None
    held = limits or {}
    days = [
        _day(offset, label, start, end, runs, as_of, held)
        for offset, (label, start, end) in enumerate(_gas_day_windows(as_of, horizon_days))
    ]
    return {"days": days, "runs": sorted(r.isoformat() for r in runs)}


__all__ = [
    "KNOTS_PER_MS",
    "MODIFICATION_NOTICE",
    "capture_points",
    "entsog_position",
    "forecast_days",
    "terminal_key",
    "terminal_position",
]
