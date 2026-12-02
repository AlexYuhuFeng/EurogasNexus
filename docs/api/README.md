# API Documentation Index

| Field | Value |
|---|---|
| **Status** | `Current` |
| **Audience** | Integrators, SDK/Client Developers, Backend Engineers, Security Reviewers |
| **Owner** | Backend & API Architecture |
| **Last verified** | `1.0.0-beta` (2026-12-02) |

Authoritative specifications for the Eurogas Nexus HTTP `/api` surface (321 public paths / 355 operations in `release`; 323 paths / 357 operations in `development` with interactive OpenAPI enabled at `/docs`, `/redoc`, and `/openapi.json`).

## Documents

| Document | Status | Audience | Purpose |
|---|---|---|---|
| [API Contract](API_CONTRACT.md) | `Normative` | Engineers, Integrators | Core route families, profile separation, and forbidden execution surfaces |
| [API Conventions](API_CONVENTIONS.md) | `Normative` | Integrators, Client Developers | `{data, meta}` envelope, keyset pagination, unified error envelope, and status semantics |
| [API Path Policy](API_PATH_POLICY.md) | `Normative` | Engineers, Integrators | Stable `/api`, `/api/internal`, `/api/dev` prefixes and rejected `/v1` aliases |
| [API Profiles](API_PROFILES.md) | `Current` | Operators, Engineers | Route exposure and caller auth across `development`, `internal`, `release`, and `demo` |
| [Data Science Functions](DATA_SCIENCE_FUNCTIONS.md) | `Normative` | Quants, Analysts, Integrators | Canonical analytical functions mapped to REST endpoints, SDK methods, and MCP tools |
| [API Surface Blueprint](API_SURFACE_BLUEPRINT.md) | `Current` | Engineers | Route-group inventory and target boundary layout |
| [API Consistency Audit (QA-03)](API_CONSISTENCY_AUDIT.md) | `Historical Record` | Engineers, QA | Dated 2026-11-15 audit of public GET endpoints and response consistency |

## Related Standards

- [API Contract Evolution Policy](../architecture/API_CONTRACT_EVOLUTION_POLICY.md) ([中文](../architecture/API_CONTRACT_EVOLUTION_POLICY-CN.md))
- [Python SDK Reference](../sdk/REFERENCE.md) · [SDK Troubleshooting](../sdk/TROUBLESHOOTING.md)
- [Product Error Taxonomy](../engineering/Architecture-V2/W8-01_ERROR_TAXONOMY.md)
