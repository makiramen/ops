"""Read-only pull (08/12/2026, Michael: Newcastle was definitely open last year, so run it): last year's daily sales, covers and
delivery straight from the Kobas Cash Log, for sites whose 2025 days are not on the Auto Cash Up sheet (M12 only starts there
on 22/04/2026). Same figures and covers rule as kobas_weekly/build.py: gross = (eat in + takeaway + delivery) net x 1.2,
covers = Kobas covers + tabs without covers + Stripe / 22. Dumps ly_kobas_<site>.json to branch kobas-probe. Changes nothing in Kobas."""
import os, sys, json, re, time, datetime
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'keyline'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kobas_pull import Kobas, BASE
from sitemap import V
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
SITES = [s for s in (os.environ.get('LY_SITES') or 'M12').split(',') if s in V]
LO, HI = datetime.date(2025, 4, 1), datetime.date(2026, 4, 30)
k = Kobas()
if not k.login(): sys.exit(30)
def num(x):
    if x is None: return None
    if isinstance(x, (int, float)): return float(x)
    try: return float(re.sub(r'[£,%\s]', '', str(x)))
    except ValueError: return None
def get(params):
    last = None
    for i in range(4):
        try:
            r = k.s.get(BASE + '/data/reports/cash-log', params=params, timeout=180)
            if r.status_code == 200: return r.json()
            last = f'{r.status_code} {r.text[:150]}'
        except Exception as e: last = repr(e)
        time.sleep(3 * (i + 1))
    raise RuntimeError(last)
for site in SITES:
    CL = {}; errs = []; a = LO
    while a <= HI:
        b = min((a.replace(day=28) + datetime.timedelta(4)).replace(day=1) - datetime.timedelta(1), HI)
        try:
            j = get([('venueIds[]', str(V[site])), ('fromDate', a.isoformat()), ('toDate', b.isoformat())])
            for v in j.get('venues', []):
                for g, lst in (v.get('data') or {}).items():
                    for row in lst if isinstance(lst, list) else []:
                        nm = str(row.get('name', '')).strip()
                        for kk, val in row.items():
                            if re.match(r'\d{4}-\d{2}-\d{2}$', kk): CL[(kk, f'{g}:{nm}')] = num(val)
        except Exception as e: errs.append(f'{a} {e}'[:200])
        a = b + datetime.timedelta(1)
    d = {}
    for day in sorted({x[0] for x in CL}):
        c = lambda key: CL.get((day, key))
        e, t, dl = (c('expectedNetPaymentsConsumptions:of which ' + x) or 0.0 for x in ('Eat-in sales', 'Takeaway sales', 'Delivery sales'))
        net = c('totalSales:Net Sales')
        if e + t + dl == 0 and net: e = net
        kc = c('covers:Covers'); tn = c('tabsWithoutCoversSet:Tabs Without Covers Set'); st = c('otherPaymentTypes:of which Stripe')
        cov = int(round((kc or 0) + (tn or 0) + round((st or 0) / 22.0)))
        sales = round((e + t + dl) * 1.2 + 1e-9, 2)
        if sales > 0: d[day] = [sales, cov, round(dl * 1.2 + 1e-9, 2)]
    json.dump({'src': 'Kobas Cash Log (last year, sites not on the Auto Cash Up sheet)', 'pulled': datetime.date.today().isoformat(), 'site': site,
               'from': min(d) if d else None, 'to': max(d) if d else None, 'errors': errs, 'd': d}, open(os.path.join(out, f'ly_kobas_{site}.json'), 'w'), separators=(',', ':'))
    print('LY cash log', site, 'days', len(d), min(d) if d else None, max(d) if d else None, 'errors', errs)
