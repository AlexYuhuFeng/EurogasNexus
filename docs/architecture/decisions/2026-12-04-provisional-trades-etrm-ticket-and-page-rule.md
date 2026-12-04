# ADR Decision 44: Provisional trades before the ETRM books them, a pre-filled ETRM ticket, and when a page is earned

- **Status:** Proposed. The owner asked for it on 2026-12-04; it is accepted when the owner merges
  this change.
- **Date:** 2026-12-04
- **Decision makers:** Owner
- **Amends:** [Decision 11](../ARCHITECTURE_DECISION_RECORD.md#decision-11-product-boundary-is-decision-support-only)
  (product boundary), AGENTS.md rules 8 and 9, Architecture V2 constitution rule 28, and the
  page sentence of [the business workflow redesign](2026-10-23-business-workflow-redesign.md).

## Context

The boundary rules were written when Nexus was a research tool beside the desk. Decision 11 forbids
"trade capture" and "ETRM replacement behavior", rule 9 says a new capability does not earn a new
page, and the same list is repeated in about a dozen documents (the product boundary policy, the
research-only compliance note, the API contract and route blueprint, the security scope, the
feature request template).

The desk now works inside Nexus during the day. The owner decided on 2026-12-04:

1. The ETRM is the sole authoritative record of every trade.
2. Nexus must still see a trade the moment it is done, or it cannot optimise during the day: the
   ETRM is not fast, and traders may book a phone trade there only at the end of the day.

Read literally, the old rules forbid the second point. They also forbid a page whose job no
existing page serves, and still list live commercial connectors and company sign-in as out of
scope, though rule 19 (live by default) and the delivered enterprise sign-in have overtaken both.

## Decision

1. **The ETRM is the record; Nexus keeps a provisional copy.** Nexus MAY hold the desk's trades as
   a provisional copy, from two sources only: the venues' own trade feeds (exchange and broker
   trade or drop-copy feeds, through the customer's own entitlement), and a phone trade recorded
   once in Nexus. Each copy is marked provisional wherever it is shown or used (position, limits,
   P&L, the daily pack). When the ETRM's bookings are read, each booking replaces its provisional
   trade, matched one to one on Nexus's id carried in an ETRM field or on the venue's own
   reference. Only what does not match is an open difference, and the ETRM's booking wins.
2. **A pre-filled ETRM ticket is allowed; writing the ETRM's books is not.** For a phone trade,
   Nexus MAY pre-fill a ticket in the ETRM's own fields: a file for the ETRM's import, or a call to
   the ETRM's own import interface where the firm provides one. The ETRM's own controls decide
   whether it is booked. Nexus MUST NOT edit, cancel or delete a booking in the ETRM, change the
   ETRM's configuration or tables, or present its copy as the official record.
3. **Nexus's own trade tables hold only what the ETRM lacks.** Trade fields mirror the ETRM's names
   and units; Nexus adds the decision behind a trade, the provisional state and the ticket's status.
4. **The rest of the boundary stays.** Nexus does not send, amend or cancel an order or a bid by
   itself (it may pre-fill one in the firm's execution tool, where a trader confirms it). It does
   not submit nominations (it prepares the instruction sheet), settle, account, give legal advice
   or official recommendations, auto-trade, or replace the firm's own sign-off.
5. **A page is earned by a job.** A new page is allowed when it serves a job and workflow that no
   existing page serves (someone does it, at a step of the desk's day), written down in the design
   system's Pages guide. Otherwise the capability joins the page whose job it serves. A technical
   module still earns no page because it exists, and one piece of information has one home: a page
   links to the page that owns a figure rather than repeating it.
6. **Stale scope lines are removed.** Live commercial connectors are allowed through the
   customer's own entitlement (rules 18 and 19). Company sign-in (OIDC) is delivered for
   single-organisation deployments (SECURITY.md) and is no longer listed as out of scope.

## Alternatives considered

- **Keep Decision 11 as written, read trades only from the ETRM.** Nexus would see a phone trade
  only after the ETRM booked it, often at the end of the day, so the live position, limits and
  opportunities would be wrong all day. Rejected by the owner.
- **Make Nexus the record of trades.** A trade-capture and accounting system with a different
  regulatory and audit burden, the cost the Architecture V3 plan (section 8.1) puts at a year or
  more. Rejected: the owner decided the ETRM is the sole authority.
- **Two blotters reconciled at the close (main today).** Every trade typed twice, and every row
  needs a note at the close. Rejected: double entry breeds differences.

## Affected owners

The desk (traders record phone trades once and assign trades); whoever runs the ETRM (the import
layout, the field that carries Nexus's id, how soon a booking can be read); the administrator
(trade feeds and their credentials in Data sources).

## Non-goals

- No order, bid, nomination, settlement or payment instruction is sent by Nexus.
- No change to the ETRM itself.
- No new service or datastore: feeds run in the existing worker and store in PostgreSQL (rule 5).
- No code in this change: it changes the rules. Building the copy, the ticket and the feeds is
  separate work, each with its own tests.

## Consequences

- The design system shows a Trades task in the Book area and a Close the business day page where
  the ETRM's bookings replace the provisional trades.
- Every place that shows a provisional trade says so; the daily pack is built from the ETRM's
  bookings once the day is closed.
- One-to-one matching needs an ETRM field that can carry Nexus's id; until the ETRM's owner
  confirms one, matching falls back to the venue's reference and terms, and a term match is shown
  as such.
