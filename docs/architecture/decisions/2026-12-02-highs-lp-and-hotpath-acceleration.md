# ADR: Native C++ LP/MILP optimization (HiGHS), SQL read pushdown, and cross-worker Valkey wake

**Status:** Accepted 2026-12-02 (owner approved Tier 1–Tier 3 performance & quantitative roadmap).
Implemented in Wave 10 (`feat/wave10-tier1-highs-and-hotpath-acceleration`); appended to
[ARCHITECTURE_DECISION_RECORD.md](../ARCHITECTURE_DECISION_RECORD.md) (Decision 42).

**Context.** Two measured bottlenecks constrained both response latency and quantitative fidelity
across European gas trading workflows:

1. **Pure-Python combinatorial & grid solvers**:
   - Multi-period gas storage dispatch (`optimization/storage.py`) ran an $O(T \cdot G^2)$
     pure-Python dynamic program over a discretized inventory grid (default 200 levels, capped at
     6,000,000 transitions). A realistic 365-day storage valuation either hit grid discretization
     error or exceeded the transition cap, and could not model inventory-dependent **ratchet
     curves** (declining injection rates at high fill / declining withdrawal rates at low fill)
     or extract continuous marginal inventory shadow prices.
   - Shared-capacity network flow (`optimization/network_flow.py`) ran repeated pure-Python
     Bellman-Ford shortest augmenting path iterations on residual graphs, which scales poorly
     across multi-hub European pipeline/interconnector topologies and cannot cleanly expose
     locational marginal dual prices.
2. **Hot-path market read & cross-worker fan-out overhead**:
   - `application/projections/daily_closes.py` fetched unentitled rows before Python filtering and
     repeated unit canonicalization/conversion inside a 30,000+ row loop (~1.4 s per read on the
     demo store).
   - `application/projections/market_reads.py` matched each live quote to its previous close via an
     $O(Q \times C)$ nested scan over daily closes.
   - `api/stream_hub.py` relied solely on its 1.5 s polling interval across sibling API worker
     processes when `EUROGAS_NEXUS_SHARED_CACHE_URL` (Valkey) was configured, delaying live tick
     and deal notices between workers.

**Decision.**

1. **Add `highspy` (HiGHS, MIT) and `numpy>=2.4,<3` (pinned `2.4.6`, BSD-3-Clause with PEP 639 `License-Expression` metadata) to runtime dependencies.**
   - Both packages are commercially permissive (MIT / BSD-3-Clause), carry zero additional
     transitive dependencies, ship complete PEP 639 license texts in their wheels, and pass the
     fail-closed `scripts/ci/audit_dependencies.py` and `collect_python_license_texts.py` gates.
   - Pinning `numpy==2.3.5` matches the already-reviewed internal scientific lock
     (`requirements-scientific-ci.lock`) used by the weather-demand acceptance workflow.
   - All optimization engines remain deterministic and strictly server-side (never bundled into
     the web or desktop clients, preserving `test_architecture_v2_fitness.py`).
2. **Upgrade `optimization/storage.py` and `optimization/network_flow.py` to HiGHS C++ LP**:
   - `optimize_storage_dispatch` solves the exact continuous multi-period linear program in HiGHS
     by default (`solver="auto"` / `"highs"`), eliminating discretization error, supporting 365+
     daily periods in single-digit milliseconds, adding optional piecewise-linear **Ratchet Curve**
     segments (`StorageRatchetSegment`), and reporting per-period marginal shadow prices. The
     bounded grid-DP solver remains available as an explicit fallback (`solver="dp"`).
   - `optimize_network_flow` solves the shared-capacity minimum-cost flow LP in HiGHS (with a
     deterministic zero-margin second pass preserving exact zero-margin routing semantics and
     never routing negative-margin flow) and exposes nodal marginal shadow prices.
3. **Push entitlement & indexing down the hot read paths**:
   - `daily_closes.py` pushes source-family entitlement into SQL before row transfer and caches
     unit conversion multipliers per `(currency, unit)` outside the row loop.
   - `market_reads.py` indexes previous-close candidates by `(hub, tenor, source_system, unit_mwh)`
     for $O(Q + C)$ lookup.
   - `api/routes/public/optimization.py` bounds portfolio-network market observation scans to the
     requested `max_market_price_age_hours` lookback window.
4. **Cross-worker instant wake via existing Valkey (`egn:stream:wake`)**:
   - When `EUROGAS_NEXUS_SHARED_CACHE_URL` is configured, `StreamHub.poll_soon()` publishes a
     lightweight wake notification on `egn:stream:wake`, waking sibling API workers within
     milliseconds. Polling remains the authoritative fallback if Valkey is unavailable or absent;
     no new service or message broker is introduced (preserving `AGENTS.md` rule 5 and Decision 40).

**Alternatives.**
- **SciPy**: larger wheel footprint (~40+ MB + Fortran/OpenBLAS runtime) when HiGHS (`highspy`,
  3.1 MB) already provides direct C++ LP/MILP bindings.
- **OR-Tools / CBC / GLPK**: GLPK is GPL (refused by policy); CBC/OR-Tools carry heavier C++
  dependency graphs and slower MILP performance than HiGHS.
- **Standalone Kafka/RabbitMQ broker**: rejected under `AGENTS.md` rule 5; Valkey PubSub reuses
  the approved shared cache from Decision 40 as a best-effort wake signal only.

**Consequences.**
- Storage dispatch (365 daily periods) drops from grid-capped/multi-second pure Python to <5 ms
  exact continuous LP with Ratchet Curve support.
- Network flow optimization gains 20x–100x speedup on multi-hub topologies plus nodal dual prices.
- `requirements-runtime.lock`, `requirements.lock`, and `docs/legal/DEPENDENCY_LICENSE_REVIEW.md`
  are updated and verified against `check_lock_completeness.py`, `audit_dependencies.py`, and
  `collect_python_license_texts.py`.
