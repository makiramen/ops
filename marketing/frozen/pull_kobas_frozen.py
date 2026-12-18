#!/usr/bin/env python3
"""pull_kobas_frozen.py: frozen ramen sold through the restaurant tills, straight from Kobas (18 Dec 2026, Michael).

Feeds the Frozen ramen tab of the Marketing Hub (Restaurants channel). Until now Matt read the Kobas "Frozen Ramen"
category by hand each week and typed units x 9.80 into the RTG KPI sheet (Profitability tab, "Sites" columns).
This does the same read on its own, twice a day, with the till's own pounds, by site, flavour and day. No Mac, no sheet.

Logs into Kobas as the keyline bot user (KOBAS_COMPANY_ID / KOBAS_USERNAME / KOBAS_PASSWORD, Actions secrets) and pulls
the All Item Sales report (/data/reports/item-by-sales/export, every consumption mode), keeping only the rows whose
Kobas category is "Frozen Ramen".
  1. per venue per week (Monday to Sunday) from --start: the weekly record
  2. per venue per day, only for the venue weeks that sold frozen ramen, from --daily-start: the daily record
Incremental: settled weeks already in the file are kept; the week to date and the last --refresh full weeks are pulled
again on every run (late Kobas edits). The file is left as it was when Kobas cannot be read.

  python3 pull_kobas_frozen.py --out marketing/frozen/kobas.json [--start 2025-12-15] [--daily-start 2026-10-26] [--refresh 2]

kobas.json:
  to            last trading day in the file (yesterday, UK)          partial   Monday of the week to date, or null
  sites         {code: name}                                         flavours  {Kobas item name: flavour}
  weekly        [[week (Monday), site, item, units, gross, net, units_at_zero], ...]   gross = incl. VAT, as rung
  daily         [[date, site, item, units, gross, net], ...]
  weeks         [[week, units, paid_units, gross, net], ...]         one line per week, every site and flavour
  units_at_zero = units rung through at 0.00 (given away, staff, promotion): from the daily rows where they exist,
                  otherwise only where the whole venue week line is 0.00.
"""
import argparse, csv, datetime, io, json, os, re, sys, time
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', 'promotions'))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'keyline'))
import fz_crypt  # noqa: E402
from kobas_pull import Kobas, BASE  # noqa: E402
from pull_promotions import venues  # noqa: E402  (every trading venue, franchise sites included)

UK = ZoneInfo('Europe/London')
SCHEMA = 1
CAT = re.compile(r'frozen', re.I)
# Kobas names for the franchise venues that carry no M code
FRANCHISE = {'O2': 'MAF3', 'West End': 'MAF1', 'Braehead': 'MAF4'}
FLAV = [(r'black\s*garlic', 'Black Garlic Tonkotsu'), (r'tori|paitan', 'Tori Paitan'), (r'hell', 'Hell'),
        (r'truffle', 'Chicken Truffle'), (r'laksa', 'Chicken Laksa')]


def log(*a): print(*a, file=sys.stderr, flush=True)


def num(s):
    try: return float(str(s).replace(',', '').replace('£', '').strip() or 0)
    except ValueError: return 0.0


def flavour(item):
    for rx, nm in FLAV:
        if re.search(rx, item, re.I): return nm
    return re.sub(r'\s*-?\s*frozen( ramen)?\s*-?\s*', ' ', item, flags=re.I).strip() or item


def parse(txt):
    """All Item Sales export -> {item: [units, gross, net]} for the Frozen Ramen category only."""
    rows = [l for l in csv.reader(io.StringIO(txt.lstrip('\ufeff'))) if any(c.strip() for c in l)]
    if not rows: return {}
    h = [c.strip().lower() for c in rows[0]]
    def ix(*names):
        for n in names:
            if n in h: return h.index(n)
        return None
    ii, ci, qi, gi, ni = ix('item'), ix('category'), ix('items sold', 'qty', 'quantity'), ix('gross sales', 'gross'), ix('net sales', 'net')
    if None in (ii, ci, qi, gi): raise RuntimeError('unexpected export header: ' + ','.join(rows[0][:8]))
    out = {}
    for l in rows[1:]:
        if len(l) <= max(ii, ci, qi, gi): continue
        nm = l[ii].strip()
        if not nm or nm.lower() == 'total' or nm.lower().startswith('of which '): continue
        if not CAT.search(l[ci]): continue
        q, g = num(l[qi]), num(l[gi])
        n = num(l[ni]) if ni is not None and len(l) > ni else 0.0
        if q == 0 and g == 0: continue
        cur = out.setdefault(nm, [0.0, 0.0, 0.0])
        cur[0] += q; cur[1] += g; cur[2] += n
    return out


def pull_one(k, vid, d0, d1):
    data = [('venueIds[]', str(vid)), ('from', d0), ('to', d1), ('piscMode', ''), ('filterByTill', 'false'),
            ('seatingArea', ''), ('consumptionMode', '')]
    last = None
    for i in range(4):
        try:
            p = k.s.post(BASE + '/data/reports/item-by-sales/export', data=data, timeout=180,
                         headers={'Content-Type': 'application/x-www-form-urlencoded'})
            if p.status_code == 200: return parse(p.text)
            last = p.status_code
        except Exception as e: last = e
        time.sleep(3 * (i + 1))
    raise RuntimeError(f'venue {vid} {d0}..{d1}: {last}')


def r2(x): return round(x + 1e-9, 2)
def qn(x): return int(x) if float(x).is_integer() else round(x, 2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=os.path.join(HERE, 'kobas.json'))
    ap.add_argument('--start', default='2025-12-15')
    ap.add_argument('--daily-start', default='2026-10-26')
    ap.add_argument('--refresh', type=int, default=2)
    a = ap.parse_args()

    today = datetime.datetime.now(UK).date()
    yday = today - datetime.timedelta(days=1)
    this_mon = today - datetime.timedelta(days=today.weekday())
    monday = lambda d: d - datetime.timedelta(days=d.weekday())
    start = monday(datetime.date.fromisoformat(a.start)); dstart = monday(datetime.date.fromisoformat(a.daily_start))
    mondays = []; m = start
    while m <= this_mon: mondays.append(m); m += datetime.timedelta(days=7)
    partial = this_mon if today > this_mon else None      # Monday morning: nothing traded yet this week
    if partial is None: mondays = [x for x in mondays if x < this_mon]
    open_weeks = {x.isoformat() for x in mondays[-(a.refresh + (1 if partial else 0)):]}   # pulled again every run

    # what the file already holds: W[(week, vid)] = {item: [q, g, n]}, DY[(week, vid)] = {date: {item: [q, g, n]}}
    W, DY, names = {}, {}, {}
    if os.path.exists(a.out) or os.path.exists(fz_crypt._enc_path(a.out)):
        try:
            d = fz_crypt.load(a.out)
            if d is None: raise FileNotFoundError(a.out)
            if d.get('schema') != SCHEMA: raise ValueError(f"schema {d.get('schema')} -> {SCHEMA}")
            code2vid = {c: int(v) for v, c in d['venue_codes'].items()}
            names = dict(d.get('sites', {}))
            for wk, vid in d.get('pulled', []): W[(wk, vid)] = {}
            for wk, vid in d.get('daily_pulled', []): DY[(wk, vid)] = {}
            for wk, site, item, q, g, n, _z in d['weekly']: W[(wk, code2vid[site])][item] = [q, g, n]
            for day, site, item, q, g, n in d['daily']:
                wk = monday(datetime.date.fromisoformat(day)).isoformat()
                DY.setdefault((wk, code2vid[site]), {}).setdefault(day, {})[item] = [q, g, n]
        except Exception as e:
            log('existing kobas.json unreadable, full backfill:', e); W, DY, names = {}, {}, {}

    k = Kobas()
    if not k.login(): log('Kobas login failed'); sys.exit(30)
    vs = venues(k)
    code = {}
    for vid, (c, nm) in vs.items():
        code[vid] = c or FRANCHISE.get(nm) or nm
        names[code[vid]] = nm
    log('venues', len(vs))

    # 1. weekly
    jobs = []
    for mon in mondays:
        wk = mon.isoformat(); end = yday if mon == partial else mon + datetime.timedelta(days=6)
        for vid in vs:
            if wk not in open_weeks and (wk, vid) in W: continue
            jobs.append((wk, vid, wk, end.isoformat()))
    log('weekly jobs', len(jobs))
    def run(j):
        try: return j, pull_one(k, j[1], j[2], j[3]), None
        except Exception as e: return j, None, str(e)
    errs = []
    with ThreadPoolExecutor(5) as ex:
        for (wk, vid, _, _), res, err in ex.map(run, jobs):
            if err: errs.append(err)
            else: W[(wk, vid)] = res
    log('weekly errors', len(errs), errs[:5])
    if jobs and len(errs) > len(jobs) * 0.3: log('too many failures, file left as it was'); sys.exit(32)

    # 2. daily, only for the venue weeks that sold frozen ramen
    djobs = []
    for mon in mondays:
        if mon < dstart: continue
        wk = mon.isoformat(); end = yday if mon == partial else mon + datetime.timedelta(days=6)
        for vid in vs:
            if not W.get((wk, vid)): DY.pop((wk, vid), None); continue
            if wk not in open_weeks and (wk, vid) in DY: continue
            DY[(wk, vid)] = {}
            d = mon
            while d <= end: djobs.append((wk, vid, d.isoformat(), d.isoformat())); d += datetime.timedelta(days=1)
    log('daily jobs', len(djobs))
    derrs = []; bad = set()
    with ThreadPoolExecutor(5) as ex:
        for (wk, vid, day, _), res, err in ex.map(run, djobs):
            if err: derrs.append(err); bad.add((wk, vid)); continue
            if res: DY[(wk, vid)][day] = res
    for key in bad: DY.pop(key, None)       # an incomplete venue week is pulled again next run, never half written
    log('daily errors', len(derrs), derrs[:5])

    # compile
    weekly, daily, flav = [], [], {}
    wt = {}
    for (wk, vid), items in sorted(W.items(), key=lambda x: (x[0][0], code.get(x[0][1], str(x[0][1])))):
        if vid not in code: continue
        dd = DY.get((wk, vid))
        for item, (q, g, n) in sorted(items.items()):
            flav[item] = flavour(item)
            if dd is not None: z = sum(v[item][0] for v in dd.values() if item in v and abs(v[item][1]) < 0.005)
            else: z = q if abs(g) < 0.005 else 0
            weekly.append([wk, code[vid], item, qn(q), r2(g), r2(n), qn(z)])
            t = wt.setdefault(wk, [0.0, 0.0, 0.0, 0.0]); t[0] += q; t[1] += q - z; t[2] += g; t[3] += n
    for (wk, vid), dd in sorted(DY.items(), key=lambda x: (x[0][0], code.get(x[0][1], str(x[0][1])))):
        if vid not in code: continue
        for day in sorted(dd):
            for item, (q, g, n) in sorted(dd[day].items()):
                daily.append([day, code[vid], item, qn(q), r2(g), r2(n)])
    daily.sort(key=lambda r: (r[0], r[1], r[2]))
    outd = {'schema': SCHEMA, 'generated_at': datetime.datetime.now(UK).strftime('%Y-%m-%d %H:%M'), 'to': yday.isoformat(),
            'source': 'Kobas All Item Sales, category Frozen Ramen, every venue, gross incl. VAT as rung through the till',
            'start': start.isoformat(), 'daily_start': dstart.isoformat(), 'partial': partial.isoformat() if partial else None,
            'sites': {c: names[c] for c in sorted(names)}, 'venue_codes': {str(v): c for v, c in sorted(code.items())},
            'flavours': flav, 'weeks': [[wk, qn(t[0]), qn(t[1]), r2(t[2]), r2(t[3])] for wk, t in sorted(wt.items())],
            'weekly': weekly, 'daily': daily,
            'pulled': sorted([wk, vid] for (wk, vid) in W if vid in code), 'daily_pulled': sorted([wk, vid] for (wk, vid) in DY if vid in code),
            'errors': len(errs) + len(derrs)}
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    fz_crypt.save(a.out, outd)   # private: encrypted at rest (fz_crypt.py)
    # run summary (markdown, goes to the Actions step summary)
    print(f"### Frozen ramen, Kobas tills: to {yday}, {len(weekly)} weekly lines, {len(daily)} daily lines, {len(errs) + len(derrs)} errors\n")
    print('| week | units | paid units | gross | net |\n|---|---|---|---|---|')
    for wk, q, p, g, n in outd['weeks'][-8:]: print(f'| {wk}{" (to date)" if wk == outd["partial"] else ""} | {q} | {p} | £{g:,.2f} | £{n:,.2f} |')


if __name__ == '__main__':
    main()
