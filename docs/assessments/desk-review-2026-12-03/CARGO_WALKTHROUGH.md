# A regas-agency cargo, walked through as the trader (2026-12-03)

Repository `/home/user/EurogasNexus` at `229bdfe` (`origin/main`), untouched. Everything ran
locally: a throwaway PostgreSQL 16 (port 55433, database `walk`, deleted at the end), the API
and the production web client on `127.0.0.1:8010`, Chromium through Playwright at 1920 x 1080,
light theme. Folder: `<review scratch folder, not kept>/walkthrough`
(called `WT` below). Screenshots: `WT/shots/`. Raw engine outputs: `WT/data/`. Scripts: `WT/tools/`.
Logs of every browser step: `WT/logs/`.

Terms used here:
- **Agency cargo**: the desk regasifies Cargo owner A's DES cargo as shipper and sells the gas for
  the owner, for a fixed commission. The owner keeps the price and FX risk; the desk keeps its fee
  and what its own operations cause.
- **Cover** (or **coverage**): sales already made against the days the cargo sends gas out.
- **Open**: send-out not yet sold.
- **Solve and present**: a feature that takes the cargo, its contract and the book, works out what
  to trade now, and shows it as a short list of trades with reasons and what stays open.

---

## 0. The answer in one paragraph

The product holds most of the pieces (contract forms, real slot notices, a regas auction case,
a cargo plan with a day-by-day send-out, an arrival what-if, a disruption-options engine, deal
capture, a position ladder, limits, a gas-day balance, packs) but **they do not know about each
other, and none of them knows the desk is an agent**. The cargo enters the book three times in
three different shapes (a 910 GWh contract delivered in one day, a 897 GWh send-out over ten days,
a won auction that books nothing), sales made for the cargo are never recognised as its cover,
and the only recommendation on screen, repeated on Today, the cargo board and the plan, is
"sell 897,298 MWh day-ahead or balance-of-month" (`WT/shots/10b_cargo_plan_sheet.png`),
whatever the desk has already sold and whoever bears the risk. When the cargo is late by three
days, the plan says "on time" and keeps the sold days as they were (`WT/shots/14a_whatif_late3d.png`).
A trader who wants to know "what do I do now, and why" ends up in a spreadsheet; section 5
shows that spreadsheet, which is what the product should do itself.

---

## 1. The scenario (what I set up, and where each figure came from)

| Item | Value | Source |
|---|---|---|
| Today | Thu 3 Dec 2026, about 02:40 UTC (gas day 2 Dec until 05:00 UTC) | clock |
| Cargo | DES, `LNG Vessel A` from Sabine Pass, ETA 3 Dec 10:00 UTC ("in a few hours"), master's notice | invented, typed |
| Size | 140,000 m3 LNG x 6.5 MWh/m3 (the product's desk default) = 910,000 MWh = 3,105,049 MMBtu (1 MWh = 3.412142 MMBtu) | typed; factor is the desk default, not the operator's |
| Terminal and hub | Zeebrugge, sends out into ZTP; the desk hedges at ZTP and on TTF | the product's terminal list |
| Slot | 10 gas days, 4 to 13 Dec 2026 (06:00 CET each), even send-out | invented, modelled on Fluxys' real Q1-27 notices the product fetched (140,000 m3 over 10 days) |
| Gas in kind / losses | 1.0 % | typed: Fluxys' tariff may not be stored (`reference_data/lng_terminal_published_tariffs.json` says so) |
| Regas fee | 1,250,000 EUR per slot | typed |
| Berthing and port | 60,000 EUR | typed |
| Grid entry | 0.32 EUR/MWh sent out | typed (ENTSOG tariffs could not be ingested, section 7) |
| Owner's purchase | 120 % HH + 4.50 USD/MMBtu, HH = NYMEX Dec-26 settlement 6.80 USD/MMBtu (typed) = 12.66 USD/MMBtu = 43.198 USD/MWh = 39.792 EUR/MWh at ECB 1.0856 | HH typed; EUR/USD **fetched** (ECB 2 Dec) |
| Commission | 0.25 EUR/MWh sent out (225,225 EUR on this cargo), fixed | contract |
| Who bears what | Owner: slot premium, regas, gas in kind, entry, demurrage, hub price, FX (paid in USD at the ECB rate of payment day). Desk: imbalance from its own nominations, capacity beyond the slot, its own scheduling penalties, credit of buyers the owner did not approve | written into the contract's "terms not modelled" text, because no field holds it |
| Hub prices | ZTP 85.25 to 85.45, TTF 85.60 to 85.90 for Dec days, Jan-27 TTF 85.20, ZTP 84.85, THE 86.90 (firm's marks) | **typed**, set from the real fetched figures: EEX TTF neutral gas price 85.393 (1 Dec), THE 87.30 (1 Dec), MIBGAS PVB DA 86.54 and Jan-27 85.58, National Gas SAP 70.953 GBP/MWh (207.94 p/th) |
| Desk's position before the cargo | sold 1,500 MW ZTP 4-13 Dec at 85.10 to Buyer B (broker, 25 Nov); sold 1,000 MW TTF Dec-26 future at 85.40 (ICE Endex, 30 Nov); bought 100 MW THE Jan-27 at 86.50 (EEX); sold 50,000 th/d NBP Feb-27 at 205.0 p/th (ICE) | invented, loaded through the blotter's file import (`WT/data/earlier_deals.csv`) |
| Limits | Cargo owner A 60 m EUR (guarantee 20 m to 30 Jun 2027); Buyer B 25 m; Buyer C 10 m; mandate: TTF/ZTP/THE/NBP, 1.5 TWh a month, 18 months, hedge band 50-110 % | set as risk users with four-eyes approval (API) |

Real data fetched under the recorded consents (publication watch and public ingestion, once
each): EEX, ICE Endex and ICE Futures Europe calendars; ENTSOG CAM auction calendar (34 items);
Fluxys Zeebrugge slot notices (3 real Q1-27 slots); DET Wilhelmshaven notices (2); THE
imbalance and VTP prices (5,664 figures); National Gas SAP/SMP (5,469); MIBGAS PVB (6,674);
EEX TTF neutral gas price (60); ECB reference FX (768); ENTSOG urgent market messages (34
outages). Not obtained: see section 7.

---

## 2. The story in plain words

**Earlier in the cargo's life: the slot auction.** I opened Desk, Cargoes, Regas auctions. The
real Zeebrugge notices the product had fetched were not offered (their auction was on 26 Nov; the
list offered only Wilhelmshaven 02), so I typed the slot. The form cannot take a Henry Hub formula
(its index hubs are NBP, TTF, ZTP, THE, PEG, PVB), so I bent it: a fixed 12.66 USD/MMBtu. The
form has no place to say the desk is an agent; I put the commission in "Desk margin". The
financing benchmark rate is not held, so the case first said "Not computed: inputs missing" and
I typed 2.00 %. 23 interactions to open, 3 more for the rate. Then it answered clearly: **bid at
most 42.493 EUR/MWh** (38.7 m EUR for the slot), headroom, break-even ZTP 42.686, a waterfall,
sensitivities, and "Hedges if the slot is won: sell ZTP BOM 1,294.4 MW" (`WT/shots/08c_case_answer.png`).
The figure is right for a principal buyer with these inputs (I checked it by hand). For an agency
it is the owner's whole margin, which nobody would bid; the product does not say whose money it is.

I closed it **Won at 0.85 EUR/MWh**. There is no field for the price paid: it went into the
free-text note. Setting the level to 0.85 first failed with "API 409: case_changed" (section 6,
D-1), so the case is stored as won at level 0.30. I then opened a must-take variant (fixed DES
84.40 EUR/MWh): bid at most **−2.244**, state "Stop"; I set the level to 0.90 and closed it Won.
The product accepted a win 3.14 EUR/MWh above its own limit (2.86 m EUR on the slot) without a
word (`WT/shots/09e_caseB_closed_won.png`). After either win the screen says "Case closed." The
won slot is recorded in the case as "nothing is in the position yet"; no slot, cargo or hedge is
written anywhere (`regas_slots` and `lng_cargo_hedges` stayed empty). The rest of the product
never hears of the auction.

**The contract and the cargo.** Deals, Contracts, New contract offers four kinds: gas supply
agreement, upstream tender, LNG master agreement, LNG cargo confirmation. I made a master
agreement with Cargo owner A (19 interactions) and a DES cargo confirmation under it (28
interactions). "We are" offers only Buyer or Seller; I chose Buyer. Nothing holds "agent", the
commission, or who bears each cost: I wrote them in "Terms not modelled yet". Zeebrugge is not in
the contract's terminal list ("No LNG terminals held yet": the list is built from GIE data the
desk cannot fetch without a key), although the auction form lists it; I typed it. The form then
says "The book reads: Zeebrugge · Dec-26 – Dec-26 · 909,971 MWh/d": **the whole cargo is booked
as the desk's own physical long, delivered in one day** (the arrival window), and the HH formula
is not valued (`WT/shots/05c_cargo_saved.png`).

The cargo board ("Cargoes in transit") stayed empty: a cargo there comes only from a vessel-feed
or ETRM file loaded by an operator script (`scripts/ops/import_lng_positions.py`). I loaded the
cargo and the slot that way (a gap: no screen does it). The board then showed one row, "Waits for
berth", with a plan: berth 4 Dec 05:00, boil-off 12,702 MWh, gas in kind 0 ("no terminal terms
held"), 897,298 MWh sent out 4-13 Dec, and one suggestion: "The ZTP 2026-12 contract has stopped
trading. Sell 897,298 MWh in day-ahead or balance-of-month as the gas is sent out."
(`WT/shots/10b_cargo_plan_sheet.png`). The plan is not linked to the confirmation (contract:
null), so it uses a desk-standard laytime and no demurrage rate.

**A few hours before arrival.** I asked my questions (section 3). Gas out by day and hub: yes,
on the plan sheet, two clicks from the board, but with gas in kind 0 and a different energy
(897,298 MWh) from the auction (900,900) and the contract (909,971). What it is worth and what the
owner nets: no screen; the regas case is the nearest, and only by bending it. Coverage: no
screen; the plan says "Hedge cover −0 %" while 360,000 MWh of ZTP for exactly these days were
already sold; the hedges tab asks me to retype hedges as hub/month/MWh/reference text. Risks: the
mandate shows a breach ("ZTP 2026-12 hedged 0 %, below 50 %"), the position ladder shows ZTP
Dec-26 **+1,447,269 MWh** (the cargo counted twice: as contract and as plan, less the ZTP sale),
credit shows Buyer B at 0 % although 39.8 m EUR of sales to it will be receivable against a 25 m
limit, and the owner's line is "incomplete". Today says "Net position today +885,971 MWh/d" and
the gas-day balance shows the whole 909,971 MWh as long on 3 Dec. What to do now: only the
single "sell 897,298 MWh" line, also on Today under "What needs me".

**After the win, entering the recommended trades.** I entered by hand on the blotter (10
interactions each) ZTP DA 2,250 MW at 85.45 to Buyer C and ZTP WE 2,250 MW at 85.35 to Buyer B.
The ladder fell by 162,000 MWh. Nothing else changed: the plan still says cover −0 % and "sell
897,298 MWh", the mandate still says hedged 0 %, Today still lists the same task, the gas-day
balance did not include them on 4 to 6 Dec, and no credit warning appeared for Buyer B (now
39.8 m EUR of deliveries against 25 m). The third trade I would place, a ZTP strip 7-13 Dec,
cannot be entered by hand (the form takes DA, WE, BOM, months, quarters, seasons; a strip needs a
file).

**Disturbances.** 18 hours late: the plan still berths 4 Dec 05:00 and starts full send-out
that gas day. 3 days late: the plan what-if says "On time", berths at arrival, sends out 6 to 16
Dec (beyond the slot's end on 14 Dec 05:00) and still says "sell 895,288 MWh"; the options engine,
asked separately, knows better ("arrives after its arrival window", 84,478 MWh "has no send-out
right", the only option infeasible, P&L −506,363 EUR) but recommends nothing; neither mentions the
~198,750 MWh already sold for 4 to 6 Dec with no gas. 12 hours and 2 days early: "waiting for
berth" 7 and 67 hours, no demurrage, nothing else (defensible for a DES slot). Prices ±15 %: the
desk's P&L swings ±15 m EUR (the cover sales, which in an agency belong to the owner), the cargo
is not valued, no advice changes, no alert. A test send-out restriction at Zeebrugge for 8 Dec:
stored and listed under physical outages, but not in Today, not alerted, not linked to the cargo
or its options.

**End of day.** The ETRM sheet lists the two hand deals correctly. The management summary and
risk pack show ZTP Dec-26 +1,285,269 MWh as the desk's open position, P&L −151,440 EUR,
"Trader 1 breach", and say nothing about an agency cargo, the owner's gas or the commission
(`WT/data/pack_management.xlsx`, `WT/data/pack_risk.xlsx`).

---

## 3. The trader's questions: what the product answered

Clicks count interactions from the landing page (each field typed or option chosen is one).

| # | Question | Verdict | Where | Clicks | Screenshot / data |
|---|---|---|---|---|---|
| A1 | Can the contract say "agent, fixed fee"? | **Not answered** | Contracts form: "We are Buyer/Seller" only | 19 + 28 | `WT/shots/04a_mspa_filled.png`, `WT/shots/05b_cargo_filled.png` |
| A2 | Can it say who bears each cost? | **Not answered** (free text only) | "Terms not modelled yet" | — | `WT/shots/05c_cargo_saved.png` |
| A3 | Is the cargo correct in the book once confirmed? | **Wrong**: 909,971 MWh/d on one day, desk's own long, formula not valued | "The book reads" line; ladder; gas-day balance | 0 | `WT/shots/05c_cargo_saved.png`, `WT/data/engines_base.json` |
| S1 | Auction: most I can bid | **Answered** (principal) / **partly** for agency; HH formula only by bending to fixed USD | Regas auctions | 23 + 3 | `WT/shots/08c_case_answer.png` |
| S2 | Record the price actually paid and its source | **Not answered** (note text only; level update failed with 409) | Close case | 4 | `WT/shots/09c_caseA_closed_won.png` |
| S3 | Win above the limit: accepted and costed? | **Partly**: accepted, not costed | Close case | 4 | `WT/shots/09e_caseB_closed_won.png` |
| S4 | Does the win link slot and cargo to the book? | **Not answered**: "recorded for the booking step; nothing is in the position yet" | case payload | — | `WT/logs/s09A.txt` |
| S5 | What should I do right after the win? | **Partly/wrong**: "sell ZTP BOM 1,294.4 MW" (wrong shape, ignores existing sales, HH and FX, agency) | case "Hedges if the slot is won" | 0 | `WT/shots/09c_caseA_closed_won.png` |
| B1 | Gas out, which days, which hub, after GIK and losses | **Partly**: day table on the plan sheet; GIK 0 because Zeebrugge terms not held; three different energies across screens | Cargoes in transit → plan | 2 | `WT/shots/10b_cargo_plan_sheet.png` |
| B2a | Worth at today's prices, per day and total | **Not answered** for this cargo (only the auction case, by bending) | — | — | — |
| B2b | Owner's net after costs and our commission | **Not answered** | — | — | hand: section 5 |
| B2c | Our result and our exposures | **Wrong**: P&L shows the cover sales as the desk's (−173,040 then ±15 m on ±15 %), cargo as desk's long | Blotter P&L, Position | 1-2 | `WT/shots/12b_position.png` |
| B3 | Coverage by day and contract; what is open | **Not answered** (plan: "cover −0 %"; ladder monthly; DA/WE sales folded into BOM on the board) | — | — | hand: section 5 |
| B3b | Does it connect the cargo to the position? | **Wrong**: counted twice on the ladder (1,447,269 MWh), never matched with its sales | Position | 1 | `WT/data/engines_base.json` |
| B4a | Price risk on the unsold part, and whose | **Partly**: ladder net; no owner/desk split | Position | 1 | — |
| B4b | FX day by day | **Not answered** (one spot rate; "forward FX not applied") | — | — | — |
| B4c | Imbalance if send-out and sales differ | **Wrong**: gas-day balance books the whole cargo on 3 Dec and counts the Buyer B strip twice (residual 18,090 instead of 54,090 MWh/d) | `GET /api/portfolio/daily-balance?hub=ZTP` (API: the screen opened on NBP, every day "Balanced") | API | `WT/data/engines_base.json`, `WT/shots/12d_scheduling_delivery.png` |
| B4d | Capacity booked vs needed | **Not answered** (no entry capacity record) | — | — | — |
| B4e | Credit on the sales | **Wrong/partly**: Buyer B 0 % now, 39.8 m EUR receivable at delivery vs 25 m limit never shown; no check when the deal was entered | Limits & P&L | 1 | `WT/shots/12c_limits_pnl.png` |
| B4f | Cargo owner's credit | **Wrong**: shown as a cargo purchase (we owe them), "incomplete"; the real exposure is the slot premium and costs we advance (~2.6 m EUR) | Limits; auction what-if "0.0 % → 68.9 %" | 1 | `WT/shots/09a_caseA_whatif.png` |
| B4g | Operational: min/max send-out, tank, berth | **Partly**: berth wait and boil-off on the plan; tank and send-out rights only inside the options engine when disrupted | Plan / Options | 2-3 | `WT/shots/10_Options.png` |
| B5 | "Do this next, by this time, for this reason" | **Wrong**: "Sell 897,298 MWh ... day-ahead or balance-of-month", no time, ignores sales made | Plan, Today "What needs me", cargo board | 0-2 | `WT/shots/12a_today.png` |
| B6 | Engines on this cargo | see section 4 | | | |
| C1a | 18 h late | **Wrong**: "leaves the hub months as they were"; send-out still full on 4 Dec | Plan → What-if | 7 | `WT/data/disrupt.json` |
| C1b | 3 days late | **Wrong** on the plan ("On time", send-out past slot end), **partly** on Options (knows it is infeasible, no recommendation, sold days not mentioned) | Plan → What-if; Options | 7 / 8 | `WT/shots/14a_whatif_late3d.png` |
| C2 | 12 h / 2 days early | **Partly**: wait 7 h / 67 h, no demurrage (right for a DES slot), nothing about earlier send-out or tank space | Plan → What-if | 7 | `WT/data/disrupt.json` |
| C3 | Hub ±15 % | **Wrong**: desk P&L +15.1 m / −15.4 m EUR (owner's hedges), cargo not valued, no change in advice, no alert; marks need a second person to approve each time | Position, Blotter | — | `WT/tools/pricecheck.py` output in section 4 |
| C4 | Send-out restriction on 8 Dec | **Not answered**: outage stored, not linked, not alerted, not on Today | — | — | `WT/data/test_umm.csv` |
| D1 | Position and P&L | **Wrong** for an agency (section 3, B2c/B3b) | Position, Blotter | 1-2 | `WT/shots/12b_position.png` |
| D2 | Limits | **Wrong**: mandate "breach, hedged 0 %" although physical sales cover the cargo; utilisation 86-97 % from the double count | Limits & P&L | 1 | `WT/shots/12c_limits_pnl.png` |
| D3 | Gas-day balance, instruction to the scheduling provider | **Wrong/absent**: balance as B4c; checklist item "Nomination · no agent named · To send" for the cargo contract; no instruction document | Today; Scheduling | 1-2 | `WT/shots/12a_today.png`, `WT/shots/12e_nominations.png` |
| D4 | End-of-day import and ETRM sheet | **Answered** | Blotter | 3 | `WT/shots/06c_import_result.png`, `WT/data/etrm_sheet.csv` |
| D5 | Daily pack: agency cargo as owner's gas and our fee | **Wrong**: desk's open position +1,285,269 MWh ZTP, nothing about the agency or the fee | Blotter → packs | 1 | `WT/data/pack_management.xlsx`, `WT/data/pack_risk.xlsx` |

---

## 4. The engines, called with this cargo

| Engine | Input it wanted | Output | Verdict |
|---|---|---|---|
| **Regas auction case** (`/api/desk/regas-auctions`, screen) | slot, owner, offer, 8 cost lines, benchmark rate, hub prices (firm marks used) | bid at most 42.493 EUR/MWh; waterfall; sensitivities (ZTP +1 → +0.990; one day late −0.024; losses +1 pp −0.847; USD/EUR +1 % −0.399); hedges "sell ZTP BOM 1,294.4 MW, 900,900 MWh" | Correct arithmetic (hand check: cargo 36,210,316 EUR, 39.792 EUR/MWh). Not actionable after the win: BOM spreads 900,900 MWh over 29 days (1,294 MW) while the send-out is 10 days at 3,754 MW, so days 4-13 stay long 2,460 MW and days 14-31 go short 1,294 MW. Ignores the desk's existing ZTP and TTF sales. No agency mode. Through the API, an HH formula typed in native units (6.80 USD/MMBtu, constant 4.50) gives cargo **11.662** EUR/MWh and max bid **70.648** instead of 39.792 and 42.437, with no warning (`WT/tools/regas_hh.py`); typed in USD/MWh (23.2026, 15.3546) it matches the hand figure. It then proposes "buy HH BOM 1,568.966 MW", a product that does not exist, in MW instead of NYMEX lots (10,000 MMBtu), for a pricing month (Dec-26) whose HH has already settled. |
| **Cargo plan** (`/api/lng/cargoes/{id}/plan`, plan sheet) | a cargo and a slot loaded by script; hedges retyped by hand | day-by-day send-out, boil-off, hub months, one suggestion | The most useful screen for B1. Not actionable for B3-B5: cover is read only from hedges retyped on the cargo, not from deals; the suggestion is "sell everything" in any state. |
| **Arrival what-if** (`/plan/what-if`, What-if tab) | ETA, slot, berth delay, laytime, demurrage | before/after table, hub months, the same suggestion | Wrong on late arrival (section 3 C1). Demurrage per day typed (78,000) is ignored for an early ship (correctly, for a DES slot) and never shown for a late one. |
| **Disruption options** (`/disruption-options`, Options tab) | ETA; the book's other slots and terminals | late 3 days: one option "stay at Zeebrugge, absorb the delay", infeasible (tank overflow 143,380 MWh, 84,478 MWh without send-out right), P&L −506,363 / −706,109 (prices +10 %) / −660,028 (−10 %), hedge leg "sell 90,090 MWh ZTP Dec BOM or DA" | The only engine that sees the slot rules, but with nothing else in the book it has no alternative to offer and says no "recommended". It does not see the sold days, the outage, or the agency. |
| **Netback** (`/api/lng/cargo-economics`, Netback screen) | arrival month, DES terms, HH (not held), terminal terms (Zeebrugge's not held) | API with HH index: "blocked: no_des_price". Screen, "From a confirmed cargo" → ZEE-01: purchase priced at **85.60 EUR/MWh "converted from USD ... TTF 2026-12"**, margin −1.14 EUR/MWh at Gate; Zeebrugge left out ("Fluxys LNG's terms forbid reproducing its tariff") | **Wrong number**: a 1.2 x HH + 4.50 USD/MMBtu cargo is shown as costing TTF; real cost 39.79 EUR/MWh, real margin about +44. Disagrees with the regas case on the same cargo by 45.8 EUR/MWh. (`WT/shots/13c_netback_from_confirmed_cargo.png`) |
| **Sell-down planner** (`/api/portfolio/sell-down-plan`, Scheduling → Delivery) | hub, DA and expected WD prices typed, penalties, lot | "sell 909,960 MWh day-ahead (37,915 lots), keep 11 MWh" | **Wrong**: it reads the cargo contract's DCQ as 909,971 MWh per day (the whole cargo on one day). For this cargo the right DA/WD split is about 85,600 MWh DA and 4,500 MWh WD a day (5 % tolerance), section 5. The screen defaults to NBP in p/th. |
| **Hedge policy** (mandate band 50-110 %) | mandate | "breach: ZTP and TTF hedged 0 %" | **Wrong**: physical forward sales of the cargo's gas are not counted as cover; an agency cargo is counted as the desk's long. |
| **LNG MILP** (`/api/lng/milp/optimize`, API only) | every number typed: hub price, regas EUR/MWh, tank 2.5 TWh, initial tank, max send-out, demurrage, FX 1.0856 | unload 910,000 MWh on day 0, send out 110,000 MWh on day 4 only, ending tank 1.4 TWh, margin 40,163,760 EUR, switching prices [] | **Not actionable**: it values gas that never leaves the tank, has no slot or send-out obligation, and for one cargo at one terminal has nothing to choose. Built for a fleet the desk does not have. |
| **Full-curve risk** (position ladder) | 250 daily price changes per hub | "VaR needs at least 250 daily price changes on every hub held; 0 available"; method `hs_flat_hub` | **Not answered** on a fresh install with typed marks; the curve method is not wired (as the server review found). |
| **Storage dispatch / extrinsic** | a storage facility | not run | The desk holds no storage; the terminal tank is not modelled as one. |

Price-shock check (marks moved and approved by a second person; `WT/tools/pricecheck.py`):

| | −15 % | 0 | +15 % |
|---|---|---|---|
| Ladder MTM (EUR) | +14,500,332 | −141,840 | −14,783,490 |
| Desk P&L day (EUR) | +15,107,052 | −151,440 | −15,409,410 |
| Regas case max bid (EUR/MWh) | 29.82 | 42.44 | 55.16 |
| Cargo plan advice | unchanged | unchanged | unchanged |
| Late-3-day option P&L (EUR) | −471,801 | −506,363 | −540,922 |
| Alert | none | none | none |

---

## 5. The hand calculation the product should have done (right after the win, and on the day)

Script: `WT/tools/hand.py`.

**Quantities.** 910,000 MWh unloaded = 3,105,049 MMBtu; 1 % gas in kind; 900,900 MWh sent out =
90,090 MWh a gas day = **3,753.75 MW** for 10 gas days (4-13 Dec).

**Owner's outcome at today's marks.** Hub value of the send-out 76,851,274 EUR (average ZTP
85.305). Less regas 1,250,000, berthing 60,000, entry 288,288, slot premium paid 0.85 x 910,000 =
773,500, commission 225,225, crossing half a bid/offer 45,045, cargo 36,210,320 EUR (39,309,923
USD). **Owner nets about 38.0 m EUR (41.76 EUR/MWh unloaded) before financing. The desk earns
225,225 EUR**, whatever the price.

**Exposures after the win, in the trader's units, and whose they are.**

| Exposure | Size | Whose under this contract | Hedgeable today with |
|---|---|---|---|
| ZTP price on the send-out | 3,754 MW x 10 days; 1,500 MW already sold (4-13 Dec strip, 85.10) → **2,254 MW open, 540,900 MWh (60 %)** | Owner | ZTP DA (Fri 4 Dec), WE (5-6 Dec), working days 7-11 Dec, WE 12-13 Dec, or a broker strip 7-13 Dec; TTF futures as a proxy, leaving ZTP-TTF basis |
| TTF Dec-26 future sold 1,000 MW | 240,000 MWh over 4-13 Dec, **432,000 MWh over 14-31 Dec with no gas behind it** | The desk, unless the owner agreed it was the cargo's | buy back TTF BOM for 14-31 Dec, or keep as a desk view |
| Henry Hub | none: Dec-26 HH has settled (6.80) | Owner | nothing to do; the product proposes buying "HH BOM" |
| EUR/USD on proceeds | 7.69 m EUR a send-out day, 76.9 m in all; 1 % = 0.77 m EUR | Owner (paid in USD at the ECB rate of payment day) | EUR/USD forwards to the payment date; remind, never force |
| Volume tolerance | ±5 % of the cargo = ±45,500 MWh, about ±4,500 MWh a day | Owner for value; **desk for imbalance** if sales are fixed | keep ~4,500 MWh/d unsold for within-day |
| Imbalance | at the real THE spread (imbalance-short 89.05 vs VTP 87.30 on 1 Dec, ~1.75 EUR/MWh), ±4,500 MWh/d x 10 = up to ~79,000 EUR | Desk | sell the tolerance within-day |
| Credit on sales | Buyer B 360,000 MWh x 85.10 + 108,000 x 85.35 = **39.8 m EUR receivable vs 25 m limit**; Buyer C 4.6 m vs 10 m | Owner for owner-approved buyers, desk otherwise | split sales; ask for a guarantee |
| Owner's credit | slot premium and pass-through costs the desk advances ≈ 2.6 m EUR, against proceeds it holds (76.9 m) | Desk | net against proceeds |

**A sound plan (as of 03:00 on 3 Dec), for the owner's account.** Sell now: ZTP DA 4 Dec 2,250
MW; ZTP WE 5-6 Dec 2,250 MW; ZTP 7-13 Dec 2,250 MW (broker strip, or working days 7-11 plus WE
12-13). Keep about 190 MW (4,500 MWh/d, the tolerance) to sell within-day each day once the
terminal confirms the send-out. Decide with the owner whether the TTF Dec short was cover: if yes,
buy back 1,000 MW TTF for 14-31 Dec (432,000 MWh); if not, it is the desk's own trade and leaves
the agency's books. Remind the owner of the EUR/USD exposure day by day. Do not touch HH.

**Outcome range for the owner.** ZTP ±15 % (±12.8 EUR/MWh): unhedged ±11.5 m EUR; with only the
existing strip ±6.9 m; after DA+WE (what I entered) ±4.8 m; with the full plan, only the
tolerance stays open: **±0.58 m EUR**.

**Coverage by day** (MWh; after the two hand trades I entered):

| Day | Send-out | Sold before | Open before | Sold after | Open after |
|---|---|---|---|---|---|
| 4 Dec | 90,090 | 36,000 | 54,090 | 90,000 | 90 |
| 5 Dec | 90,090 | 36,000 | 54,090 | 90,000 | 90 |
| 6 Dec | 90,090 | 36,000 | 54,090 | 90,000 | 90 |
| 7-13 Dec, each | 90,090 | 36,000 | 54,090 | 36,000 | 54,090 |
| Total | 900,900 | 360,000 | 540,900 | 522,000 | 378,900 |

**When the ship is late.** 18 h (arrives 4 Dec 04:00): NOR, berthing, cool-down and first gas
take about a day, so 4 Dec has no gas: 90,000 MWh sold for 4 Dec must be bought back within-day
(at about 85.4 plus the bid/offer), and the shifted last day falls on 14 Dec, outside the slot
(ends 05:00 14 Dec). 3 days (arrives 6 Dec 10:00): about 198,750 MWh sold for 4-6 Dec has no gas
(buy back DA/WE, or be cashed out at the imbalance price, ~1.75 EUR/MWh worse than the hub);
84,478 MWh cannot be sent out inside the slot (the product's own options engine says so): ask
Fluxys for an extension or secondary slot, or sell the gas in the tank. Under the agency, the
buy-back cost and any extension are the owner's; an imbalance the desk leaves open is the desk's.
**When the ship is early**: it waits for its slot (laytime starts at the window under a DES
slot), nothing changes unless the terminal can berth it earlier; then send-out could start a day
earlier and the 13 Dec sale could be pulled forward.

**What the product produced instead**: "sell 897,298 MWh in day-ahead or balance-of-month", the
same text in every state; "sell ZTP BOM 1,294.4 MW" after the win; nothing on the sold days, the
TTF tail, the buyers' limits, FX or the tolerance. That gap is the finding.

---

## 6. Defects, with reproduction

| # | Defect | Reproduce |
|---|---|---|
| D-1 | Setting the auction level after saving the benchmark rate fails with "API 409: case_changed — someone changed the case: reload it"; the level stays at the old value and the case can still be closed Won at it | Open a case, type the EUR benchmark rate, Save; open the case in a new session, click "Show the effect on position and limits", then Set level → 409 (`WT/logs/s09A.txt`). A direct API what-if and snapshot did not change the version, so the stale version comes from the screen |
| D-2 | HH formula through the regas API: index typed in native USD/MMBtu is read as USD/MWh, cargo 3.4 x too cheap, no warning | `WT/tools/regas_hh.py` (case "HH typed native 6.80"): cargo 11.6618 EUR/MWh, max bid 70.648 |
| D-3 | Netback "From a confirmed cargo" prices a 1.2 x HH + 4.50 USD/MMBtu cargo at TTF 85.60 ("converted from USD") | Netback → DES offer → From a confirmed cargo → the ZEE-01 confirmation (`WT/shots/13c_netback_from_confirmed_cargo.png`) |
| D-4 | A DES cargo confirmation is booked as one day's delivery over the narrowed arrival window (909,971 MWh/d), not over the slot's send-out | Create an LNG cargo confirmation with narrowed window 3-3 Dec; see "The book reads" and `/api/portfolio/daily-balance?hub=ZTP` (3 Dec long 909,970.7) |
| D-5 | The same cargo is counted twice on the position ladder (contract + cargo plan): ZTP Dec-26 1,447,269 MWh | confirmation + `import_lng_positions.py` cargo and slot; `/api/portfolio/position-ladder` row ZTP shows cargoes ZEE-01 897,298 inside 1,447,269 |
| D-6 | Gas-day balance counts a bilateral sale twice (as contract quantity and as booked bilateral): residual 18,090 instead of 54,090 MWh/d | `/api/portfolio/daily-balance?hub=ZTP`, 4-8 Dec lines (`WT/data/engines_base.json`) |
| D-7 | Sell-down planner reads the whole cargo as one day's DCQ: "sell 909,960 MWh DA, 37,915 lots" | `POST /api/portfolio/sell-down-plan` hub ZTP (`WT/data/engines_base.json`) |
| D-8 | Arrival what-if after a 3-day delay reports "On time" and sends gas out past the slot's end; the options engine for the same ETA says it is after the arrival window and infeasible | Plan → What-if, ETA 6 Dec 10:00 (`WT/shots/14a_whatif_late3d.png`) vs `/disruption-options?eta_utc=2026-12-06T10:00:00Z` |
| D-9 | Hand deals entered today do not reach the gas-day balance for 4-6 Dec (the ladder did take them) | enter ZTP DA and WE on the blotter; `/api/portfolio/daily-balance?hub=ZTP` still shows only the strip on 4-6 Dec |
| D-10 | Mandate hedge ratio ignores physical forward sales: "ZTP 2026-12 hedged 0 %" with 522,000 MWh sold | Limits & P&L (`WT/shots/12c_limits_pnl.png`) |
| D-11 | No pre-trade or forward credit check: 39.8 m EUR of deliveries to Buyer B (limit 25 m) shown as 0 % used | enter the deals, Limits & P&L |
| D-12 | The blotter requests `GET /api/market/fx-forward?base=MWH&quote=EUR` → 422 on every load | Book → Blotter, network log |
| D-13 | The auction form offers only notices whose auction opened at most 3 days ago (`list_notices(days=60, include_past_days=3)`): the three real Zeebrugge slots (auction 26 Nov, `closes_at` empty) are not offered, yet stay in state "open" in the store | Desk → Cargoes → Regas auctions, "From the operator's notice" |
| D-14 | Two terminal lists disagree: the contract form says "No LNG terminals held yet" (built from GIE data), the auction form lists 14 terminals | Contracts → LNG cargo confirmation → Discharge terminal |
| D-15 | Cover shown as "−0 %" | Cargo board and plan sheet |
| D-16 | The auction inputs table shows "Financing 0.000 cost of money" while the total is 104,167 EUR | `WT/shots/08c_case_answer.png` |
| D-17 | The desk-unit conversion of one row differs between screens: ZTP Dec-26 1,285,269 MWh is +1,728 MW on the Board (31 days) and 1,846.65 MW in the management pack (29 days) | Board "My book"; `WT/data/pack_management.xlsx` sheet "Open position" |
| D-18 | ENTSOG cannot be switched on: approval refuses because 79 of 200 connection points in the live sample normalise (below 90 %); ENTSOG urgent market messages ingest without that gate | `scripts/ops/approve_public_source.py --source entsog ...` → "live_validation_failed"; `scripts/ops/ingest_remit_entsog.py --commit` succeeds |
| D-19 | A test send-out restriction at Zeebrugge (8 Dec) is stored but never linked to the cargo, alerted, or shown on Today | `WT/data/test_umm.csv` via `import_remit_umm.py --platform OTHER --terms-confirmed`; then market-events drain and monitoring worker |
| D-20 | Firm marks: the only screen to type them (Opportunities → "Enter marks") appears only when no price source exists; with 8 public sources held it never appears | Deals → Opportunities |
| D-21 | Repeated sign-ins from one address hit 429 at `/api/auth/login` after the local-account attempt fails (every dev sign-in first fails local), locking the browser out until restart | sign in about 30 times within the window |

---

## 7. Everything typed by hand, and what could not be obtained

**Typed by the trader (should have been fetched or derived):**
1. Every forward hub price used: ZTP and TTF for each day 3-20 Dec, Dec-26, Jan-27, Feb-27,
   Mar-27; THE Dec-26 and Jan-27 (46 firm marks), through the API, because no screen offered it,
   and each change needed a second person's approval (four times today).
2. Henry Hub Dec-26 settlement 6.80 USD/MMBtu (no HH source; netback cannot take it for a DES
   offer; the auction form cannot take an HH formula at all).
3. Zeebrugge regas fee, gas in kind, berthing (Fluxys terms may not be stored), grid entry
   (ENTSOG tariffs not ingested): typed twice, in the auction case and in netback inputs.
4. The financing benchmark rate, per auction case (2.00 %).
5. The terminal name in the contract ("Use 'Zeebrugge', entered by hand") and the hub it sends
   into (not derived from the terminal).
6. The cargo and slot as CSV files loaded by an operator script.
7. Hedges on the cargo: the plan's Hedges tab asks to retype them (not done: it would duplicate
   the deals).
8. Counterparty names on hand deals (free text, not picked from the credit lines).
9. A 7-13 Dec strip: only by file.
10. The price paid at the auction and its source: free-text note.
11. Laytime and demurrage in the what-if (not read from the master agreement, which holds them).

**Could not obtain at all:** GIE AGSI/ALSI (needs the firm's key; also feeds the contract
terminal list and fundamentals); ENTSOG flows and tariffs (approval refused, D-18); EEX and ICE
end-of-day futures (consented, not implemented); any ZTP price (no public source); Gate and
PRISMA slot data (not implemented); forward FX (no source; the product says "forward FX not
applied").

---

## 8. What to build, prioritised

Written as what the trader needs to see or be told; then the existing engine or data it would
use; then what does not exist.

### (a) Wrong today: numbers or units that mislead

1. **"This cargo is the owner's gas; our result is the fee."** An agency cargo must not appear as
   the desk's long, in the desk's P&L, mandate or packs; its cover sales are the owner's P&L.
   Use: contract kinds (`domain/contracts/kinds.py`), `feeds_book`. Missing: a role on the
   contract (principal / agency-fee / agency-share) and a per-cost "who bears it" table.
2. **One cargo, one shape, once.** Book the cargo over the slot's send-out days, never over the
   arrival window, and only once (the plan, not the contract plus the plan). Use: cargo plan
   send-out, position source. Fix D-4, D-5, D-6, D-7, D-9.
3. **One formula engine, in quoted units.** "120 % HH + 4.50 USD/MMBtu" priced the same way in
   the auction, netback, contract and plan; refuse an index in the wrong unit. Fix D-2, D-3.
4. **Cover means cover.** A physical forward sale of the cargo's hub and days counts against the
   cargo and the mandate band. Fix D-10, D-15.
5. **A late ship is not "on time".** The plan what-if must use the slot and berth rules the
   options engine already applies (D-8).
6. **Credit as it will be.** Show the receivable each sale creates at delivery against the
   limit, and warn when a deal is entered (D-11).

### (b) Exists but unreachable or disconnected

7. **"You won: here is what is now in your book."** Close Won records the price paid, its source
   and time, and writes the slot, the cargo link and the purchase (or the agency mandate) into
   the position. Use: `position_seam` already computes it; `regas_slots`, `lng_cargo_hedges`.
8. **"Your sales for this cargo, day by day."** Link captured deals to the cargo (by hub and
   overlapping days, confirmed by the trader once) instead of retyping hedges. Use: deal capture,
   plan hub months.
9. **"The arrival moved: these sold days are now without gas; buying back costs about X; these
   days now have unsold gas."** Use: plan what-if, options engine, deal links, DA/WD prices.
10. **Outages on the cargo's terminal and days** reach the plan, the options engine, Today and an
    alert (D-19). Use: REMIT store, `lng_disruption` consumer.
11. **Terminal terms recorded once** (Zeebrugge regas, GIK, entry) and read by the auction case,
    netback and the plan; contract and auction share one terminal list (D-14).
12. **Real Zeebrugge notices** open an auction case even after the auction date, and closed
    auctions stop being "open" (D-13).
13. **Firm marks entered from the Board or the curve**, with the approval proportionate to a
    two-person desk (D-20).

### (c) Absent

14. **Solve and present** (the owner's request). Section 9.
15. **FX day by day over the send-out** with the payment dates; remind, never force.
16. **Owner's statement**: per cargo, hub value, each cost, slot premium, commission, owner's net,
    in EUR and USD; the desk's fee; for the owner's report.
17. **Volume tolerance and within-day**: keep the tolerance unsold and say how much to sell
    within-day once the terminal confirms send-out (a corrected sell-down planner).
18. **Entry capacity booked vs needed** for the send-out days.

---

## 9. "Solve and present": what it would take

**When it runs:** on a won auction, on a new or changed cargo ETA, on a deal entered against a
cargo's hub and days, on an outage on the terminal or grid, on a mark change beyond a threshold,
and on request.

**Inputs (all from records, each with its source; typed values marked):**
- the contract: role (principal / agency fee / agency share), commission, who bears each cost,
  the formula in quoted units, pricing period and whether it has fixed, payment terms and FX rule;
- the auction result: slot premium paid, its source;
- the cargo plan: ETA with confidence, berth rules, slot window, send-out by gas day, gas in
  kind, volume tolerance, tank limits;
- the book: deals linked to the cargo, other deals on the same hubs and days, mandate band,
  credit lines and future receivables;
- prices: DA/WD/WE/BOM/strip bids and offers (or marks), basis ZTP-TTF, HH and EUR/USD forwards,
  imbalance prices, each with its class;
- the trader's choices: products allowed (exchange, broker), minimum ticket, latest time to
  trade each day.

**What it optimises:** for the owner, the expected value of the send-out less crossing costs and
the penalty for open risk (a stated risk weight), subject to: total sold per day within send-out
± tolerance; only tradable products (DA, WE, working-day strips, BOM, months, futures in lots;
HH in 10,000 MMBtu lots; FX forwards by payment date); mandate size and band; credit headroom per
buyer at delivery; the desk's own imbalance limit; cut-off times. For an agency, the desk's own
objective is to minimise its imbalance and penalty exposure; it may not take the owner's price
risk on its book. For a principal purchase, both are the desk's.

**What it shows (one panel on the cargo, readable in 30 seconds):**
1. One line: "Sell 2,250 MW ZTP for 7-13 Dec now; keep 190 MW a day for within-day; buy back
   1,000 MW TTF 14-31 Dec if the owner agrees it was cover. Leaves ±0.6 m EUR open for the owner
   on ±15 %; your own exposure: imbalance up to ~80,000 EUR."
2. The trades, each with: product as Trayport names it, side, volume in MW (th/d at NBP) and
   MWh, venue, counterparty suggestion within credit, latest time, the price it assumes and its
   source, the crossing cost. A "pre-fill" button only where rule 8 allows.
3. Coverage by day before and after (the table in section 5).
4. What stays open and why (tolerance, a hub without liquidity, a choice left to the owner such
   as FX).
5. The owner's outcome range and the desk's, with and without the plan.
6. What would change the answer (ETA beyond the window, a price move, an outage), each linking to
   the same panel recomputed.
7. A "done" state: when the deals are captured and linked, the panel turns to "covered" and the
   next action is the within-day sale.

---

## 10. What I could not test, and why

- Real exchange prices and a licensed feed: none available; all forward prices are typed marks.
- ZTP: no public price exists in the product; ZTP figures are TTF minus 0.35, typed.
- GIE (key) and ENTSOG flows and tariffs (refused, D-18): fundamentals, terminal list,
  registered entry tariffs.
- The trader-confirmed order pre-fill (disabled: "later step").
- Sending the daily pack (no recipients set); the PDFs were downloaded only.
- A second trader in the browser (dev sign-in admits one account; risk approvals were done
  through the API with sessions created in the throwaway database).
- Storage dispatch and extrinsic: the desk holds no storage and the terminal tank is not a
  storage facility in the product.
- The desktop (Tauri) client and Chinese reports.
- Full-curve VaR: needs 250 days of prices the fresh store does not hold.
- The test outage is invented (marked "WALKTHROUGH TEST - not a real message") and stayed in
  the throwaway database only.
