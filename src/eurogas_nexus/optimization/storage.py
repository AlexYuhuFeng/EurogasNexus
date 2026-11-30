"""Multi-period gas storage dispatch optimizer."""

from __future__ import annotations

import math
from dataclasses import dataclass

from .models import OptimizationStatus


@dataclass(frozen=True, slots=True)
class StoragePeriod:
    """One dispatch period.

    Attributes:
        period_id: Stable period id.
        market_price_gbp_mwh: Market price in the period, GBP/MWh.
    """

    period_id: str
    market_price_gbp_mwh: float


@dataclass(frozen=True, slots=True)
class StorageFacility:
    """Storage facility parameters for dispatch optimization.

    Attributes:
        initial_inventory_mwh: Inventory at period start.
        minimum_inventory_mwh: Inventory floor.
        maximum_inventory_mwh: Inventory ceiling.
        maximum_injection_mwh: Per-period injection cap.
        maximum_withdrawal_mwh: Per-period withdrawal cap.
        injection_efficiency / withdrawal_efficiency: Energy efficiency.
        injection_cost_gbp_mwh / withdrawal_cost_gbp_mwh: Unit costs.
        terminal_inventory_mwh: Required ending inventory, or None.
    """

    initial_inventory_mwh: float
    minimum_inventory_mwh: float
    maximum_inventory_mwh: float
    maximum_injection_mwh: float
    maximum_withdrawal_mwh: float
    injection_efficiency: float = 1.0
    withdrawal_efficiency: float = 1.0
    injection_cost_gbp_mwh: float = 0.0
    withdrawal_cost_gbp_mwh: float = 0.0
    terminal_inventory_mwh: float | None = None


@dataclass(frozen=True, slots=True)
class StorageDecision:
    """One period's dispatch decision.

    Attributes:
        period_id: Period id.
        injection_mwh: Injected volume, MWh.
        withdrawal_mwh: Withdrawn volume, MWh.
        ending_inventory_mwh: Inventory at period end.
        cashflow_gbp: Period cashflow.
    """

    period_id: str
    injection_mwh: float
    withdrawal_mwh: float
    ending_inventory_mwh: float
    cashflow_gbp: float


@dataclass(frozen=True, slots=True)
class StorageDispatchResult:
    """Storage dispatch optimization result.

    Attributes:
        status: Optimization status.
        objective_value_gbp: Total objective value.
        decisions: Per-period decisions.
        terminal_inventory_mwh: Ending inventory.
        warnings: Aggregated warnings.
        human_review_required: Always True.
    """

    status: OptimizationStatus
    objective_value_gbp: float
    decisions: tuple[StorageDecision, ...]
    terminal_inventory_mwh: float
    warnings: tuple[str, ...] = ()
    human_review_required: bool = True


#: Inventory levels of the default grid: the step is the working range over this number, so a
#: 1 TWh facility is stepped in 5 GWh, not 1 MWh (10^6 levels, quant review 2026-11-26).
DEFAULT_INVENTORY_LEVELS = 200
#: The finest grid accepted, in inventory levels.
MAX_INVENTORY_LEVELS = 1_000
#: The most periods one dispatch is computed over.
MAX_STORAGE_PERIODS = 400
#: Upper bound on level-to-level transitions (periods x levels^2).
MAX_STORAGE_TRANSITIONS = 6_000_000


def default_inventory_step(facility: StorageFacility) -> float:
    """The grid step scaled to the facility: its working range over the default level count."""

    working = facility.maximum_inventory_mwh - facility.minimum_inventory_mwh
    return max(working / DEFAULT_INVENTORY_LEVELS, 1e-6) if working > 0 else 1.0


def optimize_storage_dispatch(
    facility: StorageFacility,
    periods: list[StoragePeriod],
    *,
    inventory_step_mwh: float | None = None,
) -> StorageDispatchResult:
    """Optimize inject/withdraw/hold decisions with inventory-grid dynamic programming.

    ``inventory_step_mwh`` defaults to the facility's working range over
    ``DEFAULT_INVENTORY_LEVELS``. A grid finer than ``MAX_INVENTORY_LEVELS``, more than
    ``MAX_STORAGE_PERIODS`` periods, or more than ``MAX_STORAGE_TRANSITIONS`` transitions in
    all is refused with the bound it breaks: an intrinsic value on a coarser grid is the
    honest answer, an unbounded computation is not.
    """

    _validate_facility(facility)
    if inventory_step_mwh is None:
        inventory_step_mwh = default_inventory_step(facility)
    if inventory_step_mwh <= 0:
        raise ValueError("inventory_step_mwh must be positive")
    if not math.isfinite(inventory_step_mwh):
        raise ValueError("inventory_step_mwh must be finite")
    _validate_periods(periods)
    if len(periods) > MAX_STORAGE_PERIODS:
        raise ValueError(
            f"{len(periods)} periods; at most {MAX_STORAGE_PERIODS} are computed in one dispatch"
        )
    levels = _inventory_levels(facility, inventory_step_mwh)
    grid = len(levels)
    if grid > MAX_INVENTORY_LEVELS:
        raise ValueError(
            f"inventory step {inventory_step_mwh:g} MWh gives {grid:,} inventory levels; at most "
            f"{MAX_INVENTORY_LEVELS:,}; use a coarser step"
        )
    if len(periods) * grid * grid > MAX_STORAGE_TRANSITIONS:
        raise ValueError(
            f"{len(periods)} periods on {grid:,} inventory levels is more than "
            f"{MAX_STORAGE_TRANSITIONS:,} transitions; use a coarser step or fewer periods"
        )
    initial = facility.initial_inventory_mwh
    states: dict[float, tuple[float, tuple[StorageDecision, ...]]] = {initial: (0.0, ())}

    for period in periods:
        next_states: dict[float, tuple[float, tuple[StorageDecision, ...]]] = {}
        for inventory, (value, decisions) in states.items():
            for next_inventory in levels:
                delta = next_inventory - inventory
                injection = max(delta / facility.injection_efficiency, 0.0)
                withdrawal = max(-delta * facility.withdrawal_efficiency, 0.0)
                if injection > facility.maximum_injection_mwh + 1e-9:
                    continue
                if withdrawal > facility.maximum_withdrawal_mwh + 1e-9:
                    continue
                cashflow = (
                    withdrawal * (period.market_price_gbp_mwh - facility.withdrawal_cost_gbp_mwh)
                    - injection * (period.market_price_gbp_mwh + facility.injection_cost_gbp_mwh)
                )
                candidate_value = value + cashflow
                existing = next_states.get(next_inventory)
                decision = StorageDecision(
                    period_id=period.period_id,
                    injection_mwh=injection,
                    withdrawal_mwh=withdrawal,
                    ending_inventory_mwh=next_inventory,
                    cashflow_gbp=cashflow,
                )
                if existing is None or candidate_value > existing[0]:
                    next_states[next_inventory] = (candidate_value, (*decisions, decision))
        states = next_states

    if not states:
        return StorageDispatchResult(
            status="infeasible",
            objective_value_gbp=0.0,
            decisions=(),
            terminal_inventory_mwh=facility.initial_inventory_mwh,
            warnings=("NO_FEASIBLE_STORAGE_PATH",),
        )

    target = facility.terminal_inventory_mwh
    if target is not None:
        if target not in states:
            return StorageDispatchResult(
                status="infeasible",
                objective_value_gbp=0.0,
                decisions=(),
                terminal_inventory_mwh=facility.initial_inventory_mwh,
                warnings=("TERMINAL_INVENTORY_UNREACHABLE",),
            )
        value, decisions = states[target]
        chosen_inventory = target
    else:
        chosen_inventory, (value, decisions) = max(states.items(), key=lambda item: item[1][0])

    return StorageDispatchResult(
        status="optimal",
        objective_value_gbp=value,
        decisions=decisions,
        terminal_inventory_mwh=chosen_inventory,
    )


def _validate_facility(facility: StorageFacility) -> None:
    numeric_fields = {
        "initial_inventory_mwh": facility.initial_inventory_mwh,
        "minimum_inventory_mwh": facility.minimum_inventory_mwh,
        "maximum_inventory_mwh": facility.maximum_inventory_mwh,
        "maximum_injection_mwh": facility.maximum_injection_mwh,
        "maximum_withdrawal_mwh": facility.maximum_withdrawal_mwh,
        "injection_efficiency": facility.injection_efficiency,
        "withdrawal_efficiency": facility.withdrawal_efficiency,
        "injection_cost_gbp_mwh": facility.injection_cost_gbp_mwh,
        "withdrawal_cost_gbp_mwh": facility.withdrawal_cost_gbp_mwh,
    }
    if facility.terminal_inventory_mwh is not None:
        numeric_fields["terminal_inventory_mwh"] = facility.terminal_inventory_mwh
    for name, value in numeric_fields.items():
        if not math.isfinite(value):
            raise ValueError(f"{name} must be finite")

    if facility.minimum_inventory_mwh < 0:
        raise ValueError("minimum_inventory_mwh must be non-negative")
    if facility.maximum_inventory_mwh < facility.minimum_inventory_mwh:
        raise ValueError("maximum_inventory_mwh must not be below minimum inventory")
    if not (
        facility.minimum_inventory_mwh
        <= facility.initial_inventory_mwh
        <= facility.maximum_inventory_mwh
    ):
        raise ValueError("initial_inventory_mwh must be within inventory bounds")
    if facility.maximum_injection_mwh < 0 or facility.maximum_withdrawal_mwh < 0:
        raise ValueError("injection and withdrawal limits must be non-negative")
    if not 0 < facility.injection_efficiency <= 1:
        raise ValueError("injection_efficiency must be in (0, 1]")
    if not 0 < facility.withdrawal_efficiency <= 1:
        raise ValueError("withdrawal_efficiency must be in (0, 1]")
    if facility.injection_cost_gbp_mwh < 0 or facility.withdrawal_cost_gbp_mwh < 0:
        raise ValueError("storage variable costs must be non-negative")
    terminal = facility.terminal_inventory_mwh
    if terminal is not None and not (
        facility.minimum_inventory_mwh <= terminal <= facility.maximum_inventory_mwh
    ):
        raise ValueError("terminal_inventory_mwh must be within inventory bounds")


def _validate_periods(periods: list[StoragePeriod]) -> None:
    period_ids: set[str] = set()
    for period in periods:
        if not period.period_id.strip():
            raise ValueError("period_id must not be empty")
        if period.period_id in period_ids:
            raise ValueError(f"duplicate period_id: {period.period_id}")
        period_ids.add(period.period_id)
        if not math.isfinite(period.market_price_gbp_mwh):
            raise ValueError(f"market price must be finite: {period.period_id}")


def _inventory_levels(facility: StorageFacility, step: float) -> tuple[float, ...]:
    minimum = facility.minimum_inventory_mwh
    maximum = facility.maximum_inventory_mwh
    intervals = (maximum - minimum) / step
    if not math.isfinite(intervals):
        raise ValueError("inventory step is too small for the working range; use a coarser step")
    whole_intervals = math.floor(intervals)
    if whole_intervals >= MAX_INVENTORY_LEVELS:
        raise ValueError(
            f"inventory step {step:g} MWh gives at least {whole_intervals + 1:,} "
            f"inventory levels; at most {MAX_INVENTORY_LEVELS:,}; use a coarser step"
        )
    levels = {minimum, maximum, facility.initial_inventory_mwh}
    if facility.terminal_inventory_mwh is not None:
        levels.add(facility.terminal_inventory_mwh)
    for index in range(1, whole_intervals + 1):
        level = minimum + index * step
        if level < maximum:
            levels.add(level)
    return tuple(sorted(levels))
