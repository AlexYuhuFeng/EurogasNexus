# Server, architecture, SDK and API review at `229bdfe` (2026-12-03)

Scope: the backend, API, SDK and their build and operation, with emphasis on the 47 commits
`ae99d3f..229bdfe` (PRs #69 to #88). Read-only review: nothing in the repository was edited,
committed or pushed. Everything I ran used a scratch venv (Python 3.13; CI runs 3.11), a scratch
PostgreSQL 16 cluster and scratch build folders.

The owner's three steers during the review are applied throughout: (1) keep the mathematical and
performance work and judge it on correctness, measured benefit, supportability and honest
fallbacks; (2) back-end work defaults to KEEP and is to be tested harder than it was; (3) no
"remove" without testing the thing and understanding why it was built. The verdict scale is
therefore: **keep as is / keep and fix / keep but make the fallback explicit / keep, wire or
park** (built, correct, not yet reachable from a screen). Nothing below is recommended for
deletion except the confidentiality items in section 4, and those only by renaming.

Terms used: *wired* = reachable from a screen a trader uses; *DELIBERATE* = the allow-list in
`tests/contract/test_surface_reachability.py` of API routes no screen calls on purpose; *oracle* =
an independent implementation used in tests to check another one.

---

## 0. The five most important findings

1. **A real defect in the new HiGHS storage optimiser: at a negative price it injects and
   withdraws in the same period to "earn" money by burning gas through the efficiency losses.**
   Facility 2 MWh in store, 50 % efficiencies, one period at -100: HiGHS returns objective
   +150 with injection 2.0 and withdrawal 0.5 in the same period; the old DP returns 0 (do
   nothing). The research branch `origin/research/highs-storage-oracle` (commit `009a0d0`) has a
   test for exactly this case (`test_no_simultaneous_cycling_at_negative_price`) that was never
   merged. Negative prices are rare at gas hubs but have occurred within-day; the optimiser is
   reachable from Book/Decision optimisation assessments (`POST /api/optimization/storage-dispatch`).
   **Keep and fix** (section 1.1). Everything else in the HiGHS replacement checks out and is a
   clear improvement: on a 365-day case HiGHS solves in 5 ms against 1,074 ms for the DP, with a
   higher (continuous, not grid-limited) value, and it fixes open issue #63 (a feasible target
   reported infeasible on the default grid).

2. **The storage extrinsic engine reports `max(intrinsic, rolling intrinsic, LSMC)` and silently
   picks the percentiles of whichever won; its LSMC leg is wrong by about 29 % on a simple
   case.** With zero volatility (where every method must equal intrinsic) intrinsic = rolling
   intrinsic = 2,173.16 but LSMC = 1,547.35; with volatility LSMC = 1,614 < intrinsic. The
   15-point inventory grid cannot represent the 100 MWh/period rate on a 1,000 MWh store; the
   `max()` hides it, and taking the maximum of noisy Monte Carlo estimates also biases the total
   up. The test for zero volatility checks only the rolling-intrinsic leg. **Keep and fix**
   (section 1.2). Route only; no screen.

3. **Two new money paths duplicate older ones and already disagree.** (a) The ENTSOG entry
   tariff auto-fetch added to the LNG cargo engine (`lng_cargo_economics._convert_tso_tariff_to_per_mwh`,
   line 474) re-implements `domain/route_cost/tariff_units.per_mwh`; for a quarterly capacity
   tariff they differ by 1.4 % (4.5662 versus 4.6296 EUR/MWh for 10 EUR/(kWh/h)/q in Q1 2027:
   91.25 fixed days versus the actual 90). (b) DES formula pricing (`slope x benchmark +
   premium`) now exists twice with different input conventions: the netback engine
   (`lng_cargo_netback.des_per_mwh`) takes the premium in its quoted unit (USD/MMBtu) and
   converts; the regas auction desk (`domain/lng/regas_auction.CargoTerms`) takes the constant
   and the index in the *index hub's currency per MWh*, so "120 % HH + 4.50 USD/MMBtu" must be
   typed as constant 15.3546 and HH as USD/MWh. A trader who types HH as 4.20 (its native
   USD/MMBtu) gets a cargo price 3.4 times too low on the index leg, with no warning. **Keep and
   fix**: one converter, one formula engine (section 3a).

4. **Most of the new quantitative engines are correct but not reachable, and one is not even
   called by its own route.** Full-curve FHS VaR/CVaR/PCA (`domain/risk/curve_var.py`) is never
   invoked in production: `api/routes/public/portfolio.py:229` calls `ladder_report` without
   `daily_closes_by_hub_tenor`, so the handoff's "falls back to `hs_flat_hub`" is inaccurate: the
   curve method is never attempted. `nonlinear_demand.py`, `itp_reconciliation.py`,
   `duckdb_olap.py` and `compute_kernel.py` have no caller in `src/` at all. The Rust kernel is
   never built by CI or the images, so its parity test compares NumPy with NumPy. I built it:
   parity holds to 1.3e-15 and it is 23x faster than NumPy on EWMA (0.05 ms versus 1.2 ms), but
   the expensive part of a curve VaR is elsewhere (below). **Keep, wire or park; fix the tests
   that assert less than their names say.**

5. **Confidentiality: the desk's ETRM brand is named in the public repository** in 6 tracked
   files (`docs/research/TRADER_INTEGRATION_PILOT.md` lines 3, 5, 6, 9, 10, 41 name the vendor
   and product; `examples/integrations/<etrm pilot folder>/*` (4 files); `tests/api/test_deal_capture_api.py`
   lines 453-474), and in git history since `1a43746` (PR #73). The handoff also names the demo
   hosting provider and a server path. Rename to a neutral "etrm_pilot", and decide with the
   owner whether history needs rewriting (section 4).

Also urgent, not from the 47 commits: **`main`'s next CI run will be red.**
`tests/api/test_regas_auction_api.py:147` asserts that an offer fixed to expire at
2026-12-02 18:00 UTC has not expired (fails on Python 3.11 and 3.13 today). Rule 16 says to fix
it before new work. Full results in section T.

Also important, measured: **multithreaded NumPy BLAS collapses under load on a 4-core box**. The
same 519x90 SVD took 3-4 ms single-threaded and 200-1,936 ms with 4 BLAS threads while the test
suite was running. Nothing in `deploy/`, `Dockerfile` or `src/` sets `OPENBLAS_NUM_THREADS`; on
the desk's one PC (API threads, scheduler, PostgreSQL) a risk read could stall for seconds. Set
`OPENBLAS_NUM_THREADS=1` (and `OMP_NUM_THREADS=1`) in the small-desk compose and declare it in
`core/config_contract.py`.

---

## Verdict table

| Item (PR) | Rationale held up? | Wired to a screen? | Verdict |
|---|---|---|---|
| HiGHS LP storage and network flow (#80) | Yes (issue #63 reproduced and fixed; 5 ms vs 1,074 ms) | Yes (optimisation assessment) | **Keep and fix**: negative-price cycling; merge oracle cases; show solver |
| Storage extrinsic RI + LSMC (#81) | Yes in principle | No (DELIBERATE) | **Keep and fix**: LSMC grid; no silent max(); currency-neutral names; job or cap |
| LNG MILP and switching prices (#81) | Yes (exact vs capped enumeration; hand check passed) | No (DELIBERATE) | **Keep, park**; inputs from the valuation reader before wiring |
| Full-curve FHS VaR / CVaR / PCA (#81) | Yes (removes the calendar-spread refusal) | No (route never passes tenor closes) | **Keep and wire**; show `var_method`; back-test |
| Nonlinear weather demand (#81) | Plausible, untested on real data | No | **Keep, park**; evaluate on public data |
| Embedded DuckDB (#82, #84) | No measured need recorded; in-memory, not a datastore | No | **Keep, park** (research extra) |
| Rust compute kernel (#82) | Faster (23x on EWMA) but on a path that is about 1 ms; not built anywhere | No | **Keep, park**; build in CI and ship prebuilt if ever wired |
| 100 ms batched board (#82) | Yes | Yes | **Keep as is** |
| SQL push-down, close index, tariff cache, warm-view ordering (#66, #70, #71, #80) | Yes (502s and 1.4 s reads) | Yes | **Keep**; add entitlement-equivalence test; fix duplicate tariff converter |
| Valkey pub/sub wake (#80) | Yes for several processes | Inert on the small desk | **Keep, park** |
| Unified SDK client (#83, #85) | Yes | n/a | **Keep and fix**: add desk namespace; remove test hooks from `_http.py` |
| ITP reconciliation (#83) | Yes | No | **Keep and fix** gas-day hour, then wire |
| RBAC roles (#79) | Yes | Yes | **Keep as is** |
| Teams card, Excel pane, ETRM pilot (#73) | Yes | Pilot via deal import | **Keep and rename** (confidentiality) |
| Cargo what-if, DES index pricing, forward-selling costs (#70-#72) | Yes | Yes (Desk → Cargoes) | **Keep and fix**: one formula engine with the regas desk |
| Security hardening (#69 commits) | Yes | Yes | **Keep**; verify publication hosts |
| Docs prune (#86) | Mostly | n/a | **Keep**; restore the money and versioned-deals drafts to an archive folder |

## 1. What was added: rationale, tests, correctness, measured benefit, verdict

Method for each item: the stated rationale (PR body, ADR, issue thread), whether the evidence
supports it, what I ran, and the verdict. Licences: `highspy` 1.16.0 MIT (wheel metadata
`License-Expression: MIT`); `numpy` 2.4.6/2.5.5 BSD-3-Clause; `duckdb` 1.5.6 MIT (research and
dev extras only); the Rust crate is first-party MIT with zero crates. Both the `highspy` and
`numpy` musllinux wheels exist for CPython 3.11 (downloaded and inspected). They bundle
`libstdc++`, `libgcc_s`, `libgfortran` (GPL-3 with the GCC Runtime Library Exception) and
`libquadmath` (LGPL-2.1) as shared libraries. These permit proprietary use, but
`docs/legal/DEPENDENCY_LICENSE_REVIEW.md` (line 135) does not record them: add them. No new npm
or Tauri dependency was added in the range.

### 1.1 HiGHS LP for storage dispatch and network flow (PR #80, ADR Decision 42)

- **Rationale:** the grid DP had discretisation error, a transition cap, no ratchets and no shadow
  prices; issue #63 showed a feasible target reported infeasible on the default grid. Supported:
  I reproduced #63's case; HiGHS now returns optimal, -150, (3,3) MWh as the issue expects.
- **Measured:** 60 days HiGHS 15 ms versus DP (10 MWh grid) 150 ms, value 5,787 versus 5,479;
  365 days HiGHS 5 ms versus DP 1,074 ms, value 12,601 versus 12,523. The claim "<10 ms for 365
  days" holds.
- **Oracles:** the hand-written solvers were kept as fallbacks and test oracles
  (`tests/optimization/test_wave10_highs_and_hotpaths.py`: `test_storage_highs_beats_coarsely_discretized_dp`,
  `test_network_flow_highs_matches_bellman_ford_across_random_topologies`), as the deleted draft
  ADR `DRAFT-numerical-stack.md` had asked. Good.
- **Defect:** simultaneous injection and withdrawal at negative prices (finding 1). This is a
  regression of an existing rule: the DP chooses one net inventory move per period, and the
  oracle branch's note (`docs/research/HIGHS_STORAGE_ORACLE.md` at `009a0d0`) says its
  "per-period binary mode preserves the existing rule that a dispatch can only inject or
  withdraw". Cause: the LP has independent `inj` and `wd` variables with efficiencies below 1
  and no exclusion. Fix: forbid
  it (a binary per period, which turns the LP into a small MILP HiGHS solves easily, or a
  constraint only when the period price is negative), and port the three oracle-branch cases as
  tests against `optimize_storage_dispatch` (not against SciPy, which is not a dependency).
- **The oracle branch** `origin/research/highs-storage-oracle` (base `8e93804`, PR #69's merge)
  holds six commits: `009a0d0` a SciPy-`milp` (HiGHS) storage model with a per-period binary,
  its comparison script and three tests; `27359bc` and `c2374d9` offline quote replay with
  Arrow/Parquet and DuckDB; `02cdaa5` an offline Joule listing draft; `ba22141` and `b39a81d`
  the Excel pane and ETRM pilot already cherry-picked by PR #73. Merge the storage oracle's
  three test cases (rewritten against `highspy` or with SciPy in the dev extra only), because
  they catch the defect below. Leave the replay and Joule experiments on the branch.
- **Fallbacks:** `solver="auto"` silently uses the DP if `highspy` is missing; the result carries
  `solver_backend`, but no screen shows it (`grep solver_backend clients/web/src` outside types:
  nothing). `highspy` is in the runtime lock, so this only bites a platform without a wheel.
  Show "solver: HiGHS / grid" in the assessment's method note.
- **Log noise:** constructing `highspy.Highs()` prints a two-line banner to stdout before
  `output_flag` is set (seen on every new process). Harmless; route to the logger or ignore.
- **No solve time limit** is set on any HiGHS model (`setOptionValue` sets only `output_flag`).
- **Verdict: keep and fix** (the negative-price cycling; add the oracle cases; show the backend).

### 1.2 Storage extrinsic: rolling intrinsic and LSMC (PR #81)

- **Rationale:** static intrinsic misses optionality value. Valid in general; this desk holds no
  storage capacity in the plan (storage appears on the board as fundamentals), so the user value
  depends on whether the desk books storage.
- **Measured:** 12 months, 256 LSMC and 32 RI paths: 139-153 ms (handoff: 126 ms; consistent).
  60 periods, 32 RI paths: 2.5 s, so the route's maximum (60 periods, 256 RI paths, 4,096 LSMC
  paths) is about 20 s in a request thread.
- **Correct as far as checked:** the two-factor simulator is a martingale (test passes); RI equals
  intrinsic at zero volatility (checked). **Wrong:** LSMC below intrinsic (finding 2); total =
  `max(intrinsic, RI, LSMC)` and the P10/P50/P90 switch to whichever leg is larger
  (`storage_extrinsic.py` lines 458-466) without saying so in `method`; LSMC regression and
  valuation use the same paths (small in-sample bias). All money fields are `*_gbp` names even
  when prices are EUR: the V3 plan (section 5) set out to remove `_gbp` names.
- **Verdict: keep and fix**: make the LSMC grid include every reachable inventory level (or report
  LSMC only when it converges to intrinsic at zero volatility), report each leg with its own
  percentiles and state which one is the headline, rename to currency-neutral fields, and run it
  as a background job or cap the inputs to a few seconds. Route only (DELIBERATE).

### 1.3 HiGHS MILP for LNG fleet and switching prices (PR #81)

- **Rationale:** replace Cartesian enumeration capped at 256 combinations with an exact MILP.
- **Measured and checked:** the test case solves in 25-49 ms (handoff: 10 ms on a quieter
  machine); 12 cargoes x 6 terminals x 3 speeds x 60 days: 0.06 s. A hand check (one cargo, two
  terminals, 0.1 %/day boil-off, 10 versus 12 voyage days) chose the right terminal with the
  delivered energy and margin I computed by hand (988,065.8 MWh, terminal B).
- **Concerns:** every input is typed into the request: hub prices in EUR/MWh for every terminal
  (NBP included, against rule 17's native units), `eur_usd_fx` defaults to a fixed 1.08, and
  demurrage defaults to 85,000 EUR/day (`api/routes/public/lng.py` 1060-1118). That breaks rule 19
  ("live by default"; the result must say which inputs were typed). The desk does not trade
  cargo fleets (small-desk plan section 1: "regasification but no cargo trading"; LNG cargo
  economics is parked in section 6).
- **Verdict: keep, park** (route only), and before wiring: take hub prices and FX from the
  valuation reader with their classes, as the regas desk does.

### 1.4 Full-curve FHS VaR, CVaR 97.5 %, component ES and 3-factor PCA (PR #81)

- **Rationale:** flat-hub VaR refuses a book with offsetting months (`VAR_OFFSETTING_MONTHS`),
  which is exactly a calendar-spread book. Valid and important for a desk that trades spreads.
- **Checked:** with one tenor and no EWMA it reproduces the existing `historical_var` and my hand
  quantile exactly (1,746.10, 285 observations); a perfect calendar spread gives VaR 0; fewer
  than 250 observations returns `None`; EWMA filtering uses only past variances (no look-ahead:
  `variances[idx+1]` is built from `sq[idx]` and `sigma_t = variances[:T]`). The Euler component
  CVaR sums to the portfolio CVaR (tested).
- **Not wired:** `portfolio.py:229` never passes tenor closes, so production always runs
  `hs_flat_hub`. The flat path now also returns `var_99_1d`, `cvar_975_1d` and `var_method`, which
  no screen shows. Performance: 90 tenors x 520 days took 1.6-2.1 s, and 1.45 s of it was one SVD
  slowed by BLAS thread contention (3 ms single-threaded): the Rust kernel accelerates the EWMA
  step (about 1 ms) but not this.
- **Fallback to make explicit:** once wired, the number on the Position screen changes method
  (flat-hub HS to FHS full-curve). Show `var_method` beside the figure, keep the flat figure
  available for comparison during a transition, and add the method to the daily pack.
- **Verdict: keep and wire** (it removes a real refusal); fix BLAS threads; add a back-test
  (exceptions count) before the number is relied on.

### 1.5 Nonlinear weather demand (PR #81)

- **Rationale:** HDD-linear models miss cold-snap kinks and gas-for-power in low wind.
  Reasonable.
- **Test asserts less than its name:** `test_nonlinear_weather_demand_beats_linear_hdd_on_cold_snap_and_dunkelflaute`
  generates data from exactly the model's own hinge form (knots 18, 5, 0 °C and a residual-load
  term), so "beats linear by 40 %" is guaranteed. No caller in `src/`.
- **Verdict: keep, park**; before wiring, evaluate on the shipped public series
  (`reference_data/nwe_hdd_eurostat.json` with ENTSOG demand) against the frozen
  `weather-calendar-ridge/v1`.

### 1.6 Embedded DuckDB (PR #82, #84, ADR Decision 43)

- **Rationale:** multi-year spread and correlation queries without loading PostgreSQL. In-memory
  only (`duckdb.connect(":memory:")`), no file store, so it is not a second datastore under rule
  5. Decision record exists (`docs/architecture/decisions/2026-12-02-duckdb-olap-rust-compute-and-cell-ui.md`,
  "Accepted", owner approval stated); no measured need is recorded (no timing of the PostgreSQL
  query it would replace). The deleted `DRAFT-numerical-stack.md` had put DuckDB in the research
  extra "not in the request path", which is where it sits.
- **Absent component:** on the Alpine images it is not installed; the class raises a clear
  `RuntimeError`. Nothing calls it. PR #84's statement that PyPI has no musllinux DuckDB wheel is
  true for 1.5.6 but not for 1.1-1.3 (pip lists musllinux wheels up to 1.3.2).
- **Verdict: keep, park.** If wired, expose it through one research route with the 503 hint the
  handoff proposes.

### 1.7 Optional Rust compute kernel (PR #82, ADR Decision 43)

- **Rationale:** native inner loops for EWMA, tail extraction and boil-off. The ADR claims 13x.
- **Measured:** I built it (`cargo build --release` into a scratch target; 0.24 s, zero crates):
  EWMA 500x24 is 0.052 ms versus 1.205 ms in NumPy (23x); tail metrics and boil-off match NumPy to
  1e-11 or better; EWMA matches `curve_var.ewma_scale_matrix` to 1.3e-15.
- **Supportability:** not built by CI, `Dockerfile` or `deploy/runtime/Dockerfile.api`; no
  committed `Cargo.lock`; it would need a Rust toolchain on site or a prebuilt artefact.
  `EUROGAS_COMPUTE_LIB` (declared in the config contract) loads any shared library path via
  `ctypes`: an operator-only setting, but it is code loading and should be documented as such.
  Absent, it falls back to NumPy with identical numbers, so no fallback changes a figure. No
  production code imports `compute_kernel`.
- **Verdict: keep, park** until a measured hot path needs it (the deleted draft's trigger was a
  full-book revaluation above about 60 s). If it is ever wired: build it in CI, ship it prebuilt in
  the image, and make the parity test fail when the library is expected but missing.

### 1.8 100 ms batched board (PR #82)

Front end, wired (`TraderScreen.tsx:203`). Coalesces SSE bursts within the 200 ms target of the
small-desk plan. Keep as is (front-end review covers the rest).

### 1.9 SQL push-down, close lookup, warm views, pub/sub wake (PRs #66, #70, #71, #80)

| Change | Replaced | Evidence and tests | Verdict |
|---|---|---|---|
| Entitlement filter pushed into SQL and unit scale cached in `daily_closes.py` | Python filter after fetching all rows; per-row unit conversion | ADR 42: about 1.4 s per read on the demo store. I checked the new scale against the old `per_mwh` on 12 units including `GBp/th` and `USD/MMBtu`: identical. No test proves the pushed-down entitlement returns the same rows as `filter_entitled_rows` | Keep; add the equivalence test |
| O(Q+C) previous-close index in `market_reads.py` | nested scan | `test_annotate_quotes_indexed_closes_matches_linear_scan` compares with the linear scan | Keep as is |
| ENTSOG tariff SQL filter and per-request cache (`_tso_entry_tariff`) | full-table scan per terminal per month (502 timeouts, PR #71 D-17) | `tests/integration/test_lng_cargo_economics_api.py:512`; unit conversion tested in `tests/unit/test_lng_cargo_netback.py:359` | Keep and fix the duplicate converter (finding 3) |
| Warm-view invalidation before the response starts; keeper 5 s to 15 s, watermark refresh at most every 30 s | invalidation after the response; frequent refresh thrash | PR #66/#70; `tests/unit/test_warm_views.py` (+62 lines) | Keep; note that ingested prices can now reach cached position, Today and spreads reads up to about 30 s later (deal writes still invalidate at once) |
| Valkey pub/sub wake across API workers | 1.5 s polling only | `test_stream_hub_publishes_wake_token_to_shared_cache` | Keep, parked: the small desk runs one process without Valkey, so it is inert there |

### 1.10 Unified SDK client (PR #83, #85)

- **Rationale:** per-instance configuration, pooled connections, ETag cache, retries on GET,
  lazy paging. Sound; retries are limited to GET (correct for non-idempotent POSTs).
- **Gaps:** `NexusClient` namespaces cover health, market, portfolio, optimization (including the
  two unwired engines), lng, fundamentals, physical, research, monitoring and sources, but not the
  desk's core routes: deals, ETRM sheet, daily pack, P&L, regas auctions, publications. The module
  functions (`desk.py` has only `fetch_desk_today`) do not cover them either. Production code in
  `_http.py` (lines 46-50, 568) checks whether a test has monkeypatched `httpx.post` and changes
  path accordingly: test scaffolding in the shipped SDK.
- **Verdict: keep and fix**: add `client.desk` (deals, pnl, etrm_sheet, pack, regas_auctions) and
  move the monkeypatch detection into the tests.

### 1.11 Bilateral ITP reconciliation, H/L gas, rolling MAD (PR #83)

Clean-room from an EUPL project (no code copied as far as I can see; the docstring states the
methodology only). Correct in intent; one defect: gas-day periodisation uses a fixed
`DEFAULT_GAS_DAY_START_HOUR_UTC = 5` (`itp_reconciliation.py:39`), which is wrong in summer
(04:00 UTC), while `domain/market/gas_day.py` already has the correct rule. Not called from `src/`.
**Keep, fix the gas day, then wire** to Fundamentals as the handoff's P0 item 4 proposes.

### 1.12 RBAC "trading-house" roles (PR #79)

Adds `RESEARCHER` (rank 3) and `scheduling.optimize`, a compliance audit read, and a check that
risk limits are set by risk, not compliance. Role ranks shifted (ANALYST 3 to 4, OPERATOR 4 to 5,
ADMIN 5 to 6); roles are stored as strings, not ranks, so no data migration is needed.
`Permission.GOVERNED` now admits RESEARCHER and above (existing roles keep access). Tested in
`tests/security/test_wave9_trading_house_rbac.py`. The small-desk plan parks "the six-role model";
this extends it to seven. **Keep as is**; it does not widen any existing role.

### 1.13 Teams card, Excel task pane, ETRM pilot (PR #73)

Cherry-picked from the research branch. Teams card: origin-checked HTTPS link only, sends
nothing (tests pass). Excel task pane: zero-dependency CSV importer with formula-injection
protection. ETRM pilot: a synthetic layout that exercises import, amend, repeat and cancel
through the real deal-capture API. All useful; **keep and rename** (confidentiality, section 4).

### 1.14 Cargo arrival what-if, DES confirmation handoff, forward-selling costs (PRs #70, #72)

`GET /api/lng/cargoes/{id}/disruption-options?eta_utc=&berth_delay_hours=` recomputes without
storing (`stored: false`); tested in `tests/api/test_wave4_cargo_whatif_and_auth.py`. The netback
engine gained exchange/clearing fees, hedge slippage and financing carry as typed per-MWh
assumptions (labelled `ASSUMPTION`, "entered"). These are in the parked LNG cargo engine; they
do reach the Desk → Cargoes → Netback screen. **Keep**; see 3a for the duplication with the regas
desk.

### 1.15 Security hardening (`9ac4045`, `cd34096`, `abb02df`)

SSRF redirect checks, `Cache-Control: no-store` on secret routes, Content-Length parsing,
90-day cap on privileged personal keys, metering of consented exports. One behaviour change to
watch: publication documents must now stay on the publisher's own HTTPS host
(`publication_watch.py`), where before a document on another host was allowed after its
robots.txt was read. A publisher that serves its PDF from a CDN host will now show as
"unreachable" (stated, not silent). Verify each of the twelve watched publications against the
live sites once. **Keep.**

---

## 2. Regressions and losses against `ae99d3f`

- **Small-desk install:** `deploy/small-desk/` is unchanged (`git diff --stat` shows only
  `deploy/runtime/env.server.example`, +4 lines). The image builds from wheels that exist for
  Alpine (highspy and numpy checked). DuckDB is out of the runtime image. No Rust is needed.
- **Deal capture, daily pack, one position source, trader board, regas auction desk:**
  `application/regas_auction.py` and `domain/lng/regas_auction.py` are unchanged in the range.
  Deal routes unchanged. `ladder_report` keeps the old flat path as the production path.
- **Watched publications and consent:** consent enforcement extended (consented exports metered,
  anonymous callers refused consented data); same-host rule above.
- **Stale marking, AI off switch, book/entity isolation, audit chain, dual control:** no
  weakening found in the diff. Entitlement push-down (1.9) needs its equivalence test.
- **Docs prune (53 files, PR #86):** nothing load-bearing for operation was removed: `AGENTS.md`,
  `docs/product/SMALL_DESK_PLAN.md`, `docs/product/UX_REFERENCE.md`, `docs/legal/*` and
  `docs/operations/*` are present (`docs/operations/README.md` grew). Removed and worth knowing:
  the eight unaccepted `DRAFT-*` ADRs (numerical stack, roles and segregation of duties, versioned
  deals and end-of-day close, entities and money, feed handler, languages as data, client
  surfaces, power time granularity) and the 2026-11-26 professional review that the V3 plan's
  appendix A traces its findings to. The V3 plan now cites them as "(pruned)". They remain in
  history and on `archive/full-platform-2026-11-27`. The drafts for versioned deals and money
  are the design of the "numbers you can sign" phase the desk still needs: restore those two
  into an archive folder rather than leaving them only in history. `docs/uat/TRADER_UAT_SCRIPT.md`
  was removed too; the desk's acceptance would benefit from a current version.
- **AGENTS.md rules:** unchanged in the range (`git diff ae99d3f 229bdfe -- AGENTS.md` empty).
- **ADR 42 inconsistency:** it says numpy is pinned at 2.3.5; the locks pin 2.4.6 (Python < 3.12)
  and 2.5.5 (3.12+).
- **Parked work was developed:** the small-desk plan parks LNG cargo economics and the role model;
  PRs #70-#72, #79 and #81 extended both. Not a regression, but against the agreed plan.

---

## 3. The owner's corrected business models

### 3a. Regas: contract-driven or one netback?

- **One fixed structure, principal DES only.** The regas desk (`domain/lng/regas_auction.py`)
  models the desk buying a DES cargo (fixed price, or `slope x index + constant`), paying
  terminal costs from a cost-line file (`reference_data/desk/regas_auction.toml`: regas fee,
  losses, berthing, entry, hedge spread, financing) and selling at the hub. `grep -i "agency\|profit_share"`
  finds nothing in the commercial code. There is no agency case (regasify and sell for the owner
  for a fee or profit share), and cost lines carry no "who bears it" per contract.
- **What the commits implement:** "dynamic benchmark +/- differential" and "cross-hub DES index
  selection" (`8ec13d8`, `d69968d`) add index pricing to the *netback* engine
  (`lng_cargo_netback.des_per_mwh`, `lng_cargo_economics._resolve_des_offer`), with the benchmark
  read from the valuation reader for the pricing month, MMBtu-to-MWh conversion and an FX cross
  for that month. "DES confirmation handoff" opens Netback from a saved confirmation.
  "Forward-selling execution costs" adds clearing fee, slippage and carry as typed assumptions.
  "CargoPlanSheet" is a front-end sheet for the in-transit plan.
- **Can "120 % HH + 4.50 USD/MMBtu" be expressed and computed?** In the netback engine: yes
  (slope 1.2, benchmark HH, premium 4.50 per MMBtu, currency USD). In the regas desk: yes, but
  only as constant 15.3546 USD/MWh with HH in USD/MWh. I opened a case on the seeded database
  (HH 14.333 USD/MWh = 4.20 USD/MMBtu, FX 0.95, TTF 30.00, zero costs): cargo price 30.9265 EUR/MWh,
  equal to my hand calculation `(1.2 x 14.333 + 15.3546) x 0.95`. It proposes buying 1.2 TWh of
  HH (in MWh, not the native MMBtu) and selling 1 TWh of TTF, and gives an FX sensitivity.
- **FX over a multi-day send-out:** one rate for the delivery month (`regas_auction.py` lines
  665-676, `reader.fx(base, currency, month_period)`); one optional hand rate per case. There is
  no day-by-day FX exposure over the send-out. The owner's position ("show exposure day by day,
  remind, never force") is not met.
- **Needed:** a contract model with role (principal / agency-fee / agency-profit-share), per
  cost line who bears it, the formula in its quoted units (index and constant each with unit and
  currency), and FX per send-out day; one formula engine used by both the regas desk and the
  netback.

### 3b. Beach delivery

Not implemented. `optimization/nomination.py` validates nomination and renomination windows
(pre-existing); `UpstreamResourceContractRecord` stores upstream contracts and delivery
performance against DCQ. Nothing models nominations received from the upstream, entry capacity
booked in stages (for example 70 % after day-ahead, the rest after renomination), balancing, or
passing costs back to the upstream (`grep -ri "pass.through|recharge"` finds only tariff
pass-through terms, not an upstream recharge).

### 3c. Published costs: fetched versus typed

| Cost | Today |
|---|---|
| ENTSOG entry/exit tariffs | **Fetched** into `tso_tariffs` (pre-existing ingestion) and now also used by the LNG engine as a fallback entry tariff |
| Imbalance and reference prices (THE, National Gas SAP/SMP, MIBGAS, EEX NGP) | **Fetched** under recorded consent (`domain/publications/registry.py` 591-735) |
| LNG terminal tariffs and gas-in-kind | **Transcribed by hand** into `reference_data/lng_terminal_published_tariffs.json` ("Nothing here is fetched at run time"), each with URL and read date; the firm's terms and a reviewed register take precedence |
| Regas desk cost lines | **Typed per case** or desk default from the TOML; "register" lines read the tariff register |
| Exchange and clearing fees, hedge slippage, financing | **Typed** (netback: `exchange_clearing_fee_per_mwh`, `hedge_slippage_per_mwh`, `financing_rate_pct`); financing benchmark rate from the valuation reader when held |
| Scheduling charges | Not modelled |

### 3d. Simulated data at runtime (not tests)

Simulated rows enter only through demo tooling: `ingestion/simulated_market_prices.py`
(`scripts/ops/ingest_simulated_market_prices.py`, `scripts/ops/seed_preview_runtime_data.py`,
`scripts/uat/seed_uat_fixture.py`), `ingestion/simulated_option_settlements.py`,
`application/simulated_tariffs.py` (used by the demo seed and read by `opportunities/listing.py`
when `simulated_sources` is enabled), and `scripts/demo/seed_demo_desk.py` (refuses to run in
trial and release). The small-desk compose runs `EUROGAS_NEXUS_API_PROFILE: release`
(`deploy/small-desk/compose.yaml` 29, 39), where `EUROGAS_NEXUS_ENABLE_SIMULATED_SOURCES` is forced
false. Readers exclude simulated rows from marks and VaR (`portfolio.py`: "Simulated prices are not
used for marks or VaR") and the Henry Hub fallback uses the demo series only on a demo desk
(`lng_cargo_economics.py` 260-290, 1262-1311). New in the range and model-generated rather than
market-like: the storage-extrinsic Monte Carlo paths (a model output, labelled) and the MILP's
typed defaults (FX 1.08, demurrage 85,000 EUR/day, boil-off 0.12 %/day), which are not labelled
as typed in its result.

---

## 4. Confidentiality in the public repository

Tracked files naming the ETRM brand (the vendor and product name are not repeated here):

| Path | Lines |
|---|---|
| `docs/research/TRADER_INTEGRATION_PILOT.md` | 3 (vendor and product, with the vendor's documentation URL), 5, 6, 9, 10, 41 |
| `examples/integrations/<etrm pilot folder>/<pilot>.toml` | directory and file name; lines 2, 3, 5, 8, 15-25 |
| `examples/integrations/<etrm pilot folder>/initial.csv`, `amended.csv`, `cancelled.csv` | line 1 (column prefixes) |
| `tests/api/test_deal_capture_api.py` | 453 (test name), 455 (path), 464 (format name), 474 (deal key) |

Also:
- Git history: introduced in `1a43746` (PR #73) and the branch `origin/research/highs-storage-oracle`
  (`b39a81d`); renaming in a new commit leaves it in history. Whether to rewrite history is the
  owner's decision.
- `docs/engineering/CODEX_TO_CLAUDE_HANDOFF.md` lines 5, 31, 134 (and
  `docs/engineering/ARCHITECTURE_V2_EXECUTION_STATE.md`): the demo hosting provider's name and the
  server's directory path. Low sensitivity but not needed in a public file.
- Commit metadata: the author of `1a43746` and `009a0d0` is a personal e-mail address (not printed
  here). It is the repository owner's own, already public through GitHub.
- No scheduling provider, desk city, organisation or person tied to the desk found by name search
  (I searched the phrases "scheduling provider/partner", "nominations outsourced" and major city
  names; the hits are the generic multi-office examples in `docs/architecture/GLOBAL_DEPLOYMENT.md`
  and `domain/ontology/timebase.py`, which predate the range). I do not know the provider's or
  the firm's names, so I could not search for them directly: the owner should grep for them.
- Counterparties in tests and demo are invented (`Northwind Gas Trading`, `Aldermoor Energy`,
  `Nordvik Petroleum`, `Rhinmark Handel`); test hosts use `example.org`/`nexus.example`. No key
  or token values found in added lines (scan of `git diff ae99d3f 229bdfe` for key patterns,
  private IPs other than SSRF test fixtures, and e-mail addresses).

Fix: rename the folder and format to `etrm_pilot`, the doc's first paragraph to "the customer's
ETRM", drop the vendor URL, and keep the vendor-specific mapping in the owner's private profile.

---

## 5. Reliability and operability on one PC

- **Install:** unchanged commands; the Alpine image gets prebuilt `highspy` and `numpy` wheels
  (4.3 MB and 18.7 MB). DuckDB and Rust are not in the image.
- **Absent optional parts:** DuckDB raises a clear error (nothing calls it); the Rust kernel falls
  back to NumPy with identical numbers (verified); `highspy` absent would fall back to the DP
  with different numbers, reported only in `solver_backend`.
- **Silent method switches that change numbers:**
  1. Storage extrinsic headline = max of three legs; percentiles follow the winner (1.2).
  2. Position VaR: when curve VaR is wired, the method changes; `var_method` exists in the payload
     but no screen shows it (1.4).
  3. Storage dispatch and network flow: HiGHS or the old solver, shown only in `solver_backend`.
  4. LNG cargo entry tariff: firm terms, then the transcribed published tariff, then the new
     ENTSOG auto-fetch, then "excluded"; each carries its class and source text (good), but the
     ENTSOG path converts quarterly tariffs differently from route cost (finding 3).
- **Load and timeouts:** no HiGHS time limit; storage extrinsic up to about 20 s in a request
  thread; BLAS threads not pinned (finding, section 0). Statement timeouts and the scheduler lease
  have PostgreSQL integration tests (`test_db_timeouts_postgres.py`, `test_scheduler_lease_postgres.py`)
  in the CI job; see section T for my run.
- **New single points of failure:** none added for the one-process desk; Valkey wake is inert
  without Valkey.

---

## 6. API and SDK shape

- **Size:** 323 paths / 357 operations in the development profile, 321 / 355 in release (counted
  from `create_app().openapi()`), up 2 / 2 in the range (`POST /api/lng/milp/optimize`,
  `POST /api/optimization/storage-extrinsic`). `DELIBERATE` lists 41 routes no screen calls.
- **Largest families (operations):** desk 27, market 25, portfolio 24, access 23, lng 20,
  route-cost 19, research 16, me 13, reports 12, optimization 11.
- **Overlap:** LNG cargo value is computed by seven routes: `/api/lng/cargo-economics`,
  `/api/portfolio/lng-cargo-bid`, `/api/research/lng-economics-only`, `/api/research/netback`,
  `/api/route-cost/lng-regas/assess`, `/api/desk/regas-auctions/*`, `/api/lng/milp/optimize`. The
  V3 plan (section 5) called for one engine. Research still has `backtest` and `shadow-run`.
- **Consistency:** 34 route modules define their own `_env` envelope helper (plus `_runtime_env`
  in `storage.py` and `lng.py`, and `envelope` in `functional.py`); error bodies come as
  `detail={"code": ...}` (214 sites) and `{"error", "code", "message"}` (57 sites, including the
  new MILP route), plus a few `detail="reason=..."` strings in `dependencies/`. Paging: `limit`
  in 21 modules, `cursor` in 3, `offset` in 2. Naming mixes `optimize` and `optimization`, and
  plural and singular nouns.
- **SDK:** two styles side by side (module functions per area, and `NexusClient` namespaces)
  with different coverage; neither covers the desk's daily routes (1.10).
- **A coherent surface for this desk** (keep all capability; regroup and name consistently):
  `desk/*` (today, deals, pnl, etrm-sheet, pack, regas-auctions, gas-day), `market/*` (quotes,
  closes, curves, fx, calendar, publications), `book/*` (positions, risk, limits, credit),
  `fundamentals/*`, `lng/*` (one cargo-value engine behind netback, regas and the MILP),
  `analytics/*` (optimisers, extrinsic, VaR methods, research), `admin/*`. One envelope helper,
  one error shape, one paging style; SDK generated from OpenAPI (handoff P2 item 10) with a
  `desk` namespace first.

---

## 7. Performance for two users

Measured on a scratch PostgreSQL 16 seeded with `scripts/demo/seed_demo_desk.py` (400 gas days of
simulated fundamentals and month-ahead history) plus the three deal-capture fixture files, through
`TestClient` in one process (no network, no browser). "Cold" is the first request after app
start, "warm" the median of the next five; two separate processes gave the same picture.
Measured on a shared 4-core container after the test suite had finished (load average about
3), `OPENBLAS_NUM_THREADS=1`, driver pg8000 (as in the runtime lock): indicative only.

| Read | Cold ms | Warm ms | Note |
|---|---|---|---|
| Board: quotes (`/api/market/quotes?limit=500`) | 357-427 | 107-121 | 365 KB per read; not a warm view |
| Board: spreads board | 1,669-1,797 | 13-21 | warm view |
| Board: storage / flows / LNG / forward balance | 286-863 | 13-17 | warm views |
| Board: physical flows, outages, news, publications | 30-280 | 13-32 | |
| Desk today | 2,169-2,208 | 18-19 | warm view; cold is the first screen after a restart |
| Position ladder | 365-413 | 21-22 | warm view (follows deals) |
| Deal P&L (`/api/desk/deals/pnl`) | 281-306 | 332-370 | recomputed every read, 28 SQL statements |
| Blotter, ETRM sheet, regas list | 20-26 | 17-20 | |
| Daily pack (JSON) | 1,300-1,427 | 1,320-1,391 | recomputed every read: 94 SQL statements, about 50,000 rows decoded, `daily_closes._daily_rows` called 4 times |
| Regas case read (`/api/desk/regas-auctions/{id}`) | 705-728 | 725-775 | recomputed every read by design; `price_resolver.observation_candidates` reads about 33,000 observation rows and calls `canonical_price_unit` 31,000 times |
| Regas case report | 783-1,029 | 733-847 | |

Against the small-desk targets (price on screen within 200 ms; a new deal in position and P&L
within 1 s): live prices arrive by the stream, so the board meets the target once loaded; a new
deal reaches P&L in about 0.35 s and the ladder after one recompute (about 0.4 s). The avoidable
costs, largest first: (1) the regas case re-reads tens of thousands of observation rows on every
refresh during an auction: filter by hub, product and date in SQL and cache unit scales per
unit, as PR #80 did for `daily_closes` (expected under 100 ms); (2) the daily pack reads the
same close series four times: read once per request; (3) cold start of Today and spreads (2 s):
pre-warm them at start-up (the warm-view keeper exists); (4) quotes payload 365 KB per read:
send only the board's contracts or use the stream snapshot; (5) BLAS threads (section 0).

---

## 8. Tests to add, in priority order

1. **Storage LP oracle cases** (`tests/optimization/`): port the three cases from `009a0d0`
   against `optimize_storage_dispatch` with HiGHS and with the DP on a fine grid: the #63 case
   (expect optimal -150, (3,3)); a truly unreachable target (expect infeasible); one period at
   -100 with 50 % efficiencies (expect no simultaneous injection and withdrawal, objective 0).
   Catches finding 1 today.
2. **Extrinsic consistency:** at zero volatility, LSMC, RI and intrinsic agree within 0.5 %; with
   volatility, LSMC >= intrinsic - tolerance; percentiles reported per leg. Catches finding 2.
3. **One tariff converter:** parametrised over every ENTSOG unit and each quarter of a leap and a
   non-leap year, `lng_cargo_economics._convert_tso_tariff_to_per_mwh` equals
   `tariff_units.per_mwh`. Catches finding 3a.
4. **DES formula parity:** the same "120 % HH + 4.50 USD/MMBtu" offer priced by the netback engine
   and by the regas desk gives the same EUR/MWh with the same HH and FX; and a regas formula with
   an HH value typed in USD/MMBtu is refused or converted, not used as USD/MWh.
5. **Entitlement push-down equivalence:** for a principal entitled to a subset of sources, the
   new SQL-filtered `daily_closes` rows equal the old fetch-then-`filter_entitled_rows` rows
   (SQLite and PostgreSQL).
6. **Ladder route uses the method it states:** an API test that `GET /api/portfolio/position-ladder`
   with a calendar-spread book and 260 days of tenor closes returns `var_method="fhs_full_curve_ewma"`
   once wired (and today asserts `hs_flat_hub` with `VAR_OFFSETTING_MONTHS`), so the wiring cannot
   regress silently.
7. **Rust parity that can fail:** in a CI job that builds the crate, assert `kernel_backend() ==
   "rust_cdylib"` before comparing; today the test passes comparing NumPy with NumPy.
8. **Solver bounds:** MILP and storage-extrinsic at the API's maximum input sizes finish within a
   stated time (or are refused); set and test a HiGHS `time_limit`.
9. **ITP gas day:** a summer interval is cut at 04:00 UTC and a winter one at 05:00 UTC, matching
   `domain/market/gas_day.py`.
10. **Nonlinear demand on misspecified data:** knots different from the generator's, and real
    public HDD/demand; assert only that it does no worse than the linear baseline out of sample.
11. **Hub single source:** a contract test that every hub list in `src/` and `clients/web/src`
    (section 9 list) is derived from `domain/ontology/markets.py` (or the web master), and that
    `normalize_des_benchmark` resolves aliases through `markets` (`GTF` to `ETF`, `VTP` to `CEGH`)
    instead of its own regex.
12. **Publication same-host rule:** each registry entry's current document link is on the
    publisher's host (a recorded-fixture test), so the SSRF hardening does not silently stop a
    feed.
13. **BLAS threads:** a config-contract test that the small-desk compose sets
    `OPENBLAS_NUM_THREADS=1`.
14. **Pounds versus pence per therm (pre-existing, found while checking NBP units):**
    `domain/market/units.canonical_price_unit` (line 94) upper-cases before matching, so
    `"GBP/th"` (pounds) resolves to `GBp/th` (pence): 0.85 GBP/th becomes 0.29 GBP/MWh instead
    of 29.0. Test that `GBP/th` is either converted as pounds or refused, never read as pence.
15. **SDK desk namespace:** once added, round-trip tests for deals, pnl, pack and regas cases.

---

## 9. Single source of truth: what was unified and what still duplicates it

PR #77 unified the **web** hub lists into `clients/web/src/app/masterData/hubs.ts` (nine arrays
removed). The **server** already had a registry with aliases (`domain/ontology/markets.py`, ETF
with aliases GTF and GASPOINT, CEGH with VTP, PEG with TRF; tested in
`tests/unit/test_hub_identity.py`, `tests/unit/test_danish_hub_audit.py`,
`clients/web/tests/hubAliases.test.ts`). The two are maintained separately. Remaining hand-written
hub lists or hub-to-country maps:

Server: `application/lng_cargo_netback.py:291` (`_KNOWN_HUB_CODES`, new in the range, plus a regex
at 304 that bypasses alias resolution: `GTF`, `PSV`, `PVB`, `CEGH` are not recognised);
`application/spreads_board.py:34`; `application/desk_today.py:61` and `:1862`;
`application/reports/derive.py:111` and `:179`; `application/reports/sections.py:1514`, `:1516`,
`:1524`; `application/reports/portfolio.py:40-41`; `application/reports/joins.py:417`;
`application/surveillance.py:38`; `application/instrument_catalogue.py:35`;
`domain/opportunities/market_scan.py:57`; `domain/publications/registry.py:65` and per-entry
`hubs=` at 190, 218, 313, 717, 739; `domain/news/tagging.py:80`; `application/desk_text.py:23`;
`application/tariff_coverage.py:43`.

Web: `app/model/traderBoardModel.ts:33` (`BOARD_HUBS`, re-exported by the master), `:340-343`;
`app/model/marketCockpitModel.ts:30`; `app/model/priceTerms.ts:12`; `app/model/cargoStudy.ts:18`
(`DES_BENCHMARKS`); `app/model/tickerItems.ts:305-308`; `app/model/traderEventsModel.ts:29`;
`components/market/PromptDeskPanel.tsx:26`; `components/MarketTerminal.tsx:1033`;
`app/defaultContractDraft.ts:54`.

Unit conversion has the same pattern: `lng_cargo_economics._convert_tso_tariff_to_per_mwh`
duplicates `domain/route_cost/tariff_units.per_mwh` (finding 3). Gas-day rules:
`itp_reconciliation.py:39` duplicates `domain/market/gas_day.py`.

---

## T. Test runs (exact results)

| Run | Environment | Result |
|---|---|---|
| New tests of the range (9 files: wave 4, 9-13, ITP, Teams card, LNG netback) | venv Python 3.13, numpy 2.5.5 | 51 passed |
| Full Python suite `pytest -q -n 3 tests` | same venv, no database URL (as CI's test shards) | **2 failed, 8,643 passed, 267 skipped, 3 errors** in 32 min 50 s |
| PostgreSQL integration job, `scripts/ci/run_postgres_ci.sh` | local PostgreSQL 16 (no Docker daemon in this container), CI's environment: pg8000 URL, `EUROGAS_NEXUS_PUBLIC_API_TOKEN` set | migrations to head, required tables, three API smokes ok; **180 passed**, 0 skipped, in 4 min 40 s |
| The two failures rerun | the coordinator's Python 3.11.18 venv, numpy 2.4.6 (CI's versions) | weather test passes; regas test fails |

The failures and errors:
1. **`tests/api/test_regas_auction_api.py:147` fails on any day after 2026-12-02 18:00 UTC.** It
   asserts `offer_expires_in_seconds > 0` for an offer whose expiry is fixed at
   `2026-12-02T18:00:00Z` (line 96). A time bomb from 2026-11-28 (`55973ea`), not from the 47
   commits; hosted CI was green on `229bdfe` at 16:11 UTC on 2026-12-02, before it expired. The
   next CI run on `main` will be red (rule 16: fix first). Fix: dates relative to now, as commit
   `887c9a7` did for DATA-1.
2. `tests/unit/test_weather_demand_label_basis.py::test_default_golden_hashes_and_numeric_metrics_are_preserved`
   fails on Python 3.13 with numpy 2.5.5 and passes on 3.11 with numpy 2.4.6. The lock allows
   numpy 2.5.5 on Python 3.12+ (added in this range), so the golden selection hash depends on
   the interpreter. Either pin one numpy for all Pythons or make the golden comparison
   tolerance-based.
3. Three errors in `tests/release/test_customer_artifact_exclusion.py`: `setuptools` is missing
   in my venv (environmental; CI installs `requirements-build.lock`).

Skips (267): all are environmental (PostgreSQL URL not set, so these run in the PostgreSQL job
above; Docker, PowerShell, TimescaleDB, Valkey, S3, promtool not available). No `xfail`.

Tests that assert less than their names claim (from reading them):
- `test_rust_compute_kernel_bit_parity_with_numpy_fallback`: without a built library both sides
  are NumPy (always in CI).
- `test_storage_extrinsic_zero_vol_matches_intrinsic_and_positive_vol_adds_extrinsic`: checks
  rolling intrinsic only; LSMC is 29 % below intrinsic at zero volatility and the test passes.
- `test_nonlinear_weather_demand_beats_linear_hdd_on_cold_snap_and_dunkelflaute`: data generated
  from the model's own form.
- `test_wave11_endpoints_registered_in_openapi`: asserts only that two paths exist.
- `test_full_curve_fhs_var_values_summer_winter_calendar_spread_and_pca`: exercises the domain
  function; nothing tests that the API uses it (it does not).

## What I could not verify

- The live demo server and its timings (the handoff's 126 ms and 10 ms); I reproduced the
  workloads locally instead.
- Docker builds of the Alpine images (no Docker daemon); I verified only that the musllinux
  wheels exist and what they bundle.
- Python 3.11 for the whole suite (I ran 3.13; the two failures were rerun on 3.11).
- The browser: whether any screen shows `var_method` or `solver_backend` was checked by search
  only.
- Whether each watched publication's document is on the publisher's own host (needs the live
  sites).
- The names of the desk's firm, city and scheduling provider (not given to me), so the
  confidentiality search could not look for them directly.
- Whether the owner approved ADRs 42 and 43 as they state; and whether `main` has moved since
  `229bdfe` (a CI run for `41f8e2b` on `main` started at 02:15 UTC today).

Clean-up: I stopped the scratch PostgreSQL I started and deleted its data folder; the Rust build
and wheels are in the scratch folder only. A `Cargo.lock` that `cargo build` created inside
`crates/eurogas-compute/` was deleted at once; the working tree is clean.
