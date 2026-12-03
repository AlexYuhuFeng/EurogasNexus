"""Portfolio network: a route cost's money unit is read, not assumed to be the currency.

``_money_to_gbp_mwh`` accepted any unit ending in ``/MWh`` and took the row's currency for
its money, so 10 p/MWh (GBP row) read as 10 GBP/MWh, 100 times too high, and 10 EUR/MWh on a
row marked GBP read as 10 GBP/MWh without FX. FX direction: an EURGBP rate of 0.86 takes
1 EUR to 0.86 GBP.
"""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest

from eurogas_nexus.domain.route_cost.portfolio_network import (
    FxObservationFact,
    _money_to_gbp_mwh,
)

ON = date(2026, 11, 2)
EURGBP = FxObservationFact(
    observation_id="fx-test-1",
    pair="EURGBP",
    base_currency="EUR",
    quote_currency="GBP",
    rate=0.86,
    value_date="2026-10-30",
    observed_at_utc=datetime(2026, 10, 30, 16, 0, tzinfo=UTC),
    source_system="TEST",
    source_reference="invented",
)


def _convert(value, currency, unit, fx=()):
    return _money_to_gbp_mwh(value, currency, unit, fx_rows=list(fx), asof_date=ON)


def test_pence_per_mwh_is_a_hundredth_of_a_pound() -> None:
    assert _convert(10.0, "GBP", "p/MWh")[0] == pytest.approx(0.1)
    assert _convert(10.0, "GBP", "GBP/MWh")[0] == 10.0


def test_a_unit_naming_another_currency_is_not_read() -> None:
    value, _provenance, error = _convert(10.0, "GBP", "EUR/MWh")
    assert value is None
    assert error == "TARIFF_UNIT_UNSUPPORTED:EUR/MWh"


def test_euro_converts_to_sterling_by_the_eurgbp_rate() -> None:
    value, provenance, error = _convert(10.0, "EUR", "EUR/MWh", [EURGBP])
    assert error is None
    assert value == pytest.approx(8.6)  # 10 EUR x 0.86 GBP/EUR
    assert provenance["fx_rate_used"] == 0.86
    # Euro cents are a hundredth of a euro before FX.
    assert _convert(10.0, "EUR", "ct/MWh", [EURGBP])[0] == pytest.approx(0.086)


def test_capacity_units_are_refused_before_fx() -> None:
    assert _convert(1.0, "GBP", "p/(kWh/h)/h")[2] == "TARIFF_CAPACITY_BILLING_REQUIRED"
