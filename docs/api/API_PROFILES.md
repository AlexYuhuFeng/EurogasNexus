# API Profiles

Eurogas Nexus separates API routes by profile and package (`src/eurogas_nexus/api/app.py`,
`src/eurogas_nexus/api/route_profiles.py`, `src/eurogas_nexus/api/route_registration.py`).

## Stable Public API

Package: `src/eurogas_nexus/api/routes/public`

Purpose: stable public API routes intended for clients (Web, Desktop, Python SDK, CLI, and
customer integrations).

Current surface: **328 public `/api` paths / 363 operations** across health, auth, access,
desk, market, quotes, ticks, opportunities, physical, LNG, storage, weather, fundamentals,
contracts, route cost, optimization, portfolio, risk, decision cases, research, spreads,
reports, glossary, reference network, sources, monitoring, streaming, and runtime status
(plus `/api/agents/*` and `/api/research-data/*` when `EUROGAS_NEXUS_DEFERRED_CAPABILITIES=true`).
See [API Contract](API_CONTRACT.md) and [API Conventions](API_CONVENTIONS.md). In the
`development` profile, the running server also publishes the live OpenAPI schema at
`/openapi.json` (330 paths / 365 operations including `/api/dev/*`) and interactive docs at
`/docs` and `/redoc`.

Stable clients and SDKs target `/api`. No versioned (`/api/v1/*`) or bootstrap (`/v1/*`)
aliases are exposed.

## Internal

Package: `src/eurogas_nexus/api/routes/internal`

Purpose: profile-gated service-internal and operator administration routes (`health`,
`identity_admin`, `portfolio_import`, `source_certification`). These require explicit
authentication, authorization, and audit governance contracts and are never mounted in the
`release` profile.

Current prefix: `/api/internal` (10 paths / 11 operations when enabled in `internal`).

## Development

Package: `src/eurogas_nexus/api/routes/dev`

Purpose: development-only diagnostics and credential test-login routes (`GET /api/dev/health`,
`POST /api/dev/auth/login`). Refused in `release` and `internal` profiles.

Current prefix: `/api/dev` (2 paths / 2 operations).

## Demo

Profile: `demo` (allowed only when `EUROGAS_NEXUS_ENV` is `development` or `test`;
`assert_profile_allowed` refuses it in `trial` or `release` environments).

Purpose: hosted test/demonstration server ([Self-hosted demo](../deployment/SELF_HOSTED_DEMO.md))
exposing public `/api` routes plus `/api/dev/*` credential login while hiding `/docs`,
`/redoc`, and `/openapi.json`.

## Current Profiles

| Profile | Docs (`/docs`, `/redoc`) | OpenAPI (`/openapi.json`) | Public `/api` | Internal `/api/internal` | Dev `/api/dev` | Caller Auth |
| --- | --- | --- | --- | --- | --- | --- |
| `development` | enabled | enabled | enabled | disabled | enabled | enforced (unless `EUROGAS_NEXUS_ALLOW_ANONYMOUS_CALLERS`) |
| `internal` | disabled | disabled | enabled | enabled | disabled | enforced (unless `EUROGAS_NEXUS_ALLOW_ANONYMOUS_CALLERS`) |
| `release` | disabled | disabled | enabled | disabled | disabled | enforced (`EUROGAS_NEXUS_PUBLIC_API_TOKEN` / session / OIDC / key) |
| `demo` | disabled | disabled | enabled | disabled | enabled | enforced (development/test env only) |

Note: `release` hides `/docs`, `/redoc`, `/openapi.json`, `/api/dev/*`, and `/api/internal/*`.
No DB connection, external API, secret, or live connector is required to import the app.

## Path Policy

- Preferred stable prefix: `/api`.
- Versioned (`/api/v1/*`) and bootstrap (`/v1/*`) aliases return `404`.
- Internal prefix: `/api/internal`.
- Development prefix: `/api/dev`.
