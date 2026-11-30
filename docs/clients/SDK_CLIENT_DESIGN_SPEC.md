# Python SDK Client Design Spec

> **Status: Superseded (Historical Pre-Implementation Design Record)**
>
> This document is the pre-implementation design specification for the Python SDK. It is
> superseded by the shipped `eurogas_nexus_sdk` implementation and its current documentation:
>
> - [Python SDK Quickstart](../sdk/QUICKSTART.md)
> - [Python SDK Authentication](../sdk/AUTHENTICATION.md)
> - [Python SDK Examples](../sdk/EXAMPLES.md)
> - [Python SDK Reference](../sdk/REFERENCE.md) (generated from code; 31 modules, 120 functions)
> - [Python SDK Troubleshooting](../sdk/TROUBLESHOOTING.md)
> - [SDK Package README](../../packages/python-sdk/README.md)
> - [SDK and CLI Integration Contract](SDK_CLI_CONTRACT.md)
>
> Retained for historical design context only. Current SDK functions use direct module-level
> functions taking `base_url` (rather than `client.py` / `config.py` / `errors.py` classes)
> and raise `NexusAPIError` / `SdkProtocolError` directly.

## Objective

The Python SDK is the programmatic client for Eurogas Nexus. It wraps stable
`/api` routes with typed Python functions and models so internal scripts,
notebooks, automation, and future integrations can consume the backend safely.
The SDK is a required product surface.

## Product Boundary

The SDK is an API client only.

Data path:

```text
Python SDK -> backend /api -> backend repositories -> PostgreSQL
```

It must not:

- import domain, application, runtime store, or DB internals;
- read PostgreSQL directly;
- read local backend data files;
- call vendor APIs;
- call LLM providers;
- create orders, trades, nominations, approvals, or execution records;
- hide missing inputs or data-quality warnings.

## Package Location

Current source package:

```text
packages/python-sdk/src/eurogas_nexus_sdk/
```

The SDK is a standalone package under `packages/python-sdk` and imports as
`eurogas_nexus_sdk`. It is installed as part of the repository distribution.

## API Base URL

Every SDK function requires a backend `base_url` (origin only, without `/api`).

Default stable prefix:

```text
/api
```

Versioned and bootstrap aliases are not exposed.

Observation clients provide two compatible method forms:

- `fetch_*()` returns the typed data collection for concise use;
- `fetch_*_result()` returns `SdkResult[data]` and preserves backend warnings,
  source references, `research_only`, and `human_review_required` metadata.

Production automation and decision-support workflows should use the result form
whenever provenance or warning handling matters.

## Client Shape (Superseded Design vs. Shipped Layout)

The original pre-implementation draft envisioned `client.py`, `config.py`, `errors.py`,
`models.py`, `runtime_client.py`, `reference_network_client.py`, `scenario_client.py`, and
`research_client.py`. In the shipped `eurogas_nexus_sdk` package, modules are organized
directly by domain area (`_http.py`, `_transport.py`, `health_client.py`, `runtime.py`,
`reference_network.py`, `desk.py`, `market.py`, `physical.py`, `lng.py`, `storage.py`,
`weather.py`, `route_cost.py`, `optimization.py`, `portfolio.py`, `research.py`, `reports.py`,
`glossary.py`, `sources.py`, `monitoring.py`, `streaming.py`, and related modules — see
[SDK Reference](../sdk/REFERENCE.md) for the complete generated list).

## Core Client Rules

- Use HTTPX (`httpx`) as the repository-approved HTTP client.
- Set timeouts explicitly.
- Surface errors via `NexusAPIError` (an `httpx.HTTPStatusError` carrying the backend error
  taxonomy: `error`, `family`, `severity`, `recoverability`, `correlation_id`),
  `httpx.TransportError`, `pydantic.ValidationError`, and `SdkProtocolError`.
- Preserve backend response metadata (`SdkResult.meta`).
- Never print tokens, passwords, database URLs, or full secret-bearing URLs.
- Do not retry non-idempotent requests automatically.

## Designed SDK Surfaces (Implemented State)

### Health

Purpose:

- check backend availability.

Endpoint:

```text
GET /api/health
```

Implementation status: **shipped** (`health_client.py` / `fetch_health`).

### Runtime Status

Purpose:

- expose backend/runtime/DB state to operators and clients.

Endpoints (shipped):

```text
GET /api/runtime/db
GET /api/runtime/release
GET /api/runtime/source-operations
```

Implementation status: **shipped** (`runtime.py`). (The early draft named `/api/runtime/status`.)

### Reference Network

Purpose:

- fetch map and topology objects for clients.

Endpoints:

```text
GET /api/reference-network/nodes
GET /api/reference-network/facilities
GET /api/reference-network/segments
```

Implementation status: **shipped** (`reference_network.py`).

### Scenario Validation & Research Outputs

Purpose:

- retrieve route cost, indicative netback, feasibility, allocation, nowcast,
  spread backtests, and report outputs. (The strategy laboratory's registry,
  decision-time backtest and shadow runtime were removed on 2026-11-27.)

Implementation status: **shipped** across `research.py`, `route_cost.py`,
`optimization.py`, `reports.py`, `analysis.py`, `fundamentals.py`, `lng_economics_only.py`,
and `capacity_billing.py` (see [SDK Reference](../sdk/REFERENCE.md)).

All methods must return metadata including assumptions, missing inputs,
warnings, source references, lineage, `research_only`, and
`human_review_required`.

### Route Cost And Live PnL

Purpose:

- compare DB/API-backed route economics and live market marks without direct DB
  access.

Current endpoints:

```text
GET /api/route-cost/route-candidates
GET /api/route-cost/tso-tariffs
POST /api/route-cost/calculate
POST /api/route-cost/recommend
POST /api/route-cost/lng-regas/assess
POST /api/route-cost/resource-pool/optimize
```

Current route-cost scope is European explicit-leg route economics. A route
calculation must provide tariff legs or route candidates that map to tariff
rows in PostgreSQL. The SDK must support BBL and IUK corridor examples, UK NTS
reference rows, and additional European TSO tariff rows as they are loaded.
SDK methods must preserve backend warnings and must not imply execution,
nomination submission, order routing, or official trading recommendation.

### Portfolio Positioning

Purpose:

- fetch imported external screen/broker order observations;
- fetch indicative portfolio/resource/strategy PnL snapshots;
- fetch the cockpit live summary used by Web and Windows surfaces.

Required endpoints:

```text
GET /api/portfolio/screen-orders
GET /api/portfolio/pnl-snapshots
GET /api/portfolio/live-summary
```

SDK portfolio methods must be read-only API clients. They must not connect to
PostgreSQL, import backend DB/domain modules, call ICE OCM/EEX/Trayport/Kpler/
Platts directly, create orders, route orders, cancel orders, submit nominations,
or write local order/PnL files. Returned records are decision-support
observations, not an execution or trade-capture ledger.

### Glossary

Purpose:

- expose bilingual European gas trading vocabulary to scripts, CLI, Web, and
  Windows clients.

Current endpoints:

```text
GET /api/glossary?lang=en
GET /api/glossary?lang=zh-CN
GET /api/glossary/{term}?lang=en
GET /api/glossary/{term}?lang=zh-CN
GET /api/glossary/{term}/context?lang=en&duration_start_utc=...&duration_end_utc=...
```

SDK models must include term ID, term, category, localized definition, English
definition, Mandarin Chinese definition, aliases, related terms, and source
references.

The analysis SDK must expose `fetch_glossary_context(base_url, term, lang=...,
duration_start_utc=..., duration_end_utc=...)`. Its model must preserve
`metrics`, `capacity_usage`, `related_prices`, `live_market_marks`,
`related_routes`, `related_contracts`, and `data_quality` so scripts and clients
can show hub, interconnector, LNG terminal, storage, price-assessment, route,
and live screen context without reading PostgreSQL directly.

## Authentication

current bootstrap may run without company SSO/OIDC. Future auth must be injected into
the SDK through explicit configuration.

The SDK must not store long-lived secrets in source files, logs, reports, or
test fixtures.

## Testing

SDK tests live under:

```text
tests/sdk/
```

Required tests:

- SDK targets `/api`;
- SDK does not import internal backend modules;
- HTTP errors map to safe SDK exceptions;
- response metadata is preserved;
- no secrets appear in exception strings.

## First SDK Implementation Prompt

Use after backend runtime status and API response contracts are stable:

```text
Read docs/clients/SDK_CLIENT_DESIGN_SPEC.md, docs/clients/CLIENT_API_CONTRACT.md,
docs/clients/SDK_CLI_CONTRACT.md, and the selected public ExecPlan from
`docs/engineering/EXECPLAN_INDEX.md`. Implement only the selected SDK milestone.
Keep the SDK as an API client for /api. Do not import backend internals, read
DB/files directly, call vendor APIs, or add packaging until a packaging
milestone is selected.
```
