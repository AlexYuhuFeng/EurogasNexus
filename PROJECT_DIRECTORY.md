# Project Directory

## Purpose

This file is the current directory map and ownership boundary for Eurogas
Nexus. It intentionally does not list every file. For detailed module rules use
the contracts and client docs linked below; for the verified current shape use
[docs/release/RELEASE_READINESS.md](docs/release/RELEASE_READINESS.md).

## Root layout

```text
.github/                CI workflows, issue templates, and PR template
alembic/                Alembic migrations and migration env
apps/                   Process entrypoint for the API service
clients/                API-consuming clients: web/ and desktop/
crates/                 Optional native Rust compute kernels (eurogas-compute cdylib)
data/                   Ignored local artifacts and fixtures; never runtime truth
deploy/                 Runtime container deployment files
dist/releases/          Tracked release-output placeholder; generated files are ignored
docs/                   Current runbook, design-reference, and product documentation
infra/                  Deployment component notes (deployment, docker, nginx, postgres, systemd)
packages/               Packaged consumers, including the Python SDK (NexusClient / AsyncNexusClient)
scripts/                CI, dev, ontology-generation, ops, release, and security scripts
src/eurogas_nexus/      Backend Python package (the only backend runtime package)
tests/                  Python test suite (api, contract, integration, unit, sdk, etc.)
```

The following optional or generated paths may be absent from a clean checkout:
`release-assets/`, `output/`, `tmp/`, `.venv`, `.local-runtime`, `node_modules`,
and `clients/*/dist`. They are never runtime truth or source material.

## Structure principles

Eurogas Nexus follows a conventional Python/FastAPI + React monorepo layout:

1. **Source-tree layout**: all importable backend code lives under
   `src/eurogas_nexus/`; process entrypoints under `apps/` stay thin.
2. **Layered backend**: `domain/` holds pure domain logic, `application/`
   orchestrates use cases, `db/` owns persistence, `infrastructure/` owns
   adapters, and `api/` owns HTTP delivery.
3. **One surface per directory**: `clients/` contains API-consuming clients;
   `scripts/` contains
   automation; `docs/` contains repository knowledge.
4. **No empty source placeholders**: do not create runtime packages with only
   an `__init__.py` to reserve a future capability. Keep future work in
   `docs/release/RELEASE_READINESS.md` or a public ExecPlan and create the
   package when the first implementation lands.
5. **Tests mirror the work they cover**: API tests under `tests/api`, domain
   research tests under `tests/domain/research`, workflow tests under
   `tests/domain/research` or `tests/workflow`, and client-boundary tests under
   `tests/sdk`, `tests/cli`, or `tests/contract`.



## Documentation layout

```text
docs/agents/             Agent capability contracts (transport-neutral, MCP-free)
docs/api/                API surface and path policies
docs/architecture/       Architecture policies, ADR record, status and queue
docs/clients/            Client contracts and UI standards
docs/compliance/         Compliance notes
docs/data/               Canonical data model blueprints
docs/deployment/         Deployment roles and installer runbooks
docs/engineering/        Coding standards, RFC process, and ExecPlan templates/indexes
docs/ontology/           OWL model and natural-gas semantic backbone
docs/operations/         Operator and development runbooks
docs/policies/           Product, data, and dependency policies
docs/release/            Release readiness, security evidence, and backlog
docs/research/           Energy ontology, temporal model, registries, datasets, ML readiness
```

The authoritative navigation order is in
[docs/README.md](docs/README.md) (English) and
[docs/README-CN.md](docs/README-CN.md) (Mandarin).

## Product surfaces

Eurogas Nexus is delivered through five active surfaces:

1. Backend service — `apps/api` + `src/eurogas_nexus`.
2. PostgreSQL runtime store — Alembic-managed schema under `alembic/versions`.
3. Python SDK — `packages/python-sdk/src/eurogas_nexus_sdk`.
4. CLI — `src/eurogas_nexus/cli`.
5. Web and Windows/Linux clients — `clients/web` and `clients/desktop`.

PostgreSQL is the runtime source of truth. SDK, CLI, Web, and desktop clients
consume `/api` or the SDK; they never read PostgreSQL, backend local files, raw
vendor data, or credentials directly.

## Backend ownership boundaries

`apps/` contains process entrypoints only. Business logic, route
implementations, persistence, and workflows belong under `src/eurogas_nexus`:

```text
src/eurogas_nexus/api/             FastAPI app, route profiles, routes, dependencies
src/eurogas_nexus/application/     Workflow orchestration, services, and embedded DuckDB OLAP (duckdb_olap.py)
src/eurogas_nexus/compute_kernel.py Optional ctypes bridge to crates/eurogas-compute (pure-NumPy fallback)
src/eurogas_nexus/db/              SQLAlchemy models, repositories, sessions, registry
src/eurogas_nexus/domain/          Domain models, calculations, risk (curve_var.py), LNG MILP, ITP reconciliation
src/eurogas_nexus/domain/research/ Research model/calculation package (route-cost, nonlinear weather-demand, etc.)
src/eurogas_nexus/ingestion/       Connectors and normalization boundaries
src/eurogas_nexus/optimization/    Deterministic HiGHS LP/MILP and LSMC extrinsic optimization engines
src/eurogas_nexus/security/        Tokens, credentials, permissions, identity helpers
src/eurogas_nexus/governance/      Entitlement and audit policy
crates/eurogas-compute/            Optional zero-dependency Rust cdylib compute kernel (batch FHS-VaR / LSMC)
packages/python-sdk/src/eurogas_nexus_sdk/  Typed API consumer facade (NexusClient / AsyncNexusClient + module functions)
src/eurogas_nexus/cli/             API-backed command interface
src/eurogas_nexus/mcp/             Read-only stdio MCP tools
src/eurogas_nexus/streaming/       Optional SSE contracts (Valkey PubSub wake + PG fallback)
```

Other `src/eurogas_nexus` subdirectories exist for data quality, LLM,
observations, and runtime-store contracts. Treat them as backend-owned; do
not import them from SDK, CLI, or client code.

Backend work activates `apps/api`, `src/eurogas_nexus`, `alembic`, `scripts`,
`tests`, and backend docs. Database schema changes require an Alembic migration;
do not add a second OLTP datastore (embedded in-process DuckDB OLAP operates strictly
as a read-only analytical query engine over snapshots per ADR Decision 43).

## Client ownership boundaries

```text
clients/web/src/App.tsx                 composition root only
clients/web/src/app/hooks/             workflow state and lifecycle
clients/web/src/app/model/             derived decision view models
clients/web/src/app/shell/             persistent application/map shell
clients/web/src/app/workspaces/        workspace-to-page wiring
clients/web/src/components/            domain page rendering
clients/web/src/components/traderBoard/ 100ms batched structurally-shared trading board cells
clients/web/src/components/mapScene/   decomposed infrastructure map layer hooks & controls
clients/web/src/components/ui/         shared UI primitives (WorkspaceTabs, PanelHeader,
                                       StatusBadge, MetricStrip)
clients/web/src/api/                   backend transport (client.ts) and domain DTO modules (api/types/)
clients/web/src/stores/                API and preference state
clients/web/src/i18n/                  English and Mandarin resources
clients/web/src/styles/                global CSS (app.css imports ordered partials in styles/app/)
```

The Web workspace is the single UI source for browser, Windows, and Linux
packaging. `clients/desktop` is the Tauri shell only and packages
`clients/web/dist`.

Read [docs/clients/README.md](docs/clients/README.md),
[docs/clients/WEB_APPLICATION_ARCHITECTURE-EN.md](docs/clients/WEB_APPLICATION_ARCHITECTURE-EN.md),
and [docs/clients/UI_CONTENT_STANDARDS.md](docs/clients/UI_CONTENT_STANDARDS.md)
before adding Web behavior.

## Activation rules

- Backend work activates `apps/api`, `src/eurogas_nexus`, `alembic`, `scripts`,
  `tests`, and backend docs.
- SDK work activates `packages/python-sdk/src/eurogas_nexus_sdk` and `tests/sdk`.
- CLI work activates `src/eurogas_nexus/cli` and `tests/cli`.
- Web work activates `clients/web` and uses `npm run build` plus the
  `clients/web/tests` suite.
- Windows/Linux work activates `clients/desktop`, `deploy`, and
  release scripts only when packaging is in scope.
- Directories without an active milestone remain documentation or placeholders.
  Do not add runtime behavior just because a folder exists.

## Directory rule

Keep one owner per runtime area. If a change crosses an ownership boundary,
update the relevant contract first, add a boundary test, and keep generated
contents of `dist/releases/`, plus optional `release-assets/`, `output/`,
`tmp/`, and local data directories out of Git. The tracked
`dist/releases/.gitkeep` is the only release-output placeholder.
