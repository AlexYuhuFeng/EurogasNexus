# ADR Decision 43: Embedded DuckDB OLAP, Optional Rust Compute Kernel, and Cell-Granular Batched Board Rendering

- **Status:** Accepted
- **Date:** 2026-12-02
- **Decision makers:** Owner (approved Tier 1–Tier 3 performance & quantitative roadmap)
- **Related:** [Decision 42](2026-12-02-highs-lp-and-hotpath-acceleration.md), [DEPENDENCY_LICENSE_REVIEW.md](../../legal/DEPENDENCY_LICENSE_REVIEW.md)

## Context

After moving LP/MILP optimization to HiGHS and introducing institutional risk/valuation models
(Full-Curve FHS-VaR, CVaR 97.5%, 3-factor PCA, Rolling Intrinsic + LSMC storage valuation, and
HiGHS MILP LNG fleet routing), three remaining architectural bottlenecks exist for multi-year
research analytics, compiled numerical inner loops, and high-frequency quote updates in the UI:

1. **Multi-year analytical queries (OLAP) on PostgreSQL**: scanning multi-year daily closes,
   cross-hub spreads, seasonal quantiles, and pairwise rolling correlations directly in Python
   loops or against transactional PostgreSQL tables competes with OLTP writes and incurs Python
   per-row overhead.
2. **Compiled numerical inner loops**: EWMA volatility filtering, partial-sort VaR/CVaR tail
   extraction, and compounded boil-off mass-balance loops benefit from a zero-dependency Rust
   native library while preserving seamless NumPy fallback for pure-Python environments and SDK
   wheels.
3. **High-frequency board re-rendering**: `TraderScreen` previously rebuilt the entire
   `PriceBoard` object graph via `buildBoard(...)` on every SSE quote tick, causing unnecessary
   re-renders of untouched cells and rows.

## Decision

1. **Embedded in-process DuckDB OLAP (`duckdb>=1.2,<2`, MIT)**:
   - Added as a hash-pinned optional `[research]` / `[dev]` dependency (alongside `pyarrow`) with
     zero transitive dependencies. Keeping `duckdb` in the `research`/`dev` extras ensures the
     0-CVE `python:3.11-alpine` runtime and demo containers (`deploy/runtime/Dockerfile.api`,
     `Dockerfile`) install 100% prebuilt `musllinux` wheels (including `highspy` and `numpy`)
     without C++ compilation, while glibc Linux, macOS, Windows, and CI environments run full
     vectorized DuckDB OLAP queries.
   - Runs strictly **in-process** (`:memory:` or read-only Parquet scans) inside
     `src/eurogas_nexus/application/research/duckdb_olap.py`; it is **never** a persistent
     system of record (PostgreSQL/Alembic remains the sole transactional store of record) and
     introduces zero new services, daemons, or network ports (preserving AGENTS.md Rule 5).
   - Provides vectorized SQL analytics over daily closes and Parquet snapshots: cross-hub spread
     summaries (quantiles, z-score, rolling correlation), seasonal Summer-Winter spread
     distributions, and pairwise hub correlation matrices.
2. **Optional zero-dependency Rust compute kernel (`crates/eurogas-compute/`)**:
   - Pure Rust `cdylib` + `rlib` crate (`crate-type = ["cdylib", "rlib"]`) with zero external
     crates, zero `unsafe` in math routines, and a minimal C-ABI (`extern "C"`) exported for
     `ctypes` consumption by `src/eurogas_nexus/compute_kernel.py`.
   - When compiled (`cargo build --release`), Python automatically dispatches EWMA volatility
     filtering, VaR/CVaR tail extraction, and boil-off mass conservation to the native shared
     library; when not compiled (pure-Python CI, SDK wheels, or restricted environments), it
     falls back transparently to bit-equivalent vectorized NumPy.
3. **Cell-granular 100ms batched live rendering in `Desk → Board`**:
   - Adds `clients/web/src/components/traderBoard/useBatchedBoard.ts` with a 100ms coalescing
     window (`BATCH_INTERVAL_MS = 100`), structural cell/row reference sharing
     (`reconcileBoardCells`), and per-cell semantic tick direction tracking (`computeTickDirections`).
   - Wired into `TraderScreen.tsx` so unchanged cells keep exact referential identity across
     SSE bursts.

## Licence & Commercial Clearance

- **`duckdb` 1.5.6**: MIT licence (PEP 639 `licenses/LICENSE` included in wheel), zero
  transitive dependencies, permits proprietary commercial use and redistribution with notice.
  Verified against `scripts/ci/audit_dependencies.py` and
  `scripts/release/collect_python_license_texts.py`.
- **`crates/eurogas-compute`**: first-party repository code with zero external Rust crates.

## Consequences

- Analytical multi-year spread/correlation queries execute in single-digit milliseconds via
  vectorized DuckDB SQL and support zero-copy Parquet snapshots without adding a separate OLAP
  server.
- Native Rust acceleration is opt-in at build/deploy time with zero impact on cross-platform
  Python wheel builds or CI complexity.
- Frontend `Desk → Board` caps live board rebuilds at 10 Hz with structural sharing across
  untouched contract-hub cells.
