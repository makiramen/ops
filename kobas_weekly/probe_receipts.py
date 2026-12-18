"""Read-only probe (18/12/2026, Michael): can the Kobas bot login on GitHub Actions open receipts (/epos/receipt.php)?
The covers check reads covers, server, table and items from each receipt. Dumps STRUCTURE ONLY to branch kobas-probe:
no names, no item text, no bill values (the repo is public). Changes nothing in Kobas."""
import os, re, sys, json, html, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'keyline'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'site_cc', 'live'))
from kobas_pull import Kobas, BASE
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
DAY = os.environ.get('PROBE_DAY', '2026-12-17')
JOBS = [('M18', 51), ('M12', 27), ('M10', 13)]
LABELS = {'covers', 'cover', 'table', 'tab', 'server', 'served', 'by', 'staff', 'receipt', 'order', 'paid', 'total', 'sub', 'subtotal', 'sub-total',
          'service', 'charge', 'vat', 'discount', 'eat', 'in', 'take', 'away', 'takeaway', 'delivery', 'date', 'time', 'till', 'opened', 'closed',
          'card', 'cash', 'change', 'tip', 'tips', 'gratuity', 'net', 'gross', 'no', 'number', 'guests', 'guest', 'pax', 'items', 'item', 'qty',
          'price', 'amount', 'balance', 'payment', 'payments', 'tendered', 'reopened', 'refund', 'void', 'you', 'were', 'your', 'was', 'today'}


def txt(h): return re.sub(r'[ \t]+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', re.sub(r'<br\s*/?>|</(div|p|tr|li|h\d|pre)>', '\n', h, flags=re.I))))
def mask_word(w):
    core = re.sub(r'[^A-Za-z\-]', '', w).lower()
    if core in LABELS: return w
    return re.sub(r'[A-Za-z]', 'x', re.sub(r'\d', '9', w))
def skeleton(t, n=70):
    lines = [' '.join(mask_word(w) for w in ln.split()) for ln in t.split('\n')]
    return [ln for ln in lines if ln.strip()][:n]


k = Kobas()
if not k.login():
    json.dump({'login': 'FAILED'}, open(os.path.join(out, 'receipts_probe.json'), 'w')); sys.exit(30)
res = {'login': 'ok', 'day': DAY, 'sites': []}
y, mth, d = DAY.split('-')
for site, vid in JOBS:
    S = {'site': site, 'venue': vid}
    try:
        r = k.s.post(BASE + '/reports/index.php', data={'s_day': d, 's_month': mth, 's_year': y, 'venueid1': str(vid),
                     'm': 'CORE_Reports_DailySalesByOrder', 'v': '1', 'submit': ' View '}, timeout=180)
        S['by_order_http'] = r.status_code; S['by_order_len'] = len(r.text)
        m = re.search(r'<table[^>]*class="[^"]*rollover[^"]*"[^>]*>(.*?)</table>', r.text, re.S)
        rcs, modes = [], {}
        if m:
            trs = re.findall(r'<tr[^>]*>(.*?)</tr>', m.group(1), re.S)
            cells = lambda tr: [re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', x))).strip() for x in re.split(r'<t[hd]\b[^>]*>', tr)[1:]]
            head = [c.lower() for c in cells(trs[0])]; S['by_order_header'] = head
            ir, im = head.index('receipt #'), head.index('consumption mode')
            for tr in trs[1:]:
                c = cells(tr)
                if len(c) >= len(head) and c[ir]:
                    if c[ir] not in rcs: rcs.append(c[ir]); modes[c[ir]] = c[im].lower()
        S['receipts_listed'] = len(rcs); S['eat_in'] = sum(1 for x in rcs if 'eat' in modes.get(x, ''))
        eat = [x for x in rcs if 'eat' in modes.get(x, '')]
        S['receipt_tests'] = []
        t0 = time.time(); okc = 0
        for i, rc in enumerate(eat[:25]):
            g = k.s.get(BASE + '/epos/receipt.php', params={'v': vid, 'r': rc}, timeout=60, allow_redirects=False)
            T = txt(g.text)
            cov = re.search(r'covers?\s*[:#]?\s*(\d+)', T, re.I)
            has = {'http': g.status_code, 'len': len(g.text), 'ctype': g.headers.get('Content-Type', '')[:40], 'location': (g.headers.get('Location') or '')[:80],
                   'has_covers_label': bool(re.search(r'covers?', T, re.I)), 'covers_value_found': bool(cov),
                   'has_sign_in_form': 'user_sign_in' in g.text, 'looks_denied': bool(re.search(r'permission|not authori|access denied|forbidden', T, re.I))}
            if cov: okc += 1
            if i < 2: has['skeleton'] = skeleton(T); has['html_tags'] = sorted(set(re.findall(r'<([a-z0-9]+)', g.text.lower())))[:40]
            if i < 6: S['receipt_tests'].append(has)
        S['batch'] = {'tried': min(25, len(eat)), 'with_covers_value': okc, 'seconds': round(time.time() - t0, 1)}
        a = k.s.get(BASE + '/reports/csv-gen/epos_audit.php', params={'v': vid, 'date': DAY}, timeout=120)
        lines = a.text.splitlines()
        S['audit'] = {'http': a.status_code, 'rows': len(lines), 'header': lines[0][:300] if lines else '',
                      'set_covers_rows': sum(1 for ln in lines if re.search(r'set.?covers', ln, re.I))}
    except Exception as e:
        S['error'] = f'{type(e).__name__}: {e}'[:300]
    res['sites'].append(S); time.sleep(1)
json.dump(res, open(os.path.join(out, 'receipts_probe.json'), 'w'), indent=1)
print(json.dumps({s['site']: s.get('batch', s.get('error')) for s in res['sites']}))
