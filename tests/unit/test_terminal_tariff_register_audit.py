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


def test_a_newer_document_restating_one_charge_keeps_the_others() -> None:
    """A newer document that restates only the fixed charge does not drop the per-MWh charge
    of the older one: 420,000 + 0.50 x 1,000,000 = 920,000 (it used to price 420,000)."""

    restated = [_row("new-fixed", "per_cargo", 420_000.0, date(2026, 1, 1),
                     source_url="https://example.org/tariff-2026.pdf")]
    older = [_row(r.tariff_id, r.charge_basis, r.amount, r.valid_from,
                  source_url="https://example.org/tariff-2025.pdf") for r in OLD]
    charge = _charge("2026-03", older + restated)
    assert charge.charge == 920_000.0
    assert {(c.charge_basis, c.tariff_id, c.source_url, c.valid_from) for c in charge.charges} == {
        ("per_cargo", "new-fixed", "https://example.org/tariff-2026.pdf", "2026-01-01"),
        ("per_mwh_unloaded", "old-var", "https://example.org/tariff-2025.pdf", "2025-01-01"),
    }


def test_a_document_that_replaces_the_whole_schedule_drops_older_charges() -> None:
    whole = [_row("new-fixed", "per_cargo", 420_000.0, date(2026, 1, 1),
                  replaces_schedule=True)]
    charge = _charge("2026-03", OLD + whole)
    assert charge.charge == 420_000.0
    assert [c.tariff_id for c in charge.charges] == ["new-fixed"]


def test_an_ended_charge_is_not_carried_and_an_older_one_does_not_come_back() -> None:
    # The 2025 per-MWh charge ends on 2025-12-31: a 2026 cargo pays the fixed charge only.
    ended = [_row("old-fixed", "per_cargo", 400_000.0, date(2025, 1, 1)),
             _row("old-var", "per_mwh_unloaded", 0.5, date(2025, 1, 1),
                  valid_to=date(2025, 12, 31))]
    restated = [_row("new-fixed", "per_cargo", 420_000.0, date(2026, 1, 1))]
    charge = _charge("2026-03", ended + restated)
    assert charge.charge == 420_000.0 and charge.tariff_ids == ("new-fixed",)
    # A newer statement of a charge that ends does not let the older statement return.
    capped = OLD + [_row("new-var", "per_mwh_unloaded", 0.55, date(2026, 1, 1),
                         valid_to=date(2026, 6, 30))]
    later = _charge("2026-09", capped)
    assert later.charge == 400_000.0 and later.tariff_ids == ("old-fixed",)


def test_a_newer_per_class_schedule_replaces_older_per_cargo_and_per_mwh_figures() -> None:
    by_class = [_row("new-class", "per_cargo_class", None, date(2026, 1, 1),
                     by_cargo_class={"med_max": 300_000.0, "standard": 600_000.0})]
    charge = _charge("2026-03", OLD + by_class)
    assert charge.charge == 600_000.0 and charge.tariff_ids == ("new-class",)
