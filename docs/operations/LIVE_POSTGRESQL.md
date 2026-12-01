# Live PostgreSQL Policy

## Decision

Live PostgreSQL is part of runtime readiness.

Eurogas Nexus supports connecting to a real PostgreSQL database for local
developer and operator validation. This does not mean the API connects during
import, CI requires PostgreSQL, Docker is started automatically, or migrations
run without an explicit command.

## Canonical Local Docker Runtime

The single local project entry is:

```powershell
powershell -File scripts/ops/Start-LocalAcceptance.ps1
```

It starts or reuses the canonical Docker PostgreSQL container defined by the
root `docker-compose.yml`:

- container `eurogas-nexus-postgres`, project `eurogas-nexus-pg`;
- official `postgres:16-alpine`, loopback only on `127.0.0.1:51356`;
- external verified volume `eurogas-nexus-postgres-data`, so a missing volume
  fails closed instead of silently creating an empty database;
- `PGDATA=/var/lib/postgresql/data/pgdata`;
- `scram-sha-256` for local and host authentication, no trust;
- superuser password from an ignored file secret, never a literal;
- `default_text_search_config=pg_catalog.simple`, preserving the verified source
  cluster's text-search behaviour (the Alpine template default is `english`).

The application DSN is supplied through the ignored `.dnx-out/user-uat.env`; it
is read into the process and never printed. `deploy/runtime/compose.yaml` stays
the separate production release deployment template and is not this local
instance. Docker is started only by the explicit launcher or `docker compose up
-d`, never automatically by app import or tests.

The verified volume is retained acceptance evidence: `docker compose down -v`
and any other volume removal must not be run against it. Destructive reset
belongs to an explicitly disposable scratch database or throwaway container.

## Absolute Rules

- PostgreSQL is the runtime source of truth.
- App import must not connect to PostgreSQL.
- Default unit, API, contract, integration, and security tests must pass without
  a live database unless a test is explicitly marked as live DB.
- Live DB checks are operator-invoked through documented commands.
- Migrations are explicit operator actions.
- Runtime validation is read-only unless the operator runs an Alembic migration
  command intentionally.
- Database URLs must never be printed in full.
- Restricted provider access material, licensed vendor data, and internal
  business data must not be committed.
- Public or entitled infrastructure/reference data must be persisted to
  PostgreSQL before API/SDK/client use.
- Price, screen, broker, and proprietary vendor feeds require customer access
  rights or explicit operator-owned input.

## Database URL Precedence

Use this order everywhere:

1. `RUNTIME_STORE_DATABASE_URL`
2. `DATABASE_URL`
3. `EUROGAS_NEXUS_DB_DSN` as legacy fallback only

All logs, reports, exceptions, and command output must use the redacted form.

## What Agents May Do

Agents may:

- implement import-safe SQLAlchemy engine/session helpers;
- implement read-only validation against a configured live PostgreSQL URL;
- inspect Alembic version table through read-only queries;
- report missing required tables;
- write migration files when a selected milestone requires schema creation;
- add explicit operator-invoked ingestion scripts for public or governed sources;
- run tests that do not require a live DB by default;
- add opt-in live DB tests guarded by an environment marker;
- improve Web/Windows client diagnostics that read DB posture through `/api`.

Agents may not:

- start Docker unless the user explicitly requests it;
- create a database without explicit operator instruction;
- run `alembic upgrade` automatically during API import, app startup, or tests;
- print the database URL or any secret-bearing value;
- use historical `.env` files from unrelated reference projects;
- treat SQLite or local files as trial/release runtime truth;
- let clients connect directly to PostgreSQL.

## Official Source Runtime Policy

The runtime path is DB-first. Data available from public or operator-enabled
official sources should be ingested into PostgreSQL and then exposed through
`/api` and the SDK.

Current public/keyed runtime sources:

- ECB daily euro FX reference rates;
- ENTSOG operational flow observations;
- ENTSOG connection points and TSO access metadata;
- GIE AGSI storage observations;
- GIE ALSI LNG observations;
- audited public TSO tariff rows.

Normalization invariants:

- ENTSOG flow ingestion requests only the `Physical Flow` indicator and replaces
  the previous ENTSOG flow snapshot transactionally; capacity indicators cannot
  be written into `flow_observations`.
- GIE AGSI `injection` and `withdrawal` and GIE ALSI `sendOut` are published in
  GWh/d and normalized to TWh/d.
- GIE ALSI nested `inventory.gwh` and `dtmi.gwh` values are normalized to
  `inventory_twh` and `dtmi_twh`; DTMI is an energy capacity, not a percentage.

Price and screen data are different. EEX, ICE OCM, Trayport, ICIS, Argus, Kpler,
Platts, broker, and customer screen/order feeds require customer rights and
source-specific contracts before live ingestion. Until then, only
operator-owned test marks may be inserted into local test PostgreSQL, and they
must be clearly labeled as operator-entered test records.

## Current Runtime Evidence

Latest checked local API posture:

```text
GET /api/runtime/db
database_url_present=true
connectivity.ok=true
alembic_revision=0036_job_records
required_tables=91
missing_tables=0
source=runtime-postgresql
```

The same reconciliation from the command line
(`python scripts/ops/validate_runtime_db.py --json`, redacted output above) reports
`table_inspection=performed`, no missing tables and no warnings against the local
runtime database.

That block is a historical observation of an earlier local posture, not a claim
about the current canonical Docker instance. Re-run the command through
`scripts/ops/Start-LocalAcceptance.ps1` for fresh evidence; do not edit the past
observation to match.

This evidence means the running backend process can reach the configured
PostgreSQL runtime database and sees the required schema. It does not mean each
licensed commercial provider has been live-called.

## The URL Names The Driver

SQLAlchemy selects the DBAPI driver from the URL scheme, and this project depends on the
pure-Python **pg8000** driver only (`pyproject.toml`), so the scheme is part of the
configuration rather than a detail:

```text
postgresql+pg8000://<user>:<password>@<host>:<port>/<database>
```

A bare `postgresql://` URL does **not** select `pg8000` — SQLAlchemy 2.x defaults to
`psycopg` (psycopg v3, or `psycopg2` on older 1.x/2.0 expectations depending on dialect
version), neither of which is installed here. The result is not a schema problem: the driver
import fails before any connection, so every live read and every store-gated test fails with
`ModuleNotFoundError` while the database itself is healthy. `scripts/ops/validate_runtime_db.py`
detects that case, names the driver the URL selected and the `postgresql+pg8000` scheme this
project uses, and reports the table check as **not performed** rather than listing the required
tables as missing — the database has not been shown to be missing anything.

## Standard Live Validation Command

Run only when the operator has already configured a local PostgreSQL URL in the
shell environment (using the `postgresql+pg8000` scheme above):

```bash
python scripts/ops/validate_runtime_db.py --json
```

Compatibility command:

```bash
python scripts/ops/validate_runtime_db.py --json
```

Expected behavior:

- exit non-zero if no DB URL is configured;
- exit non-zero if PostgreSQL is unreachable;
- exit non-zero if required tables are missing;
- print only redacted URL details;
- perform `SELECT 1`;
- inspect required tables;
- inspect Alembic revision if the version table exists;
- perform no writes;
- keep `table_inspection` honest: when the connection fails, the report says the
  table check did not run (`missing_tables: null`, `table_inspection: "not-performed"`)
  instead of reporting every required table as missing, and a driver import failure
  names both the driver the URL selected and the `postgresql+pg8000` scheme.

## Standard Migration Command

Run only when a milestone explicitly instructs migration execution and the
operator has confirmed the target database:

```bash
alembic upgrade head
```

This command is not part of default CI. It is a live runtime operation.

## Live DB Test Policy

Default validation remains DB-free:

```bash
ruff check .
pytest -q tests/api tests/contract tests/integration tests/security
python -c "from apps.api.main import app; print('app import ok'); print(len(app.openapi()['paths']))"
```

Opt-in live DB tests must be isolated under a clear name such as:

```text
tests/live_db/
```

Those tests must skip unless a safe live DB URL is present and the operator has
explicitly selected live DB validation.

## DB Runtime Hardening Status

The DB runtime hardening milestone is complete in the current worktree for the
tested local scope:

- runtime validation commands are documented;
- migration commands are documented;
- required-table inspection is implemented;
- Alembic revision reporting is implemented;
- import safety is tested;
- default tests remain DB-free;
- live DB validation is safe for an operator-controlled PostgreSQL instance.

Remaining production work is operational hardening, not a restart of the DB
foundation: scheduling, monitoring, backups, multi-user auth, entitlement,
export governance, incident response, and deployment-specific runbooks.

## Failure Reporting

If live PostgreSQL validation cannot run, report one of:

- `BLOCKED: no database URL configured`;
- `BLOCKED: database unreachable`;
- `PARTIAL: database reachable but required tables missing`;
- `PARTIAL: Alembic version table missing`;
- `COMPLETE: database reachable, required tables present, revision reported`.

Never include the password, full URL, `.env` content, or host credentials in the
report.

## Optional: TimescaleDB

Plain PostgreSQL 16 is the complete runtime store. An operator may add the TimescaleDB
Community Edition extension to compress the raw archive and tick tables; it is off by default
(`EUROGAS_NEXUS_TIMESCALE=off`). See [`../deployment/TIMESCALEDB.md`](../deployment/TIMESCALEDB.md)
(ADR Decision 39) before turning it on: it changes three primary keys and the restore target.
