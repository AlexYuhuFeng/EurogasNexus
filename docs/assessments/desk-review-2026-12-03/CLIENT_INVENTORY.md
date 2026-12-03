# Web client at `229bdfe`: inventory, redundancy and design-system review

Reviewer: Claude (read-only review; nothing in the repository was changed). Date: 2026-12-03.

`S` below stands for `<review scratch folder, not kept>/review2`.
`W` stands for `/home/user/EurogasNexus/clients/web/src`.
Machine-readable inventory: `S/client_inventory.json`. Screenshot index: `S/screens/INDEX.md` (205 PNGs).

**Every figure in every screenshot is simulated** (demo seed `scripts/demo/seed_demo_desk.py`, source `DEMO_Sim`). Nothing here is a market price.

## 0. Conclusions first

1. **The product has the right engines and too many doors to them.** A trader sees 4 modes, 13 first-level tabs, 3 second-level switches (9 more views), and up to 3 further levels of tabs inside screens: **19 routed trader screens, 3 help pages, 14 administration views = 36 routed screens**, reached through **6 levels of navigation** at the deepest (mode, tab, switch, in-panel tab, filter chip, fold).
2. **The 17-to-13 "tab consolidation" (#74, #75) did not remove a screen.** It moved Today, Prices, Netback, Auctions, Nominations and Storage behind a Segmented switch under the tab row. The number of screens is the same (Desk 7, Deals 3, Book 6, Research 3), and the page header now has two navigation rows. The design system says a page's title row holds its title and its line tabs only, and Segmented is for views of the same data. Board, Today and Prices are not views of the same data.
3. **The Board itself barely changed since `ae99d3f`.** Copy for Excel was added, the spreads table got tighter below 1600 px, and updates are batched at 100 ms. It still fits 1920 x 1080 without scrolling (measured page height 1080). What changed is everything around it: the duplication of its content on Today, Prices, Research → Spreads, Research → Fundamentals and Book → Position.
4. **The design system's tokens are applied almost everywhere. The components are not.** Stylesheets have no raw colours left (0, down from 203 at `ae99d3f`). But there are 1,503 raw lengths, 366 spacing values off the 4 px grid, 280 raw `<button>`s (against 181 `Button`), 49 raw `<select>`s outside the shared library (against 73 `Select`), and 32 raw `<table>`s (against 79 `DataGrid`). You can see the result: three different drop-down looks on neighbouring screens, native browser file inputs, and full-width native selects in Settings.
5. **The damage the owner saw was real and is now repaired.** Between #78 (code-splitting, 1 Dec) and #88 (2 Dec), production builds loaded the cascade layers in the wrong order. Every tab became a boxed button, the Segmented switches looked like a second heavy button bar, and command-palette rows were boxed. #88 fixed it. My production build and the hosted demo both serve `style-DBokZNXu.css`, which starts with the correct `@layer` order. The other deviations introduced in that period are smaller and listed in section 7.
6. **There is a serious responsive defect, and the repo's sweeps do not catch it.** At 1024 px and 390 px the hub-price board's figures overlap one another and cannot be read (`S/screens/desk/board-1024.png`, `S/screens/desk/board-390.png`). It already existed at `ae99d3f` (`S/screens/before_ae99d3f/desk/board-ae99d3f-1024.png`). The automated overflow sweeps pass because nothing leaves the frame: the text overlaps inside the cells.

---

## 1. How this was run (facts)

- Repository at `229bdfe`, untouched. I copied the web client to `S/work/web` and ran `npm ci` there. I built two clients: a production build (`vite build`, which is what the demo ships and where the cascade bug lived) and a development build (which is what CI tests).
- A throwaway PostgreSQL 16 ran from `S/work/pg2` on port 55432. It was migrated to `0102_publisher_consents` and seeded the way the demo image is (`scripts/demo/start_public_demo.py serve`: reference network bundle, `seed_demo_desk.py`, demo testers, and the accounts `test_trader`, `test_admin` and `test_risk`). The API served the production build on :8000.
- For the before/after comparison, the client at `ae99d3f` was built from `git archive` into `S/work/old` and served by a second API process on :8001 against the same database.
- Captures were made with Playwright and Chromium, light theme, deviceScaleFactor 1, full page. Every trader screen was captured at 1920 x 1080; daily screens also at 1440 x 900, 1024 x 768 and 390 x 844; administration at 1920 as `test_admin`; desk, book and deals at 1920 as `test_risk`; six screens in dark theme; 20 menus, drawers and dialogs. Scripts: `S/tools/crawl.mjs`, `S/tools/menus.mjs`, `S/tools/menus2.mjs`, `S/tools/dark.mjs`. Per-screen DOM measurements are in `S/work/metrics/*.json`.
- An incident during the run: my first PostgreSQL stopped at 01:45:46 UTC when the scratchpad's parent folder permissions were reset. I discarded the screens captured after that time (glossary and settings) and captured them again once the database was running from a user namespace. Every screen cited here was captured with a working database.

## 2. The numbers

| Measure | Count |
|---|---|
| Top-level areas | 6: Desk, Deals, Book, Research (modes) plus Help & Settings and Administration (utilities) |
| First-level tabs | 19: trader 13 (Desk 3, Deals 3, Book 4, Research 3), Help 3, Admin 3 |
| Second-level switches | 3 Segmented (Board/Today/Prices; In transit/Netback/Auctions; Delivery/Nominations/Storage), plus admin view tabs (4 + 4 + 6) |
| Routed screens | 36 (19 trader, 3 help, 14 admin) |
| Third-level tabs or segments inside screens | Board 3 (+1 below 1600 px), Today 2 x 2, Prices 3 x 4, Network 2 + 3 + 4, Fundamentals 5, Settings 4, Review 2, Limits 2, Reports 2, Book view 3 |
| Navigation registries | 3 in parallel: `W/app/navigation/productNavigation.ts` (6 "primary workspaces", still used by the renderer), `W/app/navigation/modeNavigation.ts` (4 modes), `W/app/navigation/viewRegistry.ts` (sub-views), plus 10 area redirects, 8 task redirects and 13 retired mode tasks |
| Component files | 181 `.tsx` under `W/components` (40 of them shared primitives in `W/components/ui`); 61 stylesheets |
| Cold-load API reads per screen | 18 to 57 distinct reads; about 18 are shell reads that every page repeats (desk/today, outages, nomination windows, reference network nodes and edges, sources, …) |
| Distinct numbers on screen (1920) | Netback 302, Board 291, Today 214, Position 187, Admin infrastructure 151 |
| Panels per screen | Today 13, Netback 8, Board 6, Position 5, Limits 5 |
| Table columns | Board hub table 27; Blotter 11; Netback terminals 10; Position 9; Delivery 9 |
| Page height at 1920 | Today 3,241 px (3 screens tall), Netback 3,336, Admin sources 1,756 to 2,385; the Board fits exactly 1,080 |

**Raw values (stylesheets, `tokens.css` excluded; full per-file table in `S/work/static/raw_229bdfe.json`; same scan at `ae99d3f` in `S/work/static/raw_ae99d3f.json`):**

| | `ae99d3f` | `229bdfe` |
|---|---|---|
| hex colours | 105 | **0** |
| rgb()/hsl() | 98 | **0** |
| `color-mix()` derivations | 106 | 176 |
| lengths > 2 px | 1,598 | 1,503 |
| padding/margin/gap written in px | n/a | 683 of 2,309 declarations |
| spacing values off the 4 px grid (3, 5, 6, 7, 9, 10, 14, 18, 22 px) | n/a | 366 (10 px alone: 138) |
| raw `font-weight` numbers | 144 | 142 (128 of them `600`) |
| raw `box-shadow` | 41 | 41 |
| gradients (the design system says none) | 20 | 20 |
| `!important` | 8 | 8 |
| legacy variables (`--eg-*`, `--space-*` …) | 67 | 27 |
| `--ds-*` tokens used but never defined | 0 | **3** (`--ds-pnl-pos`, `--ds-pnl-neg`, `--ds-topbar-height`) |

**Markup (TSX), identical before and after except where shown:** raw `<button>` 280 vs `<Button>` 171 → 181; raw `<table>` 32 vs `<DataGrid>` 79; raw `<select>` 49 outside `ui/` vs `<Select>` 73 and pickers 29; raw `<input>` 200; inline `style={{}}` 25; hand-rolled `role="tab"` 2; hand-rolled dialog/menu roles 8; glyph characters (×, ▾, ▸ …) 15. Top raw-button files: `W/components/AlertCenter.tsx` 16, `W/components/HeaderPreferencesMenu.tsx` 12, `W/components/SourceCenter.tsx` 11.

## 3. Inventory

Who uses it: **D** = trader daily, **O** = trader occasionally, **L** = only a larger trading house, **A** = administrator, **N** = nobody today. The route, components, API reads, measurements and screenshots for every entry are in `S/client_inventory.json`.

### Shell (every page)
| Item | Component | Job | Who | Same information elsewhere |
|---|---|---|---|---|
| Top bar: mark, 4 modes, search, Alerts n, data dot, avatar | `W/components/WorkspaceTopBar.tsx` | navigate, state | D | n/a |
| Situation strip: one urgent item, Details popover | `W/components/BreakingTicker.tsx`, `W/components/situationStrip.css` | what needs me | D | Alerts drawer, Today → What needs me, Network → Outages, Board → Events |
| Alerts drawer (Active/Dismissed, filter tiles, cards) | `W/components/AlertCenter.tsx` | open alerts | D | strip; Today; Limits badges |
| Account menu (Language/Appearance/Density pills; settings, manual, shortcuts, report, feedback, sign out) | `W/components/HeaderPreferencesMenu.tsx` | preferences | O | Settings → Personal repeats the same three preferences |
| Data-status dot | `W/components/TopBarStatus.tsx` | currency of data | O | per-page "As of … · 5/7 feeds stale" chip; at 1440 px also a "Figures from … updating" text in the bar |
| Search / answer / command palette (Ctrl K) | `W/components/CommandPalette.tsx`, `W/components/AnswerBar.tsx` | number or jump | D | Glossary |
| Keyboard shortcuts, first-use hints, connection notice, report a problem, first-run setup | various | n/a | O / A | n/a |

### Desk (`?workspace=market`)
| Screen (route) | Main components | Question it answers | Who | Duplicates |
|---|---|---|---|---|
| Board (`task=board`) | `W/components/TraderScreen.tsx`, `W/components/traderBoard/*` | bid/offer/last/chg, 5 hubs x 12 contracts; spreads net of transport; my position and P&L; fundamentals/events/calendar | **D** | Today, Prices, Research → Spreads, Research → Fundamentals, Book → Position |
| Today (`task=overview`) | `W/components/TodayScreen.tsx`, `W/components/today/*` | what changed; my gas day; checklist; my book; what needs me; storage; news | **D** (morning) | Board, Book → Scheduling, Research → Fundamentals (same panel), Alerts |
| Prices (`task=curves`): Hub board / Ladder / Prompt; WD/DA/WE/MA; forward curve | `W/components/MarketTerminal.tsx`, `W/components/MarketLadder.tsx` | every hub's curve; source matrix | O | Board (the Ladder is a second hub board with volumes); Board chart |
| Network (`task=network`) | `W/components/NetworkWorkspace.tsx`, `W/components/GasNetworkMap.tsx`, `W/components/mapScene/*` | flows, outages, capacity, my deals on the map | O | Board Events; strip; Fundamentals → Flows |
| Cargoes in transit (`task=cargoes`) | `W/components/CargoBoard.tsx`, `W/components/CargoPlanView.tsx` | where my cargoes are, hedge, demurrage, disruption options | L (empty for this desk) | Network → Our book |
| Netback & pricing (`task=netback`) | `W/components/research/CargoStudy.tsx` | what a cargo nets at each terminal | O (before an auction) | Regas auctions (same cost lines); Spreads cross-commodity |
| Regas auctions (`task=auctions&auction=`) | `W/components/RegasAuctionPanel.tsx` | the most I can bid for a slot | **D during an auction** | Netback |

### Deals
| Opportunities (`?workspace=scenario&task=opportunities`) | `W/components/opportunities/*` | ways to earn from the book | N (empty: "waiting for a second evaluation") | Spread candidates |
| Contracts (`?workspace=contracts&task=resources&contract=`) | `W/components/ContractWorkbench.tsx` and the contract forms | the contracts everything reads | O | n/a |
| Review (`?workspace=scenario&task=review`) | `W/components/ReviewWorkspace.tsx`, `W/components/DecisionCasePanel.tsx` | decisions waiting for approval | L | Limits → approvals; the "day board" strip repeated on Nominations and Storage |

### Book
| Position (`?workspace=contracts&task=overview`) | `W/components/PositionLadderPanel.tsx` | long/short by hub and month, MTM, VaR proxy | **D** | Board My book (th/d and MW by contract), Today My book (MWh/d) |
| Blotter (`task=deals`) | `W/components/DealBlotterPanel.tsx`, `W/components/EndOfDayPanel.tsx` | today's deals, ETRM sheets, end-of-day check, daily pack | **D** (end of day) | Research → Reports; Desk brief |
| Limits & P&L (`task=exposure`) | `W/components/RiskLimitsPanel.tsx`, `W/components/PendingChangesPanel.tsx`, `W/components/DealHedgeApprovalsPanel.tsx`, `W/components/TradingBooksPanel.tsx` | credit and mandate use | D glance / risk | Review; Today credit line; Alerts. It shows **no P&L** ("Portfolio PnL snapshots: none imported yet"). |
| Scheduling → Delivery (`task=delivery`) | `W/components/DeliveryPerformancePanel.tsx`, `W/components/DailyBalancePanel.tsx`, `W/components/SellDownPanel.tsx` | delivered vs nominated; balance; sell-down | **D** (beach) | Today My gas day and checklist |
| Scheduling → Nominations (`?workspace=scenario&task=nomination`) | decision NominationWindowPanel | is a re-nomination inside the window and cap | O | Today cut-offs |
| Scheduling → Storage plan (`task=dispatch`) | decision StorageDispatchPanel | inject/withdraw plan (every input typed by hand) | L (the desk holds no storage today) | n/a |

### Research
| Fundamentals (`task=fundamentals&view=`): Storage/LNG/Flows/Balance/Gas for power | `W/components/research/FundamentalsWorkbench.tsx` | the physical picture against history | O | Today (the same `StorageByCountryPanel`), Board Fundamentals tab, Network Flows |
| Spreads (`task=spreads`) | `W/components/research/SpreadsWorkbench.tsx`, `W/components/research/SpreadsBoard.tsx` | spreads in their year, net of transport | O | Board Spreads (same pairs, opposite sign convention, other unit) |
| Reports (`task=reports`) | `W/components/ReportsWorkspace.tsx` | market reports, stored, scheduled | weekly / managers | Blotter → Daily pack; Today → Desk brief |

### Help & Settings and Administration
Settings (Personal/Workspace/Organisation/Connection and diagnostics) is O. Manual is O and its content is **out of date**: it names "Market → Curves → Ladder", "Trader desk → Price converter", "Decision Center → Review" and "Market Positioning", none of which exist, and it shows "Release readiness signals" on a help page. Glossary is O.
Data Sources (Connectors, Catalog, Access & certification, Infrastructure), Runtime (Health, Release checks, Governance, Problem reports) and Access & Identity (Users, API Keys, Roles and scopes, Audit, SSO, Setup) are all A. Release checks and Governance are developer pages; SSO and Roles are parked per `docs/product/SMALL_DESK_PLAN.md` §6. As designed, `test_admin` (ADMIN only) is redirected from every commercial page to Admin.

### Code versus walking the app
- Every component in `W/components` is imported somewhere: I found no unreachable component. But legacy page ids (`network`, `capacity`, `review`, `orders`) and old areas (`portfolio`, `decision`, `system`, `administration`, `strategy`, `agents`, `optimize` …) still resolve through `W/app/navigation/modeNavigation.ts` redirects. That is 31 aliases a designer never sees.
- The view registry names the views `attention, catalog, access, infrastructure` and `delivery, readiness, governance, support`, but the app labels them Connectors, Catalog, Access & certification, Infrastructure and Health, Release checks, Governance, Problem reports. The `view=` URL value and the label disagree.
- Reachable but in no registry: the Board's side tabs (Fundamentals, Events, Calendar, plus Chart below 1600 px), the Network panel tabs and filters, the Prices view and tenor segments, Fundamentals' five tabs, Settings' four groups. These are in-component state, not URL state, except Fundamentals (`view=`).
- `W/components/CapacityWorkspace.tsx` survives only inside the Network panel's Capacity tab. `W/components/MarketPositioningWorkspace.tsx` renders inside Book → Position. `W/components/CopilotPanel.tsx` is hosted by the palette and Review.

## 4. Redundancy map (the most important output)

Each row is a group of screens that show the same thing or do the same job. "Common" is what they share; "Unique" is what only that screen has.

| # | Screens | Common | Unique to each | Evidence |
|---|---|---|---|---|
| R1 | **Board / Today / Prices** | hub prices (Board 60 cells bid/offer/last/chg; Today 8 key figures DA and front month; Prices hub board, Ladder 6 hubs x 25 products bid/offer/vol); a price chart (Board chart; Prices forward curve; Today sparklines) | Board: spreads, book, fundamentals, the one-screen layout. Today: gas-day net-to-clear and cut-offs, nomination checklist, what needs me, news. Prices: volumes (Ladder), Prompt view, source matrix, forward curve with comparison | `S/screens/desk/board-1920.png`, `S/screens/desk/today-1920.png`, `S/screens/desk/curves-1920.png`, `S/screens/before_ae99d3f/desk/curves-ae99d3f-1440.png` (Ladder) |
| R1a | the hub set differs on each | Board NBP TTF ZTP THE PVB; Prices TTF NBP THE PEG ZTP PSV; Today NBP TTF THE PEG; map NBP shown as 36.63 (EUR/MWh, no unit) | n/a | `S/screens/dark/network-dark-1920.png` |
| R1b | the same moment, contradictory states | Board shows simulated quotes in every row; Prices' Hub board says "Awaiting licensed feed" for every hub and "ECB FX: Unavailable"; Prices' Ladder shows simulated quotes | n/a | `S/screens/desk/curves-1920.png` vs `S/screens/desk/board-1920.png` |
| R2 | **Board Spreads / Research Spreads / Today spreads / Netback HH-TTF** | TTF-NBP, ZTP-NBP, TTF-ZTP, TTF-THE, PVB-TTF net of transport; time spreads DA-WD, DA-M1, M1-M2, Win-Sum | Board: DA and front month gross/transport/net in p/th for NBP pairs. Research: against TTF (**opposite sign**, all in EUR/MWh: Board "TTF-NBP −0.712 p/th", Research "NBP-TTF −3.089 EUR/MWh"), percentile in year, 30 closes, Cal spreads, cross-commodity, "Describe it" interpreter. Today: 2 front-month spreads with route cost and "out of the money" | `S/screens/research/spreads-1920.png` |
| R3 | **Board My book / Today My book / Book Position / Blotter P&L / Limits & P&L** | the desk's net position and P&L estimate | Board: by contract in **th/d and MW**, Net/Physical/Financial. Today: net today and front month in **MWh/d**, tightest credit line, day P&L by hub. Position: by month in **MWh**, MTM, VaR proxy, hedged %, price shock. Blotter: P&L of captured deals. Limits & P&L: **no P&L at all** | `S/screens/book/position-1920.png`, `S/screens/book/limits-1920.png` |
| R4 | **Board Fundamentals tab / Today Fundamentals / Research Fundamentals / Network Flows** | storage by country (Today and Research render **the same component**, `W/components/StorageByCountryPanel.tsx`), flows, LNG send-out | Board: GB mcm/d plus continent GWh/d, one line each. Research: history charts, Balance, Gas for power. Network: on the map | `S/screens/research/fundamentals-1920.png` |
| R5 | **Outages and alerts: strip / Alerts drawer / Today "What needs me" / Board Events tab / Network Outages / Today News and events** | Haldor field 52 mcm/d (shown in **6 places**) | drawer: acknowledge and dismiss. Network: map, Why. Today: links to the task | `S/screens/menus/alerts-drawer-test_trader-1920.png` |
| R6 | **Gas day: Today My gas day + checklist / Book Scheduling Delivery / Nominations / Storage; "The day board" strip on Nominations, Storage and Review** | the day's nominations per supply contract | Today: net to clear, cut-off countdown, record sent/confirmed. Delivery: 90-day performance, balance, sell-down. Nominations: window and cap check. Storage: dispatch | `S/screens/book/delivery-1920.png`, `S/screens/book/nomination-1920.png` |
| R7 | **Netback & pricing / Regas auctions** | the same job (what a DES cargo is worth at each terminal after regas, gas-in-kind, entry and send-out costs) | Netback: the terminals table, cost stack, sensitivity, HH vs hub. Auction: the case (window, rounds), the most to bid, snapshots, case report. The auction form asks by hand for 8 cost lines that Netback already resolves from the tariff register | `S/screens/desk/netback-1920.png`, `S/screens/desk/auctions-1920.png` |
| R8 | **Approvals: Deals → Review / Book → Limits "Changes awaiting approval" / "Deal hedge approvals"** | approval queues | three queues for a two-person desk; dual control is parked (`SMALL_DESK_PLAN.md` §6) | `S/screens/deals/review-1920.png` |
| R9 | **Reports: Research → Reports / Blotter → Daily pack / Today → Desk brief / Settings → Notifications** | text and files for managers | Reports: standard and AI-asked market reports, schedules. Daily pack: PDF/XLSX in English and Chinese, send. Brief: today's changes as a note | `S/screens/research/reports-1920.png`, `S/screens/book/blotter-1920.png` |
| R10 | **Preferences: account menu / Settings → Personal** | Language, Appearance, Density | Settings adds P&L colour, time zone, currency and unit | `S/screens/menus/account-menu-test_trader-1920.png`, `S/screens/help/settings-help-1920.png` |
| R11 | **API keys: Settings → personal keys / Admin → API Keys** | key issue | personal vs principal | `S/screens/admin/access-api_keys-admin-1920.png` |
| R12 | **System health: data dot / Settings → Connection and diagnostics / Admin Runtime Health / Manual "Release readiness signals"** | data store, sources, freshness | n/a | `S/screens/admin/runtime-delivery-admin-1920.png`, `S/screens/help/manual-help-1920.png` |
| R13 | **Sources: Connectors / Catalog / Access & certification / Infrastructure (watched publications, consents, tariff book)** | the same 39 sources in four lists | the tariff book and watched publications (which the trader needs) are buried under Admin → Infrastructure → folds | `S/screens/admin/sources-infrastructure-admin-1920.png` |

## 5. The Board at `ae99d3f` and at `229bdfe`

- At `ae99d3f` the Desk had 5 line tabs on one row: Board, Today, Prices, Network, Cargoes (`S/screens/before_ae99d3f/desk/board-ae99d3f-1920.png`). Now it has 3 line tabs plus a 3-way Segmented under them (`S/screens/desk/board-1920.png`). The number of views is the same and the navigation now takes two rows. At 1024 px the "Board" tab is clipped to "Boa" behind the Segmented (`S/screens/desk/board-1024.png`).
- Board content: identical panels (hub prices, chart, spreads net of transport, my book, Fundamentals/Events/Calendar). Additions: Copy for Excel (#77), a 100 ms batched update (#82), and below 1600 px tighter spreads cells in 11 px text (950f024 "D-13"). `W/components/TraderScreen.tsx` was split into `W/components/traderBoard/TraderBoardPanels.tsx` and `W/components/traderBoard/fundamentalSections.ts` with no change in behaviour.
- Fit: 1920 x 1080: page height 1,080, no page scroll, before and after. My book's last row (Cal-27) is cut at the panel's bottom edge in both, and the panel scrolls inside itself as specified. At 1440 x 900 it fits, but My book shows only two rows before its inner scroll (`S/screens/desk/board-1440.png`). At 1024 and 390 the hub table overlaps itself in both versions.
- The approved mock-up (`W8QsubJGMtmenxKHtbrWV2`, `Main.dc.html`) has **three** top-level areas: Desk, Book, Reports. Its board shows mid and change, with alerts as a panel on the board. The current Board shows bid, offer, last and change (the later owner default in `SMALL_DESK_PLAN.md` §9) and puts alerts in the top bar and strip.

## 6. Changes `ae99d3f..229bdfe`: why each was made, whether it worked, what to keep

Sources: the PR bodies of #69 to #88 (fetched with `gh api`), commit messages, and code comments. I tried each change in the running app.

| Change (PR or commit) | Stated rationale | Tried; achieved? | Design-system fit | Keep? |
|---|---|---|---|---|
| IA 17 → 13 tabs (#74) | "overlapping workspace tabs": Board/Today/Prices, LNG, Scheduling | Fewer tabs, the same 19 views, two navigation rows | Segmented used as navigation, against the Tabs and Segmented rules | **Keep the aim (merge the overlaps). Do it by merging screens, not by nesting them.** |
| Inline level-2 subnav (#75) | reclaim about 44 px; no jump between Scheduling views | Saves height; the purpose line and switch now share a row and the switch takes the eye | same as above | replace: with one tab row there is nothing to place inline |
| Spreads board first (#75) | the spread board was below the fold | Works: the spread board is the first thing on Research → Spreads | fine | keep; and the redesign should make the Board's spreads and this one a single table |
| Net-arb colouring (#75, `W/styles/spreads.css` `.board-net-pos/neg`) | instant arbitrage scanning | **It does not render.** `--ds-pnl-pos` and `--ds-pnl-neg` are not defined anywhere, so the net values stay ink (`S/screens/research/spreads-1920.png`) | colour on a non-P&L value; the design system says only P&L takes colour | replace with a word or glyph mark ("in the money") plus weight; if colour is wanted, use `pnl-profit`/`pnl-loss` |
| LNG quick bar FOB/DES + month (#75) | change the common inputs without opening the fold | Works | Segmented and select, fine | keep, as the header of the auction case |
| Desk scopes BOOKS:REGION:europe (#75) | both traders see the European books | Works (demo data) | n/a | keep |
| Map decomposition, static flows, no pulse (#76, #87) | 14 fps repaint loop; 2,349-line file | The map is calm; no animation seen | matches "nothing marquees" | **keep** |
| Market & vessels / Our book (#76) | separate industry view from own book | Works | Segmented, correct use | keep |
| Compact account menu (#76) | 3 long lists became pill tracks | Works, but it is a hand-made pill track (`.topbar-menu-pill-track`), a second Segmented implementation | re-implements a primitive | keep the layout; rebuild it with `W/components/ui/Segmented.tsx` |
| Copy for Excel (#77) | the end-of-day spreadsheet routine | Works (TSV, formula injection neutralised) | quiet button in the panel head, fine | **keep** |
| Hub master data in one place (#77) | 9 duplicated hub lists | Code-level. The screens still show different hub sets (R1a) | n/a | keep, and let the screens use it |
| Labelled loading frames on Today (#77) | generic grey rows | Works (seen during the first crawl, which caught Today mid-load with labelled My market / My book / Fundamentals frames; that capture was later overwritten by the settled one) | Skeleton, fine | **keep** |
| Route code-splitting (#78) | entry bundle 2.75 MB → 442 kB | Measured: `index` 443.75 kB in my build | it caused the cascade inversion until #88 | **keep** (with #88) |
| TraderScreen decomposition (#78) | file size | no visible change | n/a | keep |
| RBAC hardening, RESEARCHER, risk separation of duties (#79) | trading-house realism | n/a for two traders | adds roles the plan parked | park |
| 100 ms batched board (#82) | coalesce feed bursts | the board ticks without flicker | matches LiveValue | **keep** |
| Stylesheet split (#87) | an 8,250-line `app.css` | byte-for-byte, same cascade (`W/styles/app.css` imports 7 partials into `layer(legacy)` and leaves `W/styles/app/overrides.css` unlayered, as before) | neutral | keep |
| Cascade order fix (#88) | Vite 8 / LightningCSS dropped the `@layer` order statement; the boxed tabs | **Fixed.** Production CSS starts with `@layer ds-base,legacy,ds-theme,ds-components,ds-motion;`, and the hosted demo serves the same `style-DBokZNXu.css` | restores the design system | **keep**; a test that renders a production build should guard it |
| Token conversion of `app.css` (fadae32) | 242 raw values; "52/52 clean" | Raw colours went from 203 to 0. Control heights 34/36/38/40/42 became `--ds-control` (32): a real alignment. But it added `--ds-map-*` and `--ds-badge-*` (hue-only, white text on colour; LNG violet `#7c3aed` is close to the *simulated* violet) and 70 more `color-mix()`. Gradients (20) stayed | half-right: it satisfied the linter, not the design system | keep the conversion; review the new tokens (section 7) |
| Alert drawer overhaul (3901f29) | broken grid; filters; click outside | Works (`S/screens/menus/alerts-drawer-test_trader-1920.png`). Its position uses the undefined `--ds-topbar-height` with a 44 px fallback, so it starts at 52 px under a 56 px bar. Its cards carry red start edges | left-edge cards; undefined token | keep the behaviour; fix the token; use StatusBadge rather than edges |
| API key form redesign (fad1d59, a709f4a) | 3-column form, grouped scope cards | Works; the Principal is still a native `<select>` | mostly tokens | keep |
| Spreads clipping at 1440 (950f024 D-13) | headers clipped | No clipping, but 11 px text and 2 px padding below 1600 px | the design system says density changes rows only | replace with fewer columns at that width |
| Netback: index pricing, ENTSOG entry tariff fetch, forward-selling costs (8ec13d8, c31bff4, d69968d) | live by default | Works: tariff lines show "published, final/indicative" with their source | n/a | **keep**; feed the same resolver into the auction form |
| Cargo what-if, CargoPlanSheet (#72) | re-optimise on arrival changes | Not exercised: the desk has no cargo in transit | sheet widened by hand to 47.5 rem | park with Cargoes in transit |

## 7. Design-system conformance

References: the design system artifact `8CogrLcfupd5fLF6zEgUpT` (README, tokens, 14 component guides), the mock-up `W8QsubJGMtmenxKHtbrWV2`, `docs/product/DESIGN_TOKENS.md`, `docs/product/COMPONENTS.md`, `docs/product/UX_REFERENCE.md`.

### The ten worst deviations (from what I saw on screen, with evidence)
1. **Hub board illegible at 1024 and 390 px**: the figures and ▲/▼ glyphs overlap the next column. This was already true at `ae99d3f`. Evidence: `S/screens/desk/board-1024.png`, `S/screens/desk/board-390.png`, `S/screens/before_ae99d3f/desk/board-ae99d3f-1024.png`. The phone rule ("never sideways, wide tables scroll in a box") is not met in substance.
2. **Segmented used as second-level page navigation** (Board/Today/Prices, Cargoes, Scheduling), giving two navigation rows in the title row. Evidence: `S/screens/desk/today-1920.png`, `S/screens/book/delivery-1920.png`. The design system says: title row = title + line tabs; Segmented = views of the same data.
3. **Three drop-down looks**: shared `Select` (▾, e.g. Reports), Lucide chevron pickers (Storage facility, Nominations), and native browser selects (Delivery Hub, Contracts "All kinds", Settings with 1,000 px-wide selects, the API-key Principal). Evidence: `S/screens/research/reports-1920.png`, `S/screens/book/dispatch-1920.png`, `S/screens/book/delivery-1920.png`, `S/screens/help/settings-help-1920.png`. Count: 49 raw `<select>`.
4. **Native file inputs** ("Choose File / No file chosen") on the screen used every evening. Evidence: `S/screens/book/blotter-1920.png`.
5. **Undefined tokens**: `--ds-pnl-pos` and `--ds-pnl-neg` (#75, a feature that does not show) and `--ds-topbar-height` (3901f29, drawer offset 52 px under a 56 px bar). Evidence: `S/screens/research/spreads-1920.png`, `S/screens/menus/alerts-drawer-test_trader-1920.png`.
6. **Units and signs differ for the same figure across screens**: position in th/d and MW (Board), MWh/d (Today), MWh (Position); spreads TTF-NBP in p/th (Board) against NBP-TTF in EUR/MWh (Research); the map shows NBP as "36.63 sim" with no unit (a converted value shown as if native). This breaks "native units first" and "one number, one place". Evidence: `S/screens/dark/network-dark-1920.png`, `S/screens/book/position-1920.png`.
7. **Simulated marking is inconsistent**: on Fundamentals a page-level "Source: simulated" line, a "Simulated" chip on the chart **and** a "sim" mark on every row (the design system: one source line when everything is simulated); on Prices one board says "Awaiting licensed feed" while the Ladder on the same page shows simulated quotes. Evidence: `S/screens/research/fundamentals-1920.png`, `S/screens/desk/curves-1920.png`.
8. **Left-edge colour bars and coloured rows**: trader mandate rows, the delivery "Watch" row, alert cards and gas-day cards (37 `border-left` edges in CSS). The design system says: no left-border cards, do not colour a whole row for a state. Evidence: `S/screens/book/limits-1920.png`, `S/screens/book/delivery-1920.png`.
9. **Numeric alignment and density**: in Admin → Catalog all 78 numeric cells are left-aligned; Board spreads drop to 11 px text below 1600 px; Board price cells are 16 px-tall buttons (65 per board, below the 24 px minimum target); 60+ tab stops before you can leave the hub board. Evidence: `S/screens/admin/sources-catalog-admin-1920.png`, `S/screens/desk/board-1440.png`, `S/work/metrics/menus-test_trader-1920.json`.
10. **Unfinished and empty surfaces on daily paths**: an empty white context bar on Cargoes and Auctions; "New case" rendered as plain text on Review; Daily gas balance shows two selectors and no output; Counterparty credit has a heading and Export but no rows while a breach badge is shown; the Manual describes pages that no longer exist; two primary (black) buttons in one Admin panel; dark theme leaves the map zoom buttons and attribution chip white. Evidence: `S/screens/desk/cargoes-1920.png`, `S/screens/deals/review-1920.png`, `S/screens/book/delivery-1920.png`, `S/screens/book/limits-1920.png`, `S/screens/help/manual-help-1920.png`, `S/screens/admin/sources-attention-admin-1920.png`, `S/screens/dark/network-dark-1920.png`.

### Shared controls, one line each
- Buttons: the shared `Button` covers 181 uses, against 280 raw buttons. Heights measured: 28 and 32 (correct), plus 16 (board cells), 23 (date inputs on the blotter), 29/30 (network, sources), 42 and 72 (catalog rows as buttons) and 108 to 156 (glossary cards). The "Retire…" button sits beside "Edit" in a different size (`S/screens/menus/contract-detail-test_trader-1920.png`).
- Tabs: line tabs render correctly in the production build after #88. Two hand-rolled `role="tab"` remain.
- Segmented: correct inside panels (Net/Physical/Financial, Market & vessels/Our book). The account menu has its own copy of it.
- Tables: 79 DataGrid against 32 raw tables (CargoStudy 4, OpportunityDetail 4, SpreadsBoard 2, PromptDeskPanel 2). Row heights measured 24/28/32, except Board 24 and Today variable.
- Key figures: `KeyFigure` is used on Today and Position; Admin summary rows use their own markup ("Connected 3, Needs attention 2").
- Badges: `StatusBadge` 102 uses; the alert chips "simulated price input" are custom.
- Dialogs, drawers and popovers: shared `Dialog`/`Popover`; the alert drawer, contract side panel and cargo plan sheet are custom widths.
- Top bar: 56 px. The data-status text appears at 1440 but not at 1920. The avatar label is truncated to "t…" at every width.
- Type sizes measured on screens: 11, 12, 13, 15, 18 and 20 px only (inside the six steps). Weights: 128 raw `600`.
- Light and dark: tokens switch correctly (body background `rgb(10,11,14)` in dark); the map controls do not.

### What changed in tokens and components between `ae99d3f` and `229bdfe` (`git diff ae99d3f 229bdfe -- clients/web/src/styles clients/web/src/components/ui`)
- `W/styles/tokens.css` +21 lines: `--ds-map-pipeline/route/hub/lng/interconnector/standard` and `--ds-badge-ink/allocated-bg/candidate-bg/blocked-bg` for light and dark. They are not in the design system's `tokens.json`. They are hue-only categorical colours with white text on solid fills, and `--ds-map-lng #7c3aed` is close to `ds-status-simulated #6d28d9`.
- `W/styles/design-system.css` +179/−18: the API-key form, inside `@layer ds-components`, tokens only, plus one raw `minmax(175px, 1fr)`.
- `W/components/ui/primitives.css` +21 and `W/components/ui/WorkspaceHeader.tsx` +12: the `subnav` slot and `.workspace-page-intro-row`, the mechanism behind deviation 2.
- `W/components/ui/CopyExcelButton.tsx` (new, uses `Button`), exported from `W/components/ui/index.ts`.
- `W/styles/spreads.css` +17 (the undefined `--ds-pnl-pos/neg`), `W/styles/cargo.css` +15 (quick bar, tokens only).
- `W/styles/app.css` split into `W/styles/app/*.css`: verified as a move. The legacy layer is kept and `W/styles/app/overrides.css` stays unlayered, as the tail of the old file was.
- `W/components/WorkspaceTopBar.css`: many raw px values became tokens (good), plus the pill track and `--ds-topbar-height`.
- Before/after on the same screen: `S/screens/before_ae99d3f/desk/*-ae99d3f-<width>.png` against `S/screens/desk/*-<width>.png`.

## 8. Responsive and interaction quality (observed)
- No page scrolled sideways at any width (document width check). The real problems are inside cells: deviation 1.
- Page heights at 390 px: Today 4,799 px, Netback 4,806, Board 2,615, Auctions 2,590.
- Focus: visible (2 px outline plus ring) on every stop I walked. Keyboard order on the Board is cell by cell (60+ stops), with no grid navigation and no skip to the next panel.
- Menus: none overflowed the viewport at 1920 (account menu 280 x 500, Layers 280 x 794, strip Details, Export, hub picker). Layers is 794 px tall: 12 layers plus 5 intensity modes.
- Loading, empty and stale: labelled skeletons on Today; "reading…" in board cells at first paint; one-line empty states (good) next to unexplained empties (deviation 10); freshness chips ("5/7 feeds stale") on Network, Auctions and Review while the Board shows none.
- Alerts count changed from 6 to 46 within minutes (simulated monitoring), and the strip alternates between "Booked today: 0 trades" and the outage.
- Sign-in sessions: one crawl was signed out at about 20 minutes. Its cause was my database stopping, not the product.

## 9. What the desk would open, and what it would never open

Normal day for the two traders: **Board** (all day), **Today** (morning; its gas-day part), **Book → Scheduling → Delivery** (beach delivery, nominations), **Book → Position**, **Book → Limits** (a glance), **Book → Blotter** (end of day, daily pack), **Desk → Cargoes → Regas auctions** (during an auction, preceded by **Netback**), the **Alerts** drawer, **Ctrl K**. Occasionally: Prices (curve), Network, Research Fundamentals and Spreads, Contracts, Reports, Settings.

**Never opened by this desk** (built for a larger house or for developers): Deals → Opportunities (empty), Deals → Review (decision cases), Limits → "Changes awaiting approval" and "Deal hedge approvals", Trading books and Screen observations, Desk → Cargoes in transit (cargo fleet, demurrage, disruption options), Book → Storage plan (the desk holds no storage), Research → Gas for power, Prices → Prompt, Admin Runtime → Release checks and Governance, Access → SSO and Roles and scopes, the 34-vendor source catalogue (Argus, Platts, Kpler, NGX, CME …), the Manual's "Release readiness signals", and the RESEARCHER, compliance and risk roles from #79.

## 10. Engine results with no screen (server-side only)
From `docs/engineering/CODEX_TO_CLAUDE_HANDOFF.md` P0 and `tests/contract/test_surface_reachability.py` (DELIBERATE):
- `POST /api/optimization/storage-extrinsic`: intrinsic, rolling intrinsic and LSMC value, P10/50/90, delta hedges.
- `POST /api/lng/milp/optimize`: multi-cargo berth and tank schedule; switching price in EUR/MWh and USD/MMBtu.
- `GET /api/portfolio/position-ladder` already returns `cvar_975_1d`, `component_cvar_975_by_hub`, `pca_factors` and `fx_correlation_included`; Position shows only "VaR proxy 95 %".
- ENTSOG bilateral ITP reconciliation (`src/eurogas_nexus/domain/fundamentals/itp_reconciliation.py`): not wired.
- Also API-only: option surface and metrics, supply corridors (partly on the map), assumption-set editor, opportunity statistics and settings, desk replay, the route what-if (`/api/research/netback`, `/api/research/route-cost`), capacity billing.

## 11. Proposal sketch (opinion, separate from the facts above)

**Five screens in one tab row, no second row.** Everything else is one click deeper (a drawer, a fold, or an on-demand analysis), not one more tab.

1. **Desk** (landing; replaces Board, Today and Prices). It shows the hub board (5 hubs x 12 contracts, bid/offer/last/chg); one spreads table (net of transport, one sign convention, NBP pairs in p/th); my book (position in native units and the P&L estimate); and a right column of *what needs me* (alerts, cut-offs, breaches: Today's best part) over fundamentals. One click away: a price cell opens an *instrument drawer* (chart, ladder with volumes, forward curve, sources: today's Prices); a spread row opens its year, percentile and 30 closes (today's Research → Spreads); a fundamentals line opens its history (today's Research → Fundamentals); an outage opens the *map drawer* (today's Network: calm static map, Market/Our book kept); "Since yesterday" is a Desk brief dialog, not a page.
2. **Gas day** (replaces Today's gas-day panels and Scheduling's Delivery, Nominations and Storage). It shows the net to clear per hub with cut-offs, the checklist (sent/confirmed), delivery against nominations, and entry capacity booked in stages (70 % after day-ahead, the rest after the re-nomination); balance and sell-down. On demand: the window/cap check (today's Nominations) and, only if storage is held, the dispatch plus **storage extrinsic** analysis.
3. **Regas auction** (replaces Netback and Auctions). First the case: which contract (DES principal or agency, picked from Contracts), the cargo price formula (e.g. 120 % HH + 4.50) with the FOB/DES and month quick bar, then the terminals table netted back with fetched tariffs (Netback's resolver, so no hand-typed cost lines), and **"bid at most X"** with headroom. Then **FX exposure day by day over the send-out** (reminds, never forces), sensitivity, snapshots and the case report. On demand: **LNG MILP and switching prices**. Cargoes in transit becomes a panel of a case once a cargo is bought (parked until then).
4. **Book** (Position plus Limits & P&L). It shows position by hub and month (native units, one unit system shared with Desk), P&L day/MTD/YTD, credit and mandates with guarantees beside exposure. On demand: **full-curve risk** (CVaR, component CVaR by hub, PCA level/slope/curvature), the price shock. Approvals are hidden until risk separation of duties is unparked.
5. **End of day** (Blotter plus Reports). It shows today's deals, exchange import, hand entry, the ETRM sheets, the ETRM check with every difference, Copy for Excel, the daily pack and manager report (English and Chinese), schedules. Research → Reports' generator and the Desk brief live here.

**Secondary (account menu or palette):** Contracts (record editor, also opened from pickers), Analysis (the full Fundamentals and Spreads workbenches, Gas for power, ITP reconciliation flags, for an occasional deeper look), Settings (one place: the account menu keeps only theme and language), Help (Manual rewritten; Glossary answered in Ctrl K), Administration (one page with Sources, which absorbs Catalog/Access/Infrastructure into one list with folds; Health; Users and keys; developer views behind a fold).

**Removed from navigation, engines kept:** Opportunities (it surfaces as a line in *what needs me* when it has a candidate), Review and the approval queues, Trading books and Screen observations (Admin), Storage plan (inside Gas day, on demand), Cargoes in transit (inside an auction case), Prices → Prompt, Release checks, Governance, SSO, Roles.

**Kept from Codex and Antigravity's work:** Copy for Excel; route code-splitting with the #88 layer fix; the calm static map and the Market/Our book split; labelled loading frames; 100 ms batched board updates; one hub master list (and now use it on every screen); the alert drawer's filters and click-outside (rendered with StatusBadge, not edges); the FOB/DES quick bar; netback's auto-fetched entry tariffs and index pricing; grouped API-key scopes; the stylesheet split. **What they were solving, solved within the design system:** "too many tabs" becomes fewer screens, not nested ones; "vertical space" needs no second row; "scan the arb" becomes a word or glyph mark, with colour only through `pnl-profit`/`pnl-loss`; "clipped spreads at 1440" becomes fewer columns, not 11 px text.

## 12. What I could not check
- Real market data and licensed feeds: everything was simulated. Prices "Awaiting licensed feed" could not be compared with a live feed.
- The Tauri desktop shell, Windows high-contrast mode, and screen-reader announcements (I checked only visible focus and tab order).
- Chinese screens (not captured; the trader screens are English by the owner's rule).
- A real regas auction case, end to end (I did not submit the case form: read-only review), the ETRM import, the daily pack send, and report generation (no writes).
- The live demo was used only to confirm the served CSS file (`style-DBokZNXu.css`, correct layer prelude). No data was written there.
- On first load the network map's lines looked out of place against the basemap (`S/screens/desk/network-1920.png`), but were correct after interaction (`S/screens/menus/network-layers-test_trader-1920.png`). I could not establish whether this was a loading frame or a defect.
- Some menu captures failed (position horizon drop-down, gas-day picker); their behaviour is not reported.
