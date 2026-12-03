"""A newer terminal tariff supersedes the older one; the two are never summed.

The register keeps every operator document it reads and gives no figure an end date, so once
a newer document's figures were reviewed both documents were "in force" and a cargo paid both
fixed charges and both per-MWh charges (1,870,000 EUR instead of 970,000 below).
"""

from __future__ import annotations

from datetime import date

from eurogas_nexus.domain.route_cost.terminal_tariff_register import (
    CANDIDATE,
    REVIEWED,
    PublicTariff,
    resolve_terminal_charge,
)

TERMINAL = "test-terminal:spot"
CARGO = 1_000_000.0


def _row(tariff_id, basis, amount, start, status=REVIEWED, **extra):
    return PublicTariff(tariff_id, TERMINAL, "spot", basis, amount, "EUR", status,
                        valid_from=start, **extra)


OLD = [
    _row("old-fixed", "per_cargo", 400_000.0, date(2025, 1, 1)),
    _row("old-var", "per_mwh_unloaded", 0.5, date(2025, 1, 1)),
]
NEW = [
    _row("new-fixed", "per_cargo", 420_000.0, date(2026, 1, 1)),
    _row("new-var", "per_mwh_unloaded", 0.55, date(2026, 1, 1)),
]


def _charge(month, public):
    return resolve_terminal_charge(
        TERMINAL, arrival_month=month, cargo_mwh=CARGO, firm_terms=None, public=public
    )


def test_newer_reviewed_tariff_supersedes_the_older_one() -> None:
    charge = _charge("2026-03", OLD + NEW)
    # 420,000 a cargo + 0.55 EUR/MWh x 1,000,000 MWh
    assert charge.charge == 970_000.0
    assert charge.tariff_ids == ("new-fixed", "new-var")


def test_before_the_newer_tariff_starts_the_older_one_prices() -> None:
    charge = _charge("2025-06", OLD + NEW)
    assert charge.charge == 900_000.0
    assert set(charge.tariff_ids) == {"old-fixed", "old-var"}


def test_a_newer_candidate_does_not_displace_a_reviewed_figure() -> None:
    candidates = [_row(r.tariff_id + "-c", r.charge_basis, r.amount, r.valid_from, CANDIDATE)
                  for r in NEW]
    charge = _charge("2026-03", OLD + candidates)
    assert charge.basis == "reviewed_public"
    assert charge.charge == 900_000.0


def test_two_different_figures_starting_the_same_day_are_not_priced() -> None:
    clash = [*NEW, _row("new-fixed-2", "per_cargo", 430_000.0, date(2026, 1, 1))]
    charge = _charge("2026-03", clash)
    assert charge.charge is None
    assert charge.reason == "conflicting_tariffs_in_force"


def test_the_same_figure_read_twice_counts_once() -> None:
    again = [*NEW, _row("new-fixed-again", "per_cargo", 420_000.0, date(2026, 1, 1))]
    assert _charge("2026-03", again).charge == 970_000.0
