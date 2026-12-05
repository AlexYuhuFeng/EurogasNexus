r"""Storage extrinsic valuation: Rolling Intrinsic (HiGHS LP) + LSMC (Boogert & de Jong).

In European gas storage trading, static intrinsic value (locking the Summer-Winter
spread on Day 0) typically captures only 50-75% of a fast-cycle salt cavern's or
depleted field's true economic value. The remaining **extrinsic value** comes from
re-optimizing injection/withdrawal decisions as prompt and forward spreads fluctuate.

This module implements both institutional valuation benchmarks on top of the exact
HiGHS LP storage engine (``optimization.storage``):

1. **Two-Factor Forward Curve Simulator (Clewlow-Strickland / Schwartz-Smith)**:
   Martingale log-normal forward curve dynamics with short-term mean reversion
   (:math:`\\kappa, \\sigma_s`), long-term volatility (:math:`\\sigma_l`), factor
   correlation (:math:`\\rho`), and antithetic variates for low Monte Carlo variance.
2. **Rolling Intrinsic (RI)**:
   Along each simulated forward-curve evolution, re-solves the remaining horizon with
   HiGHS LP (honoring nonlinear ratchet curves) and rebalances the forward hedge,
   giving a tight, tradeable lower bound on total storage value.
3. **Least-Squares Monte Carlo (LSMC, Boogert & de Jong 2008)**:
   Backward dynamic programming over an inventory grid aligned to the full-rate moves, with
   cubic regression of continuation values on spot, regressed on one path set and valued
   out of sample on another. Reported as a cross-check with a zero-volatility convergence
   flag (it must reproduce intrinsic within 0.5 %).

The headline (``total_value_gbp``) is the rolling-intrinsic value, stated in
``headline_method``; it is never the larger of the legs. Every ``*_gbp`` figure is in the
currency of the prices supplied (the suffix is historical); the request layer states it
beside the result (``optimization/storage_extrinsic_request.py``, ``run_currency.py``).

Pure domain analytics: no DB, no HTTP, advisory only.
"""

from __future__ import annotations

import math
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np

from eurogas_nexus.optimization.storage import (
    StorageFacility,
    StoragePeriod,
    optimize_storage_dispatch,
)


class StorageSolveNotOptimal(ValueError):  # noqa: N818 - reads as the condition it names
    """A storage dispatch solve inside a valuation did not return an optimal plan.

    ``status`` is the dispatch status (``infeasible``, ``time_limit_reached``); ``stage`` says
    which solve: ``intrinsic`` (today's curve) or ``rolling_intrinsic`` (a re-solve of the
    remaining periods on one simulated curve, ``path`` and ``step`` naming it). Raised instead
    of indexing into an empty plan, so the route answers with a named error, never a 500.
    """

    def __init__(
        self, status: str, *, stage: str, path: int | None = None, step: int | None = None
    ) -> None:
        self.status, self.stage, self.path, self.step = status, stage, path, step
        where = "" if path is None else f" on simulated path {path}, period {step}"
        super().__init__(
            f"storage dispatch not solved ({status}) in the {stage.replace('_', ' ')} "
            f"valuation{where}; no value is given"
        )


@dataclass(frozen=True)
class TwoFactorCurveParams:
    """Two-factor seasonal forward curve volatility parameters (annualized)."""

    short_vol: float = 0.55  # prompt/spot volatility (e.g. 55% annualized on TTF/NBP)
    long_vol: float = 0.22  # back-end volatility
    mean_reversion: float = 3.5  # kappa (1/year): ~3.4-month half-life
    correlation: float = 0.45  # rho between short and long factors
    dt_years: float = 1.0 / 12.0  # step size (1/12 monthly, 1/365 daily)
    discount_rate: float = 0.0  # continuous annual risk-free rate

    def __post_init__(self) -> None:
        if self.short_vol < 0.0 or self.long_vol < 0.0:
            raise ValueError("volatilities must be non-negative")
        if self.mean_reversion < 0.0:
            raise ValueError("mean_reversion must be non-negative")
        if not (-1.0 <= self.correlation <= 1.0):
            raise ValueError("correlation must be in [-1, 1]")
        if self.dt_years <= 0.0:
            raise ValueError("dt_years must be positive")
        if self.discount_rate < -0.5 or self.discount_rate > 1.0:
            raise ValueError("discount_rate out of plausible range")


#: The leg reported as ``total_value_gbp`` (and in the ``path_value_p*`` fields).
HEADLINE_METHOD = "rolling_intrinsic"
#: v2: rolling-intrinsic headline (no maximum of legs), per-leg percentiles, LSMC on an aligned
#: grid valued out of sample with a zero-volatility convergence flag.
STORAGE_EXTRINSIC_METHOD = "highs_rolling_intrinsic_headline_lsmc_check_v2"
#: Rolling intrinsic re-solves the dispatch once per path for every period after the first, so
#: its work is ``rolling_intrinsic_paths * (periods - 1)`` HiGHS solves (about 0.6-0.75 ms each
#: at 30-60 periods). The API bounds that product so a request stays a few seconds: the default
#: of 64 paths over 60 periods (3,776 solves) is about 3 s; 256 paths over 60 periods was 11 s.
MAX_ROLLING_INTRINSIC_SOLVES = 4096
#: The budget of one background valuation (a functional run of kind ``STORAGE_EXTRINSIC``):
#: 256 paths over 60 periods, the old route maximum, 15,104 solves. Measured on one thread
#: (4-core machine, 2026-12-04) at the request maxima (60 periods, 256 rolling-intrinsic paths,
#: 4,096 LSMC paths, 51 levels): 11.4 s for a plain facility, 16.1 s for one whose rates do not
#: divide the working range and 21.7 s with a three-point ratchet (its solves take about 1.2 ms
#: rather than 0.7 ms, and its LSMC grid is refined). That stays inside a run's default 60 s
#: deadline with room for a busy machine. Every request the field limits accept is inside it;
#: the budget is checked on its own so that widening a field limit cannot widen the work.
MAX_BACKGROUND_ROLLING_INTRINSIC_SOLVES = 15_104


def rolling_intrinsic_solves(periods: int, rolling_intrinsic_paths: int) -> int:
    """HiGHS solves the rolling-intrinsic leg makes for this many periods and paths."""

    return rolling_intrinsic_paths * max(periods - 1, 0)


@dataclass(frozen=True)
class StorageExtrinsicResult:
    """Intrinsic, Rolling Intrinsic, and LSMC extrinsic storage valuation.

    ``total_value_gbp`` is the leg named by ``headline_method`` (rolling intrinsic), and the
    ``path_value_p*`` fields are that leg's percentiles. Each leg also carries its own
    percentiles and standard error. LSMC is a cross-check: use it only when
    ``lsmc_converged`` is True.
    """

    intrinsic_value_gbp: float
    rolling_intrinsic_value_gbp: float
    lsmc_total_value_gbp: float
    extrinsic_rolling_intrinsic_gbp: float
    extrinsic_lsmc_gbp: float
    extrinsic_value_gbp: float
    total_value_gbp: float
    extrinsic_share_pct: float
    delta_hedge_mwh: tuple[tuple[str, float], ...]
    path_value_p10_gbp: float
    path_value_p50_gbp: float
    path_value_p90_gbp: float
    lsmc_paths: int
    rolling_intrinsic_paths: int
    inventory_grid_points: int
    solve_ms: float
    rolling_intrinsic_p10_gbp: float = 0.0
    rolling_intrinsic_p50_gbp: float = 0.0
    rolling_intrinsic_p90_gbp: float = 0.0
    rolling_intrinsic_std_error_gbp: float = 0.0
    lsmc_p10_gbp: float = 0.0
    lsmc_p50_gbp: float = 0.0
    lsmc_p90_gbp: float = 0.0
    lsmc_std_error_gbp: float = 0.0
    lsmc_zero_vol_value_gbp: float = 0.0
    lsmc_converged: bool = False
    lsmc_grid_aligned: bool = False
    lsmc_inventory_levels: int = 0
    headline_method: str = HEADLINE_METHOD
    method: str = STORAGE_EXTRINSIC_METHOD

    def as_dict(self) -> dict[str, Any]:
        return {
            "intrinsic_value_gbp": round(self.intrinsic_value_gbp, 2),
            "rolling_intrinsic_value_gbp": round(self.rolling_intrinsic_value_gbp, 2),
            "lsmc_total_value_gbp": round(self.lsmc_total_value_gbp, 2),
            "extrinsic_rolling_intrinsic_gbp": round(self.extrinsic_rolling_intrinsic_gbp, 2),
            "extrinsic_lsmc_gbp": round(self.extrinsic_lsmc_gbp, 2),
            "extrinsic_value_gbp": round(self.extrinsic_value_gbp, 2),
            "total_value_gbp": round(self.total_value_gbp, 2),
            "extrinsic_share_pct": round(self.extrinsic_share_pct, 2),
            "delta_hedge_mwh": [
                {"period_id": pid, "net_sell_mwh": round(val, 2)}
                for pid, val in self.delta_hedge_mwh
            ],
            "path_value_p10_gbp": round(self.path_value_p10_gbp, 2),
            "path_value_p50_gbp": round(self.path_value_p50_gbp, 2),
            "path_value_p90_gbp": round(self.path_value_p90_gbp, 2),
            "lsmc_paths": self.lsmc_paths,
            "rolling_intrinsic_paths": self.rolling_intrinsic_paths,
            "inventory_grid_points": self.inventory_grid_points,
            "solve_ms": round(self.solve_ms, 2),
            "rolling_intrinsic_p10_gbp": round(self.rolling_intrinsic_p10_gbp, 2),
            "rolling_intrinsic_p50_gbp": round(self.rolling_intrinsic_p50_gbp, 2),
            "rolling_intrinsic_p90_gbp": round(self.rolling_intrinsic_p90_gbp, 2),
            "rolling_intrinsic_std_error_gbp": round(self.rolling_intrinsic_std_error_gbp, 2),
            "lsmc_p10_gbp": round(self.lsmc_p10_gbp, 2),
            "lsmc_p50_gbp": round(self.lsmc_p50_gbp, 2),
            "lsmc_p90_gbp": round(self.lsmc_p90_gbp, 2),
            "lsmc_std_error_gbp": round(self.lsmc_std_error_gbp, 2),
            "lsmc_zero_vol_value_gbp": round(self.lsmc_zero_vol_value_gbp, 2),
            "lsmc_converged": self.lsmc_converged,
            "lsmc_grid_aligned": self.lsmc_grid_aligned,
            "lsmc_inventory_levels": self.lsmc_inventory_levels,
            "headline_method": self.headline_method,
            "method": self.method,
        }


def simulate_two_factor_forward_curves(
    initial_curve: Sequence[float],
    params: TwoFactorCurveParams,
    *,
    n_paths: int = 256,
    seed: int = 42,
) -> np.ndarray:
    """Simulate risk-neutral two-factor forward curve evolutions with antithetic variates.

    Returns an array ``curves`` of shape ``(n_paths, N, N)`` where ``curves[p, m, k]``
    is the simulated forward price at decision step ``m`` for delivery period ``k >= m``
    (and ``curves[p, m, m]`` is the realized spot price at period ``m``).
    """

    f0 = np.asarray(initial_curve, dtype=np.float64)
    n_steps = int(f0.shape[0])
    if n_steps == 0:
        raise ValueError("initial_curve must be non-empty")
    if np.any(f0 <= 0.0):
        raise ValueError("two-factor log-normal curve simulation requires strictly positive prices")
    if n_paths < 2:
        raise ValueError("n_paths must be at least 2")

    # Round to even count for exact antithetic pairing.
    half = (n_paths + 1) // 2
    actual_paths = half * 2

    rng = np.random.default_rng(seed)
    z1_half = rng.standard_normal((half, n_steps))
    z2_half = rng.standard_normal((half, n_steps))
    z1 = np.concatenate([z1_half, -z1_half], axis=0)
    z2_indep = np.concatenate([z2_half, -z2_half], axis=0)

    rho = params.correlation
    sqrt_one_minus_rho2 = math.sqrt(max(0.0, 1.0 - rho * rho))
    w1 = z1
    w2 = rho * z1 + sqrt_one_minus_rho2 * z2_indep

    dt = params.dt_years
    sqrt_dt = math.sqrt(dt)
    curves = np.empty((actual_paths, n_steps, n_steps), dtype=np.float64)
    current = np.broadcast_to(f0[None, :], (actual_paths, n_steps)).copy()

    # Step 0: observe today's initial curve before step 0 shock, or step 0 is first delivery.
    # For k >= m, apply incremental shocks from m-1 -> m (at m=0 curve equals f0).
    curves[:, 0, :] = current
    k_idx = np.arange(n_steps, dtype=np.float64)
    for m in range(1, n_steps):
        # Time-to-maturity from step m-1 to delivery k >= m.
        tau = np.maximum(0.0, (k_idx[m:] - (m - 1)) * dt)
        decay = np.exp(-params.mean_reversion * tau)
        sig_s = params.short_vol * decay
        sig_l = params.long_vol
        inst_var = sig_s * sig_s + sig_l * sig_l + 2.0 * rho * sig_s * sig_l
        drift = -0.5 * inst_var * dt
        shock = (
            sig_s[None, :] * (w1[:, m : m + 1] * sqrt_dt)
            + sig_l * (w2[:, m : m + 1] * sqrt_dt)
        )
        current[:, m:] = current[:, m:] * np.exp(drift[None, :] + shock)
        curves[:, m, :] = current

    return curves[:n_paths]


def _ratchet_caps_at_inventory(
    facility: StorageFacility,
    inventory: float,
) -> tuple[float, float]:
    """Effective injection and withdrawal caps at inventory (piecewise-linear ratchet curve)."""

    inj_cap = facility.maximum_injection_mwh
    wdr_cap = facility.maximum_withdrawal_mwh
    if not facility.ratchet_segments:
        return inj_cap, wdr_cap
    ordered = sorted(facility.ratchet_segments, key=lambda seg: seg.inventory_mwh)
    if inventory <= ordered[0].inventory_mwh:
        return (
            min(inj_cap, ordered[0].max_injection_mwh),
            min(wdr_cap, ordered[0].max_withdrawal_mwh),
        )
    if inventory >= ordered[-1].inventory_mwh:
        return (
            min(inj_cap, ordered[-1].max_injection_mwh),
            min(wdr_cap, ordered[-1].max_withdrawal_mwh),
        )
    for left, right in zip(ordered, ordered[1:], strict=False):
        if left.inventory_mwh <= inventory <= right.inventory_mwh:
            span = max(1e-12, right.inventory_mwh - left.inventory_mwh)
            frac = (inventory - left.inventory_mwh) / span
            inj = left.max_injection_mwh + frac * (
                right.max_injection_mwh - left.max_injection_mwh
            )
            wdr = left.max_withdrawal_mwh + frac * (
                right.max_withdrawal_mwh - left.max_withdrawal_mwh
            )
            return min(inj_cap, inj), min(wdr_cap, wdr)
    return inj_cap, wdr_cap


#: Relative gap between the zero-volatility LSMC value and the intrinsic value within which the
#: LSMC leg is said to converge (review 2026-12-03, finding 2 and test 2: "within 0.5 %").
LSMC_CONVERGENCE_TOLERANCE = 0.005
#: An aligned grid is used when it has at most this many levels, even if fewer were asked for:
#: on an aligned grid LSMC is exact at zero volatility, which is worth the extra time.
LSMC_ALIGNED_LEVEL_CAP = 41
#: Inventory resolution used to find a grid that every full-rate move lands on (1 kWh).
_LATTICE_UNIT_MWH = 1e-3
#: Seed offsets of the independent path sets (rolling intrinsic uses ``seed`` itself).
_LSMC_REGRESSION_SEED_OFFSET = 1009
_LSMC_VALUATION_SEED_OFFSET = 2003


def lsmc_inventory_grid(facility: StorageFacility, max_points: int) -> tuple[np.ndarray, bool]:
    """Inventory levels for LSMC, and whether every full-rate move lands on one of them.

    Boogert & de Jong price storage on an inventory grid. A uniform grid whose step does not
    divide the injection and withdrawal rates cannot hold a full-rate move: with 15 levels on a
    1,000 MWh store the 100 MWh/period rate became 71.4 MWh and LSMC came out 29 % below
    intrinsic at zero volatility (review 2026-12-03, finding 2). The grid here is the lattice
    spanned by the working range, the start and target inventory, the ratchet breakpoints and
    the full-rate inventory moves (their greatest common step, to 1 kWh) when that lattice has
    at most ``max_points`` (or :data:`LSMC_ALIGNED_LEVEL_CAP`) levels; ``aligned`` is True then,
    unless a ratchet curve makes the rate move with inventory. Otherwise it is a uniform grid
    of ``max_points`` levels that also holds the start and target inventory (``aligned``
    False).
    Either way the policy may also move at full rate to a level between grid points, valued by
    linear interpolation in inventory (:func:`_run_lsmc`).
    """

    low, high = facility.minimum_inventory_mwh, facility.maximum_inventory_mwh
    span = high - low
    if span <= 0.0:
        return np.asarray([low], dtype=np.float64), True
    moves = [
        span,
        facility.initial_inventory_mwh - low,
        facility.maximum_injection_mwh * facility.injection_efficiency,
        facility.maximum_withdrawal_mwh / facility.withdrawal_efficiency,
    ]
    if facility.terminal_inventory_mwh is not None:
        moves.append(facility.terminal_inventory_mwh - low)
    for segment in facility.ratchet_segments:
        moves.extend(
            (
                segment.inventory_mwh - low,
                segment.max_injection_mwh * facility.injection_efficiency,
                segment.max_withdrawal_mwh / facility.withdrawal_efficiency,
            )
        )
    step_units = 0
    exact = True
    for value in moves:
        units = round(abs(value) / _LATTICE_UNIT_MWH)
        if abs(units * _LATTICE_UNIT_MWH - abs(value)) > 1e-9 * max(1.0, abs(value)):
            exact = False
        step_units = math.gcd(step_units, units)
    if exact and step_units > 0:
        step = step_units * _LATTICE_UNIT_MWH
        count = round(span / step) + 1
        if count <= max(max_points, LSMC_ALIGNED_LEVEL_CAP):
            # Under a ratchet curve the rate moves with inventory, so a part-rate move can
            # still fall between levels: the lattice is a good start but not exact.
            aligned = not facility.ratchet_segments
            return low + step * np.arange(count, dtype=np.float64), aligned
    grid = np.linspace(low, high, max_points)
    extra = [facility.initial_inventory_mwh]
    if facility.terminal_inventory_mwh is not None:
        extra.append(facility.terminal_inventory_mwh)
    return np.unique(np.concatenate([grid, np.asarray(extra, dtype=np.float64)])), False


def _refine_grid(grid: np.ndarray) -> np.ndarray:
    """The grid with a level added halfway between each pair of neighbours."""

    if grid.size < 2:
        return grid
    return np.sort(np.concatenate([grid, 0.5 * (grid[1:] + grid[:-1])]))


def _interp_rows(grid: np.ndarray, values: np.ndarray, at: np.ndarray) -> np.ndarray:
    """Per path ``p``: ``values[p, :]`` (given on ``grid``) linearly interpolated at ``at[p]``."""

    if grid.size == 1:
        return values[:, 0].copy()
    hi = np.clip(np.searchsorted(grid, at, side="left"), 1, grid.size - 1)
    lo = hi - 1
    weight = np.clip((at - grid[lo]) / (grid[hi] - grid[lo]), 0.0, 1.0)
    rows = np.arange(values.shape[0])
    return (1.0 - weight) * values[rows, lo] + weight * values[rows, hi]


def _interp_column(grid: np.ndarray, values: np.ndarray, at: float) -> np.ndarray:
    """``values[:, :]`` (given on ``grid``) linearly interpolated at one inventory ``at``."""

    if grid.size == 1:
        return values[:, 0].copy()
    hi = int(np.clip(np.searchsorted(grid, at, side="left"), 1, grid.size - 1))
    lo = hi - 1
    weight = min(1.0, max(0.0, (at - grid[lo]) / (grid[hi] - grid[lo])))
    if weight <= 1e-12:
        return values[:, lo]
    if weight >= 1.0 - 1e-12:
        return values[:, hi]
    return (1.0 - weight) * values[:, lo] + weight * values[:, hi]


def _rate_limits(facility: StorageFacility, inventory: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Largest inventory rise and fall in one period at each beginning inventory (ratchets)."""

    if not facility.ratchet_segments:
        up = np.full(
            inventory.shape, facility.maximum_injection_mwh * facility.injection_efficiency
        )
        down = np.full(
            inventory.shape, facility.maximum_withdrawal_mwh / facility.withdrawal_efficiency
        )
        return up, down
    caps = np.asarray(
        [_ratchet_caps_at_inventory(facility, float(x)) for x in inventory], dtype=np.float64
    )
    return (
        caps[:, 0] * facility.injection_efficiency,
        caps[:, 1] / facility.withdrawal_efficiency,
    )


def _candidate_moves(
    facility: StorageFacility, grid: np.ndarray, inventory: np.ndarray
) -> list[np.ndarray]:
    """Next-inventory candidates per path: hold, full-rate injection and withdrawal, and every
    grid level within the rate limits at the current inventory (``nan`` where out of reach)."""

    low, high = facility.minimum_inventory_mwh, facility.maximum_inventory_mwh
    up, down = _rate_limits(facility, inventory)
    candidates = [
        inventory.copy(),
        np.minimum(inventory + up, high),
        np.maximum(inventory - down, low),
    ]
    for level in grid:
        delta = level - inventory
        reachable = (delta <= up + 1e-6) & (-delta <= down + 1e-6)
        candidates.append(np.where(reachable, level, np.nan))
    return candidates


def _move_cash(
    facility: StorageFacility, inventory: np.ndarray, nxt: np.ndarray, spot: np.ndarray
) -> np.ndarray:
    """Cash of moving inventory from ``inventory`` to ``nxt`` at ``spot``, with the dispatch
    engine's conventions (inventory rises by ``eta_inj * u`` and falls by ``w / eta_wd``)."""

    delta = nxt - inventory
    inject = np.where(delta > 1e-9, delta / facility.injection_efficiency, 0.0)
    withdraw = np.where(delta < -1e-9, -delta * facility.withdrawal_efficiency, 0.0)
    return withdraw * (spot - facility.withdrawal_cost_gbp_mwh) - inject * (
        spot + facility.injection_cost_gbp_mwh
    )


def _terminal_values(
    facility: StorageFacility, grid: np.ndarray, n_paths: int, max_price: float
) -> np.ndarray:
    """Value after the last period: zero, or a charge per MWh off the required end inventory.

    The charge is linear in the miss (ten times the largest price plus costs, per MWh), not a
    flat penalty: linear interpolation between grid levels then keeps it exact, where a flat
    penalty leaks into every level between a feasible and an infeasible one and makes the
    policy avoid inventory it could in fact use.
    """

    values = np.zeros((n_paths, grid.size), dtype=np.float64)
    if facility.terminal_inventory_mwh is not None:
        rate = 10.0 * (
            abs(max_price)
            + facility.injection_cost_gbp_mwh
            + facility.withdrawal_cost_gbp_mwh
            + 1.0
        ) / min(facility.injection_efficiency, facility.withdrawal_efficiency, 1.0)
        values[:, :] = -rate * np.abs(grid - facility.terminal_inventory_mwh)[None, :]
    return values


def _basis(spot: np.ndarray, forward: float) -> np.ndarray:
    x = spot / max(1e-6, forward)
    return np.column_stack([np.ones(spot.size), x, x * x, x * x * x])


def _run_lsmc(
    facility: StorageFacility,
    periods: Sequence[StoragePeriod],
    regression_paths: np.ndarray,
    valuation_paths: np.ndarray,
    *,
    dt_years: float,
    discount_rate: float,
    grid: np.ndarray,
    checkpoint: Callable[[], None] | None = None,
) -> tuple[float, np.ndarray]:
    """Least-Squares Monte Carlo (Boogert & de Jong 2008), valued out of sample.

    Backward pass on ``regression_paths``: at each period and inventory level the decision
    maximises immediate cash plus the regressed (cubic in spot over forward) discounted
    continuation value, interpolated linearly in inventory between grid levels, and the
    realised continuation (Longstaff-Schwartz) is carried back. The regression coefficients
    are then applied in a forward pass to the independent ``valuation_paths``. The mean of
    their realised cash is the value of that one trading policy, so the estimate carries no
    in-sample (foresight) bias, and each path value is the cash outcome of that policy.
    Returns the mean and the per-path values of the valuation paths. ``checkpoint`` is called
    before each period of the backward pass.
    """

    n_reg, n_steps = regression_paths.shape
    df_step = math.exp(-discount_rate * dt_years)
    f0 = np.asarray([p.market_price_gbp_mwh for p in periods], dtype=np.float64)
    max_price = float(max(np.max(np.abs(regression_paths)), np.max(np.abs(valuation_paths))))
    levels = grid.size
    level_moves = [
        [float(nxt[0]) for nxt in _candidate_moves(facility, grid, np.asarray([level]))
         if not np.isnan(nxt[0])]
        for level in grid
    ]

    coefficients: list[np.ndarray] = [np.empty(0)] * n_steps
    val_next = _terminal_values(facility, grid, n_reg, max_price)
    tick = checkpoint or _no_checkpoint
    for t in range(n_steps - 1, -1, -1):
        tick()
        spot = regression_paths[:, t]
        disc_next = df_step * val_next
        if t == 0:
            # Every path shares today's price: the conditional mean is the plain mean.
            coeffs = np.zeros((4, levels), dtype=np.float64)
            coeffs[0, :] = np.mean(disc_next, axis=0)
        else:
            coeffs, _, _, _ = np.linalg.lstsq(_basis(spot, f0[t]), disc_next, rcond=None)
        coefficients[t] = coeffs
        regressed = _basis(spot, f0[t]) @ coeffs
        val_curr = np.empty((n_reg, levels), dtype=np.float64)
        for g_idx, level in enumerate(grid):
            here = np.full(n_reg, level)
            best_est = np.full(n_reg, -np.inf)
            best_realised = np.zeros(n_reg)
            for target_level in level_moves[g_idx]:
                cash = _move_cash(facility, here, np.full(n_reg, target_level), spot)
                est = cash + _interp_column(grid, regressed, target_level)
                better = est > best_est
                best_est = np.where(better, est, best_est)
                best_realised = np.where(
                    better, cash + _interp_column(grid, disc_next, target_level), best_realised
                )
            val_curr[:, g_idx] = best_realised
        val_next = val_curr

    n_val = valuation_paths.shape[0]
    inventory = np.full(n_val, facility.initial_inventory_mwh, dtype=np.float64)
    value = np.zeros(n_val, dtype=np.float64)
    discount = 1.0
    terminal = _terminal_values(facility, grid, n_val, max_price)
    for t in range(n_steps):
        spot = valuation_paths[:, t]
        if t == n_steps - 1:
            continuation = df_step * terminal
        else:
            continuation = _basis(spot, f0[t]) @ coefficients[t]
        best_est = np.full(n_val, -np.inf)
        best_next = inventory.copy()
        best_cash = np.zeros(n_val)
        for nxt in _candidate_moves(facility, grid, inventory):
            ok = ~np.isnan(nxt)
            target = np.where(ok, nxt, inventory)
            cash = _move_cash(facility, inventory, target, spot)
            est = np.where(ok, cash + _interp_rows(grid, continuation, target), -np.inf)
            better = est > best_est
            best_est = np.where(better, est, best_est)
            best_next = np.where(better, target, best_next)
            best_cash = np.where(better, cash, best_cash)
        value += discount * best_cash
        inventory = best_next
        discount *= df_step
    # A policy that misses the required end inventory pays for the miss (zero when it lands).
    value += discount * _interp_rows(grid, terminal, inventory)
    return float(np.mean(value)), value


def _run_rolling_intrinsic(
    facility: StorageFacility,
    periods: Sequence[StoragePeriod],
    curves: np.ndarray,
    *,
    dt_years: float,
    discount_rate: float,
    checkpoint: Callable[[], None] | None = None,
) -> tuple[float, np.ndarray]:
    """Rolling Intrinsic valuation: re-optimize remaining horizon with HiGHS LP per step.

    ``checkpoint`` is called before each path (see :func:`value_storage_extrinsic`).
    """

    n_paths, n_steps, _ = curves.shape
    tick = checkpoint or _no_checkpoint
    period_ids = [p.period_id for p in periods]
    dfs = np.array([math.exp(-discount_rate * t * dt_years) for t in range(n_steps)])

    base_res = optimize_storage_dispatch(facility, list(periods), solver="highs")
    if base_res.status != "optimal":
        raise StorageSolveNotOptimal(base_res.status, stage="intrinsic")
    base_hedge = np.array(
        [step.withdrawal_mwh - step.injection_mwh for step in base_res.decisions],
        dtype=np.float64,
    )
    base_locked_pv = float(
        sum(dfs[t] * base_res.decisions[t].cashflow_gbp for t in range(n_steps))
    )
    if n_steps <= 1:
        vals = np.full(n_paths, base_locked_pv, dtype=np.float64)
        return base_locked_pv, vals

    path_values = np.empty(n_paths, dtype=np.float64)
    for p_idx in range(n_paths):
        tick()
        hedge = base_hedge.copy()
        pv = float(
            sum(dfs[t] * hedge[t] * periods[t].market_price_gbp_mwh for t in range(n_steps))
        )
        step0 = base_res.decisions[0]
        inv = step0.ending_inventory_mwh
        pv -= dfs[0] * (
            step0.injection_mwh * facility.injection_cost_gbp_mwh
            + step0.withdrawal_mwh * facility.withdrawal_cost_gbp_mwh
        )

        for m in range(1, n_steps):
            rem_prices = curves[p_idx, m, m:]
            rem_periods = [
                StoragePeriod(
                    period_id=period_ids[m + j], market_price_gbp_mwh=float(rem_prices[j])
                )
                for j in range(n_steps - m)
            ]
            sub_fac = StorageFacility(
                initial_inventory_mwh=inv,
                minimum_inventory_mwh=facility.minimum_inventory_mwh,
                maximum_inventory_mwh=facility.maximum_inventory_mwh,
                maximum_injection_mwh=facility.maximum_injection_mwh,
                maximum_withdrawal_mwh=facility.maximum_withdrawal_mwh,
                injection_efficiency=facility.injection_efficiency,
                withdrawal_efficiency=facility.withdrawal_efficiency,
                injection_cost_gbp_mwh=facility.injection_cost_gbp_mwh,
                withdrawal_cost_gbp_mwh=facility.withdrawal_cost_gbp_mwh,
                terminal_inventory_mwh=facility.terminal_inventory_mwh,
                ratchet_segments=facility.ratchet_segments,
            )
            sub_res = optimize_storage_dispatch(sub_fac, rem_periods, solver="highs")
            if sub_res.status != "optimal" or len(sub_res.decisions) != n_steps - m:
                raise StorageSolveNotOptimal(
                    sub_res.status, stage="rolling_intrinsic", path=p_idx, step=m
                )
            new_hedge = np.array(
                [s.withdrawal_mwh - s.injection_mwh for s in sub_res.decisions],
                dtype=np.float64,
            )
            delta_h = new_hedge - hedge[m:]
            pv += float(np.sum(dfs[m:] * delta_h * rem_prices))
            hedge[m:] = new_hedge

            step_m = sub_res.decisions[0]
            inv = step_m.ending_inventory_mwh
            pv -= dfs[m] * (
                step_m.injection_mwh * facility.injection_cost_gbp_mwh
                + step_m.withdrawal_mwh * facility.withdrawal_cost_gbp_mwh
            )

        path_values[p_idx] = pv

    return float(np.mean(path_values)), path_values


def _no_checkpoint() -> None:
    """The checkpoint of a valuation nobody needs to stop (the live route)."""


def _percentiles(values: np.ndarray) -> tuple[float, float, float]:
    p10, p50, p90 = np.percentile(values, [10.0, 50.0, 90.0])
    return float(p10), float(p50), float(p90)


def _std_error(values: np.ndarray) -> float:
    if values.size < 2:
        return 0.0
    return float(np.std(values, ddof=1) / math.sqrt(values.size))


def _spot_paths(curves: np.ndarray) -> np.ndarray:
    return np.diagonal(curves, axis1=1, axis2=2).copy()


def value_storage_extrinsic(
    facility: StorageFacility,
    periods: Sequence[StoragePeriod],
    *,
    curve_params: TwoFactorCurveParams | None = None,
    lsmc_paths: int = 512,
    rolling_intrinsic_paths: int = 64,
    inventory_grid_points: int = 15,
    seed: int = 42,
    checkpoint: Callable[[], None] | None = None,
) -> StorageExtrinsicResult:
    """Value a storage contract three ways and state which one is the headline.

    * Intrinsic: the HiGHS dispatch on today's curve.
    * Rolling intrinsic (the headline): re-solve with HiGHS on each simulated curve and roll the
      forward hedge; the mean over paths is the value of that tradeable strategy.
    * LSMC (a cross-check): Boogert & de Jong on an inventory grid aligned to the full-rate moves
      where possible, regressed on one path set and valued on another. ``lsmc_converged`` says
      whether it reproduces intrinsic within :data:`LSMC_CONVERGENCE_TOLERANCE` when the
      volatility is zero; when it does not, its value is still reported but should not be used.

    The headline is never the larger of the legs: taking the maximum of noisy Monte Carlo
    estimates biases the value up and hides a leg that has gone wrong (review 2026-12-03,
    finding 2). Each leg carries its own percentiles and standard error.

    ``checkpoint``, when given, is called between units of work (before each rolling-intrinsic
    path and each LSMC period). It returns nothing and changes nothing in the valuation; it may
    raise to stop it. The background run (``application/functional_runs.py``) passes one that
    raises at the run's deadline or when the run is cancelled, so a long valuation stops there
    instead of running to the end. The live route passes none.
    """

    t0 = time.perf_counter()
    if not periods:
        raise ValueError("periods must be non-empty")
    if lsmc_paths < 16 or lsmc_paths > 20_000:
        raise ValueError("lsmc_paths must be between 16 and 20000")
    if rolling_intrinsic_paths < 2 or rolling_intrinsic_paths > 1000:
        raise ValueError("rolling_intrinsic_paths must be between 2 and 1000")
    if inventory_grid_points < 5 or inventory_grid_points > 101:
        raise ValueError("inventory_grid_points must be between 5 and 101")

    params = curve_params or TwoFactorCurveParams()
    initial_curve = [float(p.market_price_gbp_mwh) for p in periods]

    intrinsic_res = optimize_storage_dispatch(facility, list(periods), solver="highs")
    if intrinsic_res.status != "optimal":
        raise StorageSolveNotOptimal(intrinsic_res.status, stage="intrinsic")
    dfs = [math.exp(-params.discount_rate * i * params.dt_years) for i in range(len(periods))]
    intrinsic_pv = float(
        sum(dfs[i] * step.cashflow_gbp for i, step in enumerate(intrinsic_res.decisions))
    )

    delta_hedge = tuple(
        (step.period_id, step.withdrawal_mwh - step.injection_mwh)
        for step in intrinsic_res.decisions
    )

    ri_curves = simulate_two_factor_forward_curves(
        initial_curve, params, n_paths=rolling_intrinsic_paths, seed=seed
    )
    ri_val, ri_path_vals = _run_rolling_intrinsic(
        facility,
        periods,
        ri_curves,
        dt_years=params.dt_years,
        discount_rate=params.discount_rate,
        checkpoint=checkpoint,
    )

    regression_paths = _spot_paths(
        simulate_two_factor_forward_curves(
            initial_curve, params, n_paths=lsmc_paths, seed=seed + _LSMC_REGRESSION_SEED_OFFSET
        )
    )
    valuation_paths = _spot_paths(
        simulate_two_factor_forward_curves(
            initial_curve, params, n_paths=lsmc_paths, seed=seed + _LSMC_VALUATION_SEED_OFFSET
        )
    )
    lsmc_kwargs = {
        "dt_years": params.dt_years,
        "discount_rate": params.discount_rate,
        "checkpoint": checkpoint,
    }
    # Convergence check: with no volatility every path is today's curve, so LSMC must
    # reproduce intrinsic. A grid that cannot hold the dispatch shows up here. An unaligned
    # grid is refined (up to LSMC_ALIGNED_LEVEL_CAP levels) and the first grid that converges,
    # or else the closest, is used; LSMC is flagged as not converged in the second case.
    flat = np.broadcast_to(np.asarray(initial_curve, dtype=np.float64), (2, len(periods))).copy()
    scale = max(abs(intrinsic_pv), 1.0)
    grid, grid_aligned = lsmc_inventory_grid(facility, inventory_grid_points)
    candidates = [grid]
    if not grid_aligned:
        finer = grid
        while 2 * finer.size - 1 <= LSMC_ALIGNED_LEVEL_CAP:
            finer = _refine_grid(finer)
            candidates.append(finer)
        if candidates[-1].size < LSMC_ALIGNED_LEVEL_CAP:
            candidates.append(lsmc_inventory_grid(facility, LSMC_ALIGNED_LEVEL_CAP)[0])
    best_gap = math.inf
    for candidate in candidates:
        zero_vol, _ = _run_lsmc(facility, periods, flat, flat, grid=candidate, **lsmc_kwargs)
        gap = abs(zero_vol - intrinsic_pv)
        if gap < best_gap - 1e-9:
            grid, lsmc_zero_vol, best_gap = candidate, zero_vol, gap
        if gap <= LSMC_CONVERGENCE_TOLERANCE * scale:
            break
    lsmc_converged = best_gap <= LSMC_CONVERGENCE_TOLERANCE * scale
    lsmc_val, lsmc_path_vals = _run_lsmc(
        facility, periods, regression_paths, valuation_paths, grid=grid, **lsmc_kwargs
    )

    total_val = ri_val
    extrinsic = max(0.0, total_val - intrinsic_pv)
    ext_share = (100.0 * extrinsic / total_val) if total_val > 1e-9 else 0.0
    ri_p10, ri_p50, ri_p90 = _percentiles(ri_path_vals)
    lsmc_p10, lsmc_p50, lsmc_p90 = _percentiles(lsmc_path_vals)

    solve_ms = (time.perf_counter() - t0) * 1000.0
    return StorageExtrinsicResult(
        intrinsic_value_gbp=intrinsic_pv,
        rolling_intrinsic_value_gbp=ri_val,
        lsmc_total_value_gbp=lsmc_val,
        extrinsic_rolling_intrinsic_gbp=max(0.0, ri_val - intrinsic_pv),
        extrinsic_lsmc_gbp=max(0.0, lsmc_val - intrinsic_pv),
        extrinsic_value_gbp=extrinsic,
        total_value_gbp=total_val,
        extrinsic_share_pct=ext_share,
        delta_hedge_mwh=delta_hedge,
        path_value_p10_gbp=ri_p10,
        path_value_p50_gbp=ri_p50,
        path_value_p90_gbp=ri_p90,
        lsmc_paths=lsmc_paths,
        rolling_intrinsic_paths=rolling_intrinsic_paths,
        inventory_grid_points=inventory_grid_points,
        solve_ms=solve_ms,
        rolling_intrinsic_p10_gbp=ri_p10,
        rolling_intrinsic_p50_gbp=ri_p50,
        rolling_intrinsic_p90_gbp=ri_p90,
        rolling_intrinsic_std_error_gbp=_std_error(ri_path_vals),
        lsmc_p10_gbp=lsmc_p10,
        lsmc_p50_gbp=lsmc_p50,
        lsmc_p90_gbp=lsmc_p90,
        lsmc_std_error_gbp=_std_error(lsmc_path_vals),
        lsmc_zero_vol_value_gbp=lsmc_zero_vol,
        lsmc_converged=lsmc_converged,
        lsmc_grid_aligned=grid_aligned,
        lsmc_inventory_levels=int(grid.size),
    )
