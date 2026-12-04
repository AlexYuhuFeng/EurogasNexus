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
  agent or seller); the overrun charge, a stated rate or (GB) a multiple of the highest
  capacity price;
- the nomination times, where the contract states its own: the scheduling agent's cut-off for
  the desk's instruction, the TSO's nomination deadline and the last renomination (unstated,
  the system's own; see Methodology);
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
| Instruction to the scheduling agent | `gas_day_nomination_events` | prepared, marked as sent (who, when recorded, and `sent_at_utc`, when it was actually sent), confirmed with the quantity; recording sends nothing |
| Benchmark values | `beach_benchmark_values` | typed by hand (who, when) or imported from the customer's exported file (its name and SHA-256 kept, never the file) |

The product never fetches, embeds or ships a publisher's values. Where no value is entered for
the period and the contract's series is public, the cost read forms it from the public prices
the product already holds under the firm's consent, as the series' methodology in force says
(never for a licensed series): see [Benchmark methodologies](BENCHMARK_METHODOLOGY.md).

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

## Methodology and sources

Checked against the public rule texts; the contract decides what the seller bears.

**Overrun.** GB: the overrun quantity is the amount by which the shipper's allocated input
(the sum of its UDQIs at the aggregate entry point) exceeds the entry capacity it holds, fully
adjusted (UNC TPD Section B 2.12.2). The charge is that quantity times the greatest of the
prices listed in B 2.12.3, the first being a multiple of the highest bid price for capacity
allocated for the day ([UNC TPD Section B, Ofgem copy](https://www.ofgem.gov.uk/sites/default/files/docs/2005/04/10565-02_tpd_b_0.pdf)).
The entry multiplier has been 3 since 1 October 2020
([Ofgem decision on UNC 0716](https://www.ofgem.gov.uk/sites/default/files/docs/2020/09/unc_716_716a_final_decision_letter.pdf);
the [Joint Office charging guide](https://www.gasgovernance.co.uk/sites/default/files/related-files/2025-11/Charging%20Guide%20Version%202.0.pdf)
says "3 times the highest price paid"). The GB templates state `multiplier = 3` of the
`highest_capacity_price`: the product takes the highest price among the bookings recorded for
the day, while the TSO takes the highest any shipper paid, so its invoice can be higher. On
the continent each TSO sets its own overrun charge; the template states a rate. Planning reads
overrun on the expected flow; the pass-back reads it on the allocation, and says "estimate"
when no allocation is recorded.

**Imbalance.** The network codes cash out two-sided: a short day at the system buy price, a
long day at the system sell price. GB: UNC TPD Section F 2.3.1, with SMP buy the greater of
SAP plus the default differential and the highest market buy action, and SMP sell the lesser
of SAP less the default and the lowest sell action (F 1.2.1;
[TPD Section F](https://gasgovernance.co.uk/sites/default/files/related-files/2024-03/8_tpd_section_f_-_system_clearing_balancing_charges_and_neutrality.pdf)).
Continental: Regulation (EU) 312/2014 Art. 21 (daily imbalance quantity = inputs - off-takes)
and Art. 22 (marginal sell price when positive, marginal buy price when negative, each against
the weighted average price with a small adjustment;
[ACER copy](https://www.acer.europa.eu/en/Gas/Framework%20guidelines_and_network%20codes/Documents/EC%20reg%20NO%20312-2014%20BAL%20NC.pdf)).
The TSO cashes out the shipper's whole portfolio in the balancing zone, not one contract. The
pass-back line prices the seller's deviation (allocation - the scheduling agent's confirmed
quantity) at the premium of the system buy price over the reference (short) or the discount
of the system sell price under it (long), with both prices shown. Only the gas day's own
published prices settle a line; otherwise the approved assumption is used and the line says
it is an estimate.

**Instruction time.** Two times are kept: when the instruction was recorded and when it was
actually sent (`sent_at`); the deadlines are read against the sent time, and where none was
stated the read says the recorded time stood in. The TSO's times, local to the system: GB,
14:30 UK time on the day before (UNC TPD Section C 1.2, "Input Nomination Time"), with
renominations to 03:00 within the gas day (C 4.1.3(b);
[TPD Section C](https://gasgovernance.co.uk/sites/default/files/2023-06/5%20TPD%20Section%20C%20-%20Nominations.pdf));
continental, 13:00 UTC in winter and 12:00 UTC in summer on the day before, which is 14:00
CET/CEST, with renominations to three hours before the end of the gas day (Regulation (EU)
312/2014 Art. 14(1) and 15(1)). The continental times bind interconnection points; at other
entry points the national rule applies (Art. 18), so a contract may state its own. The read
says whether the instruction went before the scheduling agent's cut-off (where stated), before
the TSO's deadline, only in time for a renomination, or after renominations closed. What the
TSO received is the scheduling agent's submission; its confirmation is the record of that.

## Endpoints

Reads need `portfolio.read`:

- `GET /api/desk/beach/operations`: today and tomorrow per contract (expected flow, nomination
  status, capacity held against need by stage, next deadline, instruction status with its
  sent time read against the deadlines, confirmed quantity), each figure with unit, source and
  as-of. SDK: `fetch_beach_operations`.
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
