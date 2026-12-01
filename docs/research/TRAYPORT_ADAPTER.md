# Trayport integration research

Nexus already imports customer-exported L1 CSV through its licensed quote
import. Its Trayport connector is a shell. This spike adds an offline review
file for a mapped Joule listing, reusing the quote replay assessment. The JSON
is a Nexus format and is not a Trayport import or API format.

Use the synthetic inputs in QUOTE_REPLAY_PREFILL.md and a third JSON file:

```json
{"nexus_instrument":"fixture-TTF-Jan27","joule_instrument_id":"synthetic-listing","price_unit":"EUR/MWh","tick_size":"0.05"}
```

```sh
python -m scripts.research.trayport_draft request.json quotes.json mapping.json --expires-at 2026-11-30T15:00:05Z
python -m pytest -q tests/unit/test_research_trayport_draft.py tests/unit/test_quote_prefill_replay.py tests/unit/test_licensed_quote_import.py
```

For a connected adapter, obtain the customer's entitled Joule Direct SDK
version, an approved test account and exact product identifiers. Confirm
whether Joule or autoTRADER exposes a supported inactive-draft interface
and its field contract. Keep licensed quote intake and desktop draft
handoff independent. Venue-side staging, submission and strategy activation
are outside this offline experiment.
