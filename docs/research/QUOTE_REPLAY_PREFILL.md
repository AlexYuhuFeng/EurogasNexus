# Quote replay for draft-price qualification

Goal: demonstrate that an entitled future venue adapter can support a reviewable
draft price using only the quotes available at the decision time. This offline
spike uses synthetic normalized input. It has no network, persistence, API,
UI, or order submission interface. It imports no Kaspar or venue code.

Run `python -m scripts.research.replay_quote_prefill request.json quotes.json`.
For a synthetic request, use:

```json
{"instrument":"fixture-TTF-Jan27","source":"synthetic","side":"buy","quantity":"4","price_unit":"EUR/MWh","size_unit":"lot","as_of":"2026-11-30T15:00:00Z","max_age_seconds":5}
```

Synthetic quotes:

```json
[{"instrument":"fixture-TTF-Jan27","source":"synthetic","sequence":1,"snapshot":true,"available_at":"2026-11-30T15:00:00Z","observed_at":"2026-11-30T15:00:00Z","price_unit":"EUR/MWh","size_unit":"lot","bid":"31.25","ask":"31.30","bid_size":"10","ask_size":"10"}]
```

Expected status is candidate at 31.30 EUR/MWh, explicitly for human review.
A feed adapter would normalize channel sequence semantics and emit a snapshot
after recovery. Here sequence numbers are monotonic per source/instrument and
every event is a complete top-of-book update. There is no fill model or promise
that displayed size remains available. The candidate is omitted for gaps,
conflicts, stale or invalid quotes, mismatched units and inadequate size.

Claude can assess this on one customer-approved contract before considering
production integration. A CME customer could compare a normalized vendor
adapter with selected Kaspar MDP3 replay components. Use entitled fixtures and
check exact venue instrument mapping, tick size, lot size, permission to store
and replay, and the customer's draft interface before enabling a connector.
