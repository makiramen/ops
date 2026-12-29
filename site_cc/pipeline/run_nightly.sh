#!/bin/bash
# Site Control Centre nightly run. One site per entry in sites.json with "live": true.
# Each pull is its own fault domain: a failed pull is logged, its feed keeps the last good file, the build still runs and the page shows "Late data".
# Layout inside makiramen/ops:  site_cc/ (this folder: build.py, src.html, pipeline/, sites.json)
#   site_cc/data/<CODE>/*.json  feed files per site      site/<CODE>/index.html  published page (offline, standalone)
#   data/<CODE>_wc_*.json  AM CC weekly (read only)       builders/broth/live_matrix.txt  Mapal broth (read only)
set -u
cd "$(dirname "$0")/.."
ROOT="${OPS_ROOT:-..}"
FAILS=0
export SCC_CACHE="$(mktemp -d)"   # each Google sheet range is read once per run, shared by every site
step(){ echo "== $*"; "$@" || { echo "!! FAILED: $*"; FAILS=$((FAILS+1)); }; }
# Deliveroo daily ops (Deliveroo Daily Master sheet): one estate file for the AM CC daily tab and the Area Room, then per site below
step python3 pipeline/pull_deliveroo_daily.py --estate "$ROOT/data/deliveroo_daily.json"
# Employee of the Month nominations from Guudjob (secrets GUUDJOB_EMAIL / GUUDJOB_PASSWORD), one estate file, merged per site by pull_eotm.py (04/11/2026)
[ -n "${GUUDJOB_PASSWORD:-}" ] && step python3 pipeline/pull_guudjob_eotm.py --out data/guudjob_eotm.json --shot "$ROOT/guudjob_login.png"
# Stock-take variance kept current on the AM CC weekly files (Kobas nightly + Stocktake Variance sheet), before pull_amcc.py mirrors them, 30/11/2026
step python3 pipeline/sync_variance.py --root "$ROOT"
# Popup trend lines on the AM CC: every live site, every run; also stamps site/last_run.json so open AM CC pages refresh themselves, 17/12/2026
step python3 pipeline/sync_trends.py --root "$ROOT"
for CODE in $(python3 -c "import json;print(' '.join(k for k,v in json.load(open('sites.json'))['sites'].items() if v.get('live')))"); do
  D="data/$CODE"; mkdir -p "$D"
  step python3 pipeline/seed_site.py     --site "$CODE" --data "$D"
  # a new site (empty daily.json) backfills the cash up from May; after that the rolling 21 days
  if [ "$(cat "$D/daily.json")" = "{}" ]; then CU="--from 2026-05-04"; else CU="--days 21"; fi
  step python3 pipeline/pull_cashup.py   --site "$CODE" --data "$D" $CU
  step python3 pipeline/pull_cashup_ly.py --site "$CODE" --data "$D"   # last year's days for the year on year comparison (13/10/2026)
  step python3 pipeline/pull_deliveroo_daily.py --site "$CODE" --data "$D"
  step python3 pipeline/pull_monalisa.py --site "$CODE" --data "$D"
  step python3 pipeline/pull_amcc.py     --site "$CODE" --data "$D" --amcc "$ROOT/data"
  step python3 pipeline/pull_reviews.py  --site "$CODE" --data "$D"
  [ -f "$ROOT/data/reviews_intel.json" ] && step python3 pipeline/pull_reviews_intel.py --site "$CODE" --data "$D" --intel "$ROOT/data/reviews_intel.json"
  step python3 pipeline/pull_loyalty.py  --site "$CODE" --data "$D"
  step python3 pipeline/pull_budget.py   --site "$CODE" --data "$D" --root "$ROOT"   # Budget burn (EC ledger snapshot), 20/10/2026
  step python3 pipeline/pull_promos.py   --site "$CODE" --data "$D"                  # Marketing calendar, 20/10/2026
  step python3 pipeline/pull_eotm.py     --site "$CODE" --data "$D"
  step python3 pipeline/pull_team.py     --site "$CODE" --data "$D"
  step python3 pipeline/pull_mix.py      --site "$CODE" --data "$D"                  # drinks / sushi / sides % from Kobas_Daily, 10/11/2026
  step python3 pipeline/pull_kpisheet.py --site "$CODE" --data "$D"                 # franchise only (sites.json kpi_sheet): weekly KPIs + mix from Matt's KPI sheet, 17/11/2026
  step python3 pipeline/pull_maintenance.py --site "$CODE" --data "$D"
  step python3 pipeline/pull_ppm.py      --site "$CODE" --data "$D"
  step python3 pipeline/pull_facilities.py --site "$CODE" --data "$D"             # Ross's M&R Facilities app overlays ppm.json (needs secret PYTHONANYWHERE_TOKEN), 10/11/2026
  step python3 pipeline/pull_mapal.py    --site "$CODE" --data "$D"
  step python3 pipeline/pull_mapal_compliance.py --site "$CODE" --data "$D"
  step python3 pipeline/pull_compliance.py --site "$CODE" --data "$D"
  [ -f "$ROOT/keyline.html" ] && step python3 pipeline/pull_keyline.py --site "$CODE" --data "$D" --page "$ROOT/keyline.html"
  [ -f "$ROOT/builders/broth/live_matrix.txt" ] && step python3 pipeline/pull_broth.py --site "$CODE" --data "$D" --matrix "$ROOT/builders/broth/live_matrix.txt"
  # Asana actions: creates tasks for new page actions, reads the site section back (needs secret ASANA_TOKEN)
  [ -n "${ASANA_TOKEN:-}" ] && step python3 pipeline/pull_asana.py --site "$CODE" --data "$D"
  OUT=$(mktemp -d); mkdir -p "$ROOT/site/$CODE"
  if python3 build.py --site "$CODE" --data "$D" --out "$OUT"; then
    cp "$OUT/Site_Control_Centre_full.html" "$ROOT/site/$CODE/index.html"
    cp "$OUT/build_log.json" "$ROOT/site/$CODE/build_log.json"
  else echo "!! BUILD FAILED for $CODE, last good page left live"; FAILS=$((FAILS+1)); fi
done
# Group promotions feed for the AM CC Promotions tab (marketing calendar Events tab, month grid as fallback), 30/11/2026
step python3 pipeline/build_promos_group.py
# Operations SoT (Michael, 16/12/2026): nightly copy of PPM, maintenance, compliance, delivery issues, factory broth, the random dish food quality checks (29/12/2026) and the whole Facilities app database into his own Google Sheet. Never fails the run.
step python3 pipeline/export_ops_sot.py --root "$ROOT"
# Site directory: site/index.html links every live site with its last build and late feeds
step python3 pipeline/build_index.py --root "$ROOT"
echo "== done, failures: $FAILS"
exit 0
