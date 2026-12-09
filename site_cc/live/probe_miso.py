"""Read-only probe (09/12/2026, Michael): how is the miso soup that comes with a katsu rung in Daily Sales By Order?
Its own line at 0, its own line with a price, or no line. Item names and money only, no people, no tab names. Changes nothing in Kobas."""
import os, re, sys, json, datetime, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pull_live import parse_orders, BASE, V
def run(k, out, today):
    res = {}
    for site in ('M7', 'M18', 'M1', 'M14'):
        for back in range(0, 4):
            day = today - datetime.timedelta(back)
            r = k.s.post(BASE + '/reports/index.php', data={'s_day': f'{day.day:02d}', 's_month': f'{day.month:02d}', 's_year': str(day.year), 'venueid1': str(V[site]),
                         'm': 'CORE_Reports_DailySalesByOrder', 'v': '1', 'submit': ' View '}, timeout=120)
            rows = parse_orders(r.text) if r.status_code == 200 else None
            if not rows: res[f'{site} {day}'] = 'no rows'; continue
            mi = lambda x: bool(re.search(r'miso', x['item'], re.I)); ka = lambda x: bool(re.search(r'katsu', x['item'], re.I))
            names = collections.defaultdict(lambda: collections.Counter())
            for x in rows:
                if mi(x) or ka(x) or re.search(r'soup', x['item'], re.I): names[x['item']][f"{x['rev']:.2f}"] += 1
            def grp(key):
                G = collections.defaultdict(list)
                for x in rows: G[key(x)].append(x)
                kb = [g for g in G.values() if any(ka(x) for x in g)]
                s = {'groups_with_katsu': len(kb), 'katsu_lines': sum(1 for g in kb for x in g if ka(x)),
                     'with_zero_miso_line': sum(1 for g in kb if any(mi(x) and not x['rev'] > 0 for x in g)),
                     'with_paid_miso_line': sum(1 for g in kb if any(mi(x) and x['rev'] > 0 for x in g)),
                     'with_no_miso_line': sum(1 for g in kb if not any(mi(x) for x in g)),
                     'zero_miso_lines_in_katsu_groups': sum(1 for g in kb for x in g if mi(x) and not x['rev'] > 0),
                     'zero_miso_lines_elsewhere': sum(1 for g in G.values() if not any(ka(x) for x in g) for x in g if mi(x) and not x['rev'] > 0),
                     'paid_miso_lines_elsewhere': sum(1 for g in G.values() if not any(ka(x) for x in g) for x in g if mi(x) and x['rev'] > 0)}
                s['samples_katsu'] = [[(x['item'], x['rev'], x['mode']) for x in g if mi(x) or ka(x)] for g in kb[:8]]
                s['samples_zero_miso_no_katsu'] = [[(x['item'], x['rev'], x['mode']) for x in g] for g in G.values() if not any(ka(x) for x in g) and any(mi(x) and not x['rev'] > 0 for x in g)][:5]
                return s
            res[f'{site} {day}'] = {'rows': len(rows), 'items': {n: dict(c) for n, c in names.items()}, 'by_order': grp(lambda x: x['order']), 'by_bill': grp(lambda x: (x['tab'], x['rc']))}
    json.dump(res, open(os.path.join(out, 'miso_probe.json'), 'w'), indent=1)
