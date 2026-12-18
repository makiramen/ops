"""Covers check: turn the day's bills into site figures, per person figures and the pattern verdict. No network."""
import re, collections
import rules


def sort_bill(b, cfg):
    """Which pile a parsed eat in receipt belongs to."""
    if b['staff']: return 'staff'
    if b['tab'] is None and b['covers'] is None: return 'qr_no_tab'
    if not b['subtotal']: return 'zero_value'
    return 'table'


SPLIT_RX = re.compile(r'^(.*?\d)\s*([a-z])$', re.I)


def _mins(t):
    try: h, m = t.split(':'); return int(h) * 60 + int(m)
    except Exception: return None


def split_bills(bills, window=120):
    """18/12/2026 Michael: a split bill (table 4a and 4b at the same time) is left out, because the covers are shared between the parts.
    -> set of ids of bills whose table has a sibling (same table, another letter) within `window` minutes."""
    G = {}
    for b in bills:
        m = SPLIT_RX.match(re.sub(r'\s*\(.*?\)\s*$', '', (b.get('tab') or '').strip()))
        if m: G.setdefault((b['site'], m.group(1).lower().replace(' ', '')), []).append((m.group(2).lower(), _mins(b.get('time') or ''), id(b)))
    out = set()
    for parts in G.values():
        for s1, t1, i1 in parts:
            if any(s2 != s1 and (t1 is None or t2 is None or abs(t1 - t2) <= window) for s2, t2, _ in parts): out.add(i1)
    return out


def run(bills, cfg, history=None):
    """bills: parsed eat in receipts. history: {key: [{'date','events','misses'}]} for the days BEFORE this one inside the window.
    -> dict with left_out, sites, people, new_dishes."""
    history = history or {}
    left = collections.Counter(); T = []
    splits = split_bills(bills)
    for b in bills:
        pile = sort_bill(b, cfg)
        if pile == 'table' and id(b) in splits: pile = 'split_bill'
        if pile != 'table': left[pile] += 1; continue
        c = rules.count(b['items']); f, short = rules.flag(b['covers'], c['mains'], c['sets'], c['kids'])
        T.append(dict(b, **c, flag=f, short=short, need=c['mains']))
    S = {}; P = {}
    for b in T:
        s = S.setdefault(b['site'], collections.Counter()); key = b['site'] + ' | ' + b['server']
        p = P.setdefault(key, {'site': b['site'], 'server': b['server'], 'tables': 0, 'keyed': 0, 'mistakes': 0, 'misses': 0, 'single': 0, 'big': 0,
                               'clear': 0, 'keyed1': 0, 'k1_2plus': 0, 'blank': 0, 'blank2': 0, 'bills': []})
        if b['covers'] is None:
            s['blank'] += 1; p['blank'] += 1
            if b['need'] >= 2: s['blank2'] += 1; p['blank2'] += 1; p['bills'].append(b)
            continue
        s['tables'] += 1; s['keyed'] += b['covers']; s['sales'] += b['subtotal'] or 0
        p['tables'] += 1; p['keyed'] += b['covers']
        if b['covers'] == 1:
            s['keyed1'] += 1; p['keyed1'] += 1
            if b['mains'] >= 2: s['k1_2plus'] += 1; p['k1_2plus'] += 1
        if b['short']:
            s['short_tables'] += 1; s['covers_short'] += b['short']; p['mistakes'] += 1; p['misses'] += b['short']; p['bills'].append(b)
            if b['flag'] in ('Clear', 'Child not counted'): s['clear'] += 1; p['clear'] += 1
            if b['short'] >= cfg['big_miss_covers']: p['big'] += 1
            else: p['single'] += 1
    sites = {}
    for site, s in S.items():
        k = s['keyed']; adj = k + s['covers_short']
        sph = s['sales'] / k if k else None; sph_adj = s['sales'] / adj if adj else None
        base = {x: s.get(x, 0) for x in ('tables', 'keyed', 'sales', 'short_tables', 'covers_short', 'clear', 'keyed1', 'k1_2plus', 'blank', 'blank2')}
        sites[site] = dict(base, sph=sph, sph_adj=sph_adj, impact=(sph - sph_adj) if k else 0.0)
    people = []
    for key, p in P.items():
        events = p['mistakes'] + p['blank2']
        if not events: continue
        past = [h for h in history.get(key, []) if h.get('events')]
        days = len({h['date'] for h in past}) + 1
        why = []
        if p['big']: why.append(f"{p['big']} table{'s' if p['big'] > 1 else ''} short by {cfg['big_miss_covers']} or more covers")
        if events >= cfg['repeat_in_day']: why.append(f'{events} wrong tables in one day')
        if days >= cfg['repeat_days']: why.append(f"wrong on {days} of the last {cfg['window_days']} days")
        p.update(key=key, events=events, days_flagged=days, why=why, listed=bool(why), past_events=sum(h['events'] for h in past))
        people.append(p)
    for site, s in sites.items():
        s['listed'] = sum(1 for p in people if p['site'] == site and p['listed'])
        s['one_off'] = sum(1 for p in people if p['site'] == site and not p['listed'])
        s['sph_flag'] = round(s['impact'], 2) >= cfg['sph_impact_gbp']
        # 18/12/2026 Michael, the hard rule: a site is flagged and gets a report only when at least site_min_covers_short guests
        # were missed AND the adjusted SPH is at least sph_impact_gbp lower than the keyed SPH. Both, not either.
        s['problem'] = s['covers_short'] >= cfg['site_min_covers_short'] and s['sph_flag']
    seen = collections.Counter()
    for b in T:
        for q, n, price in b['items']:
            if not rules.classify(n) and price >= cfg['new_dish_min_price'] and n not in cfg.get('_known_other', ()): seen[n] += q
    return {'left_out': dict(left), 'tables': T, 'sites': sites, 'people': people, 'new_dishes': dict(seen)}
