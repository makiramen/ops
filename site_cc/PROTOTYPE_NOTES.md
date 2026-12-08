## Roo blanks ruled green (02/12/2026, Michael, every site, AM CC, period view and Area Room)
- On a week or row Deliveroo has reported (open, prep or inaccuracy present), a blank rating means no ratings were left: shown as "No ratings", green. A blank rider wait means 0: shown as 0.0%, green. Neither holds the Overall off green any more, and the "rider wait missing" data gap is dropped.
- A row with no Deliveroo figures at all still shows no data.


## Deliveroo (Roo) RAG bands re-ruled (01/12/2026, Michael, every site, AM CC and Area Room)
- Rating: green 4.50 and above, amber 4.40 to 4.49, red below 4.40 (4.3 and below).
- Open %: green 98.5% and above, amber 95.0% to 98.4%, red below 95% (banded on the 1dp figure shown).
- Prep: green to 16.50 min, amber 16.51 to 18.50, red above 18.50.
- Inaccurate orders: green below 3%, amber 3% to 4%, red above 4% (Michael first said 2.5, corrected to 3 the same evening).
- Rider wait over 5 min %: green below 5%, red 5% and above, no amber.
- Red Light triggers moved to the red bands ("match all the new bands"): Deliveroo rating below 4.40 (was 4.70), Deliveroo prep above 18.50 (was 15.00). Google rating untouched.
- Daily Deliveroo cell: red on a rejection, a restaurant cancellation, prep above 18.50 or inaccurate above 4%; amber on prep above 16.50 or inaccurate 3 to 4%. Supersedes the 14/10 "any missing item is a Red Light" rule.
- Applied in site_cc/src.html (DM, dmB(), rooDayRag(), KPI sheet rows, Red Light table, month tables) and patched into every built site/<CODE>/index.html; index.html (DELIV_METRIC_DEFS, daily panel, rooRag); period_view.js (prep); area_room_build/gate_template.html (DM); pipeline/pull_deliveroo_daily.py (prep_red above 18.5, the sheet's own RED flag at 15 is ignored).

## Reviews tidy, Marketing = promos in play with full briefs (21/10/2026, Michael, all 19 live sites)
- Reviews "Service issue or quality issue?" stack: no anonymous "other" slice; one named, clickable segment per issue type (e.g. "50% order accuracy"), the others dim when one is open.
- Clicking an issue bar (or its sub reason, e.g. Wrong / missing item) shows the full review cards right under it (open, orange edge, up to 25, newest first). rvInline() in src.html.
- Control Centre write up card (REVIEWS PASS) removed from the Reviews tab.
- False complaint fixed: M14 5 star Shona Cosgrove 14/10 ("didn't get the girls name") was tagged Order accuracy / Wrong or missing item. Override added to wrong_missing in both reviews_taxonomy.json files (didn't get/catch/know the ... name); label removed in data/reviews_intel.json and site_cc/data/M14/revintel.json.
- Dish label "Hell Burnt ramen" renamed "Hell ramen" everywhere (both taxonomies, reviews_intel, llm labels, every site's reviews/revintel). Michael: there is no such thing as Hell Burnt Ramen, it is Hell Ramen.
- Order accuracy colour was crimson #be185d (Michael: never pink or crimson), now #a16207 in both taxonomies, data and src.html.
- Marketing tab: shows ONLY promotions in play today at the site (Coming up and Recently finished removed, Michael: "only show what current promos we have in play"); each card opens to the full brief (mechanic, T&Cs, redemption, materials, dates, sites, sources with Drive links). Briefs live in site_cc/pipeline/promo_briefs.json, read by hand 21/10 from the marketing Drive (2026 Campaigns, Campaign Management, Slerp Marketing Plan 16EvAE6c..., Deliveroo x JTBD tracker 1pRjHId2c... tab Great Brands - H2, Partnerships sheet, Official Calendar). build.py injects the entries for the site (sites ALL or code) as PROMO.briefs; a live calendar entry with no matching brief still shows as "calendar entry only". Slerp shown per wave (live at a site from its wave date), umbrella brief merged into each wave. Edit promo_briefs.json when marketing changes a promo; not yet automated.
- Drive vs calendar disagreements found 21/10 (for marketing to settle): Slerp M16 wave 1 vs wave 3; wave 4/5 site lists; Great Brands Oct Leeds (tracker FALSE) and GLC M8 (tracker TRUE, calendar silent); Nov Aberdeen; matchas exclude M1, M6, Leith; Christmas dishes 05/11 vs 01/11; cookbook pre-order 01/10 vs 10/10 and launch 15/11 vs 12/11; Halloween 26 to 31/10 vs 31/10 only.

## Food cost RAG bands re-ruled (21/10/2026 18:35, Michael)
- Food cost: green below 25.00%, amber 25.00% to 26.00%, red above 26.00%. Red Light trigger unchanged at above 25% (Michael corrected the first 26.5 ruling at 18:42; c2ff9ab briefly had red and Red Light at 26.5). Supersedes the 13/10 Rory x Mike bands (24 / 25) shipped 20/10 in 4bcf48f.
- Applied in both shells: AM Control Centre index.html (foodRag, chip and tile labels, Budget Burn "Food % last wk" column and its intro text) and site_cc/src.html (foodRag, KPI sheet gap text, Overview headline, kqBands, Stock & Cost tile; Red Light trigger, tripwire row and chart line stay at 25).
- Food is the only band changed; wage, variance, sales, SPH, Google, efficiency and Deliveroo bands unchanged from the 20/10 unified table.

## 10/11/2026 · M3 budget rota, Rota and People sections on the KPI Sheet, Onboarding tab with write-back
- **M3 budget rota showed £0.** `pull_monalisa.py` reads Mona Lisa Input Tabs column J "Budget", blank for Maki 3 since 22/09 while column K "Projected" was filled (w/c 02/11 projected £7,319 vs actual £9,026). Michael's ruling: Budget (J) wins, fall back to Projected (K) per day when Budget is blank. `labour.json` now carries `proj` (days of the week taken from Projected) and the KPI Sheet labels the figure "Projected" (amber pill, n/7 when mixed). Matt is refilling J for M3, after which Budget takes over on its own. Same rule at every site, no per-site override.
- **KPI Sheet layout.** Deliveroo operations full width; **Rota** is its own section (labour vs budget rota, variance note, F/R target); **People** is its own section: onboarding tracker (on the tracker, fully onboarded, not yet complete, then one row per person not complete with a tick box per missing document), followed by Starters and leavers and Employee of the Month, moved off the old People and Rota tab. That tab is now **Rota** (wage tiles, labour vs target, cover gaps).
- **Onboarding tab** = carbon copy of Hanna's tracker tab for the site (`team.json` `rows`: sheet row, section, short name, ticks for D HR docs, E Passport and RTW, G Operational tasks, H Contract released), section by section in sheet order, P45 list at the end. Columns F and I (RTW expiry) are never copied. Names stay first name plus last initial.
- **Tick-off writes back.** A tick on the page is shown at once, kept in `S.onb` on that device, and POSTed to the AsanaSync web app (`op:'onb'`, site, row, col, name, by). The script opens the tracker tab, checks the name on that row still matches, sets the cell TRUE and leaves a note on the row. Page can tick, never untick (untick in the tracker). `GET ?onb=<site>` returns the live ticks and the page merges them on open, focus and every minute, so another device sees a tick before the nightly. Needs a new Apps Script deployment (Michael deploys; the deployer needs edit access to the tracker).

## 02/12/2026 (Michael): Employee of the Month
Mapal is the only nomination route. The page nomination form is removed (it only queued in the browser outbox and never reached Hanna). The card has a Nominate in Mapal button (login.mapal-os.com) and shows feed results only (Guudjob surveys, Hanna sheet fallback). Nominations typed on the page before this date no longer show.

## 03/12/2026 (Michael): Official Calendar, Events tab first, month grid only entries added (Site CC and AM CC)
- Michael sent the 2026-2027 Maki & Ramen Official Calendar with entries marketing had added to the month grid only (12 Days of Ramen and its
  January payoff, Roam for Ramen, Soho Expansion Opening, Little Moons Strawberry Matcha CRM, Perfect Ted seasonal matchas Feb to Apr). The AM CC
  Promos tab read the Events tab only, so it never showed them; the Site CC read the grid but hid any cell naming no site.
- pipeline/pull_promos.py: the Events tab is now the first read for every site page (explicit sites, dates, memo and Asana links, dates
  confirmed flag, lead). Month grid entries with no matching Events row (shared name words 60%+, dates overlapping with 3 days of slack) are kept
  and marked grid_only; a grid only cell naming no site is taken as all sites (assumed_all). Events tab unreadable = month grid alone, as before.
  Grid parsing: "15th-28th of February", an impossible day (31/04) = month end, an ALL CAPS first line is the whole name and is title cased.
- pipeline/build_promos_group.py: Events rows plus the grid only entries (flagged grid_only, count in the feed). index.html Promos tab: a
  "Calendar grid only" tag on those cards and a footnote count instead of the old "ask marketing" warning.
- src.html Marketing card: Events rows link the marketing memo and the Asana plan; "Dates not confirmed" and the lead shown when the sheet has
  them. A calendar entry is only treated as covered by a brief that is itself in play at the site today (12 Days of Ramen was being swallowed
  by any brief with "ramen" in it). No delivery sites (M7) never show a Deliveroo calendar entry.
- Still "in play today only" on the Site CC (21/10 ruling unchanged). The Tasks tab of the sheet is not used: its task names and owners are blank.
- Feeds and all live pages rebuilt from the sheet as read 03/12/2026 10:05 UTC; the nightly reads it the same way from here on.

## Annotate tab (08/12/2026, Michael)
- Own tab straight after Live, named SPH (Michael, 08/12: renamed from Annotate), heading Annotate, two sub tabs: Form and Results. The form is the Staff Annotation Form PDF, checkpoint for checkpoint: 8 critical at 5 points (40), 12 service standards at 1 point (12), total 52, or 51 when #16 is N/A.
- Bands follow the form: green 92% and above, amber 85 to 91.99%, red below 85%. A missed allergen question is an automatic red whatever the score. (The handbook draft of 04/12 said green from 90; the form is the newer document, so 92 is used.)
- Next annotation: green 13 weeks, amber 4 weeks, red 2 weeks. Second red in a row is flagged "refer to HR". A score of 100 is flagged "£100, AM to verify".
- Who: GM, AGM, AM and EC positions can fill the form and see results; HC and supervisors see neither.
- Storage: AsanaSync.gs op 'annot' writes one row per annotation to the Google Sheet "Site CC Staff Annotation Log" (created on first use) and ?annot=<site> reads it back. The score is recalculated in the script. Nothing is baked into the repo, so no scores or feedback sit in the public repo. Offline: the record waits on the device and is sent when the page is back online.
- Mapal: the Mapal link is the broker's read only export API, so the record is not written into Mapal. Team member names come from the onboarding tracker (first name + surname initial).
- Needs one new version of the AsanaSync web app deployment (same /exec URL) before records leave the device.
- 08/12 (Michael): Form and Results sit directly under the tab as a second row of tabs. F-Supervisor sees neither the Live tab nor the SPH tab. The SPH tab only shows for GM, AGM, AM and EC; HC and K-Supervisor keep Live.
