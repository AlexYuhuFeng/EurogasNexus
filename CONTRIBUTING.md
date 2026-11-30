# Contributing

Eurogas Nexus is a public, source-visible repository for a proprietary European
gas decision-support platform. Contributions must preserve the product boundary,
API boundary, and data-governance rules in this document.

This guide is for human contributors and repository maintainers. Normative
proposals follow [the RFC process](docs/engineering/RFC_PROCESS.md); bounded
implementation work follows the public [ExecPlan index](docs/engineering/EXECPLAN_INDEX.md).
Private or deleted internal milestone records are not restored.

## Repository Boundary

This repository is not an open-source project unless a separate written license
says otherwise. See `LICENSE` for the proprietary all-rights-reserved notice.

Do not submit changes that add or imply:

- trade execution;
- order entry or order routing;
- order amendment or cancellation;
- nomination submission;
- official approval workflows;
- settlement/accounting behavior;
- legal advice;
- official trading recommendations;
- auto-trading;
- ETRM replacement behavior.

All route, strategy, resource-pool, market-positioning, analysis, and report
outputs must remain decision-support candidates requiring human review.

## Public Repository Data Rules

Do not commit confidential credentials, raw licensed market data, real vendor
payloads, internal commercial data, confidential contracts, counterparty terms,
customer deployment details, real business strategy parameters, or secret-bearing
runtime configuration.

Use synthetic, public, or explicitly provenance-labelled preview data only.

## Local Setup

Pinned toolchains (verified by `python scripts/ci/check_toolchain_versions.py`):

- **Python**: `3.11.12` (`.python-version`)
- **Node.js**: `24.13.1` (`.nvmrc`)
- **Rust**: `1.94.0` (`rust-toolchain.toml`, required only for Tauri desktop builds)

### Windows PowerShell

```powershell
python -m venv .venv
# Recommended CI-identical hash-locked install:
.venv\Scripts\python.exe -m pip install --require-hashes -r requirements-build.lock -r requirements.lock
.venv\Scripts\python.exe -m pip install --no-deps --no-build-isolation -e .
# Or editable dev install without hash pinning:
# .venv\Scripts\python.exe -m pip install -e ".[dev]"
npm --prefix clients/web ci
```

### macOS / Linux shell

```bash
python3.11 -m venv .venv
. .venv/bin/activate
# Recommended CI-identical hash-locked install:
python -m pip install --require-hashes -r requirements-build.lock -r requirements.lock
python -m pip install --no-deps --no-build-isolation -e .
# Or editable dev install without hash pinning:
# python -m pip install -e ".[dev]"
npm --prefix clients/web ci
```

Install the fast pre-push verification hook (refuses untracked source files and runs fast
CI gates locally):

```bash
ln -sf ../../scripts/ci/pre_push_check.sh .git/hooks/pre-push
```

PostgreSQL is required for runtime workflows. Importing the API must remain
DB-free and network-free.

## Required Checks

Run the baseline validation before pushing:

```bash
bash scripts/ci/pre_push_check.sh
ruff check .
pytest -q tests
python scripts/ci/check_markdown_links.py
python scripts/ci/check_config_contract.py
python scripts/ci/check_toolchain_versions.py
npm --prefix clients/web run test
npm --prefix clients/web run build
python -c "from apps.api.main import app; print('app import ok'); print(len(app.openapi()['paths']))"
```

Run focused checks when touching client contracts, route-cost logic, or release
surfaces:

```bash
pytest -q tests/contract/test_client_release_surface.py
pytest -q tests/integration/test_route_cost_db_api.py tests/api/test_route_cost_api.py
```

If a future milestone adds type-checking, secret scanning, or dependency audit
jobs, keep this section and CI in sync.

## Architecture Rules

- PostgreSQL is the runtime source of truth.
- Public SDK, CLI, Web, Windows, Linux, and customer integrations target `/api`.
- Do not add versioned or bootstrap aliases. Public clients use `/api`; internal
  and development routes use `/api/internal` and `/api/dev`.
- SDK, CLI, Web, and Windows code call the backend API or SDK, not internal
  domain modules.
- Clients do not connect directly to PostgreSQL.
- Clients do not store provider credentials or raw vendor data.
- Provider credentials are backend-owned and write-only from client forms.
- Domain modules do not import FastAPI.
- Connectors ingest and normalize data; they do not perform analytics.
- Importing the API must not open DB connections or network sockets.
- Do not add heavy dependencies or restricted-license dependencies without
  explicit review.
- Dependency changes must be followed by `python scripts/ci/freeze_lock.py`
  and by committing `requirements.lock`, `requirements-runtime.lock`, and
  `requirements-build.lock` together with the change.

## Pull Request Expectations

Each PR should state:

- the milestone or issue it implements;
- changed product boundary or API contract, if any;
- validation commands run;
- whether data, credentials, or source entitlements are affected;
- whether screenshots or UI evidence are needed.

For UI changes, prefer map-first, decision-support language. Do not use labels
such as "place order", "submit nomination", "route order", "approve trade", or
"official recommendation" unless a future approved milestone changes the product
boundary.
