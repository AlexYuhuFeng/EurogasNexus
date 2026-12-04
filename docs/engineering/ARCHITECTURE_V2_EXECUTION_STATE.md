# Architecture V2 execution state

Read this before planning (AGENTS.md rule 2). Newest entry first. When this file passes about
500 lines, move the older entries to `history/` and link them below, so the current state
stays quick to read.

Earlier entries: [2026-10-31 to 2026-11-25](history/ARCHITECTURE_V2_EXECUTION_LOG_2026-10-31_TO_2026-11-25.md) · [to 2026-10-30](history/ARCHITECTURE_V2_EXECUTION_LOG_TO_2026-10-30.md).

## 2026-12-03 — PR #90 review fixes (branch `fix/engine-defects-review`, not pushed)

- **B1, full-curve VaR freshness:** `compute_full_curve_var` refuses (`tenor_history_stale`) when a
  held month is in delivery or the held months' last common close is more than four days behind
  the newest; the ladder and the daily report's outlook run the flat-hub method and name the
  reason; the method note's `closes_to` is the last day used (`var_closes_to`).
- **Storage:** `time_limit_reached` status with `highs_milp` backend; `LSMC_NOT_CONVERGED` warning;
  `StorageSolveNotOptimal` (422 `optimization_not_solved`) for a rolling-intrinsic re-solve
  without a plan; non-concave ratchet curves refused; brute-force direction check under ratchets.
- **SDK:** `StorageExtrinsicResultDTO.headline_method` defaults to `None`.
- **Threads:** `EUROGAS_NEXUS_NUMERIC_THREADS` is the one setting; the images and compose no
  longer set `OPENBLAS_NUM_THREADS` / `OMP_NUM_THREADS`, the templates leave them blank.
- Open: pricing an in-delivery month on a prompt series inside the full-curve method (needs a
  day-ahead or balance-of-month series that the roll rule can follow).

## 2026-12-02 — Waves 8–13 Performance, Quant, SDK, Docs Cleanup & Handoff to Claude

- **Merged on `main` (100% green hosted CI through `80ba050d`):**
  - **PR #78 (`a717e573`, Wave 8):** Route code-splitting (-84% entry bundle) and `TraderScreen` decomposition.
  - **PR #79 (`6f33358d`, Wave 9):** Trading-house RBAC hardening (`RESEARCHER`, scheduling planning, compliance audit read, strict Risk SoD).
  - **PR #80 (`a7944158`, Wave 10 / Tier 1):** HiGHS LP storage dispatch + ratchet curves, HiGHS LP network flow, SQL entitlement pushdown, $O(Q+C)$ close lookup, Valkey PubSub wake ([ADR Decision 42](../architecture/decisions/2026-12-02-highs-lp-and-hotpath-acceleration.md)).
  - **PR #81 (`e7aed336`, Wave 11 / Tier 2):** Full-Curve FHS-VaR + CVaR 97.5% + 3-Factor PCA + FX correlation, Storage Extrinsic (Rolling Intrinsic + LSMC, `POST /api/optimization/storage-extrinsic`), HiGHS MILP LNG Fleet Optimizer + Switching Price frontier (`POST /api/lng/milp/optimize`), Nonlinear Weather-Demand. OpenAPI surface: **323 paths / 357 operations** (dev), **321 / 355** (release).
  - **PR #82 (`af28f01f`, Wave 12 / Tier 3):** Embedded DuckDB OLAP (`duckdb_olap.py`), optional zero-dependency Rust `cdylib` (`crates/eurogas-compute/`, 13× over NumPy), 100ms cell-granular structurally-shared `Desk → Board` UI (`useBatchedBoard.ts`) ([ADR Decision 43](../architecture/decisions/2026-12-02-duckdb-olap-rust-compute-and-cell-ui.md)).
  - **PR #83 (`e45c112b`, Wave 13):** Pooled `NexusClient` / `AsyncNexusClient` with per-instance credentials, ETag `304` cache, jittered `RetryPolicy`, lazy `iter_pages()`, `SdkResult.to_records()`, Wave 11 quant SDK DTOs; clean-room ENTSOG bilateral ITP reconciliation + H/L-Gas corridors + Rolling MAD (`itp_reconciliation.py`); regenerated `docs/sdk/REFERENCE.md` (32 modules, 122 functions, 128 models).
  - **PR #84 (`9d7b7329`) & PR #85 (`80ba050d`):** Moved `duckdb` to `[research]` / `[dev]` extras so 0-CVE `python:3.11-alpine` runtime/demo Docker images stay 100% prebuilt `musllinux`; fixed `NexusClient.health.status/live/ready()` flat-JSON parsing after live Instabox verification.
  - **PR #86 (`4dd8f8ae`):** Pruned 53 obsolete/unreferenced wave logs, unaccepted `DRAFT-*.md` ADRs, dated 2026-11-26 review splits, and superseded UAT/acceptance records (509 → 456 `.md` files, 0 broken links).
  - **PR #87 (code structure slimming):** Modularized `clients/web/src/api/client.ts` (8,671 → 2,569 lines) into 7 domain DTO modules under `api/types/`, split `styles/app.css` (8,250 → 10 lines) into 8 cascade-exact partials under `styles/app/`, and extracted 4 MapLibre hooks (`useIntensityLayers`, `useOverlayBlockers`, `useNetworkBaseLayers`, `useSelectionLayer`) from `GasNetworkMap.tsx` (2,349 → 1,538 lines) into `components/mapScene/`.
- **Live Instabox Demo Server:** Redeployed (`80ba050d`, `postgres` untouched) and verified end-to-end (`POST /api/lng/milp/optimize` 10.1 ms, `POST /api/optimization/storage-extrinsic` 126.2 ms, ETag 304 quotes, `NexusClient.health`); Docker build cache pruned (`1.293 GB` reclaimed).
- **Next-session handoff for Claude:** See the prioritized P0–P2 backlog and repo guardrails in [CODEX_TO_CLAUDE_HANDOFF.md](CODEX_TO_CLAUDE_HANDOFF.md).

## 2026-11-30 — Issue integration, standards compliance, documentation and style hardening

- **Issues integrated (`integrate/issue-fixes-2026-11-30`):**
  - **#62** (search bar): routed Chinese/bilingual energy conversions and target-less phrasings (`请把 2 吉瓦时换算一下`), split `useAnswerBar` units and FX reference loaders so energy conversions stay instant while FX loads or retries, and added cold-loading conversion state (`clients/web/tests/answerBarReference.test.ts`).
  - **#64** (storage dispatch): counted actual generated inventory levels (including ceiling and off-step initial/terminal levels) before enforcing level and transition caps, removing the invalid numeric retry suggestion.
  - **#65** (integration patch): batched SQLite reference-bundle upserts within `SQLITE_LIMIT_VARIABLE_NUMBER` while keeping PostgreSQL bulk upserts intact.
  - **#66** (HTTP & cache correctness): published warm-view write invalidation before `http.response.start` in `WarmViewWriteMiddleware`, and preserved `Vary: Accept-Encoding` on `304 Not Modified` responses in `ApiReadCompressionMiddleware` / `ConditionalReadMiddleware` (RFC 9110 §15.4.5).
  - **#67** (slice 1): extracted `upsertSource` (`mapScene/mapGeoJsonSource.ts`) and Book disruption/proposal layers (`mapScene/useBookOpportunityLayers.ts`) from `GasNetworkMap.tsx`.
- **Security & regulatory compliance:**
  - Enforced `Cache-Control: no-store` on `/api/me`, `/api/auth/*`, `/api/credentials/*`, and `/api/dev/auth/*` in `SecurityHeadersMiddleware` (`tests/security/test_sensitive_cache_control.py`).
  - Closed security-review H6 cap: privileged personal API keys are now capped at 90 days on both `/api/me/api-keys` and `/api/access/api-keys` (`tests/security/test_personal_api_keys.py`).
  - Updated `scripts/ops/processing_register.py` (GDPR Art. 30), reconciled `docs/security/ASVS_CONTROL_MAPPING.md` and `docs/compliance/COMPLIANCE_AUDIT.md` (REMIT II, UK REMIT, EU DORA, EU AI Act, 7-year audit retention), and added `docs/compliance/STANDARDS_COMPLIANCE_MATRIX.md`.
- **Documentation, style & hygiene:**
  - Resolved all 6 known inaccuracies in `docs/README.md`, cleared the 2-file EN/CN translation backlog (`CODING_STANDARDS.md`, `europe-natural-gas.md`), added 7 pillar hub `README.md` indexes, codified document metadata headers in `DOCUMENTATION_POLICY.md`, and aligned `README.md`, `CONTRIBUTING.md`, and `SECURITY.md`.
  - Fixed all 36 `W`, `D301`, `D417`, and `N801` Google Python Style Guide findings and enabled `W`, `D301`, `D417` with `pydocstyle.convention = "google"` in `pyproject.toml`.
  - Removed 4 obsolete zero-reference scratch/removed-feature documents and rotated pre-2026-11-26 execution state entries to `history/ARCHITECTURE_V2_EXECUTION_LOG_2026-10-31_TO_2026-11-25.md`.

## 2026-11-28 — Package I: consented public sources are fetched (branch `sd-consent`, not pushed)

The owner reports written consents from twelve publishers (publicly available data, the firm's
own use, no resale); not seen by the development team.

- Consent records ship as data (`reference_data/publisher_consents.toml`,
  `domain/publications/consents.py`); the legal register states each with the finding it
  supersedes. Registry verdict `consented`: fetched only while the record exists and an
  administrator has not withdrawn it (Admin → Data sources → Watched publications, audited;
  `POST /api/publications/consents/{id}/withdraw|restore`).
- Scope enforced: consented families (`THE`, `NATIONAL_GAS_PRICES`, `MIBGAS`, `EEX_PUBLIC`,
  `ICE_PUBLIC`) are read by every identified user, never by an anonymous caller, and are
  internal use only in every file and report export decision.
- Fetched: THE DataExport (VTP daily average, imbalance prices, from 2021-10-01), National Gas
  API (SAP, SMP buy/sell, five years), MIBGAS yearly CSVs (PVB DA, M+1, Q+1, Y+1, from 2021),
  EEX TTF NGP 60-day file; EEX gas trading and holiday calendars, ICE Endex and IFEU schedules
  (the hand file is the fallback; EEX 24 and 31 December are early closes, 08:00-13:00 CET).
  Polite client: generic User-Agent, robots.txt, conditional requests, 2 s apart, back-off and
  Retry-After. Part C: Fluxys LNG slot sales (Zeebrugge, Dunkirk), the Grain LNG UIOLI board
  and DET's auction status become LNG slot notices the regas auction desk opens a case from
  (terminal, window, days, size). EEX and ICE price tables, PRISMA, Gate, Deutsche ReGas,
  Enagás and Loenhout: consented, not yet implemented (reasons in the legal register).
- Board: published daily prices fill NBP/TTF/THE WD and PVB DA, M1, Q1, Cal, dated, no bid or
  offer; spreads never mix a real and a simulated leg; My gas day uses the published cash-out.
- Data model: migration `0102_publisher_consents` (one table, three states, two columns),
  chained after `0101_regas_auction_cases`. Both are `conditional` since the 2026-12-04 audit
  (EN-02): each downgrade refuses while its tables hold rows (auction cases and snapshots,
  consent states) and going back is then a verified backup restore.

## 2026-11-28 — Package G: what is published is fetched, not typed (branch `sd-publications`, not pushed)

`docs/product/SMALL_DESK_PLAN.md` section 11 (owner, 2026-11-28; extends AGENTS.md rule 19).

- One registry of watched publications (`domain/publications/registry.py`): publisher, exact
  location, terms entry (required: no entry, no fetch), verdict (fetched, hand-maintained, link
  only), interval, parser. Terms of 21 publications read and quoted in
  `docs/legal/DATA_SOURCE_TERMS.md` ("Watched publications, checked 2026-11-28").
- One watcher on the existing pieces (`application/publication_watch.py`): news poller's
  fetcher and robots.txt check, raw pages kept once by digest, capacity notices, the tariff
  book's capacity alerts, notifications, the market-event outbox; run by the data scheduler
  every 15 minutes (`EUROGAS_NEXUS_PUBLICATION_WATCH=off` stops it). A document the parser cannot
  read holds the old record as "needs a person to confirm"; unreachable and not permitted are
  stated.
- Fetched: ENTSOG's CAM NC auction calendar (daily; verified live, 34 auctions for 2026/27); its
  auctions replace the rule-derived CAM dates. Exchange calendars (EEX, ICE Endex, ICE Futures
  Europe) stay hand-maintained, because their terms forbid storing them, with a dated check
  reminder and the link; the ICE lists in the file were corrected (Easter Monday, UK bank
  holidays). Everything else is link only.
- Desk → Board gains a Calendar tab; its coming week joins the events list. Admin → Data sources
  gains Watched publications (state of each, confirm a changed document: ADMIN, audited).
- Data model: migration `0100_watched_publications` (one table), reversible; chained after
  `0099_remove_strategy_laboratory`.

## 2026-11-27 — Strategy laboratory removed (branch `sd-rm-strategy`, not pushed)

Owner-approved removal of the strategy laboratory: the strategy registry, evaluation and
tracks, its decision-time "backtest" and the scheduled shadow runtime, including the inline
strategy evaluation in tick ingestion. Profit is fixed at decision time, so the "backtest"
proved no outcome. The spread laboratory, research datasets and leakage tooling, the
opportunity engine, the hand-written solvers, forward curve, position ladder, P&L, limits and
reports stay; the research bench (`/api/research/backtest`, `/api/research/shadow-run`) and the
NWE model shadow evaluation stay.

- Migration `0099_remove_strategy_laboratory` (renumbered from 0098 at the merge with
  `inno-merge-test`) chains after `0098_deal_position_source` (one head; `DB_SCHEMA_REVISION`
  0099) and drops 22 tables (registry, versions, runs, backtests,
  allocation targets, alerts, tracks, eight shadow tables). Declared `irreversible`: the
  downgrade refuses and going back means restoring the backup; `DATABASE_UPGRADE.md` says to
  export stored runs first. Identity groups and members stay as identity infrastructure. The
  full chain was applied on a scratch PostgreSQL 16 database; every dropped table is absent and
  `identity_groups`, `identity_group_members` and `market_trades` remain.
- Shared pieces moved to neutral modules rather than keeping the laboratory alive:
  `core/content_hash.py` (agent records), `domain/market_intelligence/price_series.py` (market
  discovery and research), `application/agents/review_access.py` (review capability),
  `db/models/identity_groups.py` + `db/repositories/identity_access.py` (identity groups),
  `api/routes/public/market_ticks.py` + `clients/web/src/api/promptMarket.ts` (licensed tick
  ingestion and the prompt desk read, without the evaluation hook).
- Removed: four public route modules (strategy lab, registry, tracks, shadow) and the internal
  shadow route, the agent research orchestration and shadow handlers, the strategy
  domain/application/repository/model packages, the SDK's
  strategy/shadow clients, `run_shadow_scheduler.py`/`backtest_benchmark.py`, the release
  metadata constants and manifest fields, the client pages/components/API client/store lanes,
  selection-context and inspector kinds, CSS selectors, permissions/capabilities and the unused
  translation keys. Old links (`?workspace=strategy`, `research:strategies`) still land on
  Research → Spreads; the `strategy` primary id now carries the Research label.
- Docs: the feature specs and user pages were deleted, indexes and current guides updated, SDK
  reference regenerated; historical wave/audit records stay as records. Tests that only covered
  the feature were deleted; mixed tests keep the surviving half (tick ingestion, review
  evidence, agent contracts, tick quotas).
- Validation: `ruff check .` clean; `check_markdown_links.py` resolves all 495 files;
  `generate_env_template.py --check` current; `pytest -q -n auto tests`: 8430 passed,
  268 skipped, 0 failed; Web `tsc --noEmit` clean, `npm test`: 1558 passed, 3 skipped,
  0 failed, `lint:css` clean; on PostgreSQL 16 the full Alembic chain, the gated upgrade
  tests and `validate_runtime_db.py` all report the removal's head with no
  missing required tables.

## 2026-11-27 — Position and P&L during the day from captured deals (branch `sd-ladder`, not pushed)

`docs/product/SMALL_DESK_PLAN.md` section 4 step 3, section 5 ("a new deal changes position and
P&L within one second") and section 9 (position units).

- One position source: `position_inputs.ladder_inputs` now reads the captured deals on every
  call (`application/captured_position.captured_book`), so the ladder, Today, credit exposure,
  mandate usage, the limit alerts, the opportunity stream, the reports and the daily pack all
  include them. The daily pack's context-variable overlay is removed.
- Same deal counted once, at read time: captured deals are paired with the ETRM trades in the
  book by the end-of-day check's own rule (`domain/deals/eod.pair_deals`: a pair recorded at a
  close, else the exchange reference, else hub, side and delivery period); the captured deal
  counts while its day is open, the ETRM trade once it is closed.
- Physical or financial from a rule file (`reference_data/desk/position_kinds.toml`, desk copy
  replaces it) with a per-deal choice by hand (`POST /api/desk/deals/position-kind`, audited);
  the ETRM entry sheet's physical column follows it.
- Exact decimal rows in desk units (th/d at NBP, MW elsewhere, MWh beside) for the captured
  deals in the ladder response (`captured`); the estimate wording on the ladder, Today, limits,
  limit alerts and the packs.
- Live: a `deals` topic on `/api/stream/live`; the deal routes wake the poller at once and make
  the position warm views unservable (`ViewSpec.follows_deals`); the web client re-reads on
  `deals` past the price throttle (`useLiveTopics` `immediateTopics`). Commit to notice measured
  3 to 8 ms with the wake, 1.3 s without (the default poll).
- Exchange holidays from a hand-maintained file (`reference_data/desk/trading_calendars.toml`).
- Data model: migration `0098_deal_position_source` (exchange reference on ETRM trades, the
  `deal_position_kinds` table), reversible.

## 2026-11-27 — Small-desk install and self-support, server part (branch `sd-install`, not pushed)

`docs/product/SMALL_DESK_PLAN.md` section 3 items 2, 3 and 7 (server) and section 7 (server).

- `deploy/small-desk/`: one compose stack (PostgreSQL on the SSD, config check, start-up schema
  check, reference seed, API, scheduler, market-events worker, Caddy gateway serving the web
  client and `/api` on one HTTPS address), release environment, local accounts with
  `EUROGAS_NEXUS_MFA_REQUIRED=all`, book isolation on, separate database roles, restart policies.
  No demo seed, simulated prices, Valkey, standby or SSO.
- `nexus <verb>` (`deploy/small-desk/nexus`, stdlib Python in `nexusctl/`, Python 3.10+): install,
  start, stop, status, backup, restore, update, undo-update, diagnostics. systemd units for boot
  and the nightly backup are the only Linux-specific part. Release folders are built by
  `scripts/release/package_small_desk_bundle.py`.
- `scripts/ops/upgrade_database.py` gained `plan --json` and `downgrade --to` (gated, audited,
  refuses to cross an irreversible or undeclared migration); `python -m
  eurogas_nexus.cli.desk_status` gives `nexus status` the schema, scheduler heartbeat, source
  freshness and backup marker. No data-model change.
- Rehearsed against real containers here (`tests/integration/test_small_desk_rehearsal.py`,
  opt-in with `NEXUS_REHEARSAL_IMAGE`). Runbooks: `docs/operations/SMALL_DESK_*.md`.
- Follow-up: `nexus install` records each step in `state.json` and continues from the step that
  failed when run again (keeping the first attempt's secrets); it refuses a finished installation
  and a database folder it did not create. `nexus uninstall` keeps the database, backups and
  secrets (`--delete-data` with the typed words removes them). The replaced-PC path
  (`--restore-from` + `--recovery-key`) is rehearsed: second factors and stored provider keys
  decrypt on the new PC. The release workflow's `small-desk` job attaches
  `eurogas-nexus-small-desk-<version>.tar.gz` (pinned to the published digest), and the artefact
  contract and the dry run include it.

## 2026-11-26 — Live-stream 429s while browsing fixed at the cause (branch `streamfix`, not pushed)

- Cause (measured on a local demo stack with a Playwright crawl, `scripts/uat/cold_load_requests.mjs`):
  each browser tab held four streams (quotes, opportunities, alerts, live) against the per-person
  cap of 5, re-opened all four on every cold load and the live one on every topic change, so one
  more tab, one more tester on a shared account, or a gateway that delivers the new request
  before the old close is processed hit the cap (two tabs: 429s on 2 of 8 pages, one console
  error per refused stream). A slot was freed only through the server's cancellation; a server
  that reports a disconnect through a failed write would have kept it until garbage collection.
- Client: ONE live connection per tab (`app/data/liveStream.ts`), every topic, reference-counted
  listeners, kept across page changes and workspace loads (10 s linger), backoff on drops, and a
  quiet `paused` state on a refusal ("Live updates paused" once in the top bar; retried after
  1 to 5 min) while pages re-read on a timer (`useLiveTopics` default fallback). The separate
  quotes/opportunities/alerts EventSources and `changeNotices.ts` are gone.
- Server: the live stream also carries the opportunity engine's `opportunity`/`evaluated` events
  (with `opportunities`). `CountedStreamingResponse` closes its stream however the response ends,
  a quiet stream sends a keepalive every 10 s, and the counted stream frees its slot at once on
  end, error or cancellation (`tests/security/test_stream_release.py`, a real server: 20 opened
  and closed in turn with a cap of 2, none refused; a third at once gets the coded 429 with
  `Retry-After`). `EUROGAS_NEXUS_MAX_STREAMS_PER_PRINCIPAL` default 8 (tabs per person); the
  demo profile sets 40 (shared tester accounts).
- Quotas: the pool optimiser's automatic run (a heavy POST) went out on every cold load of any
  page (15 of 22); it now runs only on Position, Deals and Review. The replay of a recorded cold
  load mix (`tests/security/test_cold_load_quotas.py`) keeps a fast crawl inside the trial
  quotas. The admin throttle counts per person once signed in (per address before).
- Sources "infrastructure" no longer asks for capacity bookings without commercial reads (403 as
  platform administrator). The report catalogue answers 200 with `availability_state.code`
  (`ready`, `pending` past a 4 s probe budget, `unavailable`) instead of failing.

## 2026-11-26 — P1-D recovery and retention merged (branch `int2`, not pushed)

- `p1-D` merged onto int2 (P1-C + P1-A + secfix). Its migration is now
  `0096_retention_by_class` after `0095_security_hardening` (one head; `DB_SCHEMA_REVISION`
  0096), declared `conditional`: the downgrade refuses while a raw-page receipt has no inline
  page (`tests/integration/test_retention_migration_postgres.py`). Its ADR is Decision 41.
- Audit retention: seven years is the default and the floor (`EUROGAS_NEXUS_AUDIT_RETENTION_DAYS`
  cannot lower it); one prune path, secfix's dual-controlled, audited prune with its chain
  anchor; the retention job keeps the audit trail and trading records (`keep`).
- The retention pass runs inside the scheduler's locked iteration (a standby never prunes)
  and in the explicit system book scope, also when started by `scripts/ops/retention.py`.
- One database-error mapping (`core/db_errors.py`) for the middleware and the handlers:
  `runtime_db_timeout`, `runtime_db_unavailable` (lost store, no writable primary, a standby's
  25006) and `runtime_db_commit_unconfirmed` (no retry hint). A connection lost while the
  audit chain is sealed at commit is no longer swallowed (it became a PendingRollbackError).
- Failover connects per host under the 5 s connect bound, the timeout fix's socket tuning
  after; the start-up probe is one-off with a 10 s socket bound; readiness uses a one-off
  engine (probes no longer count in the pool metrics). Readiness and the new
  `eurogas_db_primary_writable` gauge share one standby check (alert `EurogasDatabaseReadOnly`).
  One table of timeouts in `docs/operations/DB_RUNTIME_HARDENING.md`.
- Compose: failover and start-up wait in every database user's settings; the object-store key
  only in the scheduler and ingestion services (not the API). `deploy/ha`: read-only roots,
  capabilities dropped (a node keeps the five its root start needs), no-new-privileges, the
  replication passfile on a node-only tmpfs, and the app and owner roles documented.
- The drill scripts' one-hour "connect timeout" workaround for the socket defect removed.
- Not verified here: the HA image (pgBackRest from apt) could not be built on this machine
  (no route to the Debian mirrors), so the hardened HA stack was tested only with the real node
  entrypoint on `postgres:16` without pgBackRest; rerun `scripts/ops/ha_drill.py failover`
  where the image builds.

## 2026-11-26 — Security remediation merged onto phase 1 (branch `int2`, not pushed)

- `secfix` merged onto P1-C + P1-A. Streams keep the per-process poller (`api/stream_hub.py`)
  with secfix's rules: header-only token, session and identity re-checks (now also roles: a
  lost commercial role ends the stream), and ONE per-person cap,
  `EUROGAS_NEXUS_MAX_STREAMS_PER_PRINCIPAL` (5), counted across processes as expiring slots in
  the shared cache (per process without one); P1-A's `EUROGAS_NEXUS_STREAMS_PER_PRINCIPAL` is
  gone. The poller reads in an explicit `portfolio_scope.system_scope()`; each connection's
  guard applies its user's book scope, licences and commercial boundary
  (`tests/security/test_stream_book_scope.py`, two entities on one poller).
- Secfix's write/heavy quotas count through the shared-cache rate limiter (across processes).
- The scheduler, the upgrade command and the metrics exporter's reads run in the explicit
  system scope (`tests/security/test_background_scope.py`).
- Preflight: P1's serving checks plus secfix's start-up refusals (sign-in method, isolation,
  dual control, deployment token) reported by `config-check` before the API would crash-loop.
- Compose: secfix's hardening and per-service settings, P1's metrics tmpfs, workers and pool
  settings; Valkey hardened (read-only, no capabilities, non-root); the migration no longer
  receives the Valkey URL.
- The gated upgrade runs as the owner role and refuses up front as the application role;
  `alembic/env.py` now migrates the URL it is given (it used to prefer the environment's).
- The 5 s socket defect fixed: the connect bound no longer bounds every statement
  (`db/session.py`); a server-cancelled statement answers 503 `runtime_db_timeout` with
  `Retry-After`, is counted and leaves the connection usable; every engine audited; timeouts
  table in `docs/operations/DB_RUNTIME_HARDENING.md`. Load rerun in
  `docs/operations/API_SERVING_AND_SHARED_CACHE.md` (no 5xx; main reads still CPU-bound cold).
- Open: background jobs inside the API share its 30 s per-statement limit; the demo launcher
  needs a built web client to serve; per-person cold reads (phase 2).

## 2026-11-26 — Security review remediation (branch `secfix`)

- The 2026-11 security review (7 High, 10 Medium, 5 Low) worked through finding by finding:
  [SECURITY_REVIEW_REMEDIATION_2026-11](../security/SECURITY_REVIEW_REMEDIATION_2026-11.md);
  behaviour changes for installations in
  [the release note](../release/notes/SECURITY_HARDENING_2026-11.md).
- Book isolation on by default, enforced once in the ORM layer (`db/book_scope.py`); the
  commercial boundary is default-commercial; `risk.limits.read` and `PERM:` grants; OPERATOR no
  longer reads positions. Compatible with the role-model DRAFT ADR (phase 1 not started).
- Deployment token as a scoped service principal; licensed venue labels only from a connector
  key; hash-chained audit trail with a role split (`deploy/runtime/database_roles.sql`); TOTP;
  dual control with a cooling period and break-glass. Migration `0095_security_hardening`.
- Open: PostgreSQL row-level security, WebAuthn, an approval screen in Admin, KMS/Vault, image
  digests for PostgreSQL and Caddy, a query outside a request still sees every book.

## 2026-11-26 — Demo re-seed clear survives a feed-sized quote table (branch `seedfix`)

- Cause: `_clear` deleted `market_quotes` in one statement. `get_engine` passes its
  `connect_timeout_seconds` (5 s) to pg8000 as `timeout`, which pg8000 applies with
  `settimeout` to the whole socket, so it bounds every statement rather than only the
  connect. The continuous feed leaves the table feed-sized and `market_quotes` has no index
  leading with `source_system` (the lookup index leads with `hub`), so the DELETE is a
  sequential scan: 1,000,000 rows measured 0.73 s (Seq Scan, cost 0..35,756); at 5,000,000
  rows the seed's own engine raised `TimeoutError: timed out` after exactly 5.0 s.
- Fix: `_delete_in_batches` removes at most 5,000 rows per statement, commits per batch
  and logs progress (PostgreSQL by `ctid`, SQLite by primary-key range); `_clear` uses it
  for the quotes, prints/trades, market observations and the flow, storage, LNG, power, FX
  and rate series, still filtering on the simulated source only. The seed holds
  `SEED_CLEAR_LOCK` while clearing; the exchange feed checks it each loop and takes it in
  shared mode around each write, so a feed from a previous start (or a re-seed of a serving
  demo) pauses. The start already ran the seed before the feed. The FATAL exit is kept and
  the seed marker is written only after success, so the next start re-seeds (test).
- Measured on scratch PostgreSQL 16: a re-seed over 1,000,000 simulated quotes clears the
  table in 15.5 s over 201 batches (each statement well inside the 2 s socket timeout the
  test uses); the whole re-seed takes 26 s. With 200,000 quotes: 0.7 s clear, 12 s seed.
- Tests: batching helper (SQLite), the retry after a failed clear, the feed/seed lock, and
  `tests/integration/test_demo_seed_clear_postgres.py` (added to
  `scripts/ci/run_postgres_ci.sh`). Two stale tariff expectations (34; the quantfix merge
  made 34 legs x 3 capacity products) were corrected in the demo seed tests.
## 2026-11-26 — Phase 1, P1-A merged onto P1-C (branch `p1-int`, not pushed)

- Conflicts resolved keeping both sides: both runtime dependencies (`prometheus-client` 0.26.0,
  `valkey` 6.2.0 with `async-timeout` below Python 3.11.3), both hash pins unchanged in both
  locks; `THIRD_PARTY_NOTICES.md` regenerated (34 python-runtime packages); licence review 48.
- **Metrics, one mechanism.** P1-A's hand-written exposition lines are gone; its pool counters
  (`eurogas_db_pool_{checkouts,waits,timeouts,wait_seconds}_total`) and poller counters
  (`eurogas_stream_{polls,poll_seconds,poll_failures,refused}_total`) are `prometheus_client`
  counters in `application/process_metrics.py`, summed over workers. Pool gauges and counters
  read one source, `db.session.pool_state` (`pool_counters` plus occupancy); `observe_pools`
  still never imports the database layer. `eurogas_stream_open` dropped for P1-C's
  `eurogas_stream_connections{topic}`.
- New alert EurogasDbPoolExhausted (timeouts, or over 10 % of checkouts waited; 13 rules,
  promtool tests pass). Preflight warns when several API processes have no shared metrics
  directory. The poller logs a poll that cannot reach the store (JSON, throttled); before,
  the usual outage was answered with warning events and logged nothing.
- Checked: compose.scale.yaml multiplies only the API (scheduler and workers stay single,
  release never upgrades on start); only the API lifespan sets the 30 s statement timeout.
  Real 2-worker uvicorn with scratch PostgreSQL 16 and Valkey 8: one scrape, each family once,
  counters equal to the sum of the two workers' files (checkouts 92 + 98 = 190).
- Fixed tests that failed on one branch alone: four preflight tests (p1-C) and the liveness
  test (p1-A, `health_live` is async).

## 2026-11-26 — Phase 1, P1-A serving: one poller per process, several processes, Valkey (branch `p1-A`, not pushed)

- Decision record accepted and renamed:
  [2026-11-26-multi-process-api-and-shared-cache.md](../architecture/decisions/2026-11-26-multi-process-api-and-shared-cache.md)
  (Decision 40 in the decision log).
- Built: the per-process live-update poller (`api/stream_hub.py`, shared reads in
  `application/live_topics.Reads`, per-connection entitlement kept); no synchronous database call
  on the event loop (identity resolution, contract intake, import validation, entitlement
  audits, lifespan; a contract test guards it); the shared-cache seam with an in-process and a
  Valkey backend (rate limits, sign-in throttle, warm-view write signal, revocation notes on
  open streams); nine reader-independent warm views kept once per scope; pool sizing, request
  threads from the pool, a 30 s API statement timeout, pool and poller metrics; the load test
  `scripts/ops/load_test_desk.py`; `deploy/runtime/compose.scale.yaml` (4 processes + Valkey).
- New runtime dependency: `valkey` 6.2 (MIT), hash-pinned; no other pin moved.
- Measured on a shared 4-core machine: see
  [API_SERVING_AND_SHARED_CACHE.md](../operations/API_SERVING_AND_SHARED_CACHE.md#results-2026-11-26).
- Not done here: `LISTEN/NOTIFY` early wake of the poller (pg8000 delivers notices only on a
  round trip, so it would cost the same as the 1.5 s poll), warm-view values in Valkey (the
  write signal is shared, values stay per process), per-person views kept by scope (seven views
  read per-person state), cross-process stream caps (the cap is per process).

## 2026-11-26 — Quant review fixes (branch `quantfix`)

- Confirmed errors of the quant review fixed, each with a failing test first: VaR on one
  product and one source per hub (no day-ahead filling month-ahead gaps), moves within one
  contract (`domain/market/returns`, shared with the spread lab), 250-change minimum ("not
  enough history" below); index-priced legs carry their flat-price exposure on the index
  (`index_mwh`, `price_exposure_mwh`; `net_mwh` keeps its meaning) through hedge ratio, hedge
  bands, mandates, tenor exposure, shocks and VaR; the forward curve from one snapshot per hub
  (one as-of, settlements then the primary source, staleness per tenor, quoted-quarter shape,
  no flat fill, basis and age per point); spread-lab day-ahead legs are a signal study and held
  rolls pay costs; the strategy-lab run is labelled a signal study of decision-time margin;
  prompt-spread transport at the marginal (daily/monthly) product plus commodity and fuel, the
  yearly route kept as sunk capacity (demo tariffs gain simulated monthly/daily rows);
  network flow tells infeasible from uneconomic; storage dispatch grid scaled and bounded;
  MtM and credit replacement at forward FX per delivery month, discounted to the payment date;
  Today and the ladder read one horizon (`ladder_horizon`) and one net position
  (`net_position_by_hub`).
- Demo (seeded 2026-11-26T09:00Z): ladder MtM 84,903,959 -> 83,842,383 EUR; VaR 8,685,763 ->
  7,725,338 EUR (399 -> 386 scenarios); net 18,356,399 MWh, price exposure 17,908,000 MWh;
  NBP Dec-26 hedge 39.7 % -> 45.5 %; NBP-TTF transport 1.80 -> 2.25 (MA, monthly) / 2.70 (DA,
  daily) EUR/MWh with 1.80 sunk; Rhinmark replacement 19,377,360 -> 19,228,594 EUR.
- Not built (plan work, `ARCHITECTURE_V3_PLAN.md`): storage extrinsic value, swing/ToP,
  options, PFE, P&L attribution, power, the stored EOD ladder/VaR run.

## 2026-11-26 — P1-C: observability, scheduler safety, gated upgrades (branch `p1-C`, not pushed)

Plan v3 section 3.10 (and 3.2 for migrations), phase 1. Built:

- **Metrics.** `GET /metrics` (plain Prometheus text) for a scrape token
  (`EUROGAS_NEXUS_METRICS_SCRAPE_TOKEN`) and/or allowed networks
  (`EUROGAS_NEXUS_METRICS_ALLOWED_NETWORKS`); 404 with neither, served outside the route table,
  404 at both gateways. `prometheus_client` multi-process mode (`PROMETHEUS_MULTIPROC_DIR`,
  tmpfs in the runtime compose): latency histograms and counters by route group, method and
  status class; pool gauges and open streams summed over live workers. Database metrics at
  scrape time with aggregates (the old exporter loaded all of `ingestion_runs` per scrape):
  freshness aged by the clock against each source's stale rule, heartbeat age (+Inf when
  never), jobs, feed lag, outbox lag. `/api/runtime/metrics` keeps its JSON for the UI.
- **Logs and traces.** JSON lines (default in trial/release) with `request_id` and
  `principal_id`, redaction, one access record per request (route template, no address or
  query); Docker rotation in the runtime compose. OpenTelemetry seam, off by default.
- **Alerts.** `deploy/monitoring/prometheus/`: 12 rules, promtool unit tests (stopped
  scheduler fires), example scrape config; responses in `docs/operations/ALERT_RESPONSES.md`.
- **Scheduler.** PostgreSQL advisory lock (standby exits 3 with `--once`, takes over when the
  lock frees, notices a lost lock connection); heartbeat every 30 s while active. The demo's
  "no heartbeat, 0/42 scheduled" was real, not only a display fault: no scheduler process ran on
  the demo (its refresh loop called the ingest scripts directly), and the Runtime page counted
  schedules in source rows that only a scheduler scan creates. The demo now starts the product
  scheduler after its first catch-up (`EUROGAS_NEXUS_DEMO_SCHEDULER`, default on); the Runtime
  row reads the heartbeat (not running / stopped / the scheduler's own count and age).
- **Gated upgrades.** `scripts/ops/upgrade_database.py` (plan, check, upgrade, record-backup,
  on-start): backup marker within 24 h or an audited override; `lock_timeout` 10s and
  `statement_timeout` 1h in `alembic/env.py`; pending revisions with their reversibility;
  `database.upgrade` audit rows. Release compose `migrate` only checks; development and demo
  auto-upgrade through the same command (`EUROGAS_NEXUS_AUTO_MIGRATE`, ignored in trial and
  release). All 94 migrations declare `reversibility` (scripted,
  `scripts/dev/declare_migration_reversibility.py`); contract test for the declaration and for
  non-blocking index builds on large tables after 0094 (seven older blocking builds listed).

Decisions (P1-C):

1. **P1-C-1 `prometheus-client` added** (Apache-2.0 AND BSD-2-Clause, no dependencies; the gate
   passes). Locks updated with `uv pip compile` without `--upgrade`: only this pin moved.
2. **P1-C-2 `/metrics` outside the route table** (an outermost ASGI middleware), so the sign-in,
   permission and CSRF dependencies a scraper cannot satisfy are not bypassed per route, and
   the endpoint is not public API surface. Network binding is by allowed ranges, not a second
   listener (a second port cannot be shared by N workers).
3. **P1-C-3 OpenTelemetry not added to the locks.** Its licences pass the gate, but SDK plus
   OTLP exporter add about a dozen packages to every install for a setting that is off by
   default; the seam activates when a deployment installs them (MONITORING.md, Tracing).
4. **P1-C-4 Advisory lock, not a lease row**: no migration, released by PostgreSQL when the
   holder dies. SQLite (single process) uses a no-op lease.
5. **P1-C-5 Backup marker is an audit event** (`database.backup.recorded`), not a file: it
   lives in the database the upgrade runs against, works for pgBackRest or managed snapshots
   (`record-backup`), and auditors see it.
6. **P1-C-6 Auto-migrate refused in trial and release even when set**: plan 3.10 says never on
   start in production.
7. **P1-C-7 Job and failure alerts read last-hour gauges, not all-time counters**: pruning
   `job_records` would read as a counter reset and fire a false alert.
8. **P1-C-8 `create_index_nonblocking` ends a leftover transaction** in Alembic's autocommit
   block: under pg8000 Alembic's isolation-level read opens one, and `CONCURRENTLY` then fails.

No migration added; `DB_SCHEMA_REVISION` unchanged (0094). Verified on PostgreSQL 16
(scratch container): lock and takeover, upgrade gate, lock-timeout rollback, concurrent
index; end-to-end: 2 uvicorn workers summed in one scrape, a real Prometheus scraping with
the token, EurogasSchedulerHeartbeatMissing firing and clearing when a heartbeat started.

## 2026-11-26 — P1-D recovery and retention (branch `p1-D`, not pushed)

- Decision record accepted: `docs/architecture/decisions/2026-11-26-standby-backup-object-storage-retention.md`
  (was `DRAFT-...`), appended as ADR Decision 40 (Decision 41 after the int2 merge).
- Database tier `deploy/ha`: primary and hot standby, pgBackRest (MIT) to any S3-compatible store,
  one-command failover with fencing, rejoin by delta restore. Test object store SeaweedFS
  (Apache-2.0), test-only; MinIO not used (AGPL). No new Python dependency (S3 signing over httpx).
- Application during failover: `db/resilience.py` (start-up backoff, readiness fails on an
  unreachable or read-only database, 503 instead of 500, `runtime_db_commit_unconfirmed` for a
  commit whose outcome is unknown, failover hosts).
- Retention by class (`application/retention.py`, migration `0095_retention_by_class`,
  `DB_SCHEMA_REVISION` updated); raw pages stored once per digest; the 30/90-day deletion and
  `prune_runtime_data.py` removed; audit prune floor 7 years.
- Drills: `scripts/ops/ha_drill.py pitr|failover`; measured results in
  `docs/operations/BACKUP_RESTORE.md` and `DISASTER_RECOVERY.md`. The 50 GB exit-criterion drill
  needs the pilot servers.
- Merge notes: migration 0095 may collide with other phase-1 packages' migrations (renumber the
  later one); `scripts/ops/run_dataops_scheduler.py` and `deploy/runtime/compose.yaml` are also
  edited by P1-C (small, separate hunks).

## 2026-11-26 — Architecture plan version 3 proposed (branch `archplan`, docs only, not pushed)

- Seven professional reviews (front office, middle and back office, technology, multinational,
  security, operations and governance, quant) are kept as written in
  `docs/assessments/professional-review-2026-11-26/` (pruned).
- The response is [docs/architecture/ARCHITECTURE_V3_PLAN.md](../architecture/ARCHITECTURE_V3_PLAN.md):
  six root causes, a target per layer, removals, six phases with exit criteria, hardware, twelve
  owner decisions and a traceability table of every blocker and major finding. Ten draft decision
  records are in `docs/architecture/decisions/DRAFT-*.md`; none is accepted.
- Status: **awaiting the owner's decisions** (plan section 8). Until then no work starts from the
  plan, except what is already under way: the risk-formula fixes (branch `quantfix`) and the
  security remediation of H1 to H7 and the mediums (branch `secfix`), which the plan does not
  re-plan.
- Checked in code while writing: two reviews' claims are outdated (TimescaleDB is merged as an
  optional extension, Decision 39; option settlements and Black-76 implied volatility are merged,
  migration 0094); the suggested psycopg 3 driver is LGPL and refused by the dependency gate; two
  LNG cargo-economics engines exist (desk and research copy).

## 2026-11-26 — Half-built branches integrated (branch `halfbuilt`)

- LNG berth priority (`wip/berth-rule-on-innovation`): migration renumbered
  `0092_lng_berth_rules` on `0091_hub_one_identity` (it was 0090 on 0089; the background-jobs and
  hub-identity branches took 0090 and 0091 from the same base); engine and API as the branch left them, plus `approval_requests` on each option (the
  approvals as data). Web finished: the Options section lists the berth rules (folded, terminals
  on one rule on one line), words approvals, quotes and another company's delay from their data
  in EN and ZH, and tones "needs terminal approval" and "quote pending" as watch, not breach. Docs:
  design 17 section 9.8, ADR Decision 37 addendum, decision log, LNG4-11. The demo's Dunkerque
  call names its company. Not built: recording a terminal's rule, a call or a quote (no route or
  import writes them); the rest of the Options panel still shows the engine's English sentences
  (titles, reasons, notes, warnings) in ZH.
- TimescaleDB (`wip/timescale-on-innovation`): migration renumbered `0093_timescale_optional`
  on `0092`; off by default, a no-op on plain PostgreSQL and SQLite. The branch referenced an
  ADR 39 and a deployment guide that did not exist: added ADR Decision 39 (amends Decision 24),
  `docs/deployment/TIMESCALEDB.md` (enable, leave, proof), the TimescaleDB sections of
  `BACKUP_RESTORE.md` and `DISASTER_RECOVERY.md`, the TSL review in
  `docs/legal/DEPENDENCY_LICENSE_REVIEW.md` (self-hosted internal use permitted; not bundled or
  hosted). New `tests/integration/test_timescale_present_postgres.py`
  (`EUROGAS_NEXUS_TEST_TIMESCALE_URL`): conversion, writers on compressed chunks, idempotence,
  no-op downgrade. The restore drill fails when hypertables do not come back. Proven on
  `timescale/timescaledb:latest-pg16` (2.32.1): upgrade, downgrade, re-upgrade, a downgrade
  past 0072, dump and restore. Not turned on anywhere: doc 19 found no measured need yet.
- Portfolio and outlook report (`fix/portfolio-report-on-innovation`): finished. Its P&L and
  forward view never marked simulated marks (rule 17: it matched the ladder warning's old
  wording); tests for book isolation, a caller with no book, simulated marks and the
  counterparty fall-backs; section names and descriptions in EN and ZH (the descriptions were
  only in the main-based copy, `fix/portfolio-report-main`, which otherwise holds the same
  work); the report's PDF note in the reader's language.
- `fix/demo-review` (55 commits) was not superseded: about 30 of its commits had no
  counterpart on the innovation branch. Ported: page error boundary, report waits after a
  timeout, Chinese report masthead, "Data incomplete" reasons, section hints, palette days in the
  reader's language (also in the conversion and forward answers), the dataset, backtest, shadow,
  strategy-track and spread-lab fixes, decision cases out of platform administration, the i18n
  plural gate, the catalogue probe, the seasonal-normal index, pg8000 date decoding, gas option
  settlements (migration `0094_option_settlements`, census 315 / 351 with the topology read), the
  options follow-ups, loading rings, the copilot ring, the glossary test and policy test. Not
  ported, for the owner: `95cdcf5` (demo live public sources without a key and
  `docs/engineering/demo-data-audit.md`, a demo behaviour change), the seed's remaining "Demo"
  display names (`03b9c84`'s renames; the tests on this branch pin them), the parts of
  `f2cc17c`, `34cc0f7`, `e3e9618` and `eba65e6` that the innovation ports redid differently;
  `7cc1816` is superseded by the glossary and map ports.
- `research/agentic-decision-architecture`: its documents were already here except the Codex
  handoff, now added with a status note; the experiment stays on its branch (doc 18).
- Migration tests no longer pin the schema head (merged from `inno-merge-test`); the head is
  checked once against the alembic chain in `tests/api/test_release_metadata_api.py`.
## 2026-11-26 — Backend audit (branch `backend-audit`)

- Findings, causes, other occurrences and the structural plan:
  `BACKEND_AUDIT_2026-11-26` (pruned).
- One error envelope (`api/error_handlers.error_body`; the router's own 404/405 included);
  `api/errors.ApiError(status, code, text, params)`; the envelope adds `params` and
  `fallback_message`; 73 English-only refusals converted; gate
  `tests/contract/test_api_error_codes.py`. Uncatalogued codes keep their name (family from
  the status); `CODE_ALIASES` for the four runtime-database spellings.
- No-store rule: `meta.runtime_store` on every enveloped read without a store (middleware).
- `application/bounded_reads.read_bounded`: calculation inputs refuse past their bound (422
  `read_bound_exceeded`) instead of using part (positions, Today storage, NWE prices, reports,
  outages, news REMIT).
- Ingestion: script failures classified by their report (`classify_script_failure`); EIA
  and IIP report codes; demo catch-up ends the IIP partial-read loop; demo monitoring asks for
  enrichment only with a service identity.
- Provenance: `domain/ontology/provenance.is_simulated` (one rule, ratchet test); outage and
  observation rows carry `simulated`; `capacity_impact_mcm_d` is `None` when unknown.
- Performance: one price book per valuation snapshot (spread board 54 → 3 quote reads); one
  source-state read on reconcile.
- No route, migration, ADR or census change.

## 2026-11-26 — Commercial Intelligence V3, LNG-4: options with consequences, full cost, substitute supply, demurrage, REMIT

- `domain/lng/disruption.py`: every option listed and ranked with its flags
  (`contract_breach` with the contract and its liquidated damages or "penalty not held";
  `disrupts_normal_cargo`; `physically_possible`), a recommended set (clean, best expected,
  overall) with a reason for each; a breach option can be chosen. Full cost: P&L = direct P&L
  - opportunity cost (displaced third-party calls, knock-on on own cargoes, capacity and
  storage forgone), each arithmetic line with its `sources` and `basis`. Spot slots and
  substitute supply (upstream swing, hub gas plus transport, storage, merit order) are options.
- `application/lng_demurrage.py`: demurrage from the Confirmation Notice, voyage terms or master
  agreement in its currency; one FX function `_fx_rate` (ECB default, WMR or BFIX when
  entitled, or a rate entered by hand; no fetch, no hard-coded rate).
  `application/lng_substitutes.py`: substitute sources and one transport function
  `_transport_cost`. `application/pipeline_outages.py`: REMIT messages linked to pipeline
  supply in the `lng_disruption` consumer on `outage.published`, a manual override.
- Migration `0087_lng4_options_demurrage_outages.py` (revision `0087_lng4_options_demurrage`,
  32-character version column; `down_revision` `0086_lng_disruption`), ADR Decision 37: tables
  `pipeline_outage_links` and `lng_berth_calls`, nullable columns on seven tables.
  `DB_SCHEMA_REVISION` and the 13 pinned head literals moved.
- Routes: additive fields and FX query on the three reads and the choose body; new `GET
  /api/lng/pipeline-supplies/{id}/outage-links` and `PUT .../outage-override` (governed,
  audited `lng.pipeline_outage_override`). Census 305 paths / 340 operations. The ETRM cargo
  schedule import takes `laytime_hours`, `demurrage_rate_per_day`, `demurrage_currency`,
  `demurrage_terms`.
- Web: the Options section shows flags, recommended reasons, direct and opportunity cost,
  consequences, a breakdown with each line's sources, an FX picker, demurrage in its
  currency and the REMIT links; EN and ZH. Demo D1: the Huelva swap is a flagged breach option
  and PVB hub gas covering it is a further option.
- Design: [17](Commercial-Intelligence-V3/17_LNG_PORTFOLIO_DISRUPTION_OPTIMISATION.md)
  section 9. Fixed on the way: a disruption with no workable option was announced as
  "Disruption cleared"; it is now "No workable option", and "cleared" follows only the end of an
  open disruption. Not yet: a firm storage contract type (no storage source read), carbon and
  electricity (CE-1). Open for the owner: berth priority, counting third-party demurrage, the
  spare-slot value, the largest-link REMIT rule.

