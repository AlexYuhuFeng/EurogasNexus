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
   Backward dynamic programming over an inventory grid with cubic polynomial basis
   regression of continuation values across simulated spot paths, honoring variable
   costs, fuel loss, and inventory-dependent ratchet curves without foresight bias.

Pure domain analytics: no DB, no HTTP, advisory only.
"""

from __future__ import annotations

import math
import time
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np

from eurogas_nexus.optimization.storage import (
    StorageFacility,
    StoragePeriod,
    optimize_storage_dispatch,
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


@dataclass(frozen=True)
class StorageExtrinsicResult:
    """Intrinsic, Rolling Intrinsic, and LSMC extrinsic storage valuation."""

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
    method: str = "highs_rolling_intrinsic_and_lsmc_v1"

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


def _run_lsmc(
    facility: StorageFacility,
    periods: Sequence[StoragePeriod],
    spot_paths: np.ndarray,
    *,
    dt_years: float,
    discount_rate: float,
    grid_points: int = 15,
) -> tuple[float, np.ndarray]:
    """Boogert & de Jong (2008) Least-Squares Monte Carlo backward induction."""

    n_paths, n_steps = spot_paths.shape
    grid = np.linspace(facility.minimum_inventory_mwh, facility.maximum_inventory_mwh, grid_points)
    df_step = math.exp(-discount_rate * dt_years)
    f0 = np.asarray([p.market_price_gbp_mwh for p in periods], dtype=np.float64)

    # Precompute feasible grid-to-grid transitions at each inventory state (honoring ratchets
    # and matching optimization/storage.py efficiency conventions exactly).
    # Each entry for state g is (next_g, market_net_sell_mwh, fixed_cost_gbp).
    transitions: list[list[tuple[int, float, float]]] = []
    eta_inj = facility.injection_efficiency
    eta_wd = facility.withdrawal_efficiency

    for g_idx, inv in enumerate(grid):
        inj_cap, wdr_cap = _ratchet_caps_at_inventory(facility, float(inv))
        row: list[tuple[int, float, float]] = []
        for next_g, next_inv in enumerate(grid):
            delta = float(next_inv - inv)
            if delta > 1e-9:
                u_mwh = delta / eta_inj
                if u_mwh <= inj_cap + 1e-6:
                    # Cashflow = -(P + injection_cost) * u_mwh
                    row.append((next_g, -u_mwh, facility.injection_cost_gbp_mwh * u_mwh))
            elif delta < -1e-9:
                w_mwh = (-delta) * eta_wd
                if w_mwh <= wdr_cap + 1e-6:
                    # Cashflow = +(P - withdrawal_cost) * w_mwh
                    row.append((next_g, w_mwh, facility.withdrawal_cost_gbp_mwh * w_mwh))
            else:
                row.append((next_g, 0.0, 0.0))
        if not row:
            row.append((g_idx, 0.0, 0.0))
        transitions.append(row)

    # Terminal value matrix at t = N (paths, grid_points).
    val_next = np.zeros((n_paths, grid_points), dtype=np.float64)
    if facility.terminal_inventory_mwh is not None:
        max_p = float(np.max(spot_paths))
        step_size = float(grid[1] - grid[0]) if grid_points > 1 else 0.0
        tol = max(1e-6, 0.51 * step_size)
        penalty = max(1e6, max_p * facility.maximum_inventory_mwh * 10.0)
        for g_idx, inv in enumerate(grid):
            if abs(inv - facility.terminal_inventory_mwh) > tol:
                val_next[:, g_idx] = -penalty

    # Backward induction t = N-1 ... 0.
    for t in range(n_steps - 1, -1, -1):
        s_t = spot_paths[:, t]
        x = s_t / max(1e-6, f0[t])
        basis = np.column_stack([np.ones(n_paths), x, x * x, x * x * x])

        disc_next = df_step * val_next
        if t == 0:
            regressed = np.broadcast_to(
                np.mean(disc_next, axis=0, keepdims=True), (n_paths, grid_points)
            ).copy()
        else:
            coeffs, _, _, _ = np.linalg.lstsq(basis, disc_next, rcond=None)
            regressed = basis @ coeffs

        val_curr = np.empty((n_paths, grid_points), dtype=np.float64)
        for g_idx in range(grid_points):
            opts = transitions[g_idx]
            best_est = np.full(n_paths, -np.inf, dtype=np.float64)
            best_realized = np.zeros(n_paths, dtype=np.float64)
            for next_g, net_sell_mwh, fixed_cost in opts:
                imm = net_sell_mwh * s_t - fixed_cost
                est_total = imm + regressed[:, next_g]
                better = est_total > best_est
                if np.any(better):
                    best_est = np.where(better, est_total, best_est)
                    realized_total = imm + disc_next[:, next_g]
                    best_realized = np.where(better, realized_total, best_realized)
            val_curr[:, g_idx] = best_realized
        val_next = val_curr

    init_inv = facility.initial_inventory_mwh
    if init_inv <= grid[0]:
        path_vals = val_next[:, 0]
    elif init_inv >= grid[-1]:
        path_vals = val_next[:, -1]
    else:
        hi = int(np.searchsorted(grid, init_inv))
        lo = hi - 1
        w = (init_inv - grid[lo]) / max(1e-12, grid[hi] - grid[lo])
        path_vals = (1.0 - w) * val_next[:, lo] + w * val_next[:, hi]

    return float(np.mean(path_vals)), path_vals


def _run_rolling_intrinsic(
    facility: StorageFacility,
    periods: Sequence[StoragePeriod],
    curves: np.ndarray,
    *,
    dt_years: float,
    discount_rate: float,
) -> tuple[float, np.ndarray]:
    """Rolling Intrinsic valuation: re-optimize remaining horizon with HiGHS LP per step."""

    n_paths, n_steps, _ = curves.shape
    period_ids = [p.period_id for p in periods]
    dfs = np.array([math.exp(-discount_rate * t * dt_years) for t in range(n_steps)])

    base_res = optimize_storage_dispatch(facility, list(periods), solver="highs")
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


def value_storage_extrinsic(
    facility: StorageFacility,
    periods: Sequence[StoragePeriod],
    *,
    curve_params: TwoFactorCurveParams | None = None,
    lsmc_paths: int = 512,
    rolling_intrinsic_paths: int = 64,
    inventory_grid_points: int = 15,
    seed: int = 42,
) -> StorageExtrinsicResult:
    """Compute Intrinsic, Rolling Intrinsic (HiGHS LP), and LSMC extrinsic storage value."""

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
        raise ValueError(f"storage facility dispatch infeasible: {intrinsic_res.status}")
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
    )

    lsmc_curves = simulate_two_factor_forward_curves(
        initial_curve, params, n_paths=lsmc_paths, seed=seed + 1009
    )
    spot_paths = np.diagonal(lsmc_curves, axis1=1, axis2=2).copy()
    lsmc_val, lsmc_path_vals = _run_lsmc(
        facility,
        periods,
        spot_paths,
        dt_years=params.dt_years,
        discount_rate=params.discount_rate,
        grid_points=inventory_grid_points,
    )

    ext_ri = max(0.0, ri_val - intrinsic_pv)
    ext_lsmc = max(0.0, lsmc_val - intrinsic_pv)
    total_val = max(intrinsic_pv, ri_val, lsmc_val)
    extrinsic = max(0.0, total_val - intrinsic_pv)
    ext_share = (100.0 * extrinsic / total_val) if total_val > 1e-9 else 0.0

    p10, p50, p90 = np.percentile(lsmc_path_vals, [10.0, 50.0, 90.0])
    if ri_val > lsmc_val:
        p10, p50, p90 = np.percentile(ri_path_vals, [10.0, 50.0, 90.0])

    solve_ms = (time.perf_counter() - t0) * 1000.0
    return StorageExtrinsicResult(
        intrinsic_value_gbp=intrinsic_pv,
        rolling_intrinsic_value_gbp=ri_val,
        lsmc_total_value_gbp=lsmc_val,
        extrinsic_rolling_intrinsic_gbp=ext_ri,
        extrinsic_lsmc_gbp=ext_lsmc,
        extrinsic_value_gbp=extrinsic,
        total_value_gbp=total_val,
        extrinsic_share_pct=ext_share,
        delta_hedge_mwh=delta_hedge,
        path_value_p10_gbp=float(p10),
        path_value_p50_gbp=float(p50),
        path_value_p90_gbp=float(p90),
        lsmc_paths=lsmc_paths,
        rolling_intrinsic_paths=rolling_intrinsic_paths,
        inventory_grid_points=inventory_grid_points,
        solve_ms=solve_ms,
    )
