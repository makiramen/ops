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

## 08/12/2026 19:33 Dubai (Michael): SPH tab rolled out to every live site
- src.html: WHO_SITES = LIVE_SITES (the 19 corporate sites: M1, M3, M6, M7, M8, IKI2, M12, M13, M15, M9, M10, M11, M14, M16, M17, M18, M19, M20, M21). The SPH tab (SPH over time, Annotate, Service results) and Who has sold what on the Live tab now show on all of them, same set up as M7.
- Franchise pages (MAF1 to MAF4) carry no SPH tab (no till names feed, not scored). F-Supervisor still does not see Live or SPH.
- Tested in a headless browser before the push, one site per region: M12 (Scotland & Newcastle), M14 (North England & Midlands), M18 (South England), plus M7 unchanged, M14 as F-Supervisor (tab hidden) and MAF3 (tab hidden). Every period view carries names, no page errors, no sideways scroll.
- Annotate storage: ANN_URL still empty, scores stay on the device. Mapal write not wired: the only Mapal link we hold is the GetCompliant external reporting API (export endpoints, read only, key inside the Mapal Broker Apps Script). Waiting on Michael before any other store is chosen.

## 14/12/2026 11:05 Dubai (Michael): Live tab rework, main + sushi per cover, group league. BUILT, NOT PUSHED (auto mode blocked the push to main; waiting for Michael's go)
- Preview: Claude outputs/Site_CC_Live_tab_league_PREVIEW.html (M18 Soho, Thu 10/12, real figures: upsell archive + the 12/12 per cover probe on branch kobas-probe; feeds embedded).
- Header is the date only (Thursday 10 December), tag on the right reads UPDATED hh:mm UK or FINAL; late and feed not reachable pills stay. The weekly sheet banner is off on the Live tab only (renderBanner).
- Card: "Ramen + sushi on 1 bill" (per 10 bills, 09/12) is replaced by "Main + sushi per cover" = main + sushi pairs / mains. Main = ramen, katsu curry, donburi, yaki soba (lunch versions in, surcharges and Tofoo bites out), 1 main = 1 cover; per table the pairs are the lower of its mains and its sushi. pull_live.py: x['main'], pair() adds mains and pairs (site and per person, a person's pairs are on the items they rang).
- Bills confirmed (probe 4 to 10 Dec, 19 sites): the Source on all 18,731 paid orders is the person who rang it; 6,776 of 13,297 paid tables were closed by someone who rang nothing on them and that person gets no bill. So a bill counts for a person only when they rang an item on it (no code change needed). People add up to more than the site line because 2,296 of 13,334 tables were rung by two or more people.
- Who has sold what: columns are Waters (still + sparkling), Entrees (edamame, kimchi, miso soup), total upsells, bills, upsells vs bills, main + sushi. Click a person in any view for what they upsold item by item (day by day under a week, week by week under the month). New button This month (weeks whose Monday falls in the month). The same card is used on the SPH tab.
- Group league beside it (Live tab only): top 10 across the group on upsells vs bills, gold, silver, bronze for the top three, the site's own best three with their group place on a line above the table and under a dashed line below the top 10, own people's place shown beside their name in the left table. Bar: 10 bills (day), 25 (week), 60 (month), dropping to 5 when fewer than 10 people clear it. QR code, till logins and back of house left out. Only the top 10 are named group wide (GDPR: Hanna asked 14/12 to add a line to the staff Privacy Notice and tell staff before go live).
- Feeds: league.json on branch live-data (pull_live.py main(), every site's people for the day); weeks and month from data/sph/sph.json. Upsell archive day files go to 'v': 3 (site m, pr and two more srv columns), older days are read again once newest first (same back log route as miso soup); build_sph.py carries m, pr and mk (days of the week that have them; the page shows the week % only when mk == d).
- After the push: run Site CC live tracker once (yesterday final gets mains, pairs and league.json), the SPH tab workflow starts the back log by itself (push to archive_upsell.py), then run it again with minutes=200 if days are left; site pages pick up src.html at the nightly or need the same patch applied (ops_upload patch_live.py in the Mac folder).
- Tested headless (Chrome) on the patched M18 page: day, This week, Last week, This month, a person opened in each, the SPH tab, and an older feed with no mains or league file: no errors, no NaN / undefined.
- 11:26 Dubai rulings (Michael): the one off Kobas check on one person's upsells (side branch probe-kc-1412, kobas_weekly/probe_chk.py, output anonymised on kobas-probe) found them rung in the table's first order, none close to payment. An upsell counts for whoever rang it on the table, no cap per table and no main needed: A opens a table and B adds a miso soup, B gets the upsell, each gets a bill for what they rang (already how it works, no change). The group league also shows the main + sushi % (column added; today from league.json, weeks once the back log has run).
- 11:38 Dubai rulings (Michael: "run this on the live and on the SPH tab, sortable by main + sushi, a league table tab for just individuals with yesterday, this week, week view, month and YOY, and the week's winner; build and come back to me beforehand"). BUILT IN THE PREVIEW, NOT PUSHED. (1) The league card sits beside who has sold what on the Live tab AND on the SPH tab (the SPH tab's own period). (2) Click a league heading (Upsells, Bills, Upsells vs bills, Main + sushi) to rank the league on it; places, medals and the place beside each name follow (LGS.k). (3) New top tab League (#tabLeague, section data-p=league, renderLeague, every position, sites in WHO_SITES): week's winners (last finished week: gold, silver, bronze on upsells vs bills, the site's own winner, top three on main + sushi), then Yesterday, This week, Week view (last week, 4, 13), Month (last four months), YOY, top 10 plus every one of the site's own people with their place, Waters and Entrees columns. YOY shows the last 13 weeks with a note: upsell figures per person start 26/05/2026, so there is no last year yet. Bars: 10 bills a day, 25 a week, 20 a week over longer periods (cap 200), dropping to 5 when fewer than 10 people clear it. A period with any week not read again yet shows no main + sushi % for that site. Shared code: lgCtx, lgData, lgCard in src.html.
- Preview now shows Sun 13/12 (the real live file from branch live-data) with mains and pairs for 16/11 to 13/12 from a side branch run (probe-percover-1412, counts and initials only), so day, this week, last week and December carry a real main + sushi %; 4 and 13 weeks wait for the back log.
- 12:41 Dubai ruling (Michael: AM CC stays in the same format, with ranking and the updated maths for 1 main + 1 roll): sph_view.js and indiv_view.js. Every 'Ramen + sushi on 1 bill' figure on the AM CC SPH tab becomes 'Main + sushi per cover' = main + sushi pairs / mains (site table, upsells by item, who was working, Individuals cards, people table, a person opened), from m, pr on the site lines and columns 11, 12 on the people rows; n/a for a period with a week not read again yet. Individuals people table gets a first column #: the place on upsells vs bills within the scope shown (10 bills a day, 25 a week, 20 a week over longer periods, cap 200), gold, silver and bronze for the top three, and the table opens sorted on it. The one off login rule (under 5 bills at 100%) reads main + sushi instead of ramen + sushi bills. Cache versions sph_view.js?v=20261214b, indiv_view.js?v=20261214a. Tested headless on the patched main with the live feed: Site (all periods, upsells by item, a site opened), Individuals (all periods, a person opened, header sorts): no errors. Known: Ikigai shows 0.0% (no sushi on the menu).
- 12:47 Dubai ruling (Michael: remove Kei): Kei C. (M17, and the same login at M19) is left out of the Site CC league (top 10, places, week's winners) and gets no place, medal or top upseller on the AM CC Individuals table. The sales stay in the site figures and on the site's own who sold what. Lists: LG_OUT in site_cc/src.html, OUT in indiv_view.js.

## 14/12/2026 21:40 Dubai (Michael): MAF4 Braehead, delivery shown and the SPH tab switched on
- sites.json MAF4: delivery true (was false; Matt's KPI sheet shows delivery sales most weeks), sph_tab true (new key).
  Delivery sales now show from the cash up. The Deliveroo ops tab stays "no data" until Braehead has rows in the Deliveroo Daily Master
  (no MAF4 site_code there on 14/12), so "Deliveroo daily" reads as late data on the page until then.
- SPH tab for a franchise: build.py passes SITE.sphTab; src.html SPH_ON = sph_tab for a franchise, and a franchise page reads
  data/sph/sph_f.json, never the corporate data/sph/sph.json. New LG_ON: the League tab and the group league card beside
  "Who has sold what" stay corporate only. No Live tab for a franchise (unchanged).
- builders/build_sph.py --franchise writes data/sph/sph_f.json (franchise sites with sph_tab only, same shape). Closed weeks from the
  AM CC weekly files; weeks before the AM CC carried the site (MAF4: before w/c 09/11) from Matt's KPI sheet feed (weekly.json).
  The corporate feed was compared before and after: identical.
- site_cc/live/archive_upsell.py --franchise keeps the franchise upsell days in data/upsell/fdays/ (corporate days untouched).
  Servers are till initials only: no names file for a franchise until Michael rules on showing the franchisee's staff names
  (the repo is public). BOH is not filtered for a franchise yet (pull_depts.py is corporate only).
- .github/workflows/sph-tab.yml: two extra steps (franchise archive, 100 days back, 10 minute box; franchise feed), both continue-on-error.
- Tested in a headless browser: MAF4 as GM (SPH tab shows 13 weeks, no League tab, corporate feed never requested, no page errors)
  and M7 as GM (Live, SPH and League unchanged). The Kobas pull for venue 63 could not be run from here: first proof is the next
  SPH tab workflow run.

## 15/12/2026 10:50 Dubai (Michael, approved): AM CC franchise cards take target and food cost from Matt's KPI sheets
- builders/patch_franchise_kpis.py (new) copies, for MAF1 to MAF4 only, sales / target / vs target and food cost % from
  site_cc/data/<site>/weekly.json (Matt's sheets) into data/all_sites_wc_*.json and data/MAF*_wc_*.json, then recomputes the card's
  Red Light with the dashboard's own rule. Sales come from Matt's sheet too so both sides of "vs target" are on one basis
  (his sales include delivery). Corporate sites checked identical before and after in every week.
- Wage % is left as the weekly build wrote it, except where the build's sales are more than 10% away from Matt's: MAF1, every week
  since 09/11 (build has about £8.6k to £9.4k a week against Matt's £25k to £28k, giving a wage of 63 to 74%). Those weeks take
  Matt's wage %. The MAF1 Mona Lisa feed itself is still wrong at source and MAF1 has no covers / SPH on the AM CC.
- Runs in site-cc-nightly.yml after the pulls (continue-on-error), so it re-applies after each weekly rebuild. Idempotent.
- Back-filled 29 weekly files (w/c 26/10 to 07/12). Franchise tab rendered locally: MAF3 -12.8%, MAF1 -19.8%, MAF2 -7.3%, MAF4 +7.3%.


## 15/12/2026 19:30 Dubai (Michael: "It should be stored on google sheet", "Build it now", then "Yes" to authorise and push): annotation scores go to a Google Sheet
- Why: the M18 Soho annotations of 12/12 (six people, done on the GM's phone) could not be seen from any other device. ANN_URL was empty, scores lived in that browser only.
- Store: Google Sheet "MRSEC Annotations (Site CC)" 1LDxFuYPFxbyEOT4YeSbymoak05kd2-oBK6ACMn_eLE8 (Michael's Drive), tab Annotations, one row per annotation (site, team member, date, by, score, points, result, automatic red, missed, staff voice, CP1 to CP20, ID, Raw). Bound Apps Script "MRSEC Annotations store" = site_cc/Annotations.gs, web app Execute as Michael, access Anyone, key checked on GET and POST, duplicate IDs ignored. Tab "Screenshot backup 15-12" holds the six Soho scores typed from Michael's screenshot (scores only).
- Page (site_cc/src.html and all 23 site/*/index.html patched by text, same five edits): ANN_URL + ANN_KEY set; every record gets an id (annId; older device records get one from site, date, name, score); annPost sends a record; annSync runs once per page open on SPH sites (renderAll, any tab): reads the site's rows from the sheet, adds the ones this device lacks, and sends up the ones the sheet lacks. So annotations made before today upload themselves the first time that device opens the page again. A copy stays on the device.
- Tested: mock store on the M18 page headless (old device record sent with id and key, sheet row shown, no page errors; MAF3 sends nothing); real web app from Chrome (wrong key refused, row written, same id twice = one row, read back by site). Test row deleted. Live page not yet checked after the Pages deploy.

## 15/12/2026 19:50 Dubai: GM feedback on Annotate (PDF "SPH Dashboard Annotate: Feedback and Questions"). Two fixes BUILT, COMMITTED LOCALLY, NOT PUSHED (waiting for Michael's go)
- Bug found: the dim layer behind the form carried data-annx, so any tap inside the form that was not Yes, No or N/A (the Staff voice box included) closed the form and wiped the answers. Now only the Close button closes it.
- Save and resume: answers, staff voice and annotated by are kept as a draft per team member on the device (localStorage scc_annd_<site>), saved on every tap and keystroke. Close and come back, the button reads "Continue, n of 20". The draft is removed when the annotation is saved.
- Tested headless at phone width on M18: stray taps, Staff voice, tap outside, Close, reload, resume, save (row posted, draft gone), no page errors.
- Not decided (Michael): edit after save, review over a week instead of one table, loyalty split bills in the upsell %, checkpoint 14 wording, large water 2 points, phased rollout.
