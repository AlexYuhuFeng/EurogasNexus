# Operations & Runbooks Index

| Field | Value |
|---|---|
| **Status** | `Current` |
| **Audience** | IT Administrators, SRE / Platform Operators, Data Operators, Contributors |
| **Owner** | Platform Operations & Security |
| **Last verified** | `1.0.0-beta` (2026-11-30) |

Operational runbooks for running PostgreSQL, ingesting public and customer-licensed market data, managing SSO/OIDC and API keys, monitoring service health, and executing backups, restores, and incident response.

## Core Platform & Database Operations

| Document | Status | Audience | Purpose |
|---|---|---|---|
| [Live PostgreSQL Policy](LIVE_POSTGRESQL.md) | `Normative` | Operators, Contributors | `postgresql+pg8000://` driver rule, URL precedence, read-only `validate_runtime_db.py` |
| [DB Migrations](DB_MIGRATIONS.md) | `Normative` | Operators, Engineers | Explicit Alembic migration workflow and schema governance |
| [Database Upgrade](DATABASE_UPGRADE.md) | `Normative` | Operators | Gated `upgrade_database.py` workflow with 24-hour backup enforcement |
| [DB Runtime Hardening](DB_RUNTIME_HARDENING.md) | `Current` | Operators, Engineers | Connection pooling, statement/socket timeouts, and resilience |
| [Backup and Restore](BACKUP_RESTORE.md) | `Normative` | Operators | PostgreSQL dump/restore procedures and automated drill verification |
| [Disaster Recovery](DISASTER_RECOVERY.md) | `Normative` | Operators | RPO/RTO targets and recovery workflow |
| [Monitoring](MONITORING.md) | `Current` | Operators, SRE | Prometheus metrics, structured logging, tracing, and alerts |
| [Alert Responses](ALERT_RESPONSES.md) | `Current` | Operators | Triage and remediation steps for operational alerts |
| [Incident Response](INCIDENT_RESPONSE.md) | `Normative` | Operators, Security | Severity classification, containment, and escalation |
| [Release Rollback](RELEASE_ROLLBACK.md) | `Normative` | Operators | Safe rollback procedures and database compatibility checks |
| [Service Level Objectives](SLO.md) | `Current` | Operators, Management | Availability, freshness, and latency targets |
| [Production Reliability Spec](PRODUCTION_RELIABILITY_SPEC.md) | `Current` | Operators, Architects | Reliability controls, circuit breakers, and pool sizing |
| [API Serving & Shared Cache](API_SERVING_AND_SHARED_CACHE.md) | `Current` | Operators, Engineers | Multi-worker serving and optional Valkey cache configuration |

## Identity, Access & Security Operations

| Document | Status | Audience | Purpose |
|---|---|---|---|
| [Identity, Authorization & Audit Governance](IDENTITY_AUDIT_GOVERNANCE.md) / [CN](IDENTITY_AUDIT_GOVERNANCE-CN.md) | `Normative` | Admins, Security | Principals, roles, commercial boundary, and hash-chained audit governance |
| [Enterprise SSO](ENTERPRISE_SSO.md) · [SSO/OIDC](SSO_OIDC.md) | `Current` | Admins | OIDC Authorization Code + PKCE setup and IdP integration |
| [OIDC Access Token](OIDC_ACCESS_TOKEN.md) / [CN](OIDC_ACCESS_TOKEN-CN.md) | `Current` | Admins, Integrators | OIDC token validation and claim mapping |
| [User Access](USER_ACCESS.md) · [Access Revocation](ACCESS_REVOCATION.md) | `Current` | Admins | Role assignment, data scopes, and immediate revocation |
| [API Keys](API_KEYS.md) | `Current` | Admins, Integrators | Personal and service `nexus_...` keys vs. deployment token |
| [Security Audit](SECURITY_AUDIT.md) · [Release Signing](RELEASE_SIGNING.md) | `Current` | Security, Release | Audit trail verification and release signature checks |

## Market Data & Source Operations

| Document | Status | Audience | Purpose |
|---|---|---|---|
| [Market Data Sourcing](MARKET_DATA_SOURCING.md) | `Normative` | Data Ops, Compliance | Licensed-first priority, free public data terms, anti-scraping rule |
| [Production Source Operations](PRODUCTION_SOURCE_OPERATIONS.md) / [CN](PRODUCTION_SOURCE_OPERATIONS-CN.md) | `Normative` | Data Operators | Scheduled ingestion, retries, and source commissioning |
| [Live Price Sources](LIVE_PRICE_SOURCES.md) · [FX Fixings](FX_FIXINGS.md) · [Power Data](POWER_DATA.md) · [Interest Rates](INTEREST_RATES.md) | `Current` | Data Operators | Price, FX, power, and rate ingestion workflows |
| [REMIT Outages](REMIT_OUTAGES.md) · [GB Gas Supply](GB_GAS_SUPPLY.md) | `Current` | Data Operators | Inside-information outage messages and UK supply data |
| [Source Certification](SOURCE_CERTIFICATION.md) · [Provider Validation](PROVIDER_VALIDATION.md) | `Current` | Data Operators | Pre-enablement validation and terms approval |
| [Data Freshness](DATA_FRESHNESS.md) · [Source Coverage Read](SOURCE_COVERAGE_READ.md) · [Source Failure](SOURCE_FAILURE.md) · [Backfill](BACKFILL.md) · [Data Revisions](DATA_REVISIONS.md) | `Current` | Data Operators | Freshness SLAs, failure handling, backfills, and restatements |
| [Simulated Market Price Sources](SIMULATED_MARKET_PRICE_SOURCES.md) | `Normative` | Developers, Testers | Strict isolation and `*_Sim` provenance labelling rules |
| [Market Positioning Imports](MARKET_POSITIONING_IMPORTS-EN.md) / [CN](MARKET_POSITIONING_IMPORTS-CN.md) | `Current` | Data Operators | Read-only external screen order and PnL snapshot imports |
| [LLM Monitoring](LLM_MONITORING-EN.md) / [CN](LLM_MONITORING-CN.md) | `Current` | Operators | Optional advisory LLM observability and cost/latency controls |

## Development, Validation & Small-Desk Guides

| Document | Status | Audience | Purpose |
|---|---|---|---|
| [Local Development](LOCAL_DEVELOPMENT.md) · [Local Docker Runtime](LOCAL_DOCKER_RUNTIME.md) ([CN](LOCAL_DOCKER_RUNTIME-CN.md)) | `Current` | Contributors | Local API/UI setup and Docker workflow |
| [Validation](VALIDATION.md) | `Normative` | Contributors, QA | Lint, unit, contract, security, and release validation commands |
| [Performance Baseline](PERFORMANCE_BASELINE.md) · [Performance Budget](PERFORMANCE_BUDGET.md) | `Current` | Engineers, QA | Latency measurements and regression budgets |
| [Small-Desk Install](SMALL_DESK_INSTALL.md) ([CN](SMALL_DESK_INSTALL-CN.md)) · [Resilience](SMALL_DESK_RESILIENCE.md) · [Helpdesk Card](SMALL_DESK_HELPDESK_CARD.md) · [Fallback Card](SMALL_DESK_FALLBACK_CARD.md) ([CN](SMALL_DESK_FALLBACK_CARD-CN.md)) | `Current` | Small-Desk Operators | Single-server `nexusctl` deployment and recovery cards |
