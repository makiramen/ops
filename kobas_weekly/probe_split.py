"""Read-only probe (15/12/2026, Michael: count the split bills, GM feedback says loyalty split bills lower the upsell %).

For the last finished week (Mon to Sun) and every corporate site it reads the same two Kobas reports as the Live tab
(Daily Sales By Order, EPoS audit) and counts, per site and for the group:
  * paid eat in tables, and the bills the upsell % divides by (a table, or a receipt when an order cannot be tied to a table)
  * orders made by a split or a move (no addtotab event), how many were tied back to their table and how many became a bill of their own
  * tables paid on two or more receipts (a split payment)
  * person + bill pairs (what a person's upsell % divides by) that exist only because of a split or move order, and how many of
    those carry no upsell
Counts only: no names, no items (the repo is public). Dumps to branch kobas-probe. Changes nothing in Kobas.
"""
import os, sys, re, json, datetime, time, collections
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, '..')
sys.path.insert(0, os.path.join(ROOT, 'keyline')); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(ROOT, 'site_cc', 'live'))
from kobas_pull import Kobas, BASE
from sitemap import V
import pull_live as PL

out = sys.argv[1]; os.makedirs(out, exist_ok=True)
SITES = 'M1,M3,M6,M7,M8,IKI2,M12,M13,M15,M9,M10,M11,M14,M16,M17,M18,M19,M20,M21'.split(',')
today = datetime.datetime.now(PL.UK).date(); mon = today - datetime.timedelta(days=today.weekday() + 7)
DAYS = [mon + datetime.timedelta(days=i) for i in range(7)]
k = Kobas()
if not k.login(): sys.exit(30)

KEYS = ['days', 'tables', 'bills', 'receipt_bills', 'orders', 'split_orders', 'split_tied_receipt', 'split_tied_name', 'split_untied',
        'tables_with_split_order', 'tables_2plus_receipts', 'person_bills', 'person_bills_split_only', 'person_bills_split_only_no_upsell',
        'person_bills_no_upsell', 'upsells', 'upsells_on_split_orders', 'split_rows', 'neg_rows', 'errors']
res = {s: dict.fromkeys(KEYS, 0) for s in SITES}; TT = collections.Counter(); ACT = collections.Counter(); HEAD = set(); VOUCH = collections.Counter()
t0 = time.time()
for day in DAYS:
    for s in SITES:
        R = res[s]; vid = V[s]
        try:
            r = k.s.post(BASE + '/reports/index.php', data={'s_day': f'{day.day:02d}', 's_month': f'{day.month:02d}', 's_year': str(day.year), 'venueid1': str(vid),
                         'm': 'CORE_Reports_DailySalesByOrder', 'v': '1', 'submit': ' View '}, timeout=120)
            rows = PL.parse_orders(r.text) or []
            m = re.search(r'<table[^>]*class="[^"]*rollover[^"]*"[^>]*>(.*?)</tr>', r.text, re.S)
            if m: HEAD.update(c.lower() for c in (PL.txt(x) for x in re.split(r'<t[hd]\b[^>]*>', m.group(1))[1:]) if c)
            A = PL.parse_audit(k.s.get(BASE + '/reports/csv-gen/epos_audit.php', params={'v': vid, 'date': day.isoformat()}, timeout=120).text)
        except Exception as e:
            R['errors'] += 1; print(day, s, 'error', repr(e)[:120], flush=True); continue
        for e in A: ACT[e['act'] + ' ' + e['obj']] += 1
        order_tab, closed = PL.audit_maps(A)
        direct = set(order_tab)
        rc_tab = {}
        for x in rows:
            if order_tab.get(x['order']) and x['rc']: rc_tab.setdefault(x['rc'], order_tab[x['order']])
        how = {}
        for x in rows:
            if x['order'] in order_tab or x['mode'] != 'eat in': continue
            t = rc_tab.get(x['rc']); h = 'receipt' if t else None
            if not t:
                c = sorted((ts, i) for i, (nm, ts) in closed.items() if nm == x['tab'].strip().lower() and ts >= x['time'])
                t = c[0][1] if c else None; h = 'name' if t else None
            if t: order_tab[x['order']] = t
            how[x['order']] = h or 'untied'
        E = []
        for x in rows:
            TT[x['tt']] += 1
            if re.search(r'voucher|loyalty|reward|points|discount', x['item'], re.I): VOUCH[re.sub(r'[^a-z ]', '', x['item'].lower())[:30]] += 1
            if x['mode'] != 'eat in' or re.search(r'staff', x['tab'] + ' ' + x['tt'], re.I): continue
            x['tid'] = order_tab.get(x['order']); x['bill'] = x['tid'] or ('r' + x['rc'])
            x['comp'] = bool(re.search(r'\bcomp|waste|director', x['tt'] or '', re.I))
            x['split'] = x['order'] not in direct
            x['up'] = bool((x['rev'] or 0) > 0 and any(re.search(rx, x['item'], re.I) for rx in PL.UPS.values()))
            E.append(x)
        bt = collections.defaultdict(float)
        for x in E: bt[x['bill']] += x['rev'] or 0
        P = [x for x in E if not x['comp'] and bt[x['bill']] > 0.005]
        R['days'] += 1
        bills = {x['bill'] for x in P}
        R['bills'] += len(bills); R['tables'] += sum(1 for b in bills if not b.startswith('r')); R['receipt_bills'] += sum(1 for b in bills if b.startswith('r'))
        orders = {x['order'] for x in P}; so = {x['order'] for x in P if x['split']}
        R['orders'] += len(orders); R['split_orders'] += len(so)
        R['split_tied_receipt'] += sum(1 for o in so if how.get(o) == 'receipt'); R['split_tied_name'] += sum(1 for o in so if how.get(o) == 'name'); R['split_untied'] += sum(1 for o in so if how.get(o) == 'untied')
        R['tables_with_split_order'] += len({x['bill'] for x in P if x['split'] and not x['bill'].startswith('r')})
        rcs = collections.defaultdict(set)
        for x in P:
            if not x['bill'].startswith('r') and x['rc']: rcs[x['bill']].add(x['rc'])
        R['tables_2plus_receipts'] += sum(1 for v in rcs.values() if len(v) > 1)
        pb = collections.defaultdict(list)
        for x in P: pb[(x['src'], x['bill'])].append(x)
        R['person_bills'] += len(pb)
        for v in pb.values():
            up = any(x['up'] for x in v)
            if not up: R['person_bills_no_upsell'] += 1
            if all(x['split'] for x in v):
                R['person_bills_split_only'] += 1
                if not up: R['person_bills_split_only_no_upsell'] += 1
        R['upsells'] += sum(1 for x in P if x['up']); R['upsells_on_split_orders'] += sum(1 for x in P if x['up'] and x['split'])
        R['split_rows'] += sum(1 for x in P if x['split']); R['neg_rows'] += sum(1 for x in E if (x['rev'] or 0) < 0)
        time.sleep(0.3)
    print(day, 'done', round(time.time() - t0), 's', flush=True)
tot = dict.fromkeys(KEYS, 0)
for s in SITES:
    for kk in KEYS: tot[kk] += res[s][kk]
json.dump({'week': [DAYS[0].isoformat(), DAYS[-1].isoformat()], 'total': tot, 'sites': res, 'transaction_types': dict(TT.most_common(40)),
           'audit_actions': dict(ACT.most_common(80)), 'order_report_columns': sorted(HEAD), 'voucher_like_items': dict(VOUCH.most_common(40))},
          open(os.path.join(out, 'split_bills_probe.json'), 'w'), indent=1)
print(json.dumps(tot))
