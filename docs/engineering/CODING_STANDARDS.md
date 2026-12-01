# Coding Standards

[简体中文](CODING_STANDARDS-CN.md)

This file is the canonical English coding-standards authority for Eurogas Nexus.
Baseline: the [Google Python Style Guide](https://google.github.io/styleguide/pyguide.html)
and [PEP 8](https://peps.python.org/pep-0008/), specialized for this repository.
Enforcement: the `ruff` rule set plus `tests/contract/test_docstring_policy.py`;
this document is the reference for code review and new contributions.

---

## 1. Style Baseline

- **Line length**: 100 columns (`pyproject.toml` `line-length = 100`; the Google default of 80
  columns does not apply here — project configuration governs).
- **Rule set**: `ruff` `select = ["E", "F", "I", "B", "UP", "W", "D301", "D417"]` with
  `pydocstyle.convention = "google"` — errors, unused code, import sorting, bug-prone patterns,
  `pyupgrade` modernizations, whitespace, raw docstring escapes, and Google-style `Args:`
  completeness. Do not add new `# noqa` suppressions to mask rules; when an exception is genuinely
  required, state the reason on the same line.
- **Formatting**: Follow `ruff check --fix` output; do not debate formatting choices manually
  where `ruff` is deterministic.

## 2. Naming

| Object | Convention | Example |
|---|---|---|
| Module | `snake_case` | `route_cost_service.py` |
| Class | `CapWords` | `PortfolioOptimizationResult` |
| Function / method | `snake_case` | `optimize_resource_pool` |
| Constant | `UPPER_SNAKE_CASE` | `MAX_ARCHIVE_BYTES` |
| Private member | Single leading underscore `_` | `_resolve_gie_key` |
| Type variable | `T`, `TResult` | `SdkResult[T]` |

Key rules:
- Prefix private members with `_`; reserve double underscore `__` for avoiding inheritance
  name clashes, not for "hiding".
- Prefix boolean predicates with `is_`, `has_`, or `can_` (for example,
  `is_gas_price_observation`).
- Keep acronyms consistently uppercase or lowercase (`HTTPError`, `http_client`), never mixed.
- Avoid shadowing Python built-ins (do not name variables `list`, `input`, `id`, etc.).

## 3. Type Annotations

- Annotate all public APIs completely: function parameters, return types, and dataclass fields.
- Use `X | None` for nullable types (Python 3.11+, `target-version = "py311"`); do not use
  legacy `Optional[X]`.
- Always parameterize collection element types (`list[str]`, never bare `list`).
- Read functions that may fail cleanly should return `X | None`, and callers must handle `None`
  explicitly (never coerce missing values to `0`).

## 4. Docstrings (Google Style)

All public modules, classes, and functions must carry a docstring. Template:

```python
def evaluate_freshness(
    expectation_minutes: int,
    last_observed_at_utc: datetime | None,
    now_utc: datetime | None = None,
) -> FreshnessStatus:
    """Evaluate whether the newest observation satisfies the expectation.

    Args:
        expectation_minutes: Positive expectation window in minutes;
            non-positive means no expectation declared (unknown).
        last_observed_at_utc: Newest observation time; None when absent.
        now_utc: Evaluation clock; defaults to ``datetime.now(UTC)``.

    Returns:
        ``LIVE`` when the observation is inside the window, ``STALE`` when
        older, ``UNKNOWN`` when no observation or no expectation exists.

    Raises:
        ValueError: When ``expectation_minutes`` is not an integer-like value.
    """
```

Key rules:
- Summary line: imperative or declarative sentence ending with a period, on a single line.
- Include `Args`, `Returns`, and `Raises` sections only when applicable; because parameter types
  are already in the signature, do not repeat types in docstrings — describe semantics and
  constraints instead.
- Private functions (`_` prefix) may use a single-line summary docstring.
- Document dataclass field semantics in the class docstring rather than repeating per-field docs.

## 5. Comment Language Policy

- **Docstrings must be in English** (for toolchain compatibility, international collaboration,
  and alignment with OpenAPI/contracts).
- **Critical inline comments** may be written in English or Chinese (or bilingual for complex
  regulatory or market-convention rules) to explain **why**, not **what**:
  ```python
  # Audit item 3: having records does not mean active; expired data must be marked stale.
  if source.get("freshness_status") == "stale":
      return "stale"
  ```
- Complex domain rules (regulations, gas-day conventions, market settlement semantics) should
  carry clear bilingual or English notes consistently within the same file.
- Never write comments that merely restate the code (`i += 1  # increment i`); comments must
  capture constraint origin, trade-offs, counterexamples, or audit references.

## 6. Structure and Responsibilities

- Keep modules single-responsibility; split files exceeding ~700 lines into pure-data or
  pure-logic submodules (for example, `sources.py` -> `domain/ingestion/source_registry.py`).
- Keep functions short (prefer < 40 lines); extract complex algorithms into private helpers with
  focused unit tests.
- Import ordering is enforced by `ruff` `isort`; `import *` is forbidden.
- Domain modules (`domain/`) must not import web frameworks or DB sessions (enforced by
  import-boundary contract tests); DB access belongs strictly in `db/repositories/`.
- Clients (Web / SDK / CLI) access data exclusively through the `/api` or SDK boundary — never
  connect directly to PostgreSQL or import backend domain modules.
- Internal SDK HTTP helpers (`_get` / `_post`) return the complete `{data, meta}` envelope,
  and each `fetch_*` function unpacks `["data"]` consistently per endpoint shape.
- Always use `Field(default_factory=...)` for mutable Pydantic field defaults; never use bare
  mutable defaults such as `list[str] = []`.

## 7. Frontend TypeScript

- Follow the Google TypeScript Style Guide: explicit types, prefer `interface` over `type` for
  object contracts, `PascalCase.tsx` for component files, and `camelCase.ts` for utilities.
- Keep state updates immutable (new objects/spreads in Zustand `set`).
- Keep derived business logic in pure modules under `clients/web/src/app/*.ts`; components
  handle presentation only.
- Keep DTO types aligned with backend contracts; schema changes must update contract parity
  tests such as `tests/contract/test_sdk_backend_parity.py`.

## 8. Testing

- Name tests `test_<behavior>_<condition>`; assert contract behavior rather than private
  implementation details.
- Mock or fixture network and database dependencies (`monkeypatch`); tests must never call live
  external APIs by default.
- Contract tests (`tests/contract/`) lock cross-surface invariants; behavior changes must update
  the corresponding contracts.
- Tests are part of the specification: when updating conventions or core modules, update the
  checked module list in `tests/contract/test_docstring_policy.py` alongside the change.

## 9. Enforcement

```bash
ruff check .                          # Style, imports, lint rules
pytest -q tests/contract              # Contracts (including docstring policy)
python -c "from apps.api.main import app; print('app import ok')"
```

New code must pass all commands above before commit. The docstring policy for core modules is
enforced by `tests/contract/test_docstring_policy.py`: missing docstrings on public classes
or functions in checked modules fail the contract test.
