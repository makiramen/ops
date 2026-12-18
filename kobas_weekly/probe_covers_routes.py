"""Read-only probe (18/12/2026): find a Kobas report that shows covers per tab. Lists report links only. Changes nothing."""
import os, sys, re, json, html
H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(H, '..', 'keyline'))
from kobas_pull import Kobas, BASE
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
k = Kobas()
if not k.login(): sys.exit(30)
res = {}
def links(path):
    try:
        t = k.s.get(BASE + path, timeout=60, headers={'X-Requested-With': None}).text
        L = re.findall(r'<a[^>]+href="([^"#]+)"[^>]*>(.*?)</a>', t, re.S)
        return {'len': len(t), 'links': sorted({(h[:160], re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', x))).strip()[:60]) for h, x in L}),
                'm_values': sorted(set(re.findall(r'm=([A-Za-z_]+)', t))), 'data_urls': sorted(set(re.findall(r'["\'](/data/[a-zA-Z0-9_/\-]+)', t)))[:150],
                'opts': sorted(set(re.findall(r'<option[^>]*value="([^"]*(?:Report|report)[^"]*)"', t)))[:200]}
    except Exception as e: return repr(e)[:100]
for p in ('/reports/list/', '/reports/index.php', '/reports/', '/', '/epos/', '/epos/index.php', '/reporting/sales-breakdown'):
    res[p] = links(p)
g = {}
for m in ('CORE_Reports_Tabs', 'CORE_Reports_TabReport', 'CORE_Reports_Covers', 'CORE_Reports_ClosedTabs', 'CORE_Reports_TabHistory', 'CORE_Reports_DailySalesByTab', 'CORE_Reports_DailySalesByTable',
          'CORE_Reports_DailySalesByHour', 'CORE_Reports_Receipts', 'CORE_Reports_Transactions', 'CORE_Reports_Payments', 'CORE_Reports_DailySalesByReceipt', 'CORE_Reports_Tables'):
    try:
        t = k.s.post(BASE + '/reports/index.php', data={'m': m, 'v': '1', 's_day': '17', 's_month': '12', 's_year': '2026', 'venueid1': '58', 'venueid': '58', 'submit': ' View '}, timeout=90).text
        hd = re.findall(r'<th\b[^>]*>(.*?)</th>', t, re.S)
        g[m] = [len(t), bool(re.search(r'cover', t, re.I)), [re.sub(r'<[^>]+>', '', h).strip()[:25] for h in hd][:30]]
    except Exception as e: g[m] = repr(e)[:80]
res['guesses'] = g
json.dump(res, open(os.path.join(out, 'covers_routes.json'), 'w'), indent=1)
