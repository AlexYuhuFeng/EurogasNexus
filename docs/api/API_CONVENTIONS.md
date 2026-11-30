# Public API Conventions

Stable unversioned `/api` surface conventions shared by Web, SDK, CLI,
Desktop, and the MCP server. These are the *defaults*; per-endpoint deviations
are documented in their OpenAPI operation.

## Envelope

Every public response is `{"data": ..., "meta": {...}}`.

`meta` carries:

- `research_only: bool` — always `true` in this preview product;
- `human_review_required: bool` — always `true` for decision-support outputs;
- `source_references: string[]` — provenance of the payload
  (`runtime-postgresql`, `operator-input`, `domain-contract`, ...);
- `warnings: string[]` — non-fatal condition codes (`UPPER_SNAKE_CASE`).

Decision-support meta may additionally carry `run_id`, `snapshot_id`, and
`decision_context` (`SANDBOX_SCENARIO` | `RUNTIME_DECISION`).

## Pagination

One style (`application/keyset_paging.py`, the audit retrieval's style made general):

- `limit` (default 1,000, at most 10,000), `cursor`, and the range `from_utc`/`to_utc`
  (ISO 8601 with an offset); rows newest first by `(timestamp, id)`.
- Every page states `meta.continuation = {anchor_utc, limit, returned, has_more, cursor}`;
  follow `cursor` until `has_more` is false. A cursor used with other filters is refused
  (400 `page_cursor_filter_mismatch`); a bound without an offset is refused (400
  `page_window_timezone_required`). A CSV page carries `X-Eurogas-Page-Limit`,
  `X-Eurogas-Has-More` and `X-Eurogas-Next-Cursor` headers.
- A caller that needs a whole range asks for the range; nothing fetches a whole table.

Paged this way: `/api/market/observations`, `/api/market/fx`, `/api/audit` (its own cursor
of the same shape). Older list endpoints take `limit` only and are being moved to this
style (backend audit A5); a calculation whose inputs exceed its read bound refuses with 422
`read_bound_exceeded` instead of using part of them.

## Errors

Every HTTP failure — including route refusals (`ApiError` / `HTTPException`), FastAPI
`RequestValidationError` (422), Starlette router 404/405, `GovernedAuditError` (503),
`ReadBoundExceeded` (422), origin/CSRF guard refusals, and unexpected 500 faults — returns
the unified product error envelope built by `src/eurogas_nexus/api/error_handlers.py`
(`error_body()`):

```json
{
  "detail": {"code": "reference_node_not_found", "message": "Node 'X' not found."},
  "error": "reference_node_not_found",
  "family": "VALIDATION",
  "severity": "error",
  "recoverability": "permanent",
  "message_key": "errors.reference_node_not_found.message",
  "action_key": "errors.reference_node_not_found.action",
  "correlation_id": "8f2c41ab9e5d...",
  "params": {"node_id": "X"},
  "fallback_message": "Node 'X' not found."
}
```

Top-level envelope fields:

- `error: string` — stable machine error code (catalogued in
  `src/eurogas_nexus/domain/operations/error_taxonomy.py`, or the endpoint's declared code
  classified via HTTP status fallback).
- `family: string` — one of `AUTH`, `ENTITLEMENT`, `VALIDATION`, `DATA`, `CALCULATION`,
  `DEPENDENCY`, `CONFIGURATION`, `JOB`, `AGENT`, `SYSTEM`.
- `severity: string` — `info` | `warning` | `error` | `critical`.
- `recoverability: string` — `retry` | `after_user_action` | `permanent` | `unknown`.
- `message_key: string` / `action_key: string` — localization keys for client rendering
  (`errors.<code>.message` / `.action`, or family-level fallback keys for uncatalogued codes).
- `correlation_id: string` — request correlation identifier, echoed in the `X-Request-Id`
  response header.
- `params: object` — safe interpolation values extracted for translated client messages.
- `fallback_message: string` — optional English fallback text when present (`detail` string or
  `detail.message`).
- `operator_detail: string` — present **only** for authenticated `OPERATOR` / `ADMIN`
  identities (technical hint or exception class name on 500 faults; omitted for business users).
- `detail` — preserved unchanged as raised by the endpoint (`string`, structured `object`, or
  FastAPI's field-level validation list on 422 `RequestValidationError`).

Common status codes:

- `401` — authentication missing (`public_api_token_missing`, `unauthenticated`,
  `identity_bearer_missing`, `operator_principal_missing`).
- `403` — authentication invalid or policy denied (`public_api_token_invalid`,
  `identity_role_forbidden`, `permission_denied`, `commercial_access_not_granted`,
  `entitlement_denied`, `export_denied`, `book_outside_scope`, `origin_not_allowed`,
  `csrf_invalid`).
- `404` — unknown resource or unmatched route (`not_found`, `optimization_run_not_found`, ...).
- `422` — request validation or bounded-read/business rejection (`validation_failed`,
  `read_bound_exceeded`, ...).
- `503` — runtime dependency or configuration unavailable (`runtime_db_unavailable`,
  `runtime_db_timeout`, `runtime_db_commit_unconfirmed`, `runtime_db_required`,
  `public_api_token_not_configured`, `governed_audit_write_failed`).

See [SDK Troubleshooting](../sdk/TROUBLESHOOTING.md#read-the-error) for Python SDK handling
(`NexusAPIError`) and [Product Error Taxonomy](../engineering/Architecture-V2/W8-01_ERROR_TAXONOMY.md)
for the full specification.

## Status semantics

Optimizer/workflow `status` values map to the ontology `StatusKind`
(SUCCESS | PARTIAL | BLOCKED | UNKNOWN). Raw solver endpoints
(`/api/optimization/*`) return `optimal | feasible | infeasible` in `data`
and the mapped `StatusKind` in persisted runs.
