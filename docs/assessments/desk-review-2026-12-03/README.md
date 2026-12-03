# Desk review, 2026-12-03

Three reviews of the product at `229bdfe`, made for the owner before the whole client was
redesigned. They are the factual basis for the work that follows.

| File | What it is |
| --- | --- |
| [SERVER_REVIEW.md](SERVER_REVIEW.md) | The server, architecture, SDK and API after the 47 commits `ae99d3f..229bdfe`: what each engine does, whether it is correct and measurably better, defects to fix, tests to add. Verdict: keep everything, fix a short list. Its confidentiality finding was fixed in `41f8e2b`. |
| [CLIENT_INVENTORY.md](CLIENT_INVENTORY.md) | Every screen, tab, menu and drop-down of the web client, the redundancy map (the same information on several screens), design-system deviations, and where each capability should live. |
| [CARGO_WALKTHROUGH.md](CARGO_WALKTHROUGH.md) | One regas-agency cargo taken through the product as a trader would, from the auction to arrival, with delays, early arrival, price moves and an outage: what the product answered, what it got wrong, what is missing, 21 defects with reproduction steps, and the specification for "solve and present". |

The screenshots and raw outputs they cite were in the reviewers' scratch folders and were not
kept in the repository. Every figure in them was invented or simulated, except published
reference prices fetched under the consents recorded in `docs/legal/DATA_SOURCE_TERMS.md`.
