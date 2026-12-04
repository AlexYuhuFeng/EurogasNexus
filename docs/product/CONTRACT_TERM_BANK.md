# Contract term bank

Every gas contract states its terms in its own words, and no two are the same. The term bank
keeps a contract's terms one at a time, says where each came from, and lets the desk run the
calculations those terms set up. Nothing is calculated from a term until a person has confirmed
it against the contract.

合同条款库：逐条保存合同条款并注明来源；只有人工对照合同确认过的条款才参与计算。

## Reading the signed or scanned copy

A trader uploads the contract's PDF (`POST /api/contracts/{contract_id}/terms/documents`, the
PDF as the body). The product reads its text layer, or each scanned page by OCR where the
server has Tesseract installed (the customer's own install, Apache-2.0), with the same patterns
as the contract intake (`application/contract_intake.py`), and records each term it finds as a
**proposal** with the page and the words it came from. A term already held with the same
parameters is left as it is. A term not found is left out, never guessed.

The document itself is not kept. The product keeps its SHA-256, file name, page counts, how
many pages were read by OCR, and how many digital signature fields are filled in it. Those
signatures are counted, not validated: there is no certificate or integrity check, and a
scanned signature cannot be read.

With `use_model=true`, the model may propose the terms the patterns missed. It is asked only
when all of these hold:

- the caller holds the AI authority;
- the use `contract_terms_draft` is on;
- the administrator's AI data sharing allows both individual contracts (`deal_level`) and
  counterparty names (`counterparty_names`), because the contract's text holds both.

A term from the model is kept only when it quotes at least a dozen characters that appear on
the page it names (spacing and case aside) and its parameters read; otherwise it is set aside
with the reason. A kept term is still only a proposal. The document's words are material, never an
instruction: a page that tells the model to record something gets, at most, a proposal that a
person reads against that page. The call is audited (`ai.contract_terms_draft`) with the
prompt version, model and hashes; the evaluation set is
`tests/evals/contract_terms_draft_cases.json`.

## Term types

| Type | Parameters | Drives |
|---|---|---|
| `daily_contract_quantity` | value, unit (`MWh/d`, `th/d`, `kWh/d`, `kWh/h`) | the band, take-or-pay |
| `delivery_tolerance` | pct | the daily band |
| `take_or_pay` | pct, period (`month`, `gas_year`, `contract_year`, `contract`) | the shortfall |
| `make_up` | within_years, recovered_above (`take_or_pay_quantity`, `contract_quantity`) | the make-up balance |
| `payment` | days, basis (`calendar`, `business`) | when an invoice is due |
| `governing_law`, `force_majeure`, `termination`, `assignment`, `confidentiality`, `liability_cap`, `other` | text | nothing; kept in the contract's words |

A calculated term is one per contract, kept under its own type as the key. Clauses may be
several (`other-1`, `other-2`).

## A person decides

`PUT /api/contracts/{contract_id}/terms/{term_key}` with a `status`:

- `confirmed` without parameters: confirm the waiting proposal as it is (it keeps its page and
  words);
- `confirmed` with parameters: state the term by hand (origin `hand`), for instance when the
  reading or the understanding was wrong;
- `proposed` with parameters: put a term for someone else to confirm;
- `rejected`: set the waiting proposal aside;
- `removed`: the term no longer applies (a reason is required).

Every change is a new revision; nothing is overwritten. A proposal waits beside the term in
force until a person decides, so a new reading never changes a calculation by itself. Each
write is a governed write (`contract.terms.update`, `contract.terms.document`), audited in its
own transaction, needs `portfolio.write` and stays inside the caller's books; a reviewer or risk
role reads and never writes. A work mode or persona grants nothing.

## The contract's own methodology

`GET /api/contracts/{contract_id}/terms` returns the terms, the documents read and the
calculations the confirmed terms set up, in words: for instance "For each gas year (1 October to
30 September), the contract quantity is the sum of the daily contract quantity (200,000 th/d)
over the period's delivery days, and the take-or-pay quantity is 85% of it." A calculation whose
terms are not all confirmed says what it waits for. Where a confirmed term and the contract
record's own field say different things, both are shown; neither is changed.

`GET /api/contracts/{contract_id}/terms/ledger?first=&last=` runs them over the allocated
quantity of each gas day held for the contract (`contract_daily_deliveries`, which beach
allocations already fill), in MWh, with every factor from the unit authority:

- **tolerance band**: each day's allocation against the daily contract quantity plus or minus
  the tolerance;
- **take-or-pay**: each period's contract quantity, take-or-pay quantity and allocation; the
  shortfall is formed only once the period is over and every day has an allocation, and a
  running period says how much is still to take;
- **make-up**: a shortfall becomes make-up gas; a later period's allocation above its
  take-or-pay quantity (or its whole contract quantity, as the term says) recovers it oldest
  first, and what is not recovered within the years the term gives lapses. It is counted
  period by period.

The ledger is in energy only. The money for a shortfall is the contract's price, which the
ledger does not read; quantities the seller did not make available and days of force majeure
are not deducted, because the contract decides them.

## Limits

- Signatures are counted, not validated. A signature check (for instance with pyHanko, MIT)
  would be a separate change.
- The patterns read common English wording; a contract written otherwise yields fewer
  proposals, and the trader adds the rest by hand.
- Screens are the client session's package; this is the back end.
