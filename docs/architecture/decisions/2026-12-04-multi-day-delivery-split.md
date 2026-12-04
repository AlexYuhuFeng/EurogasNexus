# ADR: A multi-day trade is spread over its gas days by hours (MW) or equally (daily quantity)

**Status:** Accepted 2026-12-04 (the owner approved the architectural change; branch
`arch/mwsplit`). Follows the open item "Multi-day MW trades are split equally per day" of PR #92.

**Context.** A trade over several gas days holds one total (MWh). Every reader divided it
equally by the number of gas days: the position ladder's legs (`application/position_inputs`,
trades and the hedges recorded on cargoes), the scheduler's reconciliation
(`application/gas_day_reconciliation.trade_fact`), and through the legs the gas-day sheet,
Today, the mandate and credit checks. The continental hubs trade a rate per hour (MW), so a gas
day delivers the rate times its own hours: 25 on the gas day that holds the autumn clock change,
23 on the spring one. A 100 MW TTF October 2026 month is 745 hours, 74,500 MWh: 2,400 MWh on a
normal gas day and 2,500 on the gas day that starts 24 Oct 2026 06:00 CEST. Split equally it was
2,403.226 every day, a break over the reconciliation's 1 MWh tolerance on every day of March and
October, and a quarter or season was put in the wrong months (Q4-26 October 74,433.7 MWh, not
74,500). Deal capture (`domain/deals/position.delivered_mwh`) already spread a MW deal by hours,
so the captured-deal rows and the ladder disagreed. NBP trades a fixed quantity per gas day
(therms/day): there an equal split is right.

**Decision.**

1. One rule, in one module, `domain/market/delivery_split`:
   - **by hours** for a quantity per hour: the trade's own unit when it says so (MW, kWh/h);
   - **by days** for a fixed daily quantity: the trade's unit when it says per day (MWh/d, th/d);
   - for a total (MWh, th, lots) or no unit (screen and ETRM orders keep only the total), the
     hub's native quantity unit from the hub registry (`domain/ontology/markets`): MW at the
     continental hubs, th/d at NBP, MMBtu/d at Henry Hub;
   - a market whose gas day is not modelled, or a hub outside the registry with no per-hour
     unit, by days (the rule before).
   Gas-day boundaries and lengths come from `domain/market/gas_day` only.
2. Exact decimals; the parts add up to the total exactly. The running total after each gas day
   is `total x weight so far / whole weight`, rounded to 1 Wh (1e-6 MWh, the precision deal
   capture stores totals in) half to even; the last running total is the trade's total itself.
   A gas day's part is the difference of two running totals. So any run of gas days (a month,
   the horizon's remainder) adds up exactly, no day is more than 1 Wh from its exact share, and
   the remainder lands deterministically where a running total crosses a quantum.
3. A ladder leg carries the split (`PositionLeg.delivery`), with the trade's own window, so a
   leg cut shorter (`dataclasses.replace`, as `credit_moves` does) still reads each day's part.
   `PositionLeg.mwh_on(day)` and `mwh_between(first, last)` read it; `mwh_per_day` keeps its
   name and stays the average over the days. The limit legs (`CounterpartyLeg`, `MandateLeg`,
   `VolumeLeg`) take the same split.

**Consequences.** The reconciliation is quiet on the clock-change days of a MW month; the ladder,
its mark-to-market, VaR inputs, hedge ratio, mandate size and credit replacement read the hours
of each month; the gas-day sheet and Today show 2,500 / 2,300 on those days. A captured deal
stated as a total (MWh) at a continental hub is now spread by hours (it was by days); a deal in
MW, MWh/d or th/d is spread as before, to 1 Wh. Readers that still divide by days are listed in
the PR with the reason (LNG send-out and regas, which are daily physical quantities or out of
this change's scope).
