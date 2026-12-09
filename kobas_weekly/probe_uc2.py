"""Read-only probe (01/12/2026): Kobas Lead Type Summary line vs the category rows, for periods where the nightly and the
Stocktake Variance sheet disagree. Dumps to branch kobas-probe. Changes nothing in Kobas."""
import os, sys, json, html, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'keyline'))
from kobas_pull import Kobas, BASE
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
k = Kobas()
if not k.login(): sys.exit(30)
JOBS = [('M17', 49, '2026-11-21', '2026-11-28'), ('M13', 28, '2026-11-08', '2026-11-15'), ('M16', 42, '2026-11-21', '2026-11-28'),
        ('IKI2', 7, '2026-11-21', '2026-11-28'), ('M17', 49, '2026-11-07', '2026-11-14'), ('M14', 37, '2026-11-15', '2026-11-22')]
def after(t, key):
    i = t.find(key)
    if i < 0: return None
    try: return json.JSONDecoder().raw_decode(html.unescape(t[i + len(key):i + len(key) + 60000]))[0]
    except Exception as e: return f'parse error {e}'
res = []
for site, vid, a, b in JOBS:
    data = {'m': 'CORE_Reports_UsageComparison', 'v': '1', 'category': '', 'venueid': str(vid), 'opening_years': a[:4], 'opening_days': a,
            'closing_years': b[:4], 'closing_days': b}
    t = k.s.post(BASE + '/reports/index.php', data=data, timeout=300).text
    lead = after(t, 'setData("stockLeadCategory", '); cat = after(t, 'setData("stockIngredientCategory", ')
    keep = ('name', 'category_id', 'net_rev', 'actual_usage', 'theory_usage', 'usage_variance', 'usage_variance_perc')
    res.append({'site': site, 'opening': a, 'closing': b,
                'lead': [{kk: r.get(kk) for kk in keep} for r in lead['data']] if isinstance(lead, dict) else lead,
                'categories': [{kk: r.get(kk) for kk in keep} for r in cat['data']] if isinstance(cat, dict) else cat})
    time.sleep(1)
json.dump(res, open(os.path.join(out, 'uc_probe2.json'), 'w'), indent=1)
