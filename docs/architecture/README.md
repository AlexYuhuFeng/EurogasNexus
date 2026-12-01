# Architecture Documentation Index

| Field | Value |
|---|---|
| **Status** | `Current` |
| **Audience** | Software Architects, Backend/Client Engineers, Security Reviewers |
| **Owner** | Platform Architecture |
| **Last verified** | `1.0.0-beta` (2026-11-30) |

System architecture, Architecture Decision Records (ADRs), binding cross-layer contracts, and capability specifications. Architecture V2 ([Codex Entrypoint](../engineering/Architecture-V2/CODEX_ENTRYPOINT.md)) is the binding target platform and interaction authority (ADR-0016).

## Core Architecture & Governance

| Document | Status | Audience | Purpose |
|---|---|---|---|
| [Architecture Overview](ARCHITECTURE.md) | `Current` | Engineers, Reviewers | System components, data flow, and runtime boundaries |
| [Architecture Decision Record](ARCHITECTURE_DECISION_RECORD.md) | `Normative` | Architects, Engineers | Accepted ADRs and decision process |
| [Target Product Architecture](TARGET_PRODUCT_ARCHITECTURE.md) | `Current` | Architects, Product | End-to-end user workflows and multi-surface boundaries |
| [Global Deployment](GLOBAL_DEPLOYMENT.md) | `Current` | Architects, Operators | Multi-office deployment topology (UK, Canada, Singapore, China) |
| [Central Data Platform](CENTRAL_DATA_PLATFORM.md) | `Current` | Data Engineers, Architects | Ingestion-to-PostgreSQL platform boundary |
| [Module Ownership Matrix](MODULE_OWNERSHIP_MATRIX.md) | `Normative` | Engineers | Package boundaries and ownership rules |
| [Architecture V3 Plan](ARCHITECTURE_V3_PLAN.md) | `Proposal` | Architects, Owner | Draft V3 evolution plan and [draft decisions](decisions/) awaiting approval |

## Binding Contracts & Policies

| Document | Status | Audience | Purpose |
|---|---|---|---|
| [API Contract Evolution Policy](API_CONTRACT_EVOLUTION_POLICY.md) / [CN](API_CONTRACT_EVOLUTION_POLICY-CN.md) | `Normative` | Integrators, Engineers | Backward-compatibility and deprecation rules for `/api` |
| [Database Contract](DB_CONTRACT.md) | `Normative` | Backend Engineers | PostgreSQL runtime source-of-truth and migration contract |
| [Runtime Store Contract](RUNTIME_STORE_CONTRACT.md) | `Normative` | Backend Engineers | Result envelopes, no-file-fallback in trial/release, and store gating |
| [Testing Contract](TESTING_CONTRACT.md) | `Normative` | Contributors, QA | DB-free default suites, contract gates, and live-DB isolation |
| [Auth & Audit Contract](AUTH_AUDIT_CONTRACT.md) | `Normative` | Security, Engineers | Authentication, authorization, and hash-chained audit invariants |
| [Governance & Entitlement Contract](GOVERNANCE_ENTITLEMENT_CONTRACT.md) | `Normative` | Security, Compliance | Commercial data-scope and export-policy enforcement |
| [Actor Identity Model](ACTOR_IDENTITY_MODEL.md) / [CN](ACTOR_IDENTITY_MODEL-CN.md) | `Normative` | Security, Engineers | Principals, service identities, and attribution semantics |
| [Resource-Pool Contract](RESOURCE_POOL_CONTRACT-EN.md) / [CN](RESOURCE_POOL_CONTRACT-CN.md) | `Normative` | Quant, Backend, UI | Resource-pool optimization and contract-level attribution |
| [Terminology Standard](TERMINOLOGY.md) / [CN](TERMINOLOGY-CN.md) | `Normative` | All Teams | Canonical product positioning and European gas desk vocabulary |
| [Ingestion ETL Contract](INGESTION_ETL_CONTRACT.md) | `Normative` | Data Engineers | Source normalization, provenance, and bounded-read rules |
| [European Network Geometry Policy](EUROPEAN_NETWORK_GEOMETRY_POLICY.md) | `Normative` | Map & Data Engineers | Authoritative network topology vs. display approximations |

## Domain & Valuation Capabilities

| Document | Status | Audience | Purpose |
|---|---|---|---|
| [Cash Valuation Capability](CASH_VALUATION_CAPABILITY.md) | `Current` | Quants, Engineers | Dated cash-flow, FX, and early-cash discounting engine |
| [Capacity Billing Capability](CAPACITY_BILLING_CAPABILITY.md) | `Current` | Quants, Engineers | Explicit-basis capacity cost and tariff billing rules |
| [LNG Economics-Only Capability](LNG_ECONOMICS_ONLY_CAPABILITY.md) | `Current` | Quants, Engineers | LNG regasification and cargo economics model |
| [Tariff Applicability Capability](TARIFF_APPLICABILITY_CAPABILITY.md) | `Current` | Quants, Engineers | TSO tariff applicability and direction matching |
| [Weather-Demand Engine](WEATHER_DEMAND_ENGINE.md) | `Current` | Quants, Data Scientists | HDD/CDD weather-driven demand modeling |
| [Global Data Deployment Assessment](GLOBAL_DATA_DEPLOYMENT_ASSESSMENT.md) | `Current` | Architects, Operators | Cross-region data residency and deployment evaluation |
