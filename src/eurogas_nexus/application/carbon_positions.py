"""The carbon desk's position and what it is worth, read from the ETRM's copy (AGENTS.md 8, 17).

Positions are net tonnes per book, allowance (EUA, UKA) and contract (spot, or December of a
year), from ``carbon_deals`` (``etrm.carbon_deals.v1``): spot and futures count one for one,
an option is shown by its notional with its delta not computed, an auction is spot at its
settlement date, a cancelled deal counts nowhere (``domain/carbon``). The ETRM is the record;
this is a read copy and wins nowhere.

Each position is valued, in this order, in the allowance's own unit (EUR/t, GBP/t):

1. **the firm's own latest mark** (``carbon_marks``, ``etrm.carbon_marks.v1``): held, labelled
   "firm's mark" with its date and the source the ETRM states;
2. **the licensed forward** in the stored settlements (ICE Endex, EEX), read through the
   caller's own entitlement: indicative, labelled with its source and date; never read for a
   caller who holds no licence for it;
3. otherwise missing, with the reason.

The firm's own mark also prefills the carbon price of a cargo study's netback (the December
mark of the arrival year): ``firm_mark_for_year``. No price here is simulated or invented.

碳头寸：按账簿、配额与合约的净吨数；估值先用公司自己的日终标记，其次是经授权的远期价，否则标明缺失。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, time
from decimal import Decimal
from typing import Any

from eurogas_nexus.domain import carbon

_PROVENANCE_DEALS = 200
_TWO_PLACES = Decimal("0.01")


@dataclass(frozen=True)
class FirmMark:
    """The firm's own mark of one allowance contract on one day."""

    allowance: str
    contract: str
    mark_date: date
    price: Decimal
    unit: str
    source: str
    system: str

    @property
    def label(self) -> str:
        return (
            f"firm's mark, {self.mark_date.isoformat()} ({self.allowance} {self.contract}; "
            f"{self.source})"
        )


def firm_mark(session: Any, allowance: str, contract: str, as_of: date) -> FirmMark | None:
    """The newest mark of ``allowance`` ``contract`` dated on or before ``as_of``, if held."""

    from eurogas_nexus.db.models import CarbonMarkRecord as Mark

    row = (
        session.query(Mark)
        .filter(Mark.allowance == allowance, Mark.contract == contract, Mark.mark_date <= as_of)
        .order_by(Mark.mark_date.desc(), Mark.changed_at_utc.desc())
        .first()
    )
    if row is None:
        return None
    return FirmMark(
        allowance, contract, row.mark_date, Decimal(row.price), row.price_unit, row.source,
        row.system,
    )  # fmt: skip


def firm_mark_for_year(
    session: Any, year: int, *, allowance: str = "EUA", as_of: date | None = None
) -> FirmMark | None:
    """The firm's mark of the December contract of ``year``: the carbon price of a cargo
    delivered that year (a cargo's emissions fall in the year of its arrival)."""

    when = as_of or datetime.now(UTC).date()
    return firm_mark(session, allowance, carbon.december_label(year), when)


def licensed_forward(
    session: Any,
    caller: Any,
    allowance: str,
    contract: str,
    as_of: date,
    *,
    allow_simulated: bool = False,
) -> dict[str, Any] | None:
    """The newest stored settlement of the contract the caller is entitled to read.

    Simulated rows are skipped, as a real desk never reads them; with ``allow_simulated`` (the
    demo desk) the newest real settlement still wins and a simulated one is the fallback, marked
    ``simulated``. The valuation snapshot's carbon price reads through this same function.
    """

    from sqlalchemy import func

    from eurogas_nexus.application.projections.market_reads import row_allowed
    from eurogas_nexus.db.models import MarketObservationRecord as Obs
    from eurogas_nexus.domain.ontology.provenance import is_simulated

    if contract == carbon.SPOT:
        names = [f"{allowance} {word}" for word in ("SPOT", "DA", "DAY AHEAD", "DAY-AHEAD")]
    else:
        names = [f"{allowance} {contract.upper()}", f"{allowance} DEC-{2000 + int(contract[-2:])}"]
    until = datetime.combine(as_of, time.max, UTC)
    if session.get_bind().dialect.name == "sqlite":
        until = until.replace(tzinfo=None)
    unit = carbon.ALLOWANCES[allowance][1]
    rows = (
        session.query(Obs)
        .filter(func.upper(Obs.product).in_(names), Obs.unit == unit, Obs.observed_at_utc <= until)
        .order_by(Obs.observed_at_utc.desc())
        .limit(50)
        .all()
    )
    fallback: dict[str, Any] | None = None
    for row in rows:
        simulated = is_simulated(row.source_system, row.metadata_json)
        if simulated and not allow_simulated:
            continue
        if simulated and fallback is not None:
            continue
        if not row_allowed(caller.principal, row.source_system):
            continue
        observed = row.observed_at_utc
        found = {
            "price": Decimal(str(row.price)),
            "unit": row.unit,
            "as_of": observed.date() if isinstance(observed, datetime) else observed,
            "source": f"{row.market_venue} settlement {row.product}",
            "source_system": row.source_system,
            "reference": row.observation_id,
            "observed_at_utc": observed,
            "simulated": simulated,
        }
        if not simulated:
            return found
        fallback = found
    return fallback


def _valuation(
    session: Any, caller: Any, row: dict[str, Any], as_of: date
) -> dict[str, Any]:
    """How one net position is priced: the firm's mark, else the licensed forward, else why not."""

    allowance = str(row["allowance"])
    # A future past its expiry has settled into allowances held: spot is its price.
    contract = carbon.SPOT if row["expired"] else str(row["contract"])
    mark = firm_mark(session, allowance, contract, as_of)
    if mark is not None:
        return {
            "state": "held",
            "basis": "firm_mark",
            "price": float(mark.price),
            "unit": mark.unit,
            "as_of": mark.mark_date.isoformat(),
            "age_days": (as_of - mark.mark_date).days,
            "label": mark.label,
            "source": mark.source,
            "contract_priced": contract,
        }
    forward = licensed_forward(session, caller, allowance, contract, as_of)
    if forward is not None:
        return {
            "state": "indicative",
            "basis": "licensed_forward",
            "price": float(forward["price"]),
            "unit": forward["unit"],
            "as_of": forward["as_of"].isoformat(),
            "age_days": (as_of - forward["as_of"]).days,
            "label": f"licensed forward, indicative ({forward['source']}, "
            f"{forward['as_of'].isoformat()})",
            "source": forward["source"],
            "contract_priced": contract,
        }
    return {
        "state": "missing",
        "basis": None,
        "price": None,
        "unit": carbon.ALLOWANCES.get(allowance, ("", ""))[1],
        "reason": f"no firm mark and no licensed forward you may read for {allowance} {contract}",
        "contract_priced": contract,
    }


def _leg(record: Any) -> carbon.CarbonLeg:
    return carbon.CarbonLeg(
        trade_id=record.trade_id,
        book_id=record.book_id,
        allowance=record.allowance,
        instrument=record.instrument,
        side=record.side,
        quantity_t=Decimal(record.quantity_t),
        contract_year=record.contract_year,
        delivery_date=record.delivery_date,
        option_type=record.option_type,
        strike=None if record.strike is None else Decimal(record.strike),
    )


def _deal_view(record: Any) -> dict[str, Any]:
    return {
        "trade_id": record.trade_id,
        "system": record.system,
        "instrument": record.instrument,
        "side": record.side,
        "quantity_t": float(record.quantity_t),
        "price": None if record.price is None else float(record.price),
        "price_unit": record.price_unit,
        "strike": None if record.strike is None else float(record.strike),
        "option_type": record.option_type,
        "premium": None if record.premium is None else float(record.premium),
        "trade_date": record.trade_date.isoformat(),
        "delivery_date": record.delivery_date.isoformat(),
        "venue": record.venue,
        "counterparty": record.counterparty,
        "changed_at_utc": record.changed_at_utc.isoformat() if record.changed_at_utc else None,
    }


def carbon_positions(
    session: Any, *, caller: Any, as_of: date | None = None, book_id: str | None = None
) -> dict[str, Any]:
    """The carbon position per book, allowance and contract, each with its value and source.

    Cancelled deals are in no position. Only the books the caller's scope allows are read (the
    book scope of the ORM layer). The value is the net tonnes at the position's mark in the
    allowance's own currency; positions with no price are listed without a value, with why.
    """

    from eurogas_nexus.db.models import CarbonDealRecord as Deal

    day = as_of or datetime.now(UTC).date()
    query = session.query(Deal).filter(Deal.status == "booked", Deal.trade_date <= day)
    if book_id:
        query = query.filter(Deal.book_id == book_id)
    records = {(r.system, r.trade_id): r for r in query.all()}
    by_id: dict[str, list[Any]] = {}
    for record in records.values():
        by_id.setdefault(record.trade_id, []).append(record)
    legs = [_leg(r) for r in records.values()]
    rows = carbon.net_positions(legs, day)
    options = carbon.option_notionals(legs)
    totals: dict[str, dict[str, Any]] = {}
    for row in rows:
        price = _valuation(session, caller, row, day)
        net = Decimal(row["net_t"])
        row["valuation"] = price
        row["value"] = None
        if price["price"] is not None:
            value = (net * Decimal(str(price["price"]))).quantize(_TWO_PLACES)
            row["value"] = float(value)
        total = totals.setdefault(
            str(row["allowance"]),
            {"allowance": row["allowance"], "net_t": Decimal(0), "value": Decimal(0),
             "unvalued_t": Decimal(0), "currency": row["currency"], "unit": row["unit"]},
        )  # fmt: skip
        total["net_t"] += net
        if row["value"] is None:
            total["unvalued_t"] += abs(net)
        else:
            total["value"] += Decimal(str(row["value"]))
        row["provenance"] = {
            "deals": [
                _deal_view(rec)
                for trade_id in list(row["trade_ids"])[:_PROVENANCE_DEALS]
                for rec in by_id.get(trade_id, [])
            ]
        }
        for name in ("net_t", "long_t", "short_t", "pending_delivery_t"):
            row[name] = float(row[name])
        del row["trade_ids"]
    for option in options:
        option["provenance"] = {
            "deals": [
                _deal_view(rec)
                for trade_id in list(option["trade_ids"])[:_PROVENANCE_DEALS]
                for rec in by_id.get(trade_id, [])
            ]
        }
        for name in ("long_notional_t", "short_notional_t", "strike_low", "strike_high"):
            option[name] = None if option[name] is None else float(option[name])
        del option["trade_ids"]
    return {
        "as_of": day.isoformat(),
        "rows": rows,
        "options": options,
        "totals": [
            {**total, "net_t": float(total["net_t"]), "value": float(total["value"]),
             "unvalued_t": float(total["unvalued_t"])}
            for total in totals.values()
        ],  # fmt: skip
        "statement": "A read copy of the carbon deals the ETRM holds; the ETRM is the record "
        "and wins on any difference. Options are shown by notional: delta is not computed.",
        "contract_ids": ["etrm.carbon_deals.v1", "etrm.carbon_marks.v1"],
    }


__all__ = [
    "FirmMark",
    "carbon_positions",
    "firm_mark",
    "firm_mark_for_year",
    "licensed_forward",
]
