"""The carbon desk's two file contracts: ``etrm.carbon_deals.v1`` and ``etrm.carbon_marks.v1``.

The firm's EUA and UKA desk keeps its trades and its end-of-day marks in the ETRM; Nexus serves
the gas desk and reads the other desks' trades from there (owner, 2026-12-19). These contracts
carry that read: ``carbon_deals`` (spot, December futures, options, auction purchases, in tonnes
of CO2, priced in EUR/t for EUA and GBP/t for UKA) into ``carbon_deals``, and ``carbon_marks``
(the firm's own mark per allowance contract and day, with the source the ETRM states) into
``carbon_marks``. Both follow ``application/import_contracts``: a row is checked on its own and a
refused row reports its line and reason; re-sending the same row changes nothing; the ETRM's
own id is the key. The module registers its contracts, parsers and stores in that module's
tables when imported (``import_contracts`` imports it last).

The ETRM is the record (AGENTS.md rule 8): the copy is read only, nothing is written back, and
the ETRM's row wins on any difference. Assumptions are in each contract's notes
(``docs/integration/ETRM_ERP_IMPORT_CONTRACTS.md`` repeats them).

碳配额（EUA/UKA）交易与日终估值标记的导入契约：只读，ETRM 为准。
"""

from __future__ import annotations

from collections.abc import Callable
from decimal import Decimal, InvalidOperation
from typing import Any

from eurogas_nexus.application import import_contracts as ic
from eurogas_nexus.application.import_contracts import Column, ImportContract, RowError, _Row
from eurogas_nexus.domain import carbon

_CANCELLED = ("cancelled", "canceled", "deleted", "void")
_LIVE = ("", "booked", "live", "active", "confirmed", "new", "amended", "executed")
_SIDES = {"buy": "BUY", "b": "BUY", "sell": "SELL", "s": "SELL"}
_INSTRUMENTS = {
    "spot": "spot", "future": "future", "futures": "future", "option": "option",
    "options": "option", "auction": "auction",
}  # fmt: skip
_MAX_TONNES = Decimal(10) ** 10
_MAX_PRICE = Decimal(100_000)


def _c(name: str, required: bool, description: str) -> Column:
    return Column(name, required, description)


_UK_ETS_NOTE = (
    "Assumption for the step that follows (2026-12-19, to be checked against the UK ETS "
    "Authority's published scope by 2027-03-19): UK ETS maritime covers domestic UK voyages "
    "only, so an import arriving at a UK terminal from abroad is not under it."
)

CARBON_DEALS = ImportContract(
    name="etrm.carbon_deals",
    version=1,
    title="Carbon (EUA, UKA) deals from the ETRM",
    lands_in="carbon_deals (Portfolio > Exposure: the carbon position per book, allowance "
    "and contract year)",
    key="(system, trade_id)",
    columns=(
        _c("trade_id", True, "The ETRM's deal number; with the system, the row's key"),
        _c("book_id", True, "Book the deal is booked in; must be one of yours"),
        _c("allowance", True, "EUA or UKA"),
        _c("instrument", True, "spot, future, option or auction"),
        _c("side", True, "BUY or SELL (B or S)"),
        _c("quantity_t", True, "Tonnes of CO2 (one allowance is one tonne), positive; the "
           "side is the sign"),
        _c("price", True, "Deal price per tonne; may be blank on an option (its premium "
           "is the price)"),
        _c("price_unit", True, "EUR/t for EUA, GBP/t for UKA"),
        _c("trade_date", True, "Trade date, YYYY-MM-DD"),
        _c("delivery_date", True, "Spot: delivery date. Auction: settlement date. Future: "
           "expiry of the December contract (a December date; its year is the contract year). "
           "Option: expiry; its year is the contract year of the December contract"),
        _c("trade_time", False, "When the deal was struck, ISO 8601 (UTC unless an offset "
           "is given)"),
        _c("strike", False, "Option only: strike per tonne, in the price unit"),
        _c("option_type", False, "Option only: call or put"),
        _c("premium", False, "Option only: premium per tonne, in the price unit"),
        _c("venue", False, "The venue the deal was done on (ICE, EEX, AUCTION, BROKER...)"),
        _c("counterparty", False, "Counterparty short name as the ETRM carries it"),
        _c("status", False, "CANCELLED, CANCELED, DELETED or VOID marks the deal cancelled "
           "(the row is kept, in no position)"),
        _c("booked_at", False, "When the ETRM booked it, ISO 8601 (default: when first read)"),
    ),
    notes="Covers EUA and UKA spot, December futures, options on them and auction purchases "
    "(an auction purchase is taken as spot delivered at its settlement date). Assumptions "
    "(2026-12-19): only December futures are carried; an option is shown by its notional "
    "and its delta is not computed (no volatility model); marks come from the ETRM's own "
    "end-of-day file (etrm.carbon_marks.v1). A re-sent deal replaces its earlier values; a "
    "cancelled deal is kept as cancelled. Nothing is written to the ETRM, and its record "
    "wins on any difference. " + _UK_ETS_NOTE,
)

CARBON_MARKS = ImportContract(
    name="etrm.carbon_marks",
    version=1,
    title="The firm's end-of-day carbon marks from the ETRM",
    lands_in="carbon_marks (the firm's own mark that values the carbon position and is the "
    "default carbon price of a cargo study's netback)",
    key="(system, allowance, contract, mark_date)",
    columns=(
        _c("allowance", True, "EUA or UKA"),
        _c("contract", True, "spot, or the December contract as Dec-26 (Dec-2026 is read "
           "the same)"),
        _c("mark_date", True, "The business day the mark is for, YYYY-MM-DD"),
        _c("price", True, "The firm's mark per tonne, positive"),
        _c("price_unit", True, "EUR/t for EUA, GBP/t for UKA"),
        _c("source", True, "Where the ETRM says the mark comes from (its curve, a "
           "settlement, a trader), as it states it; shown with the mark"),
    ),
    notes="The firm's own end-of-day marks as the ETRM holds them (assumption, 2026-12-19: "
    "marks come from the ETRM's end-of-day run, not from a licensed market feed). A mark is "
    "shown as the firm's mark with its source and date, never as a market price. A re-sent "
    "mark replaces its earlier value. " + _UK_ETS_NOTE,
)


def _decimal(text: str, name: str) -> Decimal:
    try:
        value = Decimal(text.replace(",", "").strip())
    except InvalidOperation:
        raise RowError("number_invalid", f"{name} {text!r} is not a number") from None
    if not value.is_finite():
        raise RowError("number_invalid", f"{name} {text!r} is not a number")
    return value


def _positive(text: str, name: str, most: Decimal) -> Decimal:
    value = _decimal(text, name)
    if value <= 0:
        raise RowError("quantity_not_positive", f"{name} must be positive")
    if value > most:
        raise RowError("value_too_large", f"{name} {text!r} is larger than {most:,}")
    return value


def _plain(value: Decimal | None) -> str | None:
    return None if value is None else format(value.normalize(), "f")


def _allowance(text: str) -> str:
    code = text.strip().upper()
    if code not in carbon.ALLOWANCES:
        raise RowError("allowance_unknown", f"allowance {text!r} is not one of EUA, UKA")
    return code


def _price_unit(text: str, allowance: str) -> tuple[str, str]:
    """``(unit, currency)``: the allowance's own, EUR/t for EUA and GBP/t for UKA."""

    currency, unit = carbon.ALLOWANCES[allowance]
    if text.strip().replace(" ", "").lower() not in (unit.lower(), f"{unit}co2".lower()):
        raise RowError(
            "price_unit_mismatch", f"price_unit {text!r} is not {unit}, the unit of {allowance}"
        )
    return unit, currency


def _required(cells: dict[str, str], name: str, most: int) -> str:
    value = cells.get(name, "")
    if not value:
        raise RowError("value_required", f"{name} is required")
    if len(value) > most:
        raise RowError("value_too_long", f"{name} is longer than {most} characters")
    return value


def _option_terms(cells: dict[str, str], instrument: str) -> dict[str, Any]:
    names = ("strike", "option_type", "premium")
    if instrument != "option":
        given = [name for name in names if cells.get(name)]
        if given:
            raise RowError(
                "option_fields_on_non_option",
                f"{', '.join(given)} given on a {instrument} deal; only an option has them",
            )
        return {"strike": None, "option_type": None, "premium": None}
    option_type = ic._choice(
        cells.get("option_type", ""), "option_type", ("call", "put"), "option_type_invalid"
    )
    if not cells.get("strike"):
        raise RowError("value_required", "strike is required on an option")
    if not cells.get("premium"):
        raise RowError("value_required", "premium is required on an option")
    return {
        "strike": _positive(cells["strike"], "strike", _MAX_PRICE),
        "option_type": option_type,
        "premium": _positive(cells["premium"], "premium", _MAX_PRICE),
    }


def _parse_deal(context: Any, header: list[str], raw: list[str], cells: dict[str, str]) -> _Row:
    trade_id = _required(cells, "trade_id", 64)
    book_id = _required(cells, "book_id", 64)
    ic._check_book(context, book_id)
    allowance = _allowance(cells["allowance"])
    instrument = _INSTRUMENTS.get(cells["instrument"].strip().lower())
    if instrument is None:
        raise RowError(
            "instrument_unknown",
            f"instrument {cells['instrument']!r} is not one of {', '.join(carbon.INSTRUMENTS)}",
        )
    side = _SIDES.get(cells["side"].strip().lower())
    if side is None:
        raise RowError("side_invalid", f"side {cells['side']!r} must be BUY or SELL")
    quantity = _positive(cells["quantity_t"], "quantity_t", _MAX_TONNES)
    unit, currency = _price_unit(cells["price_unit"], allowance)
    terms = _option_terms(cells, instrument)
    price: Decimal | None = None
    if cells["price"] or instrument != "option":
        price = _positive(_required(cells, "price", 40), "price", _MAX_PRICE)
    trade_date = ic._date(cells["trade_date"], "trade_date")
    delivery = ic._date(cells["delivery_date"], "delivery_date")
    if delivery < trade_date:
        raise RowError("period_reversed", "delivery_date is before trade_date")
    if instrument == "future" and delivery.month != 12:
        raise RowError(
            "contract_not_december",
            f"delivery_date {delivery.isoformat()} is not in December: only December "
            "futures are carried",
        )
    status = cells.get("status", "").lower()
    if status not in (*_CANCELLED, *_LIVE):
        raise RowError("status_invalid", f"status {cells['status']!r} is not a known deal status")
    record: dict[str, Any] = {
        "system": context.system_key, "trade_id": trade_id, "book_id": book_id,
        "status": "cancelled" if status in _CANCELLED else "booked",
        "allowance": allowance, "instrument": instrument, "side": side,
        "quantity_t": quantity, "price": price, "price_unit": unit, "price_currency": currency,
        "trade_date": trade_date,
        "trade_time_utc": ic._instant(cells["trade_time"], "trade_time")
        if cells.get("trade_time") else None,
        "delivery_date": delivery, "contract_year": delivery.year, **terms,
        "venue": cells.get("venue", "").upper()[:32],
        "counterparty": cells.get("counterparty", "")[:160],
        "booked_at_utc": ic._instant(cells["booked_at"], "booked_at")
        if cells.get("booked_at") else None,
    }  # fmt: skip
    record["content_digest"] = ic._digest(
        {k: _plain(v) if isinstance(v, Decimal) else v for k, v in record.items()}
    )
    return _Row(0, f"{context.system_key}:{trade_id}"[:96], record)


def _parse_mark(context: Any, header: list[str], raw: list[str], cells: dict[str, str]) -> _Row:
    allowance = _allowance(cells["allowance"])
    try:
        contract, year = carbon.parse_contract(cells["contract"])
    except ValueError as exc:
        raise RowError("contract_invalid", str(exc)) from None
    unit, _currency = _price_unit(cells["price_unit"], allowance)
    price = _positive(cells["price"], "price", _MAX_PRICE)
    mark_date = ic._date(cells["mark_date"], "mark_date")
    if mark_date > context.now.date():
        raise RowError("date_in_future", f"mark_date {mark_date.isoformat()} is in the future")
    if year is not None and mark_date.year > year:
        raise RowError(
            "contract_expired", f"{contract} had expired by mark_date {mark_date.isoformat()}"
        )
    source = _required(cells, "source", 128)
    record: dict[str, Any] = {
        "system": context.system_key, "allowance": allowance, "contract": contract,
        "mark_date": mark_date, "price": price, "price_unit": unit, "source": source,
    }  # fmt: skip
    record["content_digest"] = ic._digest(
        {k: _plain(v) if isinstance(v, Decimal) else v for k, v in record.items()}
    )
    key = f"{context.system_key}:{allowance}:{contract}:{mark_date.isoformat()}"
    return _Row(0, key[:96], record)


def _store(model_name: str, key_column: str) -> Callable[..., None]:
    """Upsert each row by its key: the same content again is unchanged and writes nothing; a
    cancelled deal keeps its row, marked cancelled."""

    def store(context: Any, rows: list[_Row], report: Any, write: bool) -> None:
        from eurogas_nexus.db import models

        model = getattr(models, model_name)
        session = context.session
        file_name = (context.file_name or "upload.csv")[:256]
        for row in rows:
            held = session.get(model, row.key)
            if held is None:
                report.created += 1
                if write:
                    session.add(
                        model(**{key_column: row.key}, **row.values, file_name=file_name,
                               first_read_at_utc=context.now, changed_at_utc=context.now)
                    )  # fmt: skip
                continue
            if held.content_digest == row.values["content_digest"]:
                report.unchanged += 1
                continue
            if row.values.get("status") == "cancelled" and held.status != "cancelled":
                report.removed += 1
            else:
                report.updated += 1
            if write:
                for name, value in row.values.items():
                    setattr(held, name, value)
                held.file_name = file_name
                held.changed_at_utc = context.now

    return store


def _register() -> None:
    for contract, parser, store in (
        (CARBON_DEALS, _parse_deal, _store("CarbonDealRecord", "deal_key")),
        (CARBON_MARKS, _parse_mark, _store("CarbonMarkRecord", "mark_key")),
    ):
        ic.CONTRACTS[contract.contract_id] = contract
        ic._PARSERS[contract.name] = parser
        ic._STORES[contract.name] = store


_register()

__all__ = ["CARBON_DEALS", "CARBON_MARKS"]
