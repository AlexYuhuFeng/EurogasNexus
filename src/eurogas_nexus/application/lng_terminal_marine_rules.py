"""A terminal's own marine and berthing rules, kept by hand and reviewed four-eyes (rules 17-19).

What a terminal states in its published access code or marine rules decides which days it can
take a ship: the standard slot length, the berthing window (tidal, daylight only, or none
stated) and its own wind, wave and visibility limits. The product does not fetch these
documents: Fluxys and Elengy forbid reuse of their site content without written permission
(``lng_terminal_tariff_register.OPERATOR_TERMS``) and DET states no terms, so a person reads
the document and enters the values here, naming it (title, URL as a reference, issue and
effective dates). Every entry is ``kept_by_hand`` and carries a review-due date, the reminder to
check it against the publisher's page (rule 19).

**Four eyes.** An entry is a ``CANDIDATE`` until a second person reviews it (never the one who
entered it); only reviewed entries are ``held``, a candidate is ``indicative``. Versions are
never overwritten: the newest in force is read. Entering and reviewing are audited.

**Berth position.** An entry may also name where the terminal's berth or approach lies (latitude,
longitude) with its own source (a public operator or port publication: title, URL as a reference,
date). The ECMWF forecast is read there when the entry is reviewed (``berth_position``); a
candidate position is never used, and without one the ENTSOG map position stands. There are no
surveyed approach points: the position is the best the public sources give, entered by hand.

The values are the firm's record of a document; the code holds no terminal's values.
"""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any

from eurogas_nexus.application.lng_terminal_tariff_register import (
    TariffRegisterError,
    _audit,
    operator_for_terminal,
)
from eurogas_nexus.domain.route_cost.terminal_tariff_register import CANDIDATE, REVIEWED

WINDOW_KINDS = ("tidal", "daylight", "none_stated")
#: How far ahead the review-due reminder may be set (days from the entry).
MAX_REVIEW_INTERVAL_DAYS = 400
#: Sanity bounds on what a document can state: a value outside is a typing error, refused.
_BOUNDS = {
    "slot_days": (0.25, 14.0),
    "tides_per_slot": (1, 20),
    "tidal_hours_around_high_water": (0.0, 12.0),
    "wind_limit_kn": (5.0, 80.0),
    "wave_limit_hs_m": (0.2, 10.0),
    "visibility_limit_m": (50.0, 20_000.0),
}
KEPT_BY_HAND = "kept by hand"


def terminal_key(terminal_id: str) -> str:
    return terminal_id.split(":")[0]


def _number(name: str, value: Any) -> float | int | None:
    if value is None:
        return None
    low, high = _BOUNDS[name]
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TariffRegisterError("marine_value_invalid", f"{name} must be a number.", 422)
    if name == "tides_per_slot" and int(value) != value:
        raise TariffRegisterError("marine_value_invalid", f"{name} must be a whole number.", 422)
    if not low <= value <= high:
        raise TariffRegisterError(
            "marine_value_invalid", f"{name} {value} is outside {low}..{high}: check the document.",
            422,
        )
    return int(value) if name == "tides_per_slot" else float(value)


def _date(name: str, value: Any, *, required: bool = False) -> date | None:
    if value in (None, ""):
        if required:
            raise TariffRegisterError("marine_value_invalid", f"{name} is required.", 422)
        return None
    try:
        return value if isinstance(value, date) else date.fromisoformat(str(value))
    except ValueError as exc:
        raise TariffRegisterError(
            "marine_value_invalid", f"{name} must be a date (YYYY-MM-DD).", 422
        ) from exc


def _text(name: str, value: Any, maximum: int, *, required: bool = True) -> str:
    text = str(value or "").strip()
    if required and not text:
        raise TariffRegisterError("marine_value_invalid", f"{name} is required.", 422)
    if len(text) > maximum:
        raise TariffRegisterError("marine_value_invalid", f"{name} is too long.", 422)
    return text


def _position(body: dict[str, Any], now: datetime) -> dict[str, Any]:
    """The optional berth position: both coordinates, with the publication it came from."""

    lat, lon = body.get("berth_latitude"), body.get("berth_longitude")
    title = str(body.get("position_source_title") or "").strip()
    url = str(body.get("position_source_url") or "").strip()
    stated = body.get("position_source_date")
    if lat is None and lon is None:
        if title or url or stated not in (None, ""):
            raise TariffRegisterError(
                "marine_value_invalid", "a position source needs the position it describes.", 422
            )
        return {
            "berth_latitude": None, "berth_longitude": None, "position_source_title": None,
            "position_source_url": None, "position_source_date": None,
        }
    for name, value, limit in (("berth_latitude", lat, 90.0), ("berth_longitude", lon, 180.0)):
        if value is None:
            raise TariffRegisterError(
                "marine_value_invalid", "a berth position needs both latitude and longitude.", 422
            )
        numeric = isinstance(value, (int, float)) and not isinstance(value, bool)
        if not numeric or not -limit <= value <= limit:
            raise TariffRegisterError(
                "marine_value_invalid", f"{name} must be a number within +/-{limit:g} degrees.", 422
            )
    source_date = _date("position_source_date", stated, required=True)
    if source_date is not None and source_date > now.date():
        raise TariffRegisterError(
            "marine_value_invalid", "position_source_date cannot lie in the future.", 422
        )
    if not url.startswith(("https://", "http://")):
        raise TariffRegisterError(
            "marine_value_invalid", "position_source_url must be a URL.", 422
        )
    return {
        "berth_latitude": float(lat),
        "berth_longitude": float(lon),
        "position_source_title": _text("position_source_title", title, 256),
        "position_source_url": _text("position_source_url", url, 500),
        "position_source_date": source_date,
    }


def record_rules(
    session, terminal_id: str, body: dict[str, Any], *, actor: str, now_utc: datetime | None = None
) -> dict[str, Any]:
    """Enter what a terminal's document states (a candidate until a second person reviews it)."""

    from eurogas_nexus.db.models import LngTerminalMarineRulesRecord

    now = now_utc or datetime.now(UTC)
    terminal = _text("terminal_id", terminal_id, 64)
    window = str(body.get("window_kind") or "")
    if window not in WINDOW_KINDS:
        raise TariffRegisterError(
            "marine_value_invalid", f"window_kind must be one of {', '.join(WINDOW_KINDS)}.", 422
        )
    values = {name: _number(name, body.get(name)) for name in _BOUNDS}
    if window != "tidal" and values["tidal_hours_around_high_water"] is not None:
        raise TariffRegisterError(
            "marine_value_invalid", "tidal hours belong to a tidal window only.", 422
        )
    url = _text("document_url", body.get("document_url"), 500)
    if not url.startswith(("https://", "http://")):
        raise TariffRegisterError("marine_value_invalid", "document_url must be a URL.", 422)
    due = _date("review_due_on", body.get("review_due_on"), required=True)
    if not now.date() < due <= now.date() + timedelta(days=MAX_REVIEW_INTERVAL_DAYS):
        raise TariffRegisterError(
            "marine_value_invalid",
            f"review_due_on must be after today and within {MAX_REVIEW_INTERVAL_DAYS} days.",
            422,
        )
    position = _position(body, now)
    row = LngTerminalMarineRulesRecord(
        rule_id=uuid.uuid4().hex,
        terminal_id=terminal,
        window_kind=window,
        document_title=_text("document_title", body.get("document_title"), 256),
        document_url=url,
        document_issued_on=_date("document_issued_on", body.get("document_issued_on")),
        effective_from=_date("effective_from", body.get("effective_from")),
        note=_text("note", body.get("note"), 400, required=False),
        review_due_on=due,
        review_status=CANDIDATE,
        recorded_by=actor[:128],
        recorded_at_utc=now,
        **values,
        **position,
    )
    session.add(row)
    session.flush()
    _audit(
        session,
        actor=actor,
        action="lng_marine_rules.record",
        resource=f"lng_terminal_marine_rules:{row.rule_id}",
        outcome="recorded",
        detail=f"terminal={terminal}; window={window}; document={row.document_title[:120]}"
        + ("; berth position given" if row.berth_latitude is not None else ""),
        now=now,
    )
    return rules_payload(row, today=now.date())


def review_rules(
    session, rule_id: str, *, reviewer: str, now_utc: datetime | None = None
) -> dict[str, Any]:
    """Review an entry; four eyes: never by whoever entered it."""

    from eurogas_nexus.db.models import LngTerminalMarineRulesRecord

    now = now_utc or datetime.now(UTC)
    row = session.get(LngTerminalMarineRulesRecord, rule_id)
    if row is None:
        raise TariffRegisterError("marine_rules_not_found", "No such marine rules entry.", 404)
    if row.review_status == REVIEWED:
        return rules_payload(row, today=now.date())
    if reviewer == row.recorded_by:
        raise TariffRegisterError(
            "four_eyes", "A second person reviews an entry: you entered this one.", 403
        )
    row.review_status = REVIEWED
    row.reviewed_by = reviewer[:128]
    row.reviewed_at_utc = now
    session.flush()
    _audit(
        session,
        actor=reviewer,
        action="lng_marine_rules.review",
        resource=f"lng_terminal_marine_rules:{rule_id}",
        outcome="reviewed",
        detail=f"terminal={row.terminal_id}",
        now=now,
    )
    return rules_payload(row, today=now.date())


def _iso_date(value: date | None) -> str | None:
    return value.isoformat() if value else None


def rules_payload(row, *, today: date | None = None) -> dict[str, Any]:
    today = today or datetime.now(UTC).date()
    operator = operator_for_terminal(row.terminal_id)
    return {
        "rule_id": row.rule_id,
        "terminal_id": row.terminal_id,
        "slot_days": row.slot_days,
        "tides_per_slot": row.tides_per_slot,
        "window_kind": row.window_kind,
        "tidal_hours_around_high_water": row.tidal_hours_around_high_water,
        "wind_limit_kn": row.wind_limit_kn,
        "wave_limit_hs_m": row.wave_limit_hs_m,
        "visibility_limit_m": row.visibility_limit_m,
        "document_title": row.document_title,
        "document_url": row.document_url,
        "document_issued_on": _iso_date(row.document_issued_on),
        "effective_from": _iso_date(row.effective_from),
        "note": row.note,
        "berth_latitude": row.berth_latitude,
        "berth_longitude": row.berth_longitude,
        "position_source_title": row.position_source_title,
        "position_source_url": row.position_source_url,
        "position_source_date": _iso_date(row.position_source_date),
        "review_due_on": row.review_due_on.isoformat(),
        "review_overdue": row.review_due_on < today,
        "review_status": row.review_status,
        "recorded_by": row.recorded_by,
        "recorded_at_utc": row.recorded_at_utc.isoformat(),
        "reviewed_by": row.reviewed_by,
        "reviewed_at_utc": row.reviewed_at_utc.isoformat() if row.reviewed_at_utc else None,
        "entry": KEPT_BY_HAND,
        "operator": operator,
    }


def register_view(session, *, now_utc: datetime | None = None) -> dict[str, Any]:
    from eurogas_nexus.db.models import LngTerminalMarineRulesRecord

    today = (now_utc or datetime.now(UTC)).date()
    rows = (
        session.query(LngTerminalMarineRulesRecord)
        .order_by(
            LngTerminalMarineRulesRecord.terminal_id,
            LngTerminalMarineRulesRecord.recorded_at_utc.desc(),
        )
        .all()
    )
    from eurogas_nexus.application.lng_cargo_economics import terminal_choices

    terminals: dict[str, dict[str, Any]] = {}
    for choice in terminal_choices(session):
        terminals.setdefault(
            terminal_key(choice["terminal_id"]),
            {"terminal_id": terminal_key(choice["terminal_id"]), "name": choice["name"],
             "operator": operator_for_terminal(choice["terminal_id"])},
        )
    moment = now_utc or datetime.now(UTC)
    in_force = {
        terminal: getattr(rules_in_force(session, terminal, as_of=moment), "rule_id", None)
        for terminal in {row.terminal_id for row in rows}
    }
    position_of = {
        terminal: (berth_position(session, terminal, as_of=moment) or {}).get("rule_id")
        for terminal in in_force
    }
    return {
        "rules": [
            {
                **rules_payload(row, today=today),
                #: What the MILP reads for the terminal now (reviewed first, else the newest
                #: candidate, read as indicative), and whether this entry's position is read.
                "in_force": in_force[row.terminal_id] == row.rule_id,
                "position_in_use": position_of[row.terminal_id] == row.rule_id,
            }
            for row in rows
        ],
        #: The terminals an entry can be made for (a picker, never a typed id).
        "terminals": sorted(terminals.values(), key=lambda t: t["name"]),
        "note": "Entered by hand from the terminal's published document and reviewed by a second "
        "person; the product never fetches these documents. Check each against the publisher's "
        "page by its review-due date.",
    }


def rules_in_force(session, terminal_id: str, *, as_of: datetime) -> Any | None:
    """The entry the MILP reads for a terminal at ``as_of``: the newest reviewed one in force,
    else the newest candidate (read as indicative). ``None`` when nothing is recorded.

    An entry is in force from its ``effective_from`` (or when it was entered); an entry recorded
    after ``as_of`` is not known yet. A rule recorded under the terminal's id, else under the id
    before a ``:product`` suffix.
    """

    from eurogas_nexus.db.models import LngTerminalMarineRulesRecord as Rules

    moment = as_of if as_of.tzinfo else as_of.replace(tzinfo=UTC)
    for key in dict.fromkeys((terminal_id, terminal_key(terminal_id))):
        rows = [
            row
            for row in session.query(Rules).filter(Rules.terminal_id == key).all()
            if _aware(row.recorded_at_utc) <= moment
            and (row.effective_from is None or row.effective_from <= moment.date())
        ]
        if not rows:
            continue
        rows.sort(
            key=lambda r: (r.effective_from or date.min, _aware(r.recorded_at_utc)), reverse=True
        )
        reviewed = [r for r in rows if r.review_status == REVIEWED]
        return (reviewed or rows)[0]
    return None


def berth_position(session, terminal_id: str, *, as_of: datetime) -> dict[str, Any] | None:
    """Where a **reviewed** entry in force puts the terminal's berth, with its source; ``None``
    when no reviewed entry names one (a candidate position is never used: four eyes).

    The newest reviewed entry that names a position and is in force at ``as_of`` decides.
    """

    from eurogas_nexus.db.models import LngTerminalMarineRulesRecord as Rules

    moment = as_of if as_of.tzinfo else as_of.replace(tzinfo=UTC)
    for key in dict.fromkeys((terminal_id, terminal_key(terminal_id))):
        rows = [
            row
            for row in session.query(Rules)
            .filter(Rules.terminal_id == key, Rules.review_status == REVIEWED)
            .all()
            if row.berth_latitude is not None
            and row.berth_longitude is not None
            and _aware(row.recorded_at_utc) <= moment
            and (row.effective_from is None or row.effective_from <= moment.date())
        ]
        if rows:
            row = max(
                rows, key=lambda r: (r.effective_from or date.min, _aware(r.recorded_at_utc))
            )
            return {
                "latitude": float(row.berth_latitude),
                "longitude": float(row.berth_longitude),
                "source": f"{row.position_source_title} ({row.position_source_url}), "
                f"{row.position_source_date.isoformat() if row.position_source_date else 'undated'}"
                ", reviewed marine rules, entered by hand",
                "origin": "marine_rules",
                "rule_id": row.rule_id,
            }
    return None


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)
