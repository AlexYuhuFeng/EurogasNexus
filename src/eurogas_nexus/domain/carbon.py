"""Carbon allowances as the gas desk's book sees them: EUA and UKA, in tonnes (AGENTS.md 17).

One allowance is one tonne of CO2. The desk reads a position in tonnes and a price in EUR/t
(EUA) or GBP/t (UKA), the allowance's own currency; nothing here converts between the two.

What this module fixes, so the import, the positions and the cargo netback say the same thing:

- the contracts the ETRM files cover: spot, **December futures** (the contract year is the year
  of the December expiry), options on them, and auction purchases (taken as spot delivered at
  the auction's settlement date);
- a contract label, ``spot`` or ``Dec-26``;
- the net position per book, allowance and contract: futures and spot count one for one;
  an option is shown by its notional only, with its delta marked "not computed" (no volatility
  model is invented here).

Research only: nothing here trades, nominates or settles (AGENTS.md rule 8).

碳配额（EUA、UKA）头寸：按吨，期货与现货 1:1，期权只列名义量（不计算 delta）。
"""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any

#: Allowance code -> (currency, price unit): the allowance's own quotation.
ALLOWANCES: dict[str, tuple[str, str]] = {"EUA": ("EUR", "EUR/t"), "UKA": ("GBP", "GBP/t")}
INSTRUMENTS = ("spot", "future", "option", "auction")
SPOT = "spot"
OPTION_NOT_COMPUTED = "delta not computed"
_DECEMBER = re.compile(r"^(?:dec|december)[\s_-]*(\d{2}|\d{4})$", re.IGNORECASE)
_FIRST_YEAR, _LAST_YEAR = 2005, 2100


def december_label(year: int) -> str:
    """``Dec-26`` for the December contract of 2026."""

    return f"Dec-{year % 100:02d}"


def parse_contract(text: str) -> tuple[str, int | None]:
    """``("spot", None)`` or ``("Dec-26", 2026)``; ``ValueError`` for anything else."""

    folded = text.strip()
    if folded.lower() == SPOT:
        return SPOT, None
    found = _DECEMBER.match(folded)
    if found is None:
        raise ValueError(f"contract {text!r} is not spot or a December contract such as Dec-26")
    digits = found.group(1)
    year = 2000 + int(digits) if len(digits) == 2 else int(digits)
    if not _FIRST_YEAR <= year <= _LAST_YEAR:
        raise ValueError(f"contract year {year} is outside {_FIRST_YEAR} to {_LAST_YEAR}")
    return december_label(year), year


@dataclass(frozen=True)
class CarbonLeg:
    """One live (not cancelled) deal, as a position reads it."""

    trade_id: str
    book_id: str
    allowance: str
    instrument: str
    side: str  # BUY or SELL
    quantity_t: Decimal
    contract_year: int
    delivery_date: date
    option_type: str | None = None
    strike: Decimal | None = None

    @property
    def signed_t(self) -> Decimal:
        return self.quantity_t if self.side == "BUY" else -self.quantity_t


@dataclass
class _Cell:
    """The tonnes one position cell has summed so far."""

    net_t: Decimal = Decimal(0)
    long_t: Decimal = Decimal(0)
    short_t: Decimal = Decimal(0)
    pending_t: Decimal = Decimal(0)
    expired: bool = False
    ids: list[str] = field(default_factory=list)
    strikes: list[Decimal] = field(default_factory=list)

    def add(self, leg: CarbonLeg) -> None:
        self.net_t += leg.signed_t
        if leg.side == "BUY":
            self.long_t += leg.quantity_t
        else:
            self.short_t += leg.quantity_t
        self.ids.append(leg.trade_id)


def _currency_unit(allowance: str) -> dict[str, str]:
    currency, unit = ALLOWANCES.get(allowance, ("", ""))
    return {"currency": currency, "unit": unit}


def net_positions(legs: list[CarbonLeg], as_of: date) -> list[dict[str, Any]]:
    """The net tonnes per book, allowance and contract, spot and futures one for one.

    A spot or auction deal is the ``spot`` contract of its delivery year; ``pending_delivery_t``
    is the part whose delivery date is after ``as_of``. A December future whose expiry has
    passed is marked ``expired`` (it has settled into allowances held). Options are not in
    the net: see :func:`option_notionals`.
    """

    cells: dict[tuple[str, str, str, int], _Cell] = defaultdict(_Cell)
    for leg in legs:
        if leg.instrument == "option":
            continue
        kind = "future" if leg.instrument == "future" else "spot"
        cell = cells[(leg.book_id, leg.allowance, kind, leg.contract_year)]
        cell.add(leg)
        if kind == "spot" and leg.delivery_date > as_of:
            cell.pending_t += leg.signed_t
        if kind == "future" and leg.delivery_date < as_of:
            cell.expired = True
    rows: list[dict[str, Any]] = []
    for (book_id, allowance, kind, year), cell in sorted(cells.items()):
        rows.append(
            {
                "book_id": book_id,
                "allowance": allowance,
                "kind": kind,
                "contract": SPOT if kind == "spot" else december_label(year),
                "contract_year": year,
                "net_t": cell.net_t,
                "long_t": cell.long_t,
                "short_t": cell.short_t,
                "pending_delivery_t": cell.pending_t,
                "expired": cell.expired,
                "trade_ids": cell.ids,
                **_currency_unit(allowance),
            }
        )
    return rows


def option_notionals(legs: list[CarbonLeg]) -> list[dict[str, Any]]:
    """Options by notional per book, allowance, contract year and call or put.

    The notional is the tonnes the options are written on, long (bought) and short (sold)
    kept apart. The delta is not computed: the product holds no volatility surface.
    """

    cells: dict[tuple[str, str, int, str], _Cell] = defaultdict(_Cell)
    for leg in legs:
        if leg.instrument != "option":
            continue
        cell = cells[(leg.book_id, leg.allowance, leg.contract_year, leg.option_type or "")]
        cell.add(leg)
        if leg.strike is not None:
            cell.strikes.append(leg.strike)
    rows: list[dict[str, Any]] = []
    for (book_id, allowance, year, option_type), cell in sorted(cells.items()):
        rows.append(
            {
                "book_id": book_id,
                "allowance": allowance,
                "contract": december_label(year),
                "contract_year": year,
                "option_type": option_type,
                "long_notional_t": cell.long_t,
                "short_notional_t": cell.short_t,
                "strike_low": min(cell.strikes) if cell.strikes else None,
                "strike_high": max(cell.strikes) if cell.strikes else None,
                "delta": None,
                "delta_note": OPTION_NOT_COMPUTED,
                "trade_ids": cell.ids,
                **_currency_unit(allowance),
            }
        )
    return rows


__all__ = [
    "ALLOWANCES",
    "INSTRUMENTS",
    "OPTION_NOT_COMPUTED",
    "SPOT",
    "CarbonLeg",
    "december_label",
    "net_positions",
    "option_notionals",
]
