"""Covers check: read every bill of a trading day from Kobas with the bot login (no Mac, no browser).

Route (verified on GitHub Actions 18/12/2026, run 50300980710):
  1. POST /reports/index.php  m=CORE_Reports_DailySalesByOrder  -> every receipt # of the day with its consumption mode
  2. GET  /epos/receipt.php?v=<venue id>&r=<receipt #>          -> the printed receipt: Server, Covers, Tab, Time, items, Sub-total
Read only. Nothing here prints a name, an item or a bill value: the repo and its Action logs are public.
"""
import os, re, sys, html, time
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(H, '..', 'keyline'))
from kobas_pull import Kobas, BASE


def _cells(tr): return [re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', x))).strip() for x in re.split(r'<t[hd]\b[^>]*>', tr)[1:]]


def list_receipts(k, vid, day):
    """-> {receipt #: set of consumption modes}. Raises if the report or its header is not as expected."""
    r = k.s.post(BASE + '/reports/index.php', data={'s_day': f'{day.day:02d}', 's_month': f'{day.month:02d}', 's_year': str(day.year),
                 'venueid1': str(vid), 'm': 'CORE_Reports_DailySalesByOrder', 'v': '1', 'submit': ' View '}, timeout=180)
    if r.status_code != 200: raise RuntimeError(f'Daily Sales By Order http {r.status_code}')
    m = re.search(r'<table[^>]*class="[^"]*rollover[^"]*"[^>]*>(.*?)</table>', r.text, re.S)
    if not m: raise RuntimeError('Daily Sales By Order: no table returned')
    trs = re.findall(r'<tr[^>]*>(.*?)</tr>', m.group(1), re.S)
    head = [c.lower() for c in _cells(trs[0])] if trs else []
    for need in ('receipt #', 'consumption mode'):
        if need not in head: raise RuntimeError('Daily Sales By Order header changed, missing: ' + need)
    ir, im = head.index('receipt #'), head.index('consumption mode')
    out, cur = {}, ''
    for tr in trs[1:]:
        c = _cells(tr)
        if len(c) < len(head): continue
        if c[ir]: cur = c[ir]
        if cur: out.setdefault(cur, set()).add(c[im].lower())
    return out


def _text(h):
    h = re.sub(r'<(style|script)\b.*?</\1>', ' ', h, flags=re.S | re.I)
    h = re.sub(r'<br\s*/?>|</?(div|p|tr|td|th|li|h\d|pre|table|font|b|small)\b[^>]*>', '\n', h, flags=re.I)
    return [re.sub(r'[ \t\xa0]+', ' ', x).strip() for x in html.unescape(re.sub(r'<[^>]+>', ' ', h)).split('\n') if x.strip()]


def _gbp(s):
    m = re.search(r'(-?)\s*£\s*([0-9,]+\.\d\d)', s)
    return (-1 if m.group(1) else 1) * float(m.group(2).replace(',', '')) if m else None


def parse_receipt(page):
    """-> dict server, covers (None when the line is absent), tab, time, items [(qty, name, unit price)], subtotal, discounts, staff.
    None when the page is not a receipt."""
    L = _text(page)
    if not any(re.match(r'(server|time|tab|covers):|sub-?total|total\b', x, re.I) for x in L): return None
    o = {'server': '', 'covers': None, 'tab': None, 'time': '', 'items': [], 'subtotal': None, 'discounts': [], 'staff': False}
    isub = next((i for i, x in enumerate(L) if re.match(r'sub-?total', x, re.I)), None)
    itot = next((i for i, x in enumerate(L) if re.match(r'total\b', x, re.I)), None)      # a bill with no service charge prints TOTAL only
    end = min([i for i in (isub, itot) if i is not None], default=len(L))
    for i, x in enumerate(L):
        low = x.lower()
        if low.startswith('server:'): o['server'] = x.split(':', 1)[1].strip()
        elif low.startswith('covers:'):
            m = re.search(r'\d+', x); o['covers'] = int(m.group()) if m else None
        elif low.startswith('tab:') and o['tab'] is None: o['tab'] = x.split(':', 1)[1].strip()
        elif low.startswith('time:') and not o['time']:
            m = re.search(r'\d{1,2}:\d\d', x); o['time'] = m.group() if m else ''
    i = 0
    while i < end:
        x = L[i]; m = re.match(r'(\d+)\s*x\s+(.+)$', x)
        if m:
            q = int(m.group(1)); name = m.group(2).strip(); price = _gbp(name)
            if price is not None: name = re.sub(r'\s*-?\s*£\s*[0-9,]+\.\d\d\s*$', '', name).strip()
            elif i + 1 < end: price = _gbp(L[i + 1])
            o['items'].append((q, name, round((price or 0) / q, 2) if q else 0.0))
        elif i + 1 < end and (_gbp(L[i + 1]) or 0) < 0 and _gbp(x) is None and not re.match(r'(time|server|covers|tab):', x, re.I):
            o['discounts'].append(x)
        i += 1
    for start in (isub, itot):
        if start is None or o['subtotal'] is not None: continue
        for j in range(start, min(start + 4, len(L))):
            v = _gbp(L[j])
            if v is not None: o['subtotal'] = v; break
    o['staff'] = bool(re.search(r'staff', ' '.join(o['discounts']) + ' ' + (o['tab'] or ''), re.I))
    return o


def pull_site(k, site, vid, day, threads=4):
    """-> (bills, counts). bills = parsed eat in receipts (dict + site, receipt). counts = receipts by outcome. No names logged."""
    rc = list_receipts(k, vid, day)
    eat = [r for r, modes in rc.items() if any('eat' in m for m in modes)]
    counts = {'receipts': len(rc), 'not_eat_in': len(rc) - len(eat), 'unreadable': 0}

    def one(r):
        for attempt in range(3):
            try:
                g = k.s.get(BASE + '/epos/receipt.php', params={'v': vid, 'r': r}, timeout=60)
                if g.status_code == 200 and 'user_sign_in' not in g.text:
                    p = parse_receipt(g.text)
                    if p is not None: p.update(site=site, receipt=r, html=g.text); return p
            except Exception:
                pass
            time.sleep(1 + attempt)
        return None
    with ThreadPoolExecutor(threads) as ex: res = list(ex.map(one, eat))
    bills = [b for b in res if b]
    counts['unreadable'] = len(res) - len(bills)
    return bills, counts
