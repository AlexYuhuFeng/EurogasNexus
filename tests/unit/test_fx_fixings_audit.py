"""A period-average fixing never mixes a pair averaged over fewer days than the window states.

Invented values.
"""

from __future__ import annotations

from datetime import date

import pytest

from eurogas_nexus.domain.market.fx_fixings import FX_FIXINGS, select_fixing_rates

FIXING = FX_FIXINGS["WMR_1600_LDN"]


def _row(day: str, pair: str, rate: float) -> dict[str, object]:
    return {"source_system": "WMR", "rate_type": FIXING.fixing_id, "value_date": day,
            "pair": pair, "rate": rate}


def test_a_pair_missing_on_a_window_day_is_not_averaged_or_crossed() -> None:
    rows = [
        _row("2026-11-02", "EURUSD", 1.10), _row("2026-11-02", "GBPUSD", 1.30),
        _row("2026-11-03", "EURUSD", 1.12),
        _row("2026-11-04", "EURUSD", 1.14),
    ]
    result = select_fixing_rates(
        rows, FIXING, average_from=date(2026, 11, 2), average_to=date(2026, 11, 4)
    )

    assert result["eur_rates"] == {"USD": pytest.approx(1.12)}
    assert result["incomplete_pairs"] == ["GBPUSD"]
    assert result["fixings_used"] == 3


def test_a_complete_window_crosses_the_averaged_pairs() -> None:
    rows = [
        _row("2026-11-02", "EURUSD", 1.10), _row("2026-11-02", "GBPUSD", 1.30),
        _row("2026-11-03", "EURUSD", 1.12), _row("2026-11-03", "GBPUSD", 1.28),
    ]
    result = select_fixing_rates(
        rows, FIXING, average_from=date(2026, 11, 2), average_to=date(2026, 11, 3)
    )

    assert result["eur_rates"]["GBP"] == pytest.approx(1.11 / 1.29)
    assert result["incomplete_pairs"] == []
