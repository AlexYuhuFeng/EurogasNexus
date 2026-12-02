# Engineering Handoff to Claude (Updated 2026-12-02)

> **Active Handoff Status (2026-12-02):** Ready for Claude takeover on next session.
> Current `main` baseline: `4dd8f8ae` + code structure slimming PR #87 (all hosted CI runs green).
> Live Demo Server (Instabox, `0.0.0.0:8080`): deployed on 0-CVE `python:3.11-alpine` with `postgres` untouched and verified end-to-end.

## 1. Completed & Merged on `main` (Waves 8–13 & Hygiene)

| PR | Commit | Scope | Key Files / Highlights |
|---|---|---|---|
| **#78** | `a717e573` | Wave 8: Web Performance & Decomposition | Route code-splitting (-84% entry bundle), `TraderScreen` decomposition |
| **#79** | `6f33358d` | Wave 9: Trading-House RBAC Hardening | `RESEARCHER`, scheduling planning, compliance audit read, strict Risk SoD |
| **#80** | `a7944158` | Wave 10 (Tier 1): HiGHS LP & Hotpaths | Replaced DP/Bellman-Ford with HiGHS LP + ratchet curves (`storage.py`, `network_flow.py`), SQL entitlement pushdown, $O(Q+C)$ close lookup, Valkey PubSub wake (ADR Decision 42) |
| **#81** | `e7aed336` | Wave 11 (Tier 2): Institutional Quant Core | Full-Curve FHS-VaR + CVaR 97.5% + 3-Factor PCA + FX correlation (`curve_var.py`, `position_ladder.py`), Storage Extrinsic Rolling Intrinsic + LSMC (`storage_extrinsic.py`, `POST /api/optimization/storage-extrinsic`), HiGHS MILP LNG Fleet Optimizer + Switching Price frontier (`milp_optimizer.py`, `POST /api/lng/milp/optimize`), Nonlinear Weather-Demand (`nonlinear_demand.py`) |
| **#82** | `af28f01f` | Wave 12 (Tier 3): DuckDB OLAP, Rust Kernel & 100ms Board UI | Embedded DuckDB OLAP (`duckdb_olap.py`), optional zero-dep Rust `cdylib` (`crates/eurogas-compute/`, 13× over NumPy) + `compute_kernel.py`, 100ms cell-granular structurally-shared board (`useBatchedBoard.ts`) (ADR Decision 43) |
| **#83** | `e45c112b` | Wave 13: Unified SDK, Clean-Room ITP & Docs Sync | Pooled `NexusClient` / `AsyncNexusClient` (`packages/python-sdk/src/eurogas_nexus_sdk/client.py`, `_http.py`, `_transport.py`) with ETag 304 cache, jittered `RetryPolicy`, `iter_pages()`, `to_records()`, Wave 11 quant SDK DTOs; clean-room ENTSOG bilateral ITP reconciliation + H/L-Gas corridors + Rolling MAD (`itp_reconciliation.py`); synced API/SDK/Engineering docs & regenerated `docs/sdk/REFERENCE.md` (32 modules, 122 functions, 128 models) |
| **#84** | `9d7b7329` | Docker 0-CVE Alpine Compatibility | Moved `duckdb>=1.2,<2` to `[research]` / `[dev]` optional extras (alongside `pyarrow`) because PyPI publishes no `musllinux` wheel for DuckDB while `highspy==1.16.0` & `numpy==2.4.6` both ship prebuilt `musllinux_1_2` wheels |
| **#85** | `80ba050d` | Live-Discovered SDK Health Wire Fix | Fixed `NexusClient.health.status/live/ready()` to parse flat JSON responses from `/api/health*` |
| **#86** | `4dd8f8ae` | Docs Prune & Claude Handoff | Removed 53 obsolete/unreferenced historical wave prompts, unaccepted `DRAFT-*.md` ADRs, dated reviews, and superseded UAT/acceptance dumps (509 → 456 Markdown files, 0 broken links) |
| **#87** | current | Web Code Structure Slimming | Modularized `api/client.ts` (8,671 → 2,569 lines) into 7 `api/types/*.ts` DTO modules, decomposed `styles/app.css` (8,250 → 10 lines) into 8 cascade-exact `styles/app/*.css` partials, and extracted 4 `mapScene/` hooks (`useIntensityLayers`, `useOverlayBlockers`, `useNetworkBaseLayers`, `useSelectionLayer`) from `GasNetworkMap.tsx` (2,349 → 1,538 lines) |

**Live Instabox Demo Verification (`80ba050d`):**
- `GET /api/health/ready` → `200 OK` (`runtime_db: ok`, `required_tables: ok`), Web SPA `GET /` → `200 OK`
- `NexusClient.health.status/live/ready()` → `ok / ok / ready`
- `NexusClient.market.quotes(hub="TTF")` → 501 records + live ETag `304` cache hit
- `POST /api/optimization/storage-dispatch` → `solver_backend=highs_lp`, `status=optimal`
- `POST /api/optimization/storage-extrinsic` → `126.2 ms` (256 LSMC + 32 RI paths, 8-period delta hedge)
- `POST /api/lng/milp/optimize` → `10.1 ms` (2 cargoes, 2 terminals, 30d, Switching Prices computed in €/MWh & $/MMBtu)

## 2. Prioritized Remaining Backlog for Claude

### P0 — Frontend Integration of Wave 11–13 Quant & Physical Engines
1. **Storage Extrinsic UI (`clients/web/src/components/`)**: Wire `POST /api/optimization/storage-extrinsic` into the Storage Dispatch / Optimization view to display Intrinsic vs Rolling Intrinsic vs LSMC Extrinsic value, P10/P50/P90 distribution, and monthly delta hedge MWh table (then remove `/api/optimization/storage-extrinsic` from `DELIBERATE` in `tests/contract/test_surface_reachability.py`).
2. **LNG MILP & Switching Price Frontier UI (`CargoBoard.tsx` / `CargoStudy.tsx`)**: Wire `POST /api/lng/milp/optimize` to show optimal multi-cargo berth/tank schedules, boil-off balance, and the Switching Price Frontier (€/MWh and USD/MMBtu distance-to-switch) (then remove `/api/lng/milp/optimize` from `DELIBERATE`).
3. **Full-Curve Risk Visuals in `Desk → Book` (`PortfolioWorkspace.tsx`)**: Surface `cvar_975_1d`, `component_cvar_975_by_hub`, `pca_factors` (Level/Slope/Curvature), and `fx_correlation_included` returned by `GET /api/portfolio/position-ladder`.
4. **ENTSOG Bilateral ITP Reconciliation & MAD Flags in Fundamentals/Network**: Wire `src/eurogas_nexus/domain/fundamentals/itp_reconciliation.py` into `application/projections/` and `/api/fundamentals/flows` so the UI surfaces bilateral TSO discrepancy alerts (>5%), H-Gas vs L-Gas toggle, supply-origin corridor rollups, and non-destructive Rolling MAD telemetry anomaly badges.

### P1 — Map Decomposition, Demo Historical Depth & DuckDB Research Endpoint
5. **Finish Remaining `GasNetworkMap.tsx` Polish (`components/mapScene/`)**: `useIntensityLayers`, `useOverlayBlockers`, `useNetworkBaseLayers`, and `useSelectionLayer` are now extracted (2,349 → 1,538 lines); remaining follow-up is extracting the fallback SVG renderer & map label layer if needed, plus tightening initial map load latency.
6. **Seed Multi-Hub Historical Closes on Demo Server**: Seed sufficient multi-hub daily close history in `scripts/demo/` so `GET /api/portfolio/position-ladder` exercises `var_method="fhs_ewma_curve"` (Full-Curve FHS-VaR + CVaR 97.5% + 3-Factor PCA) live on Instabox instead of falling back to `hs_flat_hub`.
7. **Expose DuckDB OLAP Research API (Optional Extra Guarded)**: Add an analytical spread/correlation endpoint backed by `src/eurogas_nexus/application/research/duckdb_olap.py` with clean NumPy fallback (or explicit 503 hint) on Alpine images that do not install `[research]`.
8. **Excel Integration Polish**: Add one-click "Copy Power Query M Snippet" / CSV export with `meta.as_of_utc` & provenance header across `Desk → Board`, `Desk → Book`, and `Desk → Cargo`.

### P2 — Platform Hardening, MCP Identity & Docs Phase 2
9. **Persisted MCP Service Identity (Decision D6 / Finding CA-05)**: If customer-facing read-only MCP is requested in `trial`/`release`, implement persisted scoped service identity before lifting the fail-closed gate in `src/eurogas_nexus/mcp/server.py`.
10. **OpenAPI → TypeScript Client Generation & SDK Typed Coverage**: Generate typed web DTOs from `/openapi.json` and progressively upgrade remaining `dict[str, Any]` returns in `NexusClient` namespaces to strict Pydantic DTOs.
11. **Docs Hygiene Phase 2 (Optional, Owner-Confirmed)**: Remaining ~456 `.md` files include ~100 EN/CN bilingual pairs (`*-CN.md`) and ~65 `docs/operations/` runbooks. Confirm with the owner before consolidating bilingual duplicates or archiving older operational runbooks.

## 3. Critical Repository Guardrails & Operational Gotchas

- **Unit authority AST gate (`tests/unit/test_unit_authority.py`)**: NEVER hardcode `0.29307107` or `29.3071` outside `domain/ontology/quantity.py` / `domain/market/units.py`; always import `UNITS["MMBtu"].in_base`.
- **Domain StrEnum ontology gate (`tests/contract/test_domain_enum_ontology_gate.py`)**: Any new `StrEnum` in `src/eurogas_nexus/domain/` must either live in `domain/ontology/vocabulary.py` or be explicitly registered in `_REVIEWED_DOMAIN_STR_ENUMS`.
- **OpenAPI & Reachability contracts**: Adding any `/api/*` route requires updating `docs/release/RELEASE_READINESS.md` & `docs/release/SECURITY_ACCEPTANCE_EVIDENCE.md` (currently `323 paths / 357 operations` in dev) AND wiring it in `clients/web/src` or `DELIBERATE` in `tests/contract/test_surface_reachability.py`.
- **SDK Reference contract (`tests/contract/test_sdk_reference_current.py`)**: Run `python -I scripts/docs/generate_sdk_reference.py --output docs/sdk/REFERENCE.md` after any SDK change.
- **Config contract (`scripts/ci/check_config_contract.py`)**: Every `os.environ` read in `src/` must be declared in `src/eurogas_nexus/core/config_contract.py` and `.env.example` / `deploy/runtime/env.server.example` regenerated via `scripts/ci/generate_env_template.py`.
- **0-CVE Alpine Docker Rule**: Both `Dockerfile` and `deploy/runtime/Dockerfile.api` pin `python:3.11-alpine`. Only packages with `musllinux` wheels belong in `requirements-runtime.lock`; glibc-only C++ packages (`duckdb`, `pyarrow`) belong in `[project.optional-dependencies] research` & `dev`.
- **Commercial License Rule (`AGENTS.md` Rule 18)**: Strictly zero copyleft (no EUPL-1.2 / GPL / AGPL). Clean-room methodology adoption only (e.g., `ec-jrc/eurogastp` is EUPL-1.2).
- **Instabox Demo Server Redeploy**: ALWAYS run `cd /data/home/eurogas-nexus/deploy/demo && docker compose up -d --no-deps --build demo` — **NEVER touch or recreate `postgres`**.

---

## Historical Research Handoff (2026-11-26)

> **Research record (2026-11-26).** The handoff of branch `research/agentic-decision-architecture`
> (`515f3b9`). Its verdicts are in
> [Commercial-Intelligence-V3/18](Commercial-Intelligence-V3/18_CODEX_ASSESSMENT_REVIEW.md): the
> documents are on this branch; the experiment (`application/agents/decision_research.py`,
> `route_follow_up.py`, the two `scripts/research/` harnesses and `tests/evals/test_decision_research.py`)
> stays on the research branch. Its 23 tests pass against this branch's agent runtime (checked
> 2026-11-26); taking it in would need it moved out of the product package, without the
> `IngestionInvalidationV1` wiring of `opportunities/schedule.py`.

### Codex to Claude handoff (2026-11-26)

**Objective:** Determine where dynamic planning adds value beyond calculations and fixed workflows, and leave an isolated, testable experiment for independent review.

**Branch:** `research/agentic-decision-architecture`, from latest fetched `origin/main` at `6d21b898661d6466418b3aaeab505a7bc4fb4013`. A separate worktree protected the prior innovation worktree. No LNG or architecture development branch was used as a dependency. The approved local DeepSeek harness was unavailable, so Codex implemented the offline experiment directly.

**Commits:** `a3d45afad2f9dff4f454f8145a979cade04b75ad` contains the experimental code, harness and tests. The documentation commit contains this handoff. Resolve that commit by running `git log -1 --format=%H -- docs/engineering/CODEX_TO_CLAUDE_HANDOFF.md`.

| Files | Review |
| --- | --- |
| `src/eurogas_nexus/application/agents/decision_research.py` | Strict synthetic route study, cost-only or route investigation dispatch, versioned evidence and time gates, invocation of two existing read-only deterministic capabilities, denial/refusal trace. |
| `scripts/research/benchmark_decision_research.py`, `tests/evals/test_decision_research.py` | Reusable synthetic fixture, A/B harness, refusal, parity, authorisation and failure checks. |
| [Architecture review](../research/AGENTISATION_ARCHITECTURE_REVIEW.md), [Proposal](../architecture/AGENTIC_DECISION_ARCHITECTURE_PROPOSAL.md), [ADR](../architecture/decisions/2026-11-25-governed-agent-research-boundary.md), [Evaluation](../research/AGENTISATION_EVALUATION_RESULTS.md) | Evidence for conclusions, integration proposal and measured limitations. |

**Interface and operations impact:** No public interface amendments. The research module is unwired. No migration, new dependency, production configuration, permission changes, API registration or MCP export. No provider or execution path. The runtime preserves its own capability permissions and the wrapper kept all results synthetic and indicative.

**Validation:** 208 focused tests passed, including 15 new cases. A/B returned the same 1.30 EUR/MWh and scenario feasibility. Direct p50 18.09 µs, governed p50 92.34 µs. Model value and costs are unmeasured. The date/time and conflict checks consume fixture metadata, and do not certify provenance or discover source conflicts. The scenario assessment does not verify current rights, cash or actual portfolio allocation.

**Selective integration:** Consider adopting the architecture review, ADR boundaries and evaluation criteria. Leave the offline module and fixture harness experimental. Establish canonical data sourcing, scoped identity and user-authorised analytical paths before using a similar workflow live. Defer one-agent-per-cargo design, tick-path LLMs, orchestration replacement, and customer MCP exposure. Resolve missing-identity behavior and proof-of-approval separately before broadening commercial workflows.

**LNG coordination:** Retain the ongoing LNG programme's portfolio snapshot, shared-resource constraints, rights and capacity models. Integrate through a future read-only adapter around its existing service after that interface stabilises. No observed code overlap beyond relying on the existing agent runtime and route domain services.

**Review and rollback:** Compare the branch to the base SHA and run the evaluation commands. Inspect worktrees with `git worktree list`. If approved, cherry-pick the documentation or extract the evidence policy independently. The code commit can be reverted independently after integration. It carries no stored state.


**Foundational follow-up:** The typed v1 invalidation contract and scheduler consumer
are in `src/eurogas_nexus/streaming/contracts.py` and
`src/eurogas_nexus/application/opportunities/schedule.py`, with JSON fixtures in
`tests/contract/test_ingestion_invalidation_contract.py`. Review this separately
from the research module. It preserves existing debounce and database shape.
The lifecycle proposal records licensing, upgrade and rollback considerations
for each infrastructure candidate. No new optional deployment profile is proposed.
Review `git log --oneline origin/main..HEAD` for the foundational follow-up SHA.

## Follow-up planner component

`application/agents/route_follow_up.py` implements one optional plan choice after
a baseline route investigation. The caller supplies one to three complete
synthetic scenarios using a shared cutoff. The provider receives generated IDs,
purpose enums and baseline status codes. Its reply can select one ID. The chosen
scenario runs through the same runtime, authority checks and evidence gates.
A disabled or unavailable provider, out-of-range ID or malformed reply takes
the first alternative in the caller's fixed order. A blocked baseline ends
the investigation. The existing approved adapter enforces the installation
profile and is called with a 64-token output cap and a three-second HTTP
timeout. Planner latency and branch status appear in the result.

Run the fixed workflow locally with
`python -m scripts.research.benchmark_decision_research --follow-up`.
On a permitted installation, append `--provider` to compare the single-choice
model path on the identical synthetic scenario. The harness prompts for an
approved key. Tests cover controlled responses, timeout, malformed/overreaching
replies and permission denial. Live provider usefulness and commercial
validation remain unmeasured. Keep the component offline during review.

## Live model evidence

The follow-up planner has now run against two local Qwen models through the
actual HTTP adapter. Both matched fixed-order selection at 3 of 9 feasible
cases. The fixture-specific deterministic purpose rule found 9 of 9. The
models added seconds of latency, and the larger one also hit timeouts.
Retain the evidence gates and optional research harness. Leave model-based
routing disabled unless a held-out evaluation establishes incremental value.
[Protocol, results and raw case data](../research/ROUTE_FOLLOW_UP_LIVE_MODEL_EVALUATION.md)
