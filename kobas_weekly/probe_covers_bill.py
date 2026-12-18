"""Read-only probe (18/12/2026, Michael: "let's analyse this bill", M19 17/12 table W11). Item lines and till events for named tabs,
and whether the Sales Breakdown totals honour a time window (covers for one table). Dumps to branch kobas-probe. Changes nothing."""
import os, sys, re, json, datetime
H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(H, '..', 'keyline')); sys.path.insert(0, os.path.join(H, '..', 'site_cc', 'live')); sys.path.insert(0, H)
from kobas_pull import Kobas, BASE
import pull_live as L
from sitemap import V
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
site, day = 'M19', datetime.date(2026, 12, 17); vid = V[site]; TABS = {'13715': 'W11', '13740': 'E6', '13742': 'E4', '13770': 'M9'}
k = Kobas()
if not k.login(): sys.exit(30)
p = k.s.post(BASE + '/reports/index.php', data={'s_day': f'{day.day:02d}', 's_month': f'{day.month:02d}', 's_year': str(day.year), 'venueid1': str(vid),
             'm': 'CORE_Reports_DailySalesByOrder', 'v': '1', 'submit': ' View '}, timeout=180)
rows = L.parse_orders(p.text) or []
A = L.parse_audit(k.s.get(BASE + '/reports/csv-gen/epos_audit.php', params={'v': vid, 'date': day.isoformat()}, timeout=180).text)
order_tab, closed = L.audit_maps(A)
res = {'tabs': {}}
for tid, nm in TABS.items():
    items = [[x['time'], x['order'], x['item'], x['rev'], x['tt'], L.who(re.sub(r'\s*-\s*till.*$', '', x['src'], flags=re.I))] for x in rows if order_tab.get(x['order']) == tid]
    ev = [[e['ts'][11:19], e['act'], e['obj'], e['tgt'][:40], L.who(e['staff']), e['till']] for e in A if (e['obj'] == 'tab' and L.tab_id(e['tgt']) == tid) or (e['act'] == 'addtotab' and order_tab.get(e['tgt'].strip()) == tid)]
    res['tabs'][nm + ' ' + tid] = {'items': items, 'events': ev}
def tot(params):
    try:
        g = k.s.get(BASE + '/data/report/group-sales/totals', params=params, timeout=120)
        j = g.json(); return [g.status_code, j['covers']['eatin']['total'], j['tables']['eatin']['tabs_total'], round(j['sales']['eatin']['gross'], 2)]
    except Exception as e: return ['ERR', repr(e)[:120]]
d = day.isoformat(); T = {}
T['full day'] = tot({'start_date': d, 'end_date': d, 'venue_id': vid})
T['datetime 13:54-13:55'] = tot({'start_date': d + ' 13:54:00', 'end_date': d + ' 13:55:00', 'venue_id': vid})
T['datetime T 13:54-13:55'] = tot({'start_date': d + 'T13:54:00', 'end_date': d + 'T13:55:00', 'venue_id': vid})
T['datetime 12:29-12:30'] = tot({'start_date': d + ' 12:29:00', 'end_date': d + ' 12:30:00', 'venue_id': vid})
for a, b in (('start_time', 'end_time'), ('hfrom', 'hto'), ('from_time', 'to_time'), ('start_hour', 'end_hour'), ('time_from', 'time_to')):
    T[a + ' 13-14'] = tot({'start_date': d, 'end_date': d, 'venue_id': vid, a: '13:00', b: '14:00'})
    T[a + ' 13-14 int'] = tot({'start_date': d, 'end_date': d, 'venue_id': vid, a: '13', b: '14'})
res['totals_window_test'] = T
try:
    pg = k.s.get(BASE + '/reporting/sales-breakdown', timeout=60).text
    res['sales_breakdown_page'] = {'len': len(pg), 'data_urls': sorted(set(re.findall(r'["\'](/data/[a-zA-Z0-9_/\-]+)', pg)))[:80], 'scripts': re.findall(r'<script[^>]+src="([^"]+)"', pg)[:30],
                                   'inputs': sorted(set(re.findall(r'ng-model="([^"]+)"', pg)))[:80]}
    js = {}
    for s in res['sales_breakdown_page']['scripts']:
        if not re.search(r'sales|report|breakdown|app|main|bundle', s, re.I): continue
        try:
            t = k.s.get(s if s.startswith('http') else BASE + s, timeout=60).text
            hits = sorted(set(re.findall(r'group-sales/[a-zA-Z0-9_\-/]+', t)))
            ctx = [t[max(0, m.start() - 300):m.end() + 500] for m in re.finditer(r'group-sales/totals', t)][:2]
            if hits: js[s[-80:]] = {'routes': hits, 'ctx': ctx}
        except Exception as e: js[s[-80:]] = repr(e)[:80]
    res['js'] = js
except Exception as e: res['sales_breakdown_page'] = repr(e)[:120]
json.dump(res, open(os.path.join(out, 'covers_bill.json'), 'w'), indent=1)
print(json.dumps(T))
