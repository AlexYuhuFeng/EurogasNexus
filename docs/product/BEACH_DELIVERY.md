# Beach-delivered gas

Status: back end built (2026-12-03). Screens are the client session's package.

Gas bought at a beach terminal: the seller nominates its production each gas day; the desk is
the shipper at the terminal's entry point into the hub, books entry capacity in stages (each
with its own window and deadline), and passes costs back to the seller as the contract says.
The product is a second screen: it records what happened and reads the position, cost and
performance from it. It never sends a nomination, an instruction, a bid or a settlement.

## The contract

A typed contract kind, `BEACH_SUPPLY` (see [CONTRACT_TYPES.md](CONTRACT_TYPES.md)), written
through the governed contract write with schema `beach-supply/v1`
(`domain/beach/terms.py`). The terms:

- seller, the desk's role (shipper), who nominates (the seller), quantity unit (th/d, MWh/d,
  kWh/d or kWh/h), DCQ and tolerance;
- the entry point (name, key, system GB or continental, hub);
- price: fixed, or benchmark + premium, in `price_terms` (`domain/lng/price_terms.py`, the same
  shape LNG contracts use);
- the benchmark series the price is read from, and whether it is licensed or public;
- the capacity plan: stages from the longer product to the shorter (annual, quarterly, monthly,
  daily, within-day), each with a cumulative target share of the expected flow, a booking
  window (days before the product period, local time) and who books it (desk, scheduling
  agent or seller); the overrun rate;
- the pass-back lines (entry capacity, commodity charge, overrun, imbalance, other): at cost,
  a share, or a rate;
- take-or-pay and make-up, stored as written and not computed yet.

Three templates are in `reference_data/desk/` (names and figures invented):

| Template | Price | Units | Capacity plan |
|---|---|---|---|
| `beach_contract_gb_day_ahead_premium` | NBP day-ahead of each gas day + 0.5 p/th | th/d, capacity kWh/d | 70 % annual, 90 % monthly, 101 % daily |
| `beach_contract_continental_fixed` | 31.25 EUR/MWh fixed | MWh/d, capacity kWh/h | 70 % quarterly, 101 % daily by the scheduling agent |
| `beach_contract_gb_month_average` | NBP month-ahead averaged over the month before delivery - 0.25 p/th | th/d, capacity kWh/d | annual, quarterly, daily |

Every unit goes through the unit authority (`domain/market/units`); there is no second
converter. A kWh/h figure counts the hours of its gas day (06:00 to 06:00 CET: 23 or 25 hours
on the clock-change days).

## Daily records

Every write is audited (`desk.beach` events) and needs `gas_day.record`, except benchmark
values, which need `portfolio.write`. A reviewer or viewer reads and never writes. Work mode
and persona grant nothing.

| Record | Stored in | Notes |
|---|---|---|
| Nomination received, allocation | `beach_daily_quantities` | each revision kept; the newest mirrored to `contract_daily_deliveries` in MWh |
| Capacity booked per stage, its confirmation | `capacity_bookings` | with the contract, stage, who booked it and when, who recorded it |
| Instruction to the scheduling agent | `gas_day_nomination_events` | prepared, marked as sent (who, when), confirmed with the quantity; recording sends nothing |
| Benchmark values | `beach_benchmark_values` | typed by hand (who, when) or imported from the customer's exported file (its name and SHA-256 kept, never the file) |

The product never fetches, embeds or ships a publisher's values.

## Calculations

- **Capacity**: need against held per gas day and stage; the shortfall, the next deadline in
  the entry point's zone (UK time for GB, CET or CEST by date on the continent) and in UTC, and
  what overrun would cost if nothing more is booked.
- **Daily cost** in the contract's own units and currency, each input with its source and
  whether it was entered by hand.
- **Pass-back** statement per line and day, each amount tied to the records it rests on. A line
  it cannot compute is listed and kept out of the total.
- **Hub balance contribution**: the beach intake, the rest of the book's flows at the hub, the
  imbalance and its cash-out cost.
- **Performance** against the benchmark alone and against benchmark + premium, per day and per
  period, side by side, in the book's P&L read (`GET /api/desk/deals/pnl`, `beach` block). A
  missing benchmark reads "not available: benchmark for <day> not entered", never zero.

FX: the cost read shows, day by day, the payable in a currency other than the book's base
currency (`fx_exposure`). It is an exposure read; no hedge is suggested.

## Endpoints

Reads need `portfolio.read`:

- `GET /api/desk/beach/operations`: today and tomorrow per contract (expected flow, nomination
  status, capacity held against need by stage, next deadline, instruction status, confirmed
  quantity), each figure with unit, source and as-of. SDK: `fetch_beach_operations`.
- `GET /api/desk/beach/templates`, `/contracts`, `/performance`, `/benchmarks`
- `GET /api/desk/beach/{contract_id}/capacity`, `/cost`, `/pass-back`, `/balance`

Writes:

- `POST /api/desk/beach/{contract_id}/nominations`, `/allocations`, `/capacity`,
  `/capacity/{booking_id}/confirm`, `/instructions` (`gas_day.record`)
- `POST /api/desk/beach/benchmarks`, `/benchmarks/import` (`portfolio.write`)

## Demo

The demo desk carries one beach contract, "Esker beach", on the UK book at about 20,000 th/d:
the annual stage booked, an overnight top-up booked to today and open for tomorrow (closing
tomorrow at 03:00 UK time), nominations, allocations to yesterday, the instruction confirmed
to today and marked as sent for tomorrow. Its benchmark values are simulated and marked so.
