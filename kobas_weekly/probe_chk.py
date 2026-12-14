"""14/12/2026 (Michael: check when one person's upsells were rung). One site, a few days. Output carries no names and no site:
the person checked is 'T', everyone else is a letter. Counts, times and menu item names only."""
import os, sys, re, json, datetime
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'site_cc', 'live'))
import pull_live as PL
SITE, TARGET = 'M17', 'KC'
DAYS = ['2026-12-13', '2026-12-12', '2026-12-11', '2026-12-07', '2026-12-05', '2026-11-27', '2026-11-20']
out = sys.argv[1]; k = PL.Kobas()
if not k.login(): sys.exit(30)
vid = PL.V[SITE]; R = {}; lab = {}
def L(name):
    i = PL.initials(re.sub(r'\s+-\s+till.*$', '', name or '', flags=re.I))
    if i == TARGET: return 'T'
    if PL.who(re.sub(r'\s+-\s+till.*$', '', name or '', flags=re.I)) == 'QR code': return 'QR'
    return lab.setdefault(i, chr(65 + len(lab)) if len(lab) < 26 else 'Z%d' % len(lab))
for ds in DAYS:
    day = datetime.date.fromisoformat(ds)
    try:
        r = k.s.post(PL.BASE + '/reports/index.php', data={'s_day': f'{day.day:02d}', 's_month': f'{day.month:02d}', 's_year': str(day.year), 'venueid1': str(vid), 'm': 'CORE_Reports_DailySalesByOrder', 'v': '1', 'submit': ' View '}, timeout=120)
        rows = PL.parse_orders(r.text) or []
        A = PL.parse_audit(k.s.get(PL.BASE + '/reports/csv-gen/epos_audit.php', params={'v': vid, 'date': day.isoformat()}, timeout=120).text)
    except Exception as e: R[ds] = {'err': repr(e)[:200]}; continue
    order_tab, closed = PL.audit_maps(A)
    closer = {}; opened = {}; acts = {}
    for e in A:
        t = PL.tab_id(e['tgt']) if e['obj'] == 'tab' else None
        if not t: continue
        acts.setdefault(t, []).append([e['ts'][11:19], L(e['staff']), e['act']])
        if e['act'] == 'finalpayment': closer[t] = [L(e['staff']), e['ts'][11:19]]
        if e['act'] in ('new', 'neworder') and t not in opened: opened[t] = e['ts'][11:19]
    tabs = {}
    for x in rows:
        if x['mode'] != 'eat in' or re.search(r'staff', x['tab'] + ' ' + x['tt'], re.I): continue
        t = order_tab.get(x['order']) or ('r' + x['rc'])
        u = next((n for n, rx in PL.UPS.items() if re.search(rx, x['item'], re.I)), None)
        tabs.setdefault(t, []).append({'tm': x['time'], 'by': L(x['src']), 'o': x['order'][-4:], 'item': x['item'][:40], 'rev': x['rev'], 'u': u if (x['rev'] or 0) > 0 else None, 'tt': x['tt'][:20]})
    mine = {t: v for t, v in tabs.items() if any(l['by'] == 'T' for l in v)}
    # audit actions by T that are not ordinary order taking, counts only
    tact = {}
    for e in A:
        if L(e['staff']) == 'T': tact[e['act'] + ':' + e['obj']] = tact.get(e['act'] + ':' + e['obj'], 0) + 1
    # everyone's picture for the day: bills they rang on, bills where they rang ONLY upsell items, upsell lines
    ppl = {}
    for t, v in tabs.items():
        if sum(l['rev'] or 0 for l in v) <= 0.005: continue
        for p in {l['by'] for l in v}:
            m = [l for l in v if l['by'] == p]; a = ppl.setdefault(p, {'bills': 0, 'only_upsell_bills': 0, 'upsells': 0, 'lines': 0})
            a['bills'] += 1; a['lines'] += len(m); a['upsells'] += sum(1 for l in m if l['u']); a['only_upsell_bills'] += all(l['u'] for l in m)
    R[ds] = {'people': ppl, 'T_audit_acts': tact,
             'T_tabs': [{'tab': n, 'opened': opened.get(t), 'closed': (closed.get(t) or [None, None])[1], 'closer': (closer.get(t) or [None])[0],
                         'lines': sorted(v, key=lambda l: l['tm']), 'acts': [a for a in acts.get(t, []) if a[2] not in ('neworder', 'addtotab')][:40]}
                        for n, (t, v) in enumerate(sorted(mine.items(), key=lambda kv: min(l['tm'] for l in kv[1])))]}
    print(ds, 'tabs', len(tabs), 'T tabs', len(mine), flush=True)
    json.dump(R, open(os.path.join(out, 'chk.json'), 'w'), separators=(',', ':'))
