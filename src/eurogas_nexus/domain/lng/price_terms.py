"""A cargo price per MWh from the way a contract states it: one formula for every LNG tool.

A cargo price is stated as a fixed figure or as ``multiplier x index + constant``, each in its
currency per MWh, MMBtu or therm (pence per therm for NBP). Both the cargo study (``des_per_mwh``)
and the regas auction case price a cargo through these two functions, so the same offer gives
the same price per MWh in both, to the last decimal::

    per MWh   = per MMBtu x MMBtu per MWh       (3.412141633 from the ontology's unit table)
              = pence per therm / 100 x therms per MWh
    formula   = multiplier x index per MWh + constant per MWh   (index currency)

Pure and exact: Decimal in, Decimal out.

LNG 船货价格换算：固定价或"倍数 × 指数 + 常数"，统一换算为每 MWh 价格。
"""

from __future__ import annotations

from decimal import Decimal

from eurogas_nexus.domain.lng.cargo_economics import MMBTU_PER_MWH
from eurogas_nexus.domain.ontology.quantity import convert as _convert_units

#: Therms in one MWh, from the ontology's unit table.
THERM_PER_MWH = Decimal(str(_convert_units(1.0, "MWh", "th")))
_HUNDRED = Decimal(100)

#: The energy unit a price is stated in, by every spelling the tools use.
_PER_MMBTU = ("per_mmbtu", "MMBtu")
_PENCE_PER_THERM = ("p_th", "th")


def energy_unit(unit: str) -> str:
    """``MWh``, ``MMBtu`` or ``p/th`` for ``USD/MMBtu``, ``per_mmbtu``, ``GBp/th``, ``p_th`` ..."""

    tail = unit.split("/")[-1]
    if unit in _PER_MMBTU or tail == "MMBtu":
        return "MMBtu"
    if unit in _PENCE_PER_THERM or tail == "th":
        return "p/th"
    return "MWh"


def price_per_mwh(value: Decimal, unit: str) -> tuple[Decimal, str]:
    """A price per MWh in its own currency, and the factor used, said in words."""

    kind = energy_unit(unit)
    if kind == "MMBtu":
        return value * MMBTU_PER_MWH, f"x {MMBTU_PER_MWH.quantize(Decimal('0.000001'))} MMBtu/MWh"
    if kind == "p/th":
        return (value / _HUNDRED * THERM_PER_MWH,
                f"x {THERM_PER_MWH.quantize(Decimal('0.0001'))} th/MWh / 100 p")
    return value, ""


def formula_per_mwh(multiplier: Decimal, index_per_mwh: Decimal, constant: Decimal,
                    constant_unit: str = "MWh") -> Decimal:
    """``multiplier x index + constant`` per MWh, the constant converted from its unit."""

    return multiplier * index_per_mwh + price_per_mwh(constant, constant_unit)[0]


__all__ = ["THERM_PER_MWH", "energy_unit", "formula_per_mwh", "price_per_mwh"]
