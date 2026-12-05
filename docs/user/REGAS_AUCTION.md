# Regas auctions: reference slot prices, under the slot's contract

Desk → Cargoes → **Regas auctions** (`?workspace=market&task=auctions`). The second view of the one
LNG workspace, behind the switch at the top of Cargoes ("Cargoes in transit | Regas auctions").

When a terminal auctions a regasification slot, the screen works out two reference slot prices
for the trader's own decision, never an instruction: the **price at target margin** (the slot price
that leaves the desk its target margin) and the **break-even slot price** (the slot price at which
the desk nets zero). What the slot is worth depends on the **contract** it is used under:

- **Principal**: the desk buys the cargo (delivered at the terminal, DES, under the cargo owner's
  price terms), pays the slot and every cost of getting the gas to the hub, sells the gas at the
  hub and keeps what is left. The reference is the desk's own net, after its target margin.
- **Agency**: the desk books the slot and sends out the gas **for** the cargo owner, who keeps the
  gas and its price. The desk is paid a fee (fixed, a share of the owner's profit, or both, with a
  floor or a cap) and may carry some costs itself. The contract usually sets a **slot price limit
  under the contract**, measured against the owner: the least the owner must net per MWh, which the
  owner tells the desk (a contractual term).

Every contract can be different, so the screen does not know "principal" or "agency" as kinds: a
case reads its contract as **data** (which costs exist, who bears each, how each is measured,
whether the desk buys the cargo, who pays the slot, how the desk is paid, what the bid is measured
against) and computes from that. Three desk templates are starting points; each case keeps its own
copy, which the desk can change.

The screen computes and prepares. **It never bids, orders, nominates, invoices or books**
(`AGENTS.md` rule 8): a trader bids on the terminal's platform, puts hedges on in the execution
tool and sends the owner's statement themselves. "Prepare hedge orders" is shown disabled with the
note "later step; a trader confirms in the execution tool". Exchange exposure is shown, never
hedged by the tool.

## Words used here

- **Unloaded energy (E)**: the slot's energy, the cargo discharged into the terminal (MWh).
- **Sent out**: what reaches the grid after the terminal keeps its fuel and losses ("gas in kind").
- **Bearer**: who carries a cost line: the desk, the cargo owner, or both in a stated share.
- **Pass-through**: a cost the desk pays and recharges to the owner at cost (it nets to zero for
  the desk; the owner bears it).
- **Measured against**: whose minimum the reference slot price keeps: the desk's (its target
  margin), or the owner's (the slot price limit under the contract).
- **Remuneration**: what the owner pays the desk under an agency contract.
- **Residual exposure**: what still moves the desk's own account once the contract has said who
  bears what (the hub price for a principal; the profit share, a cost the desk bears, for an
  agent).

## The contract

### Choosing one

The new-case form has a **Contract** picker: the desk's templates, and "First version (the desk
carries every cost)", which is how every case worked before contracts existed. A template copies
its terms into the case; the case keeps that copy, so editing a template later never changes a
case already open. A template whose contract does not buy the cargo sets the offer to "No cargo
purchase (agency)".

On the case, the **Contract** section shows:

- the contract's name and kind, and "carried over from the first version" for an older case;
- **the question the contract leaves open**, when it does not say what the bid is measured
  against: "Is the reference the desk's own net, or the cargo owner's net proceeds?" with the two
  answers as buttons. Until it is answered there is no reference slot price, never a guess. A
  template chosen with only part of its bid limit section (a minimum, say) keeps the template's
  other fields, what it is measured against included;
- **figures the contract sets** that are not held yet (a fee, a share, a floor, the owner's
  minimum, a demurrage rate): each can be entered, and is then marked with who entered it and
  when. A cost the terminal operator or another body **publishes** is entered on its cost line
  instead; until then the line says "not held: published by the terminal operator" (or the port
  authority, the transmission system operator, the grid operator), never zero;
- **who nets what**: at the reference slot price, at the auction's current level (and before the slot when
  neither exists): the slot price, the desk's total and per MWh, the owner's total and per MWh,
  and for an agency contract the desk's remuneration;
- **what a day late or early does**: to the reference slot price, to the desk and to the owner. The send-out
  moves with the ship; where that takes send-out days past the slot's last day (or before its
  first), each row says how many, and a case entered as late or early says so in words: the
  figures assume the terminal agrees to send out on those days under the slot;
- **the exchange exposure** when the cargo is paid in another currency than the hub's: the
  payment, what recorded hedges cover, what is open, and what a 1 % move costs;
- **the risks the desk keeps** under this contract, in words;
- **send-out per day** as a table of MWh per day, with the terminal's minimum and maximum
  send-out per day; the server refuses a profile that does not add up to the slot or breaks a
  limit, and says which day;
- for an agency contract, the **owner statement** (PDF or XLSX, English or Chinese).

Every cost line on the case also shows **Borne by** (the desk, the cargo owner, shared).

### How the reference slot prices are found

The contract splits every amount between the two parties. For any slot price B:

    desk + owner = hub revenue − every cost − B        (the cargo price and the desk's fee
                                                        move money between them; they cancel)

The reference slot price is the B at which the measured party nets exactly its minimum (the
price at target margin for the desk, the slot price limit under the contract for the owner):

- measured against the **desk**: the desk's net after the slot = its minimum (a margin per MWh
  sent out, or a total);
- measured against the **owner**: the owner's net proceeds after the slot and the desk's fee =
  the owner's minimum (per MWh unloaded, per MWh sent out, or a total).

A profit share, a floor or a cap makes the party's account a broken line in B; the price is solved
exactly on each straight piece (no search, no rounding). Where the account is flat at the minimum
(a 100 % share, say), it is the highest slot price at which the party still nets it. Two
cases give no number, and the answer says which:

- the measured party keeps its minimum **whatever the slot costs** (for example the owner pays the
  slot and the desk's fixed fee is measured): "No slot price limit under the contract", with a
  request to check who pays the slot and what the price is measured against;
- the measured party reaches its minimum **at no slot price** (the desk's fee is below the desk's
  minimum, say): **Stop**, with the minimum that cannot be reached; that explanation is the
  headline where the figure would be.

The **break-even slot price** is the B at which the desk nets zero (its target margin left out),
solved the same way. It is absent where the slot price does not move the desk's net (the owner
pays the slot), never invented.

### Worked examples, one per template

All three use the first version's market: a TTF slot of 1,000,000 MWh unloaded, sent out evenly
over 10 to 13 January 2027 at 30.00, 30.40, 30.80 and 31.20 EUR/MWh; gas in kind 1 %; regas fee
450,000 EUR; entry 0.50 EUR/MWh sent out; hedging at the desk default of half a bid/offer of
0.05 EUR/MWh (no quotes held). So:

    sent out   = 1,000,000 x 0.99                            =    990,000 MWh
    hub value  = 250,000 x (30.00 + 30.40 + 30.80 + 31.20)   = 30,600,000.00 EUR
    gas in kind (1 %)                                       =    306,000.00
    entry      = 990,000 x 0.50                              =    495,000.00
    hedging    = 990,000 x 0.05 (sell January)               =     49,500.00

**Principal, DES purchase** (`regas_contract_principal_des.toml`). The desk buys at 28.00 EUR/MWh,
pays port dues of 120,000, finances the cargo payment at 4.0 % for 30 days (ACT/365) and keeps at
least 0.25 EUR/MWh sent out. Demurrage, 40,000 a day, applies only when the ship is late.

    desk before the slot = 30,600,000 − 306,000 − 450,000 − 495,000 − 120,000 − 49,500
                           − 92,054.79 (28,000,000 x 4 % x 30/365) − 28,000,000  = 1,087,445.21
    price at target margin = 1,087,445.21 − 0.25 x 990,000                       =   839,945.21
                           = 0.8399 EUR/MWh unloaded
    break-even slot price  = 1,087,445.21 (the desk nets zero)  = 1.0874 EUR/MWh unloaded

At that price the desk nets its 247,500 minimum and the owner receives 28,000,000 for the cargo.
One day late moves the price at target margin by +297,000 (the days slide onto higher prices) − 3,068.49 (one
more day of money) − 40,000 (demurrage) = +253,931.51; one day early by −346,500 + 3,068.49.

**Agency, fixed fee** (`regas_contract_agency_fixed_fee.toml`). The owner keeps the gas, carries
the terminal costs, the hedging and the slot; the desk pays port dues of 120,000 and recharges
them at cost; the desk earns 0.12 EUR/MWh sent out and carries balancing at 0.03 EUR/MWh sent out;
the owner must net 29.00 EUR/MWh unloaded.

    owner before the slot and the fee = 30,600,000 − 306,000 − 450,000 − 495,000 − 120,000
                                        − 49,500                                 = 29,179,500
    desk fee                          = 0.12 x 990,000                           =    118,800
    slot price limit under the contract = 29,179,500 − 118,800 − 29,000,000       =     60,700
                                      = 0.0607 EUR/MWh unloaded
    desk                              = 118,800 − 29,700 balancing = 89,100 at any slot price
                                        (so no break-even slot price is given)

The desk's residual exposure is the balancing charge; the hub price and the slot are the owner's.

**Agency, profit share** (`regas_contract_agency_profit_share.toml`). As above without port dues;
the desk earns 20 % of the owner's net (slot included) above 28.50 EUR/MWh unloaded, at least
50,000; the owner must net 29.00 EUR/MWh unloaded.

    owner before the fee = 29,299,500 − B;  profit above the base = 799,500 − B
    29,299,500 − B − 0.2 x (799,500 − B) = 29,000,000   →   B = 174,500, fee 125,000
    desk = 125,000 − 29,700 balancing = 95,300

With the base at 28.95 instead, 20 % of the profit (20,000 at that bid) is under the floor: the
fee is 50,000 and B = 249,500. The desk's residual exposure is the share: it moves with the hub.

### A formula on Henry Hub, with the units

A cargo priced at 120 % of Henry Hub plus 4.50 USD/MMBtu, January Henry Hub at 3.00 USD/MMBtu,
0.92 EUR per USD:

    (1.2 x 3.00 + 4.50) USD/MMBtu = 8.10 USD/MMBtu
    x 3.412141633 MMBtu per MWh   = 27.63835 USD/MWh
    x 0.92 EUR per USD            = 25.4273 EUR/MWh

The case states the formula as written ("1.2 x HH + 4.50 USD/MMBtu"), the factor and the rate it
used. The formula is short Henry Hub in January: the hedge it implies is to buy it back. The
cargo study (Cargo economics) prices a DES formula through the same conversion, so a price means
the same in both.

These examples are the hand-worked tests in `tests/unit/test_regas_contract.py`.

### A new kind of contract, without code

A contract is a TOML file in `src/eurogas_nexus/reference_data/desk/` whose name starts with
`regas_contract_` (or a file of that name in the folder named by `EUROGAS_NEXUS_DEAL_FORMATS_DIR`).
Nothing in the code refers to a template by name: a new file appears in the picker. Its parts:

| Part | What it says |
|---|---|
| `name`, `role`, `description` | Words shown on the case; `role` is a label, not a branch in the code |
| `[delivery]` | `term` (DES or FOB) and `shipping_borne_by` |
| `[cargo] purchase` | Whether the desk buys the cargo; if not, there is no cargo price |
| `[revenue] desk_share_pct` | The share of the hub proceeds that is the desk's (100 principal, 0 agency) |
| `[slot]` | `bearer` (desk, owner or shared) and `desk_share_pct` when shared |
| `[[element]]` | One cost each: `key`, `label`, `measure`, `source`, `bearer` and the options below |
| `[remuneration]` | `paid_by`; `[[remuneration.fixed]]` with `amount` and `basis`; `[remuneration.share]` with `pct`, `of` (payer_net or revenue), `above_per_mwh`, `include_slot`; `floor`, `cap` |
| `[bid_limit]` | `measured_against` (desk, owner, or empty to ask), `minimum`, `basis` |
| `notes` | Lines of text kept with the case |

An element's `measure` is one of per_cargo, per_mwh_unloaded, per_mwh_sent_out, per_day,
percent_in_kind, capacity_x_tariff, hedge_spread, financing. Its `source` says where the figure
comes from: published (with `figure` = regas, gas_in_kind, entry or terminal_other when the
product holds it, and `published_by` for the words shown when it does not), register, contract
(the figure is in `value`, or empty for "set by the contract"), hand, or computed (with a
`default`). Options: `pass_through = true` (the desk pays and recharges), `when` = always, late or
early with `free_days`, `days` for a fixed number of days, `capacity` for capacity x tariff,
`financing_on` = cargo_payment or hub_value, `desk_share_pct` for a shared cost, and a `note`.
A figure left as `""` is "set by the contract": the case asks for it and does not compute until
it is entered.

A contract the calculation cannot use is refused with what to change: an unknown key or field, a
key longer than 40 characters, more than 40 elements, 8 fixed fees or 20 notes, a share other than
0 or 0.01 to 100 %, a cap below the floor, a negative minimum, floor or cap, free days or days
that are not a whole number from 0 to 366, a fee period of no days, gas in kind adding up to
100 % or more, or a contract with no cost elements at all. A case that names a template and gives
only some sections (`bid_limit`, say) keeps the template's other sections.

### Cases from before contracts

A case opened before contracts existed has no contract stored. It is read under "First version":
every cost line is the desk's, the desk buys the cargo and the bid is measured against the desk's
net after the cost lines (the desk margin is one of them). Its answer is exactly what it was.

## The won or planned slot in the fleet optimiser

`GET /api/desk/regas-auctions/{case_id}/optimiser-input` returns the case as one terminal and one
cargo in the body `POST /api/lng/milp/optimize` takes: the slot is a terminal whose tank is the
slot's energy, whose send-out is the profile's busiest day and which takes the ship within the
arrival tolerance; the cargo arrives delivered with the contract's demurrage when the desk bears
it; the regas tariff is every cost line plus the gas kept in kind, per MWh unloaded. The
optimiser's margin on that cargo is then the case's room before the slot. The optimiser works in
EUR and binary floats: a slot at a hub quoted in another currency is said to be unusable rather
than converted silently, and figures are rounded at that seam. A case whose contract has the desk
not buying the cargo (an agency) is unusable too: the optimiser would value the owner's gas as
the desk's, free; the answer says so (`desk_does_not_buy`). Nothing is booked.

## What the screen shows

- **The list** of auction cases, open first, each with its countdown to the auction close.
- **The answer**, recomputed whenever a price, FX rate, mark or limit changes (the session's live
  stream) and on every read:
  - **Price at target margin** (or **Slot price limit under the contract** when the contract
    measures the owner's minimum): in the auction's own quotation (per MWh of slot energy, or one
    total per slot) and as a total, with the range within the cargo's volume tolerance. A
    reference for the trader's decision, not an instruction; at **Stop** with no such price the
    stop explanation is shown in its place;
  - **Break-even slot price**: the slot price at which the desk nets zero, when the slot price
    moves the desk's net;
  - **Auction level**: the level the trader enters as the auction moves (who and when is kept;
    every change is in the level history and the audit trail);
  - **Headroom** = price at target margin − level, and its state: **Room to bid** (green),
    **At target margin** (amber: headroom within 2 % of the price at target margin), **Stop**
    (red: the level is above the price at target margin, or nothing is left);
  - **Break-even hub price**: the average hub price over the send-out days at which the price at
    target margin equals the level. When the cargo is priced on the same hub, the price hardly moves the
    answer and the screen says so instead of quoting a meaningless price.
- **From hub revenue to the reference slot price**: the waterfall as a table.
- **What moves it**: change in the price at target margin for 1 unit up in each hub price used (1 p/th at
  NBP, 1 EUR/MWh on the continent), the ship one day late, losses one percentage point higher, and
  +1 % in the FX rate when the cargo is in another currency.
- **Price exposure**: per hub and month, the long from revenue, the short from the cargo formula,
  what the formula itself covers and the residual (MWh; money per unit move = the residual).
- **Hedges if the slot is won**: the contracts (by hub and month, Trayport names: Jan-27, BOM),
  side, volume in the desk's unit (MW, th/d at NBP) and energy, their crossing cost at half the
  bid/offer, and the month contract's last trading day. Futures only; no options.
- **Show the effect on position and limits**: a read-only what-if through the one position source
  and the limits service: position added by hub and month, each mandate's state before and after,
  and the cargo owner's credit line use before and after. Nothing is booked.
- **Inputs and where each came from**: every cost line with its value, total and source
  (tariff register, published tariff, computed, desk default, or "entered by hand by <who> on
  <date>" with the operator's tariff link); every send-out day's price in the hub's own unit with
  its source and time; the defaults the answer stands on.
- **Snapshots**: "Save snapshot" keeps the answer a trader acted on (inputs, each price with its
  time and source, the result, and the valuation snapshot it was read through), so after the
  window the desk and the remote risk function see what the reference prices were at each point
  and why.
- **Close the case**: won, lost or lapsed, with a note. A won case records what the slot and its
  hedges would become in the position (the regas slot, the hedge legs, the cargo purchase); it is
  not booked: booking is a later step a person confirms.
- **Case report**: one PDF and one XLSX, English or Chinese, for the emailed risk pack.

## The first version's formula in plain words

    energy unloaded    E      = slot quantity x the stated factor (MWh)
    energy sent out           = E x (1 - losses %)
    revenue                   = for each send-out day: energy sent out that day x that day's hub price
    cargo                     = E x the cargo price (fixed, or slope x index + constant), in the hub's currency
    cost lines                = regas fee + berthing + storage + entry x sent out + hedging
                                + financing + margin x sent out + late-ship buffer + other
    price at target margin (total)  = revenue - cost lines - cargo
    price at target margin (quoted) = total / E (per MWh), or the total (per slot)
    break-even slot price     = the same with the desk margin line added back (zero margin)
    headroom                  = quoted price at target margin - auction level

The day's hub price is the one price the whole product uses for that day: the contract that covers
it (day-ahead, balance of month, the month). Revenue is valued at that price; crossing the
bid/offer when hedging is the hedging cost line, so the two together are what the desk can sell at.
Financing is the cargo payment x (benchmark rate + the desk's spread) x days tied up / 365.

## First-version worked example

A TTF slot at Gate of 1,000 GWh (factor 1,000 MWh per GWh), sent out evenly over 10 to 13 January
2027; day prices 30.00, 30.40, 30.80 and 31.20 EUR/MWh. Losses 1 %. Regas fee 450,000 EUR; berthing
120,000 EUR; entry 0.50 and margin 0.25 EUR/MWh sent out; hedging at half a bid/offer of
0.025 EUR/MWh; late-ship buffer 50,000 EUR; financing 4.0 % (2.5 % benchmark + 1.5 pp) for 30 days.
The cargo owner offers a fixed 28.00 EUR/MWh. The auction stands at 0.60 EUR/MWh.

| Step | EUR | EUR/MWh unloaded |
|---|---:|---:|
| Hub value of the slot's energy (250,000 MWh a day x the four prices) | 30,600,000.00 | 30.6000 |
| Fuel and boil-off losses (1 %) | −306,000.00 | −0.3060 |
| Terminal regas fee | −450,000.00 | −0.4500 |
| Berthing and port | −120,000.00 | −0.1200 |
| Send-out and grid entry (990,000 MWh x 0.50) | −495,000.00 | −0.4950 |
| Hedging (sell 990,000 MWh Jan-27 x 0.025) | −24,750.00 | −0.0248 |
| Financing (28,000,000 x 4 % x 30/365) | −92,054.79 | −0.0921 |
| Desk margin (990,000 x 0.25) | −247,500.00 | −0.2475 |
| Late-ship buffer | −50,000.00 | −0.0500 |
| Cargo under the offer (1,000,000 x 28.00) | −28,000,000.00 | −28.0000 |
| **Price at target margin** | **814,695.21** | **0.8147** |

Break-even slot price: 814,695.21 + 247,500 (the margin line) = 1,062,195.21 EUR, 1.0622 EUR/MWh.

Headroom 0.8147 − 0.60 = 0.2147 EUR/MWh: **Room to bid**. At 0.80 it reads **At target margin**
(0.0147 is within 2 % of 0.8147); at 0.82 it reads **Stop**.

What moves it: TTF up 1 EUR/MWh +990,000 EUR (+0.99/MWh); one day late +293,931.51 EUR (the days
slide to 11-14 January, all at higher prices, less one more day of money); losses one point higher
−298,250 EUR. Break-even TTF at 0.60: 30.3831 EUR/MWh on average over the send-out days.

The same slot with a **formula** cargo, 1.0 x TTF (average of the send-out days) − 2.50: the index
is 30.60, the cargo 28.10 EUR/MWh. The formula is short 1,000,000 MWh of TTF in January while the
revenue is long 990,000 MWh: the formula covers 990,000 MWh and the residual is a 10,000 MWh short
(the energy lost to fuel is paid for but not sold). The hedge is to **buy** 10,000 MWh Jan-27, and
a 1 EUR/MWh TTF move changes the price at target margin by only −13,288 EUR, so no break-even price is quoted.

These figures are the hand-worked examples in `tests/unit/test_regas_auction.py`.

## Where inputs come from, and when they are missing

- Hub prices, FX for the delivery month and the overnight benchmark come through the valuation
  reader every screen uses: licensed prices only through the firm's entitlement, public data,
  else the firm's own marks. Bid/offer for the hedging line comes from executable quotes when held.
- Terminal figures (regas fee, gas in kind, entry tariff) come from the firm's terms, the reviewed
  tariff register and the published tariffs the product holds. Most terminal sites may not be
  stored (`docs/legal/DATA_SOURCE_TERMS.md`): the desk enters the figure from the operator's
  published tariff with its link, and the answer says "entered by hand by <who> on <date>".
- **A missing input is never zero.** The answer says "Not computed: inputs missing", lists what is
  missing ("TTF price: 4 days with no licensed or public price", a cost line, the benchmark rate)
  and offers to enter each by hand. Whatever is entered by hand is listed under the answer and in
  the report.
- **A hub price entered by hand is typed as the market quotes it**: Henry Hub and JKM in
  USD/MMBtu, NBP in GBp/th, the continental hubs in EUR/MWh (or per MWh in the hub's currency
  when the trader states that unit). The product brings it to per MWh with the unit authority's
  factors and keeps the figure as typed beside it. `GBp/th` (or `p/th`) is pence and `GBP/th`
  pounds per therm, a hundredfold apart: 0.70 GBP/th and 70 GBp/th are both 23.8850 GBP/MWh. A
  unit it does not convert, or one in another currency than the hub's, is refused. A price saved before units were stated stays per MWh, so a saved case gives the same
  answer.
- **Simulated prices** (the demo desk) give an answer labelled "Illustration, not a bid level"
  with the `sim` mark beside the figure; it never reads Room, At target margin or Stop.

## Deadlines

The auction close and the cargo offer's expiry raise the existing alerts (to the trader, book
scoped) 120 minutes ahead (warning) and 30 minutes ahead (critical), and appear in Desk → Board's
events list and calendar. A case whose offer lapses before the auction closes says so. On the
case, both deadlines are shown in the zone the auction is stated in, the zone named by the
event's own date (GMT or BST for a UK window, CET or CEST for a continental one), with the UTC
instant on hover and the countdowns beside them.

## The desk's own definitions

`src/eurogas_nexus/reference_data/desk/regas_auction.toml` holds, in plain text the desk can edit:
how the auction quotes (per MWh or per slot), the auction formats, the "at target margin" band, the
offer kinds, pricing periods and price units, the default volume tolerance, the cost lines (label,
basis, where each comes from, defaults), the financing days, day count and spread, and the alert
lead times. A copy with the same name in the folder named by `EUROGAS_NEXUS_DEAL_FORMATS_DIR`
replaces it; no code change. Every default an answer uses is stated on the screen.

## Assumptions to confirm with the traders

The traders have been asked, and have not yet answered. Until they do, the defaults below stand
and are stated on the screen:

1. Which terminals (the picker offers every terminal the firm's terms, the tariff register or the
   published tariffs name; another can be entered by hand).
2. How each auction runs (rising rounds, sealed bid, first come first served). The calculation is
   the same; only the level history differs.
3. How the auction is quoted: per MWh of slot energy by default.
4. How cargo owners price: fixed (EUR, GBP or USD per MWh, USD/MMBtu, p/th) or a formula on one
   hub's index, over the send-out days (each day weighted the same) or one month.
5. Which costs they include: the ten default lines; the desk margin defaults to 0.25 EUR/MWh sent
   out, hedging to half a bid/offer of 0.05 per MWh when no quotes are held, storage, late-ship
   buffer and other to zero.
6. Financing: 30 days tied up, the benchmark plus 1.5 pp, ACT/365, on the cargo payment.
7. "At target margin" means headroom within 2 % of the price at target margin.
8. Send-out even over the slot's days unless edited; an LNG slot in m3 at 6.5 MWh per m3 unless
   the operator's factor is entered.
9. Whether they hedge during the window or only after winning: the hedges are shown either way,
   nothing is placed.

### About the contracts

These are defaults in the templates until the desk confirms them; each is stated on the case:

10. Principal: the bid is measured against the desk's net after a margin of 0.25 EUR/MWh sent
    out; financing is on the cargo payment; demurrage applies only when the ship is late, with no
    free days, at the contract's rate.
11. Agency: the owner bears the terminal costs, the hedging and the slot; port dues are paid by
    the desk and recharged at cost; balancing charges are the desk's; the bid is measured against
    the owner's net per MWh unloaded, at a minimum the owner gives.
12. Profit share: measured on the owner's net including the slot, above a base price per MWh
    unloaded, with a floor; no cap.
13. Arrival: the planned day is the slot's first day and the tolerance is the delay horizon
    (7 days, `delay_horizon_days` in the desk definition) unless entered.
14. Exchange exposure is the cargo payment in its own currency, spread evenly over the send-out
    days, at the case's rate; a recorded hedge covers its amount, spread over the days in
    proportion. Nothing is hedged by the tool.
