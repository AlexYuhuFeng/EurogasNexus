"""What landing one cargo at a terminal costs, and on which basis (CP-11, design C.5).

Resolution order when pricing a terminal for an arrival month and a cargo size:

1. the firm's own terms for that terminal (``TerminalTerms``: what the firm pays under its
   contracts);
2. the **reviewed** public tariff in force for the arrival month;
3. a **candidate** public tariff in force (not yet reviewed): priced, marked indicative;
4. nothing: left out, with the reason.

A public tariff at one terminal can be several figures of one product (a fixed charge per
cargo and a charge per MWh unloaded, or one total per cargo class); the charge for a cargo is
the per-class total of the smallest class that holds it, else the sum of the per-cargo figures
and the per-MWh figures times the cargo. Gas retained in kind and anything the figure excludes
(port fees, entry tariff) are reported, not added. Pure and DB-free.

The register keeps every document it has read, so an older document's figures stay "in force"
after a newer one starts. Supersession is per charge within a product and status: for each
charge basis, the figure from the latest start date on or before the month prices the cargo
(summing two documents' figures for one charge charged the cargo twice), and a charge a newer
document does not restate stays as the latest document that states it gives it. A newer document
that declares it replaces the whole schedule (``replaces_schedule``) drops every older charge. A
charge whose latest statement has ended (``valid_to`` before the month) is not priced, and an
older statement of it does not come back. The per-cargo-class total and the per-cargo plus
per-MWh figures are two forms of one regas charge: the newer form replaces the older. Two
different figures for one charge basis from the same start date cannot be told apart and are
not priced. The answer names, per charge, the figure, document and start date it came from.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from eurogas_nexus.domain.portfolio.lng_bid import CARGO_CLASSES, TerminalTerms, regas_charge

REVIEWED = "REVIEWED"
CANDIDATE = "CANDIDATE"
#: Per-cargo charge bases a cargo's regas charge is built from (others are reported).
_PER_CARGO = {"per_cargo"}
_PER_MWH = {"per_mwh_unloaded"}


@dataclass(frozen=True)
class PublicTariff:
    """One published figure, as the register holds it (only the fields pricing reads)."""

    tariff_id: str
    terminal_id: str
    product: str
    charge_basis: str
    amount: float | None
    currency: str
    review_status: str
    valid_from: date | None = None
    valid_to: date | None = None
    by_cargo_class: dict[str, float] | None = None
    excludes: tuple[str, ...] = ()
    source_url: str = ""
    #: The document states the whole schedule: charges older documents state and it does not
    #: are no longer charged (the register holds no such statement yet; it defaults to False).
    replaces_schedule: bool = False


@dataclass(frozen=True)
class ChargeSource:
    """Where one charge of a terminal's price came from: the figure, document and start date."""

    charge_basis: str
    tariff_id: str
    source_url: str
    valid_from: str | None
    amount: float | None
    currency: str


@dataclass(frozen=True)
class TerminalCharge:
    """The regas charge for one cargo and where it came from."""

    terminal_id: str
    basis: str  # firm_terms | reviewed_public | candidate_public | missing
    charge: float | None
    currency: str | None
    indicative: bool
    reason: str | None = None
    tariff_ids: tuple[str, ...] = ()
    excludes: tuple[str, ...] = field(default_factory=tuple)
    #: Per charge, the figure, document and start date it came from.
    charges: tuple[ChargeSource, ...] = ()


def in_force(tariff: PublicTariff, day: date) -> bool:
    if tariff.valid_from is not None and day < tariff.valid_from:
        return False
    return tariff.valid_to is None or day <= tariff.valid_to


def _month_start(arrival_month: str) -> date:
    year, month = arrival_month.split("-")
    return date(int(year), int(month), 1)


def _start(row: PublicTariff) -> date:
    return row.valid_from or date.min


#: The two forms of a terminal's regas charge: one total per cargo class, or per-cargo and
#: per-MWh figures. A document stating one form replaces an older document's other form.
_CLASS_FORM = {"per_cargo_class"}
_COMPONENT_FORM = _PER_CARGO | _PER_MWH


def _current_figures(rows: list[PublicTariff], day: date) -> list[PublicTariff] | None:
    """The figures in force for ``day``, one per charge basis, or None when two different
    figures for one charge basis start on the same day.

    ``rows`` are one product and status. Per charge basis the latest statement starting on or
    before ``day`` wins; when it has ended by ``day`` the charge is not charged. A newer document
    that replaces the whole schedule drops older documents' other charges.
    """

    started = [row for row in rows if _start(row) <= day]
    if not started:
        return []
    schedule = [_start(row) for row in started if row.replaces_schedule]
    if schedule:
        cut = max(schedule)
        started = [row for row in started if _start(row) >= cut]
    by_basis: dict[str, PublicTariff] = {}
    for basis in sorted({row.charge_basis for row in started}):
        stated = [row for row in started if row.charge_basis == basis]
        latest = max(_start(row) for row in stated)
        current = [row for row in stated if _start(row) == latest]
        first = current[0]
        if any(
            (row.amount, row.currency, row.by_cargo_class)
            != (first.amount, first.currency, first.by_cargo_class)
            for row in current[1:]
        ):
            return None
        if first.valid_to is not None and day > first.valid_to:
            continue  # the latest statement of this charge has ended
        by_basis[basis] = first
    class_start = max((_start(r) for b, r in by_basis.items() if b in _CLASS_FORM), default=None)
    parts_start = max(
        (_start(r) for b, r in by_basis.items() if b in _COMPONENT_FORM), default=None
    )
    if class_start is not None and parts_start is not None and class_start != parts_start:
        older = _COMPONENT_FORM if class_start > parts_start else _CLASS_FORM
        by_basis = {b: r for b, r in by_basis.items() if b not in older}
    return list(by_basis.values())


def _sources(rows: list[PublicTariff]) -> tuple[ChargeSource, ...]:
    return tuple(
        ChargeSource(
            charge_basis=row.charge_basis,
            tariff_id=row.tariff_id,
            source_url=row.source_url,
            valid_from=row.valid_from.isoformat() if row.valid_from else None,
            amount=row.amount,
            currency=row.currency,
        )
        for row in sorted(rows, key=lambda r: r.charge_basis)
    )


def public_charge(rows: list[PublicTariff], cargo_mwh: float) -> float | None:
    """The charge for one cargo from the figures of one product, or None if it cannot land."""

    by_class = [row for row in rows if row.charge_basis == "per_cargo_class" and row.by_cargo_class]
    if by_class:
        totals = by_class[0].by_cargo_class or {}
        for name, energy in CARGO_CLASSES:
            if cargo_mwh <= energy * 1.05:
                total = totals.get(name)
                return None if total is None else float(total)
        return None
    priced = [
        row for row in rows if row.charge_basis in _PER_CARGO | _PER_MWH and row.amount is not None
    ]
    if not priced:
        return None
    return sum(
        row.amount if row.charge_basis in _PER_CARGO else row.amount * cargo_mwh for row in priced
    )


def resolve_terminal_charge(
    terminal_id: str,
    *,
    arrival_month: str,
    cargo_mwh: float,
    firm_terms: TerminalTerms | None,
    public: list[PublicTariff],
    product: str = "spot",
    operator_needs_terms: bool = False,
) -> TerminalCharge:
    """Price one cargo at one terminal in the order of design C.5."""

    if firm_terms is not None:
        charge = regas_charge(firm_terms, cargo_mwh)
        if charge is not None:
            return TerminalCharge(
                terminal_id,
                "firm_terms",
                charge,
                firm_terms.currency,
                False,
                tariff_ids=(),
            )
    day = _month_start(arrival_month)
    held = [row for row in public if row.terminal_id == terminal_id]
    rows = [row for row in held if in_force(row, day)]
    ambiguous = False
    for status, basis, indicative in (
        (REVIEWED, "reviewed_public", False),
        (CANDIDATE, "candidate_public", True),
    ):
        for wanted in (product, "term", "spot"):
            chosen = [row for row in held if row.review_status == status and row.product == wanted]
            if not chosen:
                continue
            chosen = _current_figures(chosen, day)
            if chosen is None:
                ambiguous = True
                continue
            if not chosen:
                continue
            charge = public_charge(chosen, cargo_mwh)
            if charge is None:
                continue
            excludes = tuple(sorted({item for row in chosen for item in row.excludes}))
            return TerminalCharge(
                terminal_id,
                basis,
                charge,
                chosen[0].currency,
                indicative,
                tariff_ids=tuple(row.tariff_id for row in chosen),
                excludes=excludes,
                charges=_sources(chosen),
            )
    if operator_needs_terms and not rows:
        reason = "needs_firm_terms"
    elif not rows:
        reason = "no_tariff_in_force"
    elif ambiguous:
        reason = "conflicting_tariffs_in_force"
    else:
        reason = "cargo_class_not_offered"
    return TerminalCharge(terminal_id, "missing", None, None, False, reason=reason)
