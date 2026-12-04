# Product Boundary Policy

Eurogas Nexus is decision support and desk workflow for European gas trading.
It is not an execution, legal, approval, nomination, settlement, or ETRM system.
The ETRM is the sole authoritative record of trades (ADR Decision 44).

## Allowed

- Backend API service shell.
- Future worker and scheduler boundaries.
- PostgreSQL-backed persistence once approved by a DB milestone.
- API-backed Python SDK. The SDK is required for the current release and expands through SDK
  milestones after API contracts exist.
- API-backed CLI once approved by CLI milestones.
- API-backed web workspace once approved by web milestones.
- API-backed Windows client shell once approved by Windows milestones.
- Research data ingestion and normalization once approved by ingestion
  milestones.
- Dry-run tests and fixture-based development.
- Live connectors to public and licensed sources through the customer's own
  entitlement (AGENTS.md rules 18 and 19), including the venues' trade feeds.
- A provisional copy of the desk's trades (venue trade feeds, a phone trade
  recorded once), marked provisional until the ETRM's booking replaces it.
- A pre-filled ticket for the ETRM's own import, booked under the ETRM's controls.
- A pre-filled order in the firm's own execution tool, confirmed there by a trader.

## Not Allowed

- Trade execution.
- Order entry or routing: sending, amending or cancelling an order or bid.
- Trade capture as the record of trades: the copy is provisional, the ETRM is the record.
- Nomination submission (the product prepares the instruction sheet).
- Settlement, payment instructions or accounting.
- Official approval workflow in place of the firm's own sign-off.
- Legal advice.
- Official trading recommendation.
- Auto-trading.
- ETRM replacement behavior: editing, cancelling or deleting an ETRM booking,
  changing the ETRM, or presenting the copy as the record.

## Phase Restrictions

Backend foundation milestones must not add frontend, desktop, Node, Rust, or
Tauri runtime dependencies.

Web and Windows runtime implementation is allowed only when the selected
milestone is a web or Windows client milestone. Those clients must consume
`/api` and must not read PostgreSQL, backend local files, raw vendor data, or
credentials directly.

## Required Language For Future Analysis Outputs

Where relevant, analysis outputs must include:

- assumptions;
- missing inputs;
- warnings;
- source references;
- lineage;
- `research_only`;
- `human_review_required`.

