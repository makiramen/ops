"""Probe (10/12/2026, Michael: comp tabs must not count for upsells): how does a comp show up in Kobas?
Aggregates only, no names, no item text (the repo is public). Run by kobas-probe.yml, dumps to branch kobas-probe."""
import os, re, sys, json, datetime, collections
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import pull_live as PL
from pull_live import Kobas, BASE, V
KW = r'comp|complim|manager|mgr|staff|promo|free|foc|influenc|\bpr\b|owner|waste|void|market|vip|guest|director|teddy|training|test|voucher|discount|gift'
def klass(tab):
    t = (tab or '').strip().lower()
    if not t: return '(blank)'
    if re.search(KW, t): return 'KW:' + re.sub(r'\d+', '#', ' '.join(re.findall(KW + r'|tab|table', t)))
    if re.search(r'\d', t) and len(t) <= 14: return 'table-like'
    return 'other'
def main():
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    k = Kobas()
    if not k.login(): sys.exit(30)
    R = {}
    for site in ('M16', 'M18', 'M9', 'M7'):
        for d in ('2026-12-04', '2026-12-05', '2026-12-06', '2026-12-08'):
            day = datetime.date.fromisoformat(d); vid = V[site]; o = {}
            try:
                r = k.s.post(BASE + '/reports/index.php', data={'s_day': f'{day.day:02d}', 's_month': f'{day.month:02d}', 's_year': str(day.year), 'venueid1': str(vid), 'm': 'CORE_Reports_DailySalesByOrder', 'v': '1', 'submit': ' View '}, timeout=120)
                m = re.search(r'<table[^>]*class="[^"]*rollover[^"]*"[^>]*>(.*?)</table>', r.text, re.S)
                trs = re.findall(r'<tr[^>]*>(.*?)</tr>', m.group(1), re.S) if m else []
                o['header'] = [PL.txt(x).lower() for x in re.split(r'<t[hd]\b[^>]*>', trs[0])[1:]] if trs else None
                rows = PL.parse_orders(r.text) or []
                B = collections.defaultdict(lambda: {'rev': 0.0, 'n': 0, 'tt': set(), 'tab': '', 'mode': '', 'src': set()})
                for x in rows:
                    b = B[(x['tab'], x['rc'])]; b['rev'] += x['rev']; b['n'] += 1; b['tt'].add(x['tt']); b['tab'] = x['tab']; b['mode'] = x['mode']; b['src'].add(re.sub(r'\d+', '#', x['src'])[:20])
                tt = collections.Counter(); kc = collections.Counter(); zero = collections.Counter(); ttrev = collections.Counter(); srcs = collections.Counter(); zitems = collections.Counter()
                for x in rows:
                    tt[x['mode'] + '|' + x['tt']] += 1; ttrev[x['mode'] + '|' + x['tt']] += x['rev']
                    if x['mode'] == 'eat in' and not x['rev']: zitems[x['tt']] += 1
                for b in B.values():
                    c = klass(b['tab']); kc[b['mode'] + '|' + c] += 1
                    for s in b['src']: srcs[s] += 1
                    if abs(b['rev']) < 0.005: zero[b['mode'] + '|' + c + '|' + '+'.join(sorted(b['tt']))] += 1
                o['rows'] = len(rows); o['tt_rows'] = dict(tt); o['tt_rev'] = {a: round(v, 2) for a, v in ttrev.items()}; o['tab_class_bills'] = dict(kc); o['zero_rev_bills'] = dict(zero); o['zero_rev_eatin_rows_by_tt'] = dict(zitems); o['sources'] = dict(srcs)
            except Exception as e: o['orders_err'] = repr(e)[:200]
            try:
                A = PL.parse_audit(k.s.get(BASE + '/reports/csv-gen/epos_audit.php', params={'v': vid, 'date': d}, timeout=120).text)
                acts = collections.Counter(e['act'] + ':' + e['obj'] for e in A); o['audit_acts'] = dict(acts)
                o['audit_kw_targets'] = dict(collections.Counter(e['act'] + ':' + e['obj'] + ' -> ' + re.sub(r'\d+', '#', ' '.join(re.findall(KW, e['tgt'].lower()))) for e in A if re.search(KW, e['tgt'], re.I) or re.search(KW, e['act'] + e['obj'], re.I)))
            except Exception as e: o['audit_err'] = repr(e)[:200]
            try:
                C = PL.cash_log(k, vid, day); o['cash_log_keys'] = sorted(C.keys()); o['cash_log_kw'] = {a: v for a, v in C.items() if re.search(KW + r'|tab', a, re.I)}
            except Exception as e: o['cash_err'] = repr(e)[:200]
            R[site + ' ' + d] = o
    json.dump(R, open(os.path.join(out, 'comp_probe.json'), 'w'), indent=1, sort_keys=True)
main()
