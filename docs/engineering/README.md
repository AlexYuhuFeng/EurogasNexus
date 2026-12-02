# Engineering Governance & Index

This directory contains the engineering standards, change-governance policies,
and historical delivery records for Eurogas Nexus. To avoid mixing live
normative rules with completed wave logs, documents are grouped into **Active
Normative & Operational Guides** versus **Historical Delivery & Review Archives**.

## Active Normative Standards & Governance

- [Coding standards](CODING_STANDARDS.md) ([中文](CODING_STANDARDS-CN.md)) - code review, modularity, and implementation conventions.
- [CI and branch protection](CI_AND_BRANCH_PROTECTION.md) - required hosted CI checks, pre-push gate (`scripts/ci/pre_push_check.sh`), and merge rules.
- [Documentation policy](DOCUMENTATION_POLICY.md) - Diátaxis structure, link checks, and generated reference freshness.
- [Repository hygiene](REPOSITORY_HYGIENE.md) - directory ownership, scratch boundaries, and artifact hygiene.
- [Multi-surface development](MULTI_SURFACE_DEVELOPMENT.md) - keeping Backend, PostgreSQL, SDK, CLI, Web, and Desktop in lockstep.
- [RFC process](RFC_PROCESS.md) - when a change needs a normative proposal and how acceptance works.
- [RFC index](RFC_INDEX.md) - public registry of accepted or active RFCs (`RFC-0001` through `RFC-0008`).
- [RFC template](RFC_TEMPLATE.md) - starting structure for a new normative proposal.
- [ExecPlan index](EXECPLAN_INDEX.md) - current implementation-plan registry.
- [ExecPlan template](EXECPLAN_TEMPLATE.md) - required checklist for a bounded change.
- [Weather model CI contract](WEATHER_MODEL_CI_CONTRACT.md) - numerical regression gate for weather-demand models.
- [Desk evidence replay](DESK_EVIDENCE_REPLAY.md) - deterministic replay of desk decision evidence.
- [Architecture V2 Execution State](ARCHITECTURE_V2_EXECUTION_STATE.md) - active Architecture V2 status & checkpoint ledger.

## Historical Delivery Wave Archives & Design Records

Completed wave blueprints, superseded handoffs, and point-in-time closure reviews
are preserved for auditability and traceability; they are **not** normative
specifications when superseded by current ADRs, contracts, or code:

- `Architecture-V2/` - Architecture V2 wave prompts, error taxonomy (`W8-01_ERROR_TAXONOMY.md`), and stage checklists.
- `Commercial-Intelligence-V3/` - Commercial Intelligence V3 design basis and milestone records.
- `history/` - Archived delivery milestones and historical audits.
- Point-in-time reviews (`CODEX_TO_CLAUDE_HANDOFF.md`, `DELIVERY_RECOVERY_EXECPLAN.md`, `NUMPY_RUNTIME_CLOSURE_20261029.md`, `DOCUMENTATION_DELIVERY_REVIEW.md`, `UX01_EXECPLAN.md`).

README files are descriptive navigation. Normative requirements use the key
words defined by RFC 2119 and RFC 8174 and live in the applicable policy,
contract, RFC, or ADR.
