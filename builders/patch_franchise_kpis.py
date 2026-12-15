#!/usr/bin/env python3
"""Franchise cards on the AM Control Centre: sales vs target and food cost % from Matt's franchise KPI sheets.

15/12/2026 (Michael, approved): the four franchise cards (MAF1 to MAF4) showed "+0.0% vs target" and food N/A because the
weekly build reads Mona Lisa, which carries no target and no food cost for a franchise. The Site Control Centre already reads
Matt's "Franchise Site KPIs" sheets every night into site_cc/data/<site>/weekly.json (sales, target, food cost %). This script
copies three things from that feed into the AM CC weekly files, for franchise sites only:

  kpis.sales.actual / target / var_pct   sales and target from Matt's sheet, so the two sides of "vs target" are on one basis
                                         (Matt's sales include delivery, like his target). prev / wow follow from his prior week.
  kpis.food_pct.actual                   food cost % from Matt's sheet
  red_light                              recomputed with the dashboard's own rule (sales vs target <= -10%, wage > 26%, food > 25%)

Nothing else is touched: covers, SPH, wage %, hours and waste stay as the weekly build wrote them (one exception, wage % in a week
where the build's sales are plainly broken, see patch_site), and a corporate site is never read or written. Idempotent, so it runs after every nightly pull (site-cc-nightly.yml) and re-applies itself after a weekly rebuild.

Usage: patch_franchise_kpis.py --root <repo root>
"""
import argparse, glob, json, os, re

SRC = "Franchise KPI sheet (Matt), Analysis tab"
FOOD_GAP = "Food %"          # the standing "franchise site, not in the Mona Lisa Food Cost % table" gap line


def red_light(var, wage, food, old):
    trips = []
    if var is not None and var <= -10: trips.append(f"sales {var:.1f}% vs target")
    if wage is not None and wage > 26: trips.append(f"wage {wage:.1f}%")
    if food is not None and food > 25: trips.append(f"food {food:.1f}%")
    out = dict(old or {}); out["status"] = "red" if trips else "green"; out["triggers"] = trips
    return out


def patch_site(s, rows, wc):
    """s = one site's block in a weekly file. Returns True when something changed."""
    r = rows.get(wc)
    if not r: return False
    before = json.dumps(s, sort_keys=True)
    k = s.setdefault("kpis", {}); sales = k.setdefault("sales", {}); food = k.setdefault("food_pct", {})
    sa, tg, fd = r.get("sales"), r.get("target"), r.get("food")
    num = lambda v: isinstance(v, (int, float)) and v > 0
    if num(sa) and num(tg):
        # Where the weekly build's own sales are more than 10% away from Matt's (MAF1 w/c 07/12/2026: £8,622 against £25,664, so a
        # wage of 67%), its wage % sits on the wrong sales, so wage % comes from Matt's sheet too for that week. Otherwise wage is left alone.
        own = sales.get("actual") if sales.get("source") != SRC else None
        w = k.setdefault("wage_pct", {})
        if num(r.get("wage")) and ((num(own) and abs(own - sa) / sa > 0.10) or w.get("source") == SRC):
            w["actual"] = round(float(r["wage"]), 2); w["source"] = SRC
        sales["actual"] = round(float(sa), 2); sales["target"] = round(float(tg), 2)
        sales["var_pct"] = round((sa - tg) / tg * 100, 2)
        p = rows.get(prev_monday(wc)) or {}
        if num(p.get("sales")):
            sales["prev"] = round(float(p["sales"]), 2); sales["wow_abs"] = round(sa - p["sales"], 2)
            sales["wow_pct"] = round((sa - p["sales"]) / p["sales"] * 100, 2)
        sales["source"] = SRC
    if num(fd):
        food["actual"] = round(float(fd), 2); food["source"] = SRC
        if isinstance(s.get("gaps"), list): s["gaps"] = [g for g in s["gaps"] if not str(g).startswith(FOOD_GAP)]
    if sales.get("source") == SRC or food.get("source") == SRC:
        s["red_light"] = red_light(sales.get("var_pct"), (k.get("wage_pct") or {}).get("actual"), food.get("actual"), s.get("red_light"))
    return json.dumps(s, sort_keys=True) != before


def prev_monday(wc):
    import datetime as dt
    return (dt.date.fromisoformat(wc) - dt.timedelta(days=7)).isoformat()


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--root", required=True); A = ap.parse_args(); R = A.root
    SJ = json.load(open(os.path.join(R, "site_cc", "sites.json"), encoding="utf-8"))["sites"]
    fr = [c for c, v in SJ.items() if v.get("franchise")]
    feed = {}
    for c in fr:
        try: W = json.load(open(os.path.join(R, "site_cc", "data", c, "weekly.json"), encoding="utf-8"))
        except Exception: continue
        if not str(W.get("src") or "").startswith("Franchise KPI sheet"): continue      # only Matt's sheet feed, never an AM CC echo
        K = W.get("k") or []
        feed[c] = {r[0]: dict(zip(K, r)) for r in W.get("main") or [] if r and r[0]}
    changed = 0
    files = glob.glob(os.path.join(R, "data", "all_sites_wc_*.json")) + [f for c in feed for f in glob.glob(os.path.join(R, "data", f"{c}_wc_*.json"))]
    for fp in sorted(files):
        m = re.search(r"_wc_(\d{4}-\d{2}-\d{2})\.json$", fp)
        if not m: continue
        try: D = json.load(open(fp, encoding="utf-8"))
        except Exception: continue
        sites = D.get("sites") if isinstance(D.get("sites"), dict) else {}
        hit = False
        for c in feed:
            s = sites.get(c)
            if isinstance(s, dict) and (s.get("franchise") or SJ[c].get("franchise")): hit = patch_site(s, feed[c], m.group(1)) or hit
        if hit:
            with open(fp, "w", encoding="utf-8") as f: f.write(json.dumps(D, indent=2))      # same layout the weekly build writes
            changed += 1
    print(f"franchise KPIs: {len(feed)} sites with Matt's sheet feed ({', '.join(sorted(feed)) or 'none'}), {changed} weekly files updated")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
