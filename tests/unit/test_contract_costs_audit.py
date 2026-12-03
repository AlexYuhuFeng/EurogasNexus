"""Opportunity cost reads: amounts in different currencies are never added.

``storage_cost`` added the capacity, injection and withdrawal fees of the approved assumption
set and labelled the sum in the first fee's currency, though each fee names its own currency:
1 EUR + 0.5 GBP + 0.5 GBP read as 2 EUR/MWh.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from eurogas_nexus.application import contract_costs
from eurogas_nexus.domain.valuation.assumptions import AssumptionValue


def _fees(*currencies: str):
    keys = ("storage.capacity_fee", "storage.injection_fee", "storage.withdrawal_fee")
    amounts = (Decimal("1.0"), Decimal("0.5"), Decimal("0.5"))
    return [
        AssumptionValue(key, amount, f"{ccy}/MWh", ccy)
        for key, amount, ccy in zip(keys, amounts, currencies, strict=True)
    ]


def _patch(monkeypatch, values) -> None:
    def fake(_session, day: date, keys):
        assert day == date(2027, 1, 1)
        return "set-1@v1", values, None

    monkeypatch.setattr(contract_costs, "_assumption", fake)


def test_fees_in_one_currency_are_added(monkeypatch) -> None:
    _patch(monkeypatch, _fees("EUR", "EUR", "EUR"))
    out = contract_costs.storage_cost(None, None, facility="Test Store", period="2027-01")
    assert (out["value"], out["currency"], out["unit"]) == (2.0, "EUR", "EUR/MWh")
    assert out["basis"] == "assumption"


def test_fees_in_two_currencies_are_missing_not_summed(monkeypatch) -> None:
    _patch(monkeypatch, _fees("EUR", "GBP", "GBP"))
    out = contract_costs.storage_cost(None, None, facility="Test Store", period="2027-01")
    assert out["value"] is None
    assert out["basis"] == "missing"
    assert "different currencies (EUR, GBP)" in out["note"]
