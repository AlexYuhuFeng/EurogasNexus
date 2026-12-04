# Benchmark methodologies

A contract priced on a benchmark names a series (`nbp-da-assessment`) and an averaging rule
(the value of each delivery day, the average over the month before delivery, ...). The series
has a methodology of its own: the product it prices, how a delivery day's or a month's value is
formed, the unit, and since when. Publishers change methodologies; a desk that misses a change
prices on the wrong number. This page describes how the product keeps the methodology each
series is read by, shows it in the glossary, announces a change, lets the model draft a change
from a notice, and reads a public series from prices it already holds.

Code: `domain/benchmarks/methodology.py` (pure), `application/benchmark_methodology.py`,
`api/routes/public/benchmarks.py`. Seed: `reference_data/desk/benchmark_methodologies.toml`.
Table: `benchmark_methodology_versions` (migration `0104_benchmark_methodology`).

## A methodology version

`benchmark-methodology/v1`, one strictly validated block:

| Field | Meaning |
|---|---|
| `series`, `label` | the key a contract names and how the desk calls it (generic words) |
| `hub`, `product`, `averaging`, `n_days` | what is priced and how a period's value is formed, the same words as a contract's `price_terms.index` |
| `licence` | `licensed` (enters only through the customer's own entitlement) or `public` |
| `unit` | the unit values are published in; its currency is the hub's (NBP in GBP, continental hubs in EUR) |
| `value_rule_en`, `value_rule_zh_cn` | how one period's value is formed, in the desk's own words |
| `definition_en`, `definition_zh_cn` | what the series is |
| `reference` | where the methodology is written down (title, edition, section); never the document |
| `effective_from` | the first gas day the version applies to |
| `public_source` | for a public series the product holds: the stored product (`PVB day-ahead`) and tenor |

A licensed series has no public source. The version in force on a day is the latest whose
`effective_from` is on or before it. The product ships version 0 of four series (two GB, two
Iberian; names generic); the desk records the version it relies on as version 1 onwards. Rows
are never changed: a correction is a new version.

## Recording a version: four eyes and audit

`PUT /api/desk/benchmarks/methodologies/{series}` needs `portfolio.write`. It is a governed
write, `desk.benchmark_methodology.update`, under four eyes by default
(`governance/four_eyes.py`, approver: the desk): the call answers 202 with the proposal, each
changed field before and after; a different person with `portfolio.write` approves it through
`/api/portfolio/change-requests`. The version, its audit row and the proposal's approval are
written in one transaction. A reviewer, a viewer or a scheduler reads and never records; a work
mode or persona grants nothing. On a one-person installation an administrator can switch four
eyes off for this write (itself audited).

## The glossary and the change notice

Each series' version in force today is a glossary term, category `benchmark`
(`GET /api/glossary?category=benchmark`): the definition and the value rule in English and
Chinese, the unit, the rule in a line, and which version is in force, who recorded and approved
it.

When an approved version changes a series, one notification is queued (category `source`) for
the firm's channels: each changed field before and after, the date it takes effect, how many
of the recording person's contracts name the series, and, when the change alters how a
period's value is formed (product, averaging, unit, value rule, source), a warning to check the
values entered for periods from that date. `GET /api/desk/benchmarks/methodologies/{series}`
lists every version with what changed, and the caller's contracts that name the series: whether
each still fits the version in force and whether the version changed since the contract started.

## A model draft from a notice

`POST /api/desk/benchmarks/methodologies/{series}/draft` takes a notice the trader pastes (a
publisher's methodology change notice) and returns the model's proposed changes to the record.
The AI use is `benchmark_methodology_draft` (level `propose`, `domain/ai/register.py`):

- the model is shown the notice and the record's fields as held, nothing else;
- it may propose product, averaging, N, unit, value rule, effective date and reference, each
  with the sentence of the notice it rests on;
- a proposal is kept only when its field is one of those, its quotation (at least 12
  characters) is in the notice, and the record still reads with it (a PVB unit in USD is set
  aside: PVB is priced in EUR); everything else is listed as set aside with the reason;
- nothing is stored. A person reads the proposal, edits it and records it as a version, which a
  second person approves; the version keeps the notice's SHA-256 and that it was model-drafted,
  never the notice.

The call needs `portfolio.write` and the AI authority, honours the organisation's AI switch, and
is audited (`ai.benchmark_methodology_draft`, with the prompt version and hashes). The
evaluation set `tests/evals/benchmark_methodology_draft_cases.json` records model replies,
including one that followed an instruction planted in a notice, and what the checks keep.

## Reading a public series

A beach contract's cost read takes the benchmark value typed by hand or imported for the period
first. Where none is held and the contract's series is `public`, the value is formed from the
public prices the product already holds under the firm's written consent
(`application/public_prices`), as the version in force says:

- the value of each delivery day: the day-ahead price for that day;
- the average over the month before delivery: every month-ahead close for the delivery month
  traded in the month before, formed only once that month is over in the held prices;
- the average over the delivery month: every day of the month, formed only once each is held.

It is read only when the contract's index fits the version in force (hub, product, averaging,
licence); otherwise the price says where they differ. The input names its source ("read from
public prices held under consent"), the closes averaged and the methodology version. A licensed
series is never read this way, whatever the store holds; its values enter by hand or from the
customer's own file. No public source of an NBP day-ahead or month-ahead series is held today,
so NBP contracts keep entering their benchmark by hand or by import.

## Endpoints

- `GET /api/desk/benchmarks/methodologies` (`portfolio.read`): each series, the version in force
  today and the latest recorded.
- `GET /api/desk/benchmarks/methodologies/{series}` (`portfolio.read`): versions, changes and the
  caller's contracts that name it.
- `PUT /api/desk/benchmarks/methodologies/{series}` (`portfolio.write`, four eyes, audited).
- `POST /api/desk/benchmarks/methodologies/{series}/draft` (`portfolio.write`, AI authority,
  audited; stores nothing).

The screens are the client session's package (`tests/contract/test_surface_reachability.py`).
