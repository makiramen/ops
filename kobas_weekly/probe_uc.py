"""Read-only probe (01/12/2026): why the nightly Stock Usage Comparison for M3 w/c 23/11 differs from the Kobas screen
(screen: Food actual 7,095.11 / theory 6,761.98 / variance 333.00 / 4.7%). Dumps M3 stock checks and the report for several
opening/closing pairs, with every key Kobas returns per category, to branch kobas-probe. Changes nothing in Kobas."""
import os, re, sys, json, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'keyline'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kobas_pull import Kobas, BASE
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
k = Kobas()
if not k.login(): sys.exit(30)
VID = 5
res = {}
checks = []; off = 0
while True:
    r = k.s.get(BASE + '/data/v2/stock/check', params={'limit': 100, 'offset': off, 'orderBy[log_date]': 'DESC',
                'filterBy[log_date][gte]': '2026-11-10', 'filterBy[log_date][lte]': '2026-12-02 23:59:59'}, timeout=180)
    try: j = r.json()
    except Exception: open(os.path.join(out, 'check_list_error.txt'), 'w').write(f'{r.status_code}\n{r.text[:3000]}'); break
    checks += j
    if len(j) < 100: break
    off += 100
checks = [c for c in checks if c.get('venue_id') == VID]
res['checks'] = [{kk: c.get(kk) for kk in ('id', 'name', 'log_date', 'c_date', 'm_date', 'type', 'status', 'total_value', 'user_name', 'modified')} for c in checks]
res['check_keys'] = sorted(checks[0].keys()) if checks else []
def const(t, name):
    i = t.find(f"'{name}',")
    if i < 0: return None
    j = t.find(');</script>', i)
    try: return json.loads(t[i + len(name) + 3:j].strip())
    except Exception as e: return f'parse error {e}'
days = sorted({c['log_date'][:10] for c in checks if c.get('type') == 'stock'})
res['stock_days'] = days
pairs = [(a, b) for a in days for b in days if '2026-11-20' <= a <= '2026-11-25' and '2026-11-27' <= b <= '2026-12-01' and a < b]
res['runs'] = []
for n, (a, b) in enumerate(pairs):
    data = {'m': 'CORE_Reports_UsageComparison', 'v': '1', 'category': '', 'venueid': str(VID), 'opening_years': a[:4], 'opening_days': a,
            'closing_years': b[:4], 'closing_days': b}
    rr = k.s.post(BASE + '/reports/index.php', data=data, timeout=300)
    t = rr.text
    if n == 0 or (a, b) == ('2026-11-22', '2026-11-29'): open(os.path.join(out, f'uc_M3_{a}_{b}.html'), 'w').write(t)
    td = const(t, 'table_data')
    consts = sorted(set(re.findall(r"'([a-z_]+)',\s*[\[{0-9\"]", t)))[:80]
    summ = [re.sub(r'<[^>]+>', ' ', m).strip() for m in re.findall(r'(?:Usage Variance|Control Gap|Gross Profit)[^<]*<[^>]*>[^<]*|(?:Usage Variance|Control Gap)[^<]{0,80}', t)][:12]
    res['runs'].append({'opening': a, 'closing': b, 'status': rr.status_code, 'heading': (re.search(r'Viewing report for ([^<]*)', t) or [None, None])[1],
                        'total_net_revenue': const(t, 'total_net_revenue'), 'consts': consts, 'summary_text': summ,
                        'categories': {cid: v.get('total') for cid, v in td.items()} if isinstance(td, dict) else td,
                        'cat_keys': {cid: sorted(v.keys()) for cid, v in list(td.items())[:2]} if isinstance(td, dict) else None})
    time.sleep(1)
json.dump(res, open(os.path.join(out, 'uc_probe_M3.json'), 'w'), indent=1)
print(json.dumps({'days': days, 'pairs': pairs}))
