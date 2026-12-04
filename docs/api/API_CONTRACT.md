# API Contract

## Purpose

`src/eurogas_nexus/api` owns the FastAPI app factory, route registration, route
profiles, route modules, API services, and dependency providers.

## Current Routes

- `GET /api/health`
- `GET /api/market/quotes` for normalized PostgreSQL L1 quotes.
- `GET /api/market/opportunities` for backend-calculated, time-limited intraday
  decision snapshots.
- `GET /api/market/spreads` as a compatibility projection of persisted
  opportunities.
- `GET /api/desk/today` for the Today screen: key figures, what changed, the book
  against the market and fundamentals, computed once on the server with each figure's
  unit, as-of time and freshness state (see
  [API_CONTRACT_EVOLUTION_POLICY.md](../architecture/API_CONTRACT_EVOLUTION_POLICY.md)).
- Market reports (`docs/user/REPORTS.md`): `GET /api/reports/catalogue`, `POST
  /api/reports/plan` (question to an editable plan), `POST /api/reports/market` (generate and
  store), `GET /api/reports/market`, `GET /api/reports/market/{report_id}` and `GET
  /api/reports/market/{report_id}/html` (one self-contained `text/html` file; PDF by printing).
  Reading a stored report re-checks the reader's licences and books.
- `GET /api/internal/health` in the internal profile only.
- `GET /api/dev/health` in the development profile only.

## Route Profiles

- `development`: stable public `/api` routes, `/api/dev` diagnostics,
  documentation, and OpenAPI exposure.
- `internal`: stable public `/api` routes plus `/api/internal` routes without
  documentation or OpenAPI exposure.
- `release`: stable public `/api` routes without documentation, OpenAPI, dev
  routes, or internal routes.
- Stable public, internal, and development-only routes must remain separated by
  package and route profile.

## Rules

- `apps.api.main` must expose `app`.
- API import must not require DB, network, or secrets access.
- Routes must delegate business orchestration to application services once
  those services exist.
- Market clients must display backend opportunity economics and must not
  calculate authoritative spread, route cost, or quantity limits locally.
- Expired opportunity snapshots must not remain actionable in API reads.
- Development-only and internal routes must live under their route packages and
  be gated by route profiles.

## Forbidden Product Surfaces

- Trade execution and order routing endpoints.
- Nomination submission endpoints.
- Endpoints that make the product the record of trades, or edit, cancel or delete
  an ETRM booking. Provisional trades and pre-filled ETRM tickets are allowed
  (ADR Decision 44).
- Official approval endpoints.
- Legal advice or official recommendation endpoints.

## Milestone 6 Additions

- Contract tests verify development profile exposes docs/openapi.
- Contract tests verify release profile hides docs/openapi.

## Path Policy

- Public client and SDK routes use `/api`.
- Versioned `/api/v1/*` and bootstrap `/v1/*` aliases are not exposed.
- Internal routes use `/api/internal`.
- Development routes use `/api/dev`.
- Route registration explicitly wires public/internal/dev package routers via
  profile flags.
- Contract tests verify release excludes dev/internal paths.
