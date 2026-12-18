"""Read-only probe (18/12/2026, Michael: "how do we prevent management messing with covers ... analyse Lakeside and M19").
Bill level check of keyed covers against what was rung: mains per bill, spend per bill, who served. Dumps to branch kobas-probe.
Changes nothing in Kobas. Staff appear as first name + surname initial only (public repo)."""
import os, sys, re, csv, io, json, datetime, collections
H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(H, '..', 'keyline')); sys.path.insert(0, os.path.join(H, '..', 'site_cc', 'live')); sys.path.insert(0, H)
from kobas_pull import Kobas, BASE
import pull_live as L
from sitemap import V
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
SITES = (os.environ.get('PROBE_SITES') or 'M17,M19,M18,M20').split(',')
D1 = datetime.date.fromisoformat(os.environ.get('PROBE_TO') or '2026-12-17'); N = int(os.environ.get('PROBE_DAYS') or 14)
DAYS = [D1 - datetime.timedelta(i) for i in range(N)][::-1]
k = Kobas()
if not k.login(): sys.exit(30)
inv = collections.Counter(); samp = collections.defaultdict(list); disc = {}

def one(job):
    site, day = job; vid = V[site]; r = {'site': site, 'day': day.isoformat(), 'flags': []}
    try:
        p = k.s.post(BASE + '/reports/index.php', data={'s_day': f'{day.day:02d}', 's_month': f'{day.month:02d}', 's_year': str(day.year), 'venueid1': str(vid),
                     'm': 'CORE_Reports_DailySalesByOrder', 'v': '1', 'submit': ' View '}, timeout=180)
        rows = L.parse_orders(p.text) or []
        if site == SITES[0] and day == DAYS[-1]:
            m = re.search(r'<table[^>]*class="[^"]*rollover[^"]*"[^>]*>(.*?)</table>', p.text, re.S)
            trs = re.findall(r'<tr[^>]*>(.*?)</tr>', m.group(1), re.S) if m else []
            cells = lambda tr: [L.txt(x) for x in re.split(r'<t[hd]\b[^>]*>', tr)[1:]]
            hd = [c.lower() for c in cells(trs[0])] if trs else []
            disc['by_order_header'] = hd
            if 'table' in hd: disc['by_order_table_values'] = sorted({cells(t)[hd.index('table')] for t in trs[1:] if len(cells(t)) >= len(hd)})[:60]
        A = L.parse_audit(k.s.get(BASE + '/reports/csv-gen/epos_audit.php', params={'v': vid, 'date': day.isoformat()}, timeout=180).text)
        cat, lead = {}, {}
        cs = k.s.post(BASE + '/data/reports/item-by-sales/export', data=[('venueIds[]', str(vid)), ('from', day.isoformat()), ('to', day.isoformat()), ('piscMode', ''),
                      ('filterByTill', 'false'), ('seatingArea', ''), ('consumptionMode', '')], timeout=180, headers={'Content-Type': 'application/x-www-form-urlencoded'}).text
        rd = csv.reader(io.StringIO(cs)); Hd = [h.strip().lower() for h in next(rd, [])]; ii, ic, il = Hd.index('item'), Hd.index('category'), Hd.index('lead type')
        for c in rd:
            if len(c) > ic and c[ii].strip() and not re.match(r'\s*(of which|total)', c[ii], re.I): cat[c[ii].strip()] = c[ic].strip(); lead[c[ii].strip()] = c[il].strip().lower()
        T = k.s.get(BASE + '/data/report/group-sales/totals', params={'start_date': day.isoformat(), 'end_date': day.isoformat(), 'venue_id': vid}, timeout=180).json()
        r['breakdown'] = {kk: T.get(kk) for kk in ('covers', 'tables', 'orders') if kk in T}
        if site == SITES[0] and day == DAYS[-1]: disc['totals_keys'] = {kk: (sorted(v.keys()) if isinstance(v, dict) else type(v).__name__) for kk, v in T.items()} if isinstance(T, dict) else str(type(T))
        try:
            C = L.cash_log(k, vid, day); r['cash_log'] = {kk: v for kk, v in C.items() if re.search(r'cover|stripe', kk, re.I)}
        except Exception as e: r['flags'].append('cash log ' + repr(e)[:80])
    except Exception as e:
        r['flags'].append('ERR ' + repr(e)[:200]); return r
    for e in A:
        key = (e['act'], e['obj']); inv[key] += 1
        if len(samp[key]) < 4 and e['obj'] != 'user': samp[key].append(e['tgt'][:80])
    order_tab, closed = L.audit_maps(A); sp_par, _ = L.split_maps(A)
    # anything that looks like covers in the audit log, tied to the tab the same staff + till last touched
    last = {}; cev = []
    for e in A:
        kk = (e['staff'], e['till'])
        if e['obj'] == 'tab' and L.tab_id(e['tgt']): last[kk] = L.tab_id(e['tgt'])
        if re.search(r'cover|guest|pax', e['act'] + ' ' + e['obj'], re.I):
            cev.append([e['ts'][11:19], e['act'], e['obj'], e['tgt'][:60], L.tab_id(e['tgt']) or last.get(kk), L.who(e['staff'])])
    r['cover_events'] = cev
    opened = {}
    for e in A:
        t = L.tab_id(e['tgt']) if e['obj'] == 'tab' else None
        if t and t not in opened: opened[t] = e['ts'][11:19]
    rc_tab = {}
    for x in rows:
        if order_tab.get(x['order']) and x['rc']: rc_tab.setdefault(x['rc'], order_tab[x['order']])
    B = {}
    for x in rows:
        if x['mode'] != 'eat in' or re.search(r'staff', x['tab'] + ' ' + x['tt'], re.I): continue
        tid = order_tab.get(x['order']) or rc_tab.get(x['rc'])
        bill = sp_par.get(tid, tid) if tid else 'r' + x['rc']
        c = cat.get(x['item']) or ''; it = x['item']
        ramen = bool((re.match(r'(vegan )?ramen', c, re.I) or (re.search(r'special|lunch', c, re.I) and re.search(r'ramen', it, re.I))) and not re.search(r'surcharge', it, re.I))
        main = bool(ramen or (re.search(r'donburi|yaki ?soba', c, re.I) and not re.search(r'bites|surcharge|^extra', it, re.I))
                    or (re.search(r'special|lunch|tofoo', c, re.I) and re.search(r'ramen|katsu curry|katsu$|yaki ?soba|teriyaki rice|don$', it.strip(), re.I) and not re.search(r'surcharge|frozen', it, re.I)))
        comp = bool(re.search(r'\bcomp|waste|director', x['tt'] or '', re.I))
        b = B.setdefault(bill, {'id': bill, 'tab': x['tab'], 'first': x['time'], 'last': x['time'], 'rev': 0.0, 'mains': 0, 'sushi': 0, 'wet': 0, 'food': 0, 'tap': 0, 'comp': 0, 'orders': set(), 'srv': collections.Counter()})
        b['first'] = min(b['first'], x['time']); b['last'] = max(b['last'], x['time']); b['rev'] += x['rev'] or 0; b['orders'].add(x['order']); b['srv'][L.who(re.sub(r'\s*-\s*till.*$', '', x['src'], flags=re.I))] += 1
        if comp: b['comp'] += 1; continue
        if main: b['mains'] += 1
        if re.search(L.SUSHI_RX, c, re.I): b['sushi'] += 1
        if re.search(r'tap water', it, re.I): b['tap'] += 1
        elif lead.get(it) == 'wet': b['wet'] += 1
        elif lead.get(it) == 'food' and not re.match(r'extra', c, re.I): b['food'] += 1
    r['bills'] = [[b['id'], b['tab'], b['first'], b['last'], round(b['rev'], 2), b['mains'], b['sushi'], b['food'], b['wet'], b['tap'], b['comp'], len(b['orders']),
                   b['srv'].most_common(1)[0][0], opened.get(b['id']), (closed.get(b['id']) or [None, None])[1]] for b in B.values()]
    r['bill_cols'] = ['id', 'tab', 'first', 'last', 'rev', 'mains', 'sushi', 'food', 'wet', 'tap', 'comp', 'orders', 'server', 'opened', 'closed']
    return r

from concurrent.futures import ThreadPoolExecutor
jobs = [(s, d) for s in SITES for d in DAYS]
with ThreadPoolExecutor(4) as ex: res = list(ex.map(one, jobs))
# candidate routes that might list covers per table (read only GETs)
vid = V[SITES[0]]; d = DAYS[-1].isoformat(); cand = {}
for path in ('/data/report/group-sales/tables', '/data/report/group-sales/tabs', '/data/report/group-sales/covers', '/data/report/group-sales/orders', '/data/report/group-sales',
             '/data/report/group-sales/breakdown', '/data/tab', '/data/tabs', '/data/reports/tabs', '/data/reports/covers', '/data/epos/tabs'):
    try:
        g = k.s.get(BASE + path, params={'start_date': d, 'end_date': d, 'venue_id': vid, 'venueIds[]': vid, 'fromDate': d, 'toDate': d}, timeout=60)
        cand[path] = [g.status_code, g.headers.get('content-type', '')[:40], re.sub(r'"[A-Z][a-z]+ [A-Z][a-z]+"', '"#"', g.text[:400])]
    except Exception as e: cand[path] = ['ERR', repr(e)[:80]]
disc['candidates'] = cand
try:
    pg = k.s.get(BASE + '/reports/list/', timeout=60).text
    disc['report_links'] = sorted(set(re.findall(r'href="([^"]*(?:report|m=CORE)[^"]*)"', pg)))[:200]
except Exception as e: disc['report_links'] = repr(e)[:80]
disc['audit_actions'] = sorted([[a, o, n, samp[(a, o)]] for (a, o), n in inv.items()], key=lambda x: -x[2])
json.dump(disc, open(os.path.join(out, 'covers_discovery.json'), 'w'), indent=1)
json.dump(res, open(os.path.join(out, 'covers_bills.json'), 'w'), separators=(',', ':'))
print('days', len(res), 'bills', sum(len(x.get('bills') or []) for x in res), 'flags', [x['flags'] for x in res if x['flags']][:5])
