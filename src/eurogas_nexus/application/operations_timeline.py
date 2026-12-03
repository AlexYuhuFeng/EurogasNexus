"""Operations, one rolling timeline (web client stage 2): every physical flow per hub and gas day.

A read that composes what exists, with no storage of its own: the caller's gas-day lines and
hub balances (``application/gas_day.gas_day_view``, the same scope and lines as "My gas day" and
the daily balance) for today's gas day and the days after it, and the gas day checklist
(``application/gas_day_checklist``) for today and tomorrow, the two days a status can be
recorded for. Per hub:

- **rows**: one per flow (a contract or upstream delivery, an LNG send-out slot, a scheduled
  storage, offtake, import or export line, a trade), each with its quantity per gas day in the
  hub's desk unit, signed into the hub ``+`` and out ``-``, the basis it is known on, the book
  it belongs to and, for today and tomorrow, its recorded status (to instruct, instructed,
  confirmed by the scheduling agent, changed) with who recorded it and when;
- **days**: the hub's balance per gas day (in, out, net, its state within the band, the cost
  of leaving the net open at cash-out, with its basis) and the day's cut-offs.

Quantities are never added across hubs or across days. Nothing here nominates, books capacity
or sends anything (AGENTS.md rule 8): the instruction sheet is prepared from these lines on the
client, a person sends it to the scheduling agent and records it through
``POST /api/desk/gas-day/status``.

运营时间线：按枢纽与燃气日列出每条实物流（带状态）、平衡与截止时间；只读，不提交任何提名。
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

#: How many gas days the timeline reads by default and at most.
DEFAULT_DAYS = 8
MAX_DAYS = 14
#: Today's and tomorrow's gas day: the days a status can be recorded for.
TRACKED_DAYS = 2
#: Checklist steps that are a line of the instruction sheet (what the agent nominates).
SHEET_STEPS = frozenset({"nomination", "renomination", "lng_send_out"})


def _row_key(line) -> str:
    """One row per flow across days: a schedule line's id changes per day, its flow does not."""

    if line.ref.startswith("schedule:"):
        return "|".join(("schedule", line.direction, line.kind, line.label, line.point or "",
                         line.book_id or ""))
    return line.ref


def _group(line) -> str:
    if line.venue is not None or line.ref.startswith("trade:") or line.prompt_trade:
        return "trades"
    if line.kind == "lng_send_out":
        return "send_out"
    if line.kind.startswith("storage"):
        return "storage"
    if line.kind in {"supply", "upstream"}:
        return "entry"
    return "other"


def _status_of(item: dict[str, Any] | None) -> dict[str, Any] | None:
    if item is None:
        return None
    status = item["status"]
    return {
        "step": item["step"],
        "status": status["status"],
        "origin": status["origin"],
        "by": status["by"],
        "at_utc": status["at_utc"],
        "note": status["note"],
        "deadline": item.get("deadline"),
        "urgency": item.get("urgency"),
        "mismatch": item.get("mismatch"),
        "nominated": item.get("nominated"),
        "expected": item.get("expected"),
    }


def operations_timeline(session, caller, *, now: datetime, days: int = DEFAULT_DAYS,
                        inputs=None) -> dict[str, Any]:
    """The timeline payload for ``GET /api/desk/operations/timeline``."""

    from eurogas_nexus.application.gas_day import (
        GasDayView,
        gas_day_hours,
        gas_day_view,
        hub_payload,
        native_quantity,
    )
    from eurogas_nexus.application.gas_day_checklist import checklist
    from eurogas_nexus.domain.market.gas_day import gas_day_label
    from eurogas_nexus.domain.ontology.markets import quote_currency
    from eurogas_nexus.domain.portfolio.gas_day_balance import IN

    days = max(TRACKED_DAYS, min(int(days), MAX_DAYS))
    today = date.fromisoformat(gas_day_label(now))
    gas_days = [today + timedelta(days=offset) for offset in range(days)]
    if inputs is None:
        from eurogas_nexus.application.position_inputs import ladder_inputs

        inputs = ladder_inputs(caller, today, today, gas_days[-1])
    view = gas_day_view(session, caller, now=now, inputs=inputs, days=gas_days)
    tracked = GasDayView(
        scope=view.scope,
        days=gas_days[:TRACKED_DAYS],
        balances={day: view.balances[day] for day in gas_days[:TRACKED_DAYS]},
        book_names=view.book_names,
        contracts=view.contracts,
    )
    steps = checklist(session, caller, now=now, view=tracked)
    # The checklist item behind a line on a tracked day: its nomination (or renomination), or
    # an LNG slot's send-out step.
    status_by: dict[tuple[str, str], dict[str, Any]] = {}
    other_steps: list[dict[str, Any]] = []
    for day in steps["days"]:
        for item in day["items"]:
            if item["step"] in SHEET_STEPS:
                status_by[(day["gas_day"], item["ref"])] = item
            else:
                other_steps.append({**item, "gas_day": day["gas_day"]})

    hubs: dict[str, dict[str, Any]] = {}
    for day in gas_days:
        label = day.isoformat()
        for hub, balance in view.balances[day].items():
            entry = hubs.setdefault(hub, {
                "hub": hub,
                "unit": "th/d" if hub.upper() == "NBP" else "MWh/d",
                "currency": quote_currency(hub),
                "rows": {},
                "days": {},
            })
            summary = hub_payload(session, balance, day, now, view.book_names)
            entry["days"][label] = {
                "gas_day": label,
                "state": summary["state"],
                "band": summary["band"],
                "in": summary["in"],
                "out": summary["out"],
                "net": summary["net"],
                "cost_of_nothing": summary["cost_of_nothing"],
                "cutoffs": summary["cutoffs"],
                "delegated": summary["delegated"],
                "simulated": summary["simulated"],
                "lines": len(summary["lines"]),
            }
            for line in balance.lines:
                key = _row_key(line)
                row = entry["rows"].setdefault(key, {
                    "key": key,
                    "ref": line.ref,
                    "group": _group(line),
                    "kind": line.kind,
                    "direction": line.direction,
                    "label": line.label,
                    "point": line.point,
                    "book_id": line.book_id or None,
                    "book": view.book_names.get(line.book_id, line.book_id) or None,
                    "cargo_id": (line.source_ref.split(":", 1)[1]
                                 if (line.source_ref or "").startswith("cargo:") else None),
                    "simulated": False,
                    "days": {},
                })
                sign = 1.0 if line.direction == IN else -1.0
                cell = row["days"].get(label)
                mwh = sign * line.mwh + (cell["quantity"]["mwh"] if cell else 0.0)
                item = status_by.get((label, line.ref))
                row["days"][label] = {
                    "gas_day": label,
                    "ref": line.ref,
                    "quantity": native_quantity(hub, mwh, day),
                    "basis": line.basis,
                    "simulated": line.simulated,
                    "status": _status_of(item),
                    "adjustments": [
                        {"kind": adj.kind, "source": adj.source, "id": adj.ref,
                         "asset": adj.label, "share_out_pct": round(adj.share * 100.0, 2)}
                        for adj in line.adjustments
                    ],
                }
                row["simulated"] = row["simulated"] or line.simulated

    out_hubs = []
    for hub in sorted(hubs, key=lambda name: (name.upper() != "NBP", name)):
        entry = hubs[hub]
        rows = sorted(entry["rows"].values(), key=lambda row: (
            ("entry", "send_out", "storage", "other", "trades").index(row["group"]),
            row["direction"] != IN, row["label"]))
        out_hubs.append({**entry, "rows": rows, "days": [entry["days"][d.isoformat()]
                                                         for d in gas_days
                                                         if d.isoformat() in entry["days"]]})
    populated = any(hub["rows"] for hub in out_hubs)
    return {
        "as_of_utc": now.isoformat(),
        "scope": view.scope.payload(),
        "days": [
            {"gas_day": day.isoformat(),
             "which": "today" if offset == 0 else "tomorrow" if offset == 1 else "ahead",
             "hours": gas_day_hours(day),
             "tracked": offset < TRACKED_DAYS}
            for offset, day in enumerate(gas_days)
        ],
        "hubs": out_hubs,
        # Terminal steps and cargo windows that are not a quantity on the sheet.
        "steps": other_steps,
        "statuses": steps["statuses"],
        "populated": populated,
        "simulated": any(hub_row["simulated"] for hub in out_hubs for hub_row in hub["rows"]),
        "empty": None if populated else {
            "code": "no_flows",
            "reason": "No physical flow in the books you hold for these gas days",
            "action": "A supply contract, a won cargo, storage or the schedule fills this",
        },
        "execution": "none: the product prepares the instruction sheet; a person sends it",
    }
