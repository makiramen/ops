#!/usr/bin/env python3
"""build_frozen.py: builds the Frozen ramen tab of the Marketing Hub from the feeds (18 Dec 2026, Michael).

Reads the feeds beside it (kobas, shopify, rtg, meta, visits, asana: encrypted at rest, see fz_crypt.py) and writes data.json,
which the tab reads (no password since 21 Dec 2026, Michael). Nothing is hand rolled and no date is fixed: every view is worked out from today's
date, so new weeks and new months appear by themselves.

Views: Current week, Last week, Week before, Last 4 weeks, every calendar month, Year to date, All time.
Rules
  Online       Shopify orders with a frozen pack, UK day, frozen lines after discounts plus shipping, less refunds
               (refund counted on the order's own day), cancelled orders left out. Weeks before the Shopify file starts
               come from Matt's RTG KPI sheet (Shopify Net Sales).
  Restaurants  Kobas tills, Frozen Ramen category, pounds as rung through (VAT included).
  B2B          Matt's sheet (Sales Other), by week.
  Ads          Meta, frozen ads account. Weeks before Meta starts come from Matt's Marketing column.
  Costs        Matt's sheet (Labour, COGS, Variables), in the week the factory made the stock.
A weekly figure from the sheet sits on that week's Monday, so a calendar month takes the weeks that start in it.

  python3 build_frozen.py [--today 2026-12-18] [--plain out.json]
"""
import argparse, datetime, json, os, re, sys
from collections import Counter, defaultdict
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fz_crypt  # noqa: E402
from pc_areas import AREAS  # noqa: E402

UK = ZoneInfo('Europe/London')
DAY = datetime.timedelta(days=1)
GREEN, RED, GREY = '#15803D', '#B91C1C', '#4B5563'
LGREEN, LRED, LGREY = '#86EFAC', '#FECACA', '#E5E7EB'
MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
WD = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
WDL = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
FLAVS = ['Black Garlic Tonkotsu', 'Hell Ramen', 'Tori Paitan', 'Chicken Laksa']
KOBAS_FLAV = {'Hell': 'Hell Ramen'}
FEEDS = ('kobas', 'shopify', 'rtg', 'meta', 'visits', 'asana', 'history')
BADGE = {'green': ('#DCFCE7', '#166534'), 'red': ('#FEE2E2', '#B91C1C'), 'amber': ('#FEF3C7', '#92400E'), 'grey': ('#E5E7EB', '#374151')}


# ---------- small helpers ----------
def D(s): return datetime.date.fromisoformat(s)
def monday(d): return d - datetime.timedelta(days=d.weekday())
def num(x):
    try: return float(x)
    except (TypeError, ValueError): return 0.0
def blank(x): return x is None or x == ''
def uk(s):
    try: return datetime.datetime.strptime(str(s).strip()[:10], '%d/%m/%Y').date()
    except ValueError: return None
def g0(x):
    x = round(x); return ('-£' if x < 0 else '£') + f'{abs(x):,}'
def g2(x): return ('-£' if x < -0.004 else '£') + f'{abs(x):,.2f}'
def n0(x): return f'{round(x):,}'
def pc(a, b, dp=0): return '' if not b else f'{a / b * 100:.{dp}f}%'
def dl(d): return f'{d.day} {MON[d.month - 1]}'
def dly(d): return f'{d.day} {MON[d.month - 1]} {d.year}'
def rl(a, b):
    if a == b: return dl(a)
    if a.year != b.year: return f'{dly(a)} to {dly(b)}'
    if a.month == b.month: return f'{a.day} to {dl(b)}'
    return f'{dl(a)} to {dl(b)}'
def chg(cur, prev, light=False, good_up=True):
    """('+16%', colour). Empty when there is nothing to compare with."""
    if not prev or prev < 0: return '', (LGREY if light else GREY)
    p = (cur - prev) / prev * 100
    s = ('+' if p > 0.5 else '') + f'{p:.0f}%'
    if abs(p) < 0.5: return '0%', (LGREY if light else GREY)
    up = p > 0
    if good_up is None: return s, (LGREY if light else GREY)
    ok = up == good_up
    return s, ((LGREEN if ok else LRED) if light else (GREEN if ok else RED))
def badge(t, c): return {'t': t, 'bg': BADGE[c][0], 'fg': BADGE[c][1]}
def plural(n, w): return f'{n0(n)} {w}' + ('' if round(n) == 1 else 's')


def bundle(title):
    """A Shopify pack title -> (tidy name, ramens in the pack, {flavour: ramens})."""
    t = re.sub(r'\s+', ' ', title).strip()
    low = t.lower()
    if 'discovery' in low: return 'Discovery Pack', 3, {'Black Garlic Tonkotsu': 1, 'Hell Ramen': 1, 'Tori Paitan': 1}
    fl = []
    for key, name in (('tonkotsu', 'Black Garlic Tonkotsu'), ('garlic', 'Black Garlic Tonkotsu'), ('hell', 'Hell Ramen'), ('tori', 'Tori Paitan'), ('laksa', 'Chicken Laksa')):
        if key in low and name not in fl: fl.append(name)
    m = re.search(r'(\d)\s*pack', low)
    size = int(m.group(1)) if m else 2
    if not fl: return t, size, {}
    if len(fl) == 1: return t, size, {fl[0]: size}
    return t, max(size, len(fl)), {f: 1 for f in fl}


def ad_name(raw, alias):
    if raw in alias: return alias[raw]
    m = re.match(r'\d{2}/\d{2}/\d{4}:(.+)', raw)
    if m:
        p = [x.strip() for x in m.group(1).split(':') if x.strip() and x.strip().lower() != 'frozen ramen']
        return p[0] + (f' ({", ".join(p[1:])})' if len(p) > 1 else '')
    t = re.sub(r'(?i)frozenramen|abcd-test|bc-test|\buk\b|ver\d', ' ', raw)
    t = re.sub(r'[_\-]+', ' ', t); t = re.sub(r'\s+', ' ', t).strip()
    return (t[:1].upper() + t[1:].lower()) if t else raw


# ---------- the build ----------
class Build:
    def __init__(self, today, feeds, cfg):
        self.today, self.asof = today, today - DAY
        self.cfg = cfg
        self.kob, self.shop, self.rtg, self.meta, self.vis, self.asana, self.hist = (feeds.get(k) for k in ('kobas', 'shopify', 'rtg', 'meta', 'visits', 'asana', 'history'))
        self.S = defaultdict(lambda: dict(on=0.0, ono=0, onp=0, onk=0, re=0.0, reu=0, b2=0.0, b2o=0, ad=0.0))
        self.load_sheet(); self.load_shop(); self.load_kobas(); self.load_meta(); self.load_visits()
        days = [d for d, v in self.S.items() if any(v.values())]
        self.first = min(days) if days else self.asof

    # ----- feeds into one daily series -----
    def load_sheet(self):
        self.weeks = {}     # Monday -> sheet row
        tabs = (self.rtg or {}).get('tabs') or {}
        for r in (tabs.get('profitability') or [])[1:]:
            r = list(r) + [''] * 17
            w = uk(r[1])
            if not w: continue
            self.weeks[w] = dict(o_shop=num(r[2]), o_sites=num(r[3]), o_other=num(r[4]), sh_net=num(r[7]), s_sites=num(r[8]), s_other=num(r[9]),
                                 labour=num(r[11]), cogs=num(r[12]), var=num(r[13]), mkt=num(r[14]),
                                 costs_in=not (blank(r[11]) and blank(r[12]) and blank(r[13])), var_in=not blank(r[13]),
                                 b2b_in=not (blank(r[9]) and blank(r[4]) and blank(r[2]) and blank(r[3])))
        self.sheet_first = min(self.weeks) if self.weeks else None
        # ramens by week from the Input tab (pack counts x ramens a pack), for the weeks before Shopify
        self.sheet_ramens = {}
        inp = tabs.get('input') or []
        if len(inp) > 3:
            sizes = inp[1]
            for r in inp[3:]:
                w = uk(r[0]) if r else None
                if not w: continue
                t = sum(num(r[i]) * num(sizes[i]) for i in range(12, min(len(r), len(sizes))))
                if t: self.sheet_ramens[w] = t
        for w, r in self.weeks.items():
            if w > self.asof: continue
            self.S[w]['b2'] += r['s_other']; self.S[w]['b2o'] += int(r['o_other'])

    def load_shop(self):
        self.orders = []
        o = (self.shop or {}).get('orders') or {}
        for name, v in o.items():
            day, sales, ship, ref, new, cx, items = v[:7]
            disc = v[7] if len(v) > 7 else None
            d = D(day)
            if cx or d > self.asof: continue
            self.orders.append(dict(name=name, d=d, fz=sales, ship=ship, ref=ref, new=new, items=items, disc=disc, total=sales + ship - ref))
        self.orders.sort(key=lambda x: (x['d'], x['name']))
        self.shop_first = self.orders[0]['d'] if self.orders else None
        self.shop_start = None
        if self.shop_first:
            self.shop_start = self.shop_first if self.shop_first.weekday() == 0 else monday(self.shop_first) + 7 * DAY
        for x in self.orders:
            x['ram'] = sum(bundle(t[0])[1] * t[1] for t in x['items']); x['packs'] = sum(t[1] for t in x['items'])
            if x['d'] >= self.shop_start:
                s = self.S[x['d']]; s['on'] += x['total']; s['ono'] += 1; s['onp'] += x['ram']; s['onk'] += x['packs']
        # weeks before the daily Shopify file: the one off Shopify history (history feed), else Matt's sheet
        hist = {D(k): v for k, v in ((self.hist or {}).get('weeks') or {}).items()}
        self.online_first = min(list(hist) + ([self.shop_start] if self.shop_start else []), default=None)
        for w, h in hist.items():
            if w > self.asof or (self.shop_start and w >= self.shop_start): continue
            s = self.S[w]; s['on'] += h[1]; s['ono'] += h[0]; s['onp'] += h[2]; s['onk'] += h[3]
        for w, r in self.weeks.items():
            if w in hist or w > self.asof or (self.shop_start and w >= self.shop_start): continue
            s = self.S[w]; s['on'] += r['sh_net']; s['ono'] += int(r['o_shop']); s['onp'] += int(self.sheet_ramens.get(w, 0))
        self.areas = {D(k): v for k, v in ((self.shop or {}).get('areas') or {}).items()}

    def load_kobas(self):
        k = self.kob or {}
        self.kd = [[D(r[0])] + r[1:] for r in k.get('daily') or []]
        self.kw = [[D(r[0])] + r[1:] for r in k.get('weekly') or []]
        self.kstart = D(k['daily_start']) if k.get('daily_start') else None
        self.ksites, self.kflav = k.get('sites') or {}, k.get('flavours') or {}
        self.kto = D(k['to']) if k.get('to') else None
        for r in self.kd:
            if r[0] <= self.asof: s = self.S[r[0]]; s['re'] += r[4]; s['reu'] += r[3]
        for r in self.kw:
            if self.kstart and r[0] >= self.kstart: continue
            s = self.S[r[0]]; s['re'] += r[4]; s['reu'] += r[3]

    def load_meta(self):
        m = self.meta or {}
        self.ads = [[D(r[0])] + r[1:] for r in m.get('ads') or [] if D(r[0]) <= self.asof]
        self.demo = [[D(r[0])] + r[1:] for r in m.get('demo') or [] if D(r[0]) <= self.asof]
        self.region = [[D(r[0])] + r[1:] for r in m.get('region') or [] if D(r[0]) <= self.asof]
        self.meta_first = min((r[0] for r in self.ads), default=None)
        self.meta_last = max((r[0] for r in self.ads), default=None)
        self.adday = defaultdict(lambda: [0.0, 0, 0, 0, 0.0])     # day -> [spend, ad views, link clicks, purchases, sales credited]
        self.adlast = {}                                           # ad -> last day it spent, over the whole feed
        for r in self.ads:
            e = self.adday[r[0]]; e[0] += r[4]; e[1] += r[5]; e[2] += r[6]; e[3] += r[7]; e[4] += r[8]
            if r[4] > 0: self.adlast[r[3]] = max(self.adlast.get(r[3], r[0]), r[0])
        self.meta_start = None
        if self.meta_first: self.meta_start = self.meta_first if self.meta_first.weekday() == 0 else monday(self.meta_first) + 7 * DAY
        for r in self.ads:
            if r[0] >= self.meta_start: self.S[r[0]]['ad'] += r[4]
        for w, r in self.weeks.items():
            if w > self.asof or (self.meta_start and w >= self.meta_start): continue
            self.S[w]['ad'] += r['mkt']
        self.alias = self.cfg.get('ad_names') or {}

    def load_visits(self):
        v = self.vis or {}
        self.vdays = {D(k): x for k, x in (v.get('days') or {}).items() if D(k) <= self.asof}
        self.vsrc = {D(k): x for k, x in (v.get('src') or {}).items() if D(k) <= self.asof}
        self.vsales = {D(k): x for k, x in (v.get('sales_src') or {}).items() if D(k) <= self.asof}

    # ----- sums over a range -----
    def agg(self, a, b):
        t = dict(on=0.0, ono=0, onp=0, onk=0, re=0.0, reu=0, b2=0.0, b2o=0, ad=0.0)
        if a is None: return dict(t, tot=0.0)
        for d, v in self.S.items():
            if a <= d <= b:
                for k in t: t[k] += v[k]
        t['tot'] = t['on'] + t['re'] + t['b2']
        return t

    def shop_detail(self, a, b):
        r = dict(n=0, sales=0.0, fz=0.0, ram=0, packs=0, new=0, ret=0, ship=0.0, ref=0.0, disc=0.0, disc_known=True, flav=Counter(), bun={}, basket=Counter(), frm=None, to=None)
        if a is None or not self.orders: return r
        for x in self.orders:
            if not (a <= x['d'] <= b): continue
            r['n'] += 1; r['sales'] += x['total']; r['fz'] += x['fz']; r['ship'] += x['ship']; r['ref'] += x['ref']
            if x['disc'] is None: r['disc_known'] = False
            else: r['disc'] += x['disc']
            r['ram'] += x['ram']; r['packs'] += x['packs']; r['new' if x['new'] else 'ret'] += 1
            r['basket'][min(x['packs'], 3)] += 1
            share = x['fz'] / x['ram'] if x['ram'] else 0
            for it in x['items']:
                nm, size, parts = bundle(it[0]); q = it[1]
                e = r['bun'].setdefault(nm, dict(units=0, sales=0.0, ram=0, size=size, parts=Counter()))
                e['units'] += q; e['ram'] += size * q
                e['sales'] += it[2] if len(it) > 2 else share * size * q
                for f, k in parts.items(): e['parts'][f] += k * q; r['flav'][f] += k * q
        r['frm'], r['to'] = max(a, self.shop_first), min(b, self.asof)
        return r

    def area_detail(self, a, b):
        c = Counter()
        if a is None: return c
        for w, v in self.areas.items():
            if monday(a) <= w <= b:
                for oc, n in v.items():
                    m = re.match(r'[A-Z]+', oc)
                    if m: c[m.group(0)] += n
        return c

    def kobas_detail(self, a, b):
        r = dict(units=0, zero=0, gross=0.0, sites={}, flav=Counter())
        if a is None: return r
        rows = []
        if self.kstart and a >= self.kstart: rows = [(x[1], x[2], x[3], x[4], x[3] if x[4] == 0 else 0) for x in self.kd if a <= x[0] <= b]
        else:
            rows = [(x[1], x[2], x[3], x[4], x[6] if len(x) > 6 else 0) for x in self.kw if a <= x[0] <= b and not (self.kstart and x[0] >= self.kstart)]
            rows += [(x[1], x[2], x[3], x[4], x[3] if x[4] == 0 else 0) for x in self.kd if a <= x[0] <= b]
        for site, item, u, gr, z in rows:
            fl = self.kflav.get(item, item); fl = KOBAS_FLAV.get(fl, fl)
            r['units'] += u; r['zero'] += z; r['gross'] += gr; r['flav'][fl] += u
            s = r['sites'].setdefault(site, dict(units=0, zero=0, gross=0.0, flav=Counter()))
            s['units'] += u; s['zero'] += z; s['gross'] += gr; s['flav'][fl] += u
        return r

    def meta_detail(self, a, b):
        r = dict(spend=0.0, purch=0, value=0.0, ads={}, demo={}, reg=Counter(), frm=None, to=None, impr=0, clicks=0, atc=0, lpv=0, camps={}, plays=0, thru=0, allclicks=0)
        if a is None or not self.ads: return r
        for x in self.ads:
            if not (a <= x[0] <= b): continue
            x = list(x) + [0] * (14 - len(x)) + ([''] if len(x) < 15 else [])
            r['spend'] += x[4]; r['purch'] += x[7]; r['value'] += x[8]; r['impr'] += x[5]; r['clicks'] += x[6]; r['atc'] += x[9]; r['lpv'] += x[10]
            r['plays'] += x[11]; r['thru'] += x[12]; r['allclicks'] += x[13]
            e = r['ads'].setdefault(x[3], dict(spend=0.0, purch=0, value=0.0, first=x[0], last=x[0], impr=0, clicks=0, atc=0, lpv=0, camp=x[1], adset=x[2], plays=0, thru=0, allclicks=0, obj=''))
            e['spend'] += x[4]; e['purch'] += x[7]; e['value'] += x[8]; e['impr'] += x[5]; e['clicks'] += x[6]; e['atc'] += x[9]; e['lpv'] += x[10]
            e['plays'] += x[11]; e['thru'] += x[12]; e['allclicks'] += x[13]; e['obj'] = x[14] or e['obj']
            if x[4] > 0: e['last'] = max(e['last'], x[0])
            c = r['camps'].setdefault(x[1] or 'No campaign name', dict(spend=0.0, purch=0, value=0.0, ads=set()))
            c['spend'] += x[4]; c['purch'] += x[7]; c['value'] += x[8]
            if x[4] > 0: c['ads'].add(x[3])
        for x in self.demo:
            if a <= x[0] <= b:
                e = r['demo'].setdefault((x[1], x[2]), [0.0, 0, 0, 0.0])
                e[0] += x[3]; e[1] += x[4]; e[2] += x[5]; e[3] += x[6]
        for x in self.region:
            if a <= x[0] <= b: r['reg'][x[1]] += x[2]
        if r['ads']: r['frm'], r['to'] = max(a, self.meta_first), min(b, self.meta_last)
        return r

    def visit_detail(self, a, b):
        r = dict(ok=False, f=[0, 0, 0, 0], src={}, frm=None, to=None)
        if a is None: return r
        ds = [d for d in self.vdays if a <= d <= b]
        if not ds: return r
        r['ok'] = True; r['frm'], r['to'] = min(ds), max(ds)
        for d in ds:
            for i in range(4): r['f'][i] += self.vdays[d][i]
            for k, v in (self.vsrc.get(d) or {}).items():
                e = r['src'].setdefault(k, [0, 0, 0.0]); e[0] += v[0]
            for k, v in (self.vsales.get(d) or {}).items():
                e = r['src'].setdefault(k, [0, 0, 0.0]); e[1] += v[0]; e[2] += v[1]
        return r

    # ----- one view -----
    def view(self, key, label, sub, a, b, pa, pb, kind, short, was_tail=''):
        cur, prev = self.agg(a, b), self.agg(pa, pb)
        has = pa is not None and prev['tot'] > 0
        sd, sp = self.shop_detail(a, b), self.shop_detail(pa, pb)
        md, mp = self.meta_detail(a, b), self.meta_detail(pa, pb)
        vd, vp = self.visit_detail(a, b), self.visit_detail(pa, pb)
        kd = self.kobas_detail(a, b)
        v = {'k': key, 'label': label, 'sub': sub, 'short': short, 'hasChange': has, 'range': rl(a, b)}
        was = lambda x, f=g0: (f'was {f(x)}{was_tail}' if has else '')
        partial = key == 'cur'
        b2b_in = True
        if partial: b2b_in = bool(self.weeks.get(a, {}).get('b2b_in')) and cur['b2'] > 0

        # hero and cards
        d, dc = chg(cur['tot'], prev['tot'], light=True) if has else ('', LGREY)
        hl = {'cur': 'Sales so far this week', 'lw': 'Total frozen sales, last week', 'wb': 'Total frozen sales, ' + short, 'l4w': 'Total frozen sales, last 4 weeks',
              'ytd': 'Total frozen sales, year to date', 'all': 'Total frozen sales, all time'}.get(key, 'Total frozen sales, ' + short)
        tail = 'Online and restaurants. B2B not in yet' if (partial and not b2b_in) else 'Online, restaurants and B2B'
        v['hero'] = {'label': hl, 'value': g0(cur['tot']), 'd': d, 'dc': dc, 'sub': (was(prev['tot']) + '. ' if has else '') + tail}
        aov = cur['on'] / cur['ono'] if cur['ono'] else 0
        spa = cur['on'] / cur['ad'] if cur['ad'] else 0
        spp = prev['on'] / prev['ad'] if prev['ad'] else 0
        c1 = chg(cur['on'], prev['on']) if has else ('', GREY)
        c2 = chg(cur['onp'], prev['onp']) if has else ('', GREY)
        c3 = chg(cur['ono'], prev['ono']) if has else ('', GREY)
        c4 = chg(cur['ad'], prev['ad'], good_up=None) if has else ('', GREY)
        c5 = (('up' if spa > spp else 'down'), (GREEN if spa > spp else RED)) if (has and spa and spp and abs(spa - spp) >= 0.005) else ('', GREY)
        packs = f'{n0(cur["onk"])} packs' if cur['onk'] else ''
        nometa = self.meta_first is None and not cur['ad']     # no Meta feed yet and nothing on Matt's sheet for this view
        v['cards'] = [
            {'label': 'Online sales', 'value': g0(cur['on']), 'd': c1[0], 'dc': c1[1], 'sub': was(prev['on'])},
            {'label': 'Ramens sold online', 'value': n0(cur['onp']) if cur['onp'] else ('0' if not cur['ono'] else 'Not counted'), 'd': c2[0] if prev['onp'] else '', 'dc': c2[1],
             'sub': '. '.join(x for x in [(f'was {n0(prev["onp"])}{was_tail}' if has and prev['onp'] else ''), packs] if x)},
            {'label': 'Online orders', 'value': n0(cur['ono']), 'd': c3[0], 'dc': c3[1], 'sub': '. '.join(x for x in [was(prev['ono'], n0), (f'Average order {g2(aov)}' if aov else '')] if x)},
            {'label': 'Ad spend', 'open': 'paid', 'value': g0(cur['ad']) if not nometa else 'Not in yet', 'd': c4[0], 'dc': c4[1], 'sub': was(prev['ad']) if not nometa else 'Meta ads arrive with the Windsor key'},
            {'label': 'Sales per £1 of ads', 'open': 'ret', 'value': g2(spa) if spa else ('Not in yet' if nometa else 'No ads'), 'd': c5[0], 'dc': c5[1], 'sub': '. '.join(x for x in [(f'was {g2(spp)}' if has and spp else ''), 'Online sales ÷ ad spend'] if x)}]

        # channels
        ch = []
        for nm, val, n, pv, pn, unit in (('Online shop', cur['on'], cur['ono'], prev['on'], prev['ono'], 'order'), ('Restaurants', cur['re'], cur['reu'], prev['re'], prev['reu'], 'ramen'),
                                         ('B2B and other', cur['b2'], cur['b2o'], prev['b2'], prev['b2o'], 'order')):
            dd = chg(val, pv) if has else ('', GREY)
            sh = val / cur['tot'] * 100 if cur['tot'] else 0
            notin = nm.startswith('B2B') and partial and not b2b_in
            if notin: dd = ('', GREY)
            ch.append({'name': nm, 'value': 'Not in yet' if notin else g0(val), 'orders': '' if notin else n0(n), 'aov': g2(val / n) if n else '', 'share': f'{sh:.0f}%', 'shareT': f'{sh:.0f}% of sales',
                       'w': f'{sh:.1f}%', 'd': dd[0], 'dc': dd[1], 'was': was(pv), 'meta': ' · '.join(x for x in [was(pv), plural(n, unit) if n else ''] if x), 'unit': unit + 's'})
        v['chan'] = ch
        srcs = ['Online from Shopify' + ('' if (self.shop_start and a >= self.shop_start) else ' (by week before ' + dl(self.shop_start) + ')' if self.shop_start else ''),
                'restaurants from the Kobas tills', "B2B from Matt's weekly sheet (RTG KPI, Profitability tab)"]
        v['chanNote'] = ', '.join(srcs) + '. ' + rl(a, b) + '.'

        # products
        note = rl(sd['frm'], sd['to']) if sd['n'] else 'no Shopify orders in this view'
        v['prodNote'] = v['nrNote'] = note
        v['hasProd'] = sd['n'] > 0
        v['portions'], v['prodUnits'], v['prodOrders'] = n0(sd['ram']), n0(sd['packs']), n0(sd['n'])
        bsales = sum(e['sales'] for e in sd['bun'].values())
        v['prodSales'] = g0(bsales)
        mx = max((e['units'] for e in sd['bun'].values()), default=0)
        pr = []
        for nm, e in sorted(sd['bun'].items(), key=lambda kv: (-kv[1]['units'], kv[0])):
            pu = sp['bun'].get(nm, {}).get('units', 0)
            dd = chg(e['units'], pu) if has and sp['n'] else ('', GREY)
            pr.append({'name': nm, 'units': n0(e['units']), 'ram': n0(e['ram']), 'sales': g0(e['sales']), 'share': pc(e['units'], sd['packs']), 'w': pc(e['units'], mx, 1),
                       'size': f'{e["size"]} ramens a pack', 'parts': [{'q': n0(q), 'n': f} for f, q in e['parts'].most_common()], 'd': dd[0] or ('new' if has and sp['n'] and not pu else ''), 'dc': dd[1],
                       'was': f'was {pu}' if has and sp['n'] and pu else ''})
        v['prods'] = pr
        fm = max(sd['flav'].values(), default=0)
        v['flav'] = [{'name': f, 'n': n0(q), 'share': pc(q, sd['ram']), 'w': pc(q, fm, 1)} for f, q in sd['flav'].most_common()]
        v['basket'] = {'one': pc(sd['basket'][1], sd['n']), 'two': pc(sd['basket'][2], sd['n']), 'three': pc(sd['basket'][3], sd['n']), 'n': n0(sd['n'])}
        v['newret'] = {'newN': n0(sd['new']), 'retN': n0(sd['ret']), 'newPct': pc(sd['new'], sd['n']) or '0%', 'retPct': pc(sd['ret'], sd['n']) or '0%', 'retW': pc(sd['ret'], sd['n'], 1) or '0%',
                       'newW': pc(sd['new'], sd['n'], 1) or '0%'}
        gross = sd['fz'] + sd['disc']
        v['bridge'] = {'gross': g0(gross), 'disc': ('-' + g0(sd['disc']) if sd['disc'] else '£0') if sd['disc_known'] else 'in gross', 'ref': ('-' + g0(sd['ref'])) if sd['ref'] else '£0',
                       'ship': g0(sd['ship']), 'total': g0(sd['sales']), 'refPct': pc(sd['ref'], gross, 1) or '0%'}
        v['shopNote'] = note

        # ads
        v['hasAds'] = bool(md['ads'])
        v['adNote'] = rl(md['frm'], md['to']) if md['ads'] else 'no Meta data in this view'
        rows = []
        for raw, e in sorted(md['ads'].items(), key=lambda kv: -kv[1]['spend']):
            if e['spend'] < 0.5: continue
            pe = mp['ads'].get(raw)
            rows.append({'name': ad_name(raw, self.alias), 'spend': g2(e['spend']), 'purch': n0(e['purch']), 'sales': g0(e['value']), 'ret': f'{e["value"] / e["spend"]:.2f}×' if e['spend'] else '',
                         '_s': e['spend'], '_r': e['value'] / e['spend'] if e['spend'] else 0, '_p': e['purch'], '_v': e['value'], '_pr': (pe['value'] / pe['spend'] if pe and pe['spend'] >= 20 else None),
                         '_ps': pe['spend'] if pe else 0, '_days': (e['last'] - e['first']).days + 1})
        v['ads'] = [{k: x[k] for k in ('name', 'spend', 'purch', 'sales', 'ret')} for x in rows]
        paid = vd['src'].get('Meta paid social', [0, 0, 0.0])
        v['hasVisits'] = vd['ok']
        v['visitNote'] = rl(vd['frm'], vd['to']) if vd['ok'] else ''
        v['claim'] = {'metaP': n0(md['purch']), 'metaV': g0(md['value']), 'metaR': f'{md["value"] / md["spend"]:.2f}×' if md['spend'] else '',
                      'shopO': n0(paid[1]), 'shopV': g0(paid[2]), 'shopR': f'{paid[2] / md["spend"]:.2f}×' if md['spend'] and vd['ok'] else ''}
        f, pf = vd['f'], vp['f']
        rate = lambda x, i: (x[i] / x[0] * 100 if x[0] else 0)
        v['funnel'] = [{'label': lab, 'n': n0(f[i]), 'rate': f'{rate(f, i):.1f}%' if i else '', 'w': f'{rate(f, i):.1f}%' if i else '100.0%',
                        'was': (f'was {n0(pf[0])}' if not i else f'was {rate(pf, i):.1f}%') if (has and vp['ok']) else ''}
                       for i, lab in enumerate(['Visited the shop', 'Added to cart', 'Reached checkout', 'Bought'])]
        v['src'] = [{'name': k, 'sessions': n0(e[0]), 'orders': n0(e[1]), 'sales': g0(e[2]), 'conv': pc(e[1], e[0], 1) or '0.0%'} for k, e in sorted(vd['src'].items(), key=lambda kv: -kv[1][2])]

        v['adx'] = self.adx(a, b, cur, prev, md, mp, vd, vp, has, was_tail)

        # restaurants by site
        smax = max((s['gross'] for s in kd['sites'].values()), default=0)
        paidu = kd['units'] - kd['zero']
        fshort = lambda f: f.replace(' Tonkotsu', '').replace(' Ramen', '').replace('Chicken ', '')
        v['rk'] = {'range': rl(a, min(b, self.kto or b)), 'units': n0(kd['units']), 'paid': n0(paidu), 'zero': n0(kd['zero']), 'gross': g2(kd['gross']), 'avg': g2(kd['gross'] / paidu) if paidu else '£0.00',
                   'nSites': str(len(kd['sites'])),
                   'sites': [{'name': (self.ksites.get(c, c) + (f' ({c})' if self.ksites.get(c, c) != c else '')), 'units': n0(s['units']), 'zero': n0(s['zero']) if s['zero'] else '', 'sales': g2(s['gross']),
                              'share': pc(s['gross'], kd['gross']) or '0%', 'w': pc(s['gross'], smax, 1) or '0%', 'flav': ' · '.join(f'{q} {fshort(fl)}' for fl, q in s['flav'].most_common())}
                             for c, s in sorted(kd['sites'].items(), key=lambda kv: (-kv[1]['gross'], -kv[1]['units']))],
                   'flav': [{'name': fl, 'n': n0(q), 'share': pc(q, kd['units'])} for fl, q in kd['flav'].most_common()], 'has': kd['units'] > 0}

        # map and nations
        ar = self.area_detail(max(a, self.shop_first) if self.shop_first else a, b) if self.shop_first else Counter()
        tot = sum(ar.values()); amax = max(ar.values(), default=0)
        v['bub'] = [{'l': f'{10.1058 * AREAS[c][2] + 79.815:.1f}%', 't': f'{-11.005 * AREAS[c][1] + 648.127:.1f}%', 's': f'{round(10 + 6.4 * n ** 0.5)}px', 'tip': f'{AREAS[c][0]} ({c}): {plural(n, "order")}'}
                    for c, n in ar.most_common() if c in AREAS]
        v['areas'] = [{'code': c, 'name': AREAS.get(c, (c,))[0], 'orders': n0(n), 'share': pc(n, tot), 'w': pc(n, amax, 1)} for c, n in ar.most_common(10)]
        nat = Counter()
        for c, n in ar.items(): nat[AREAS[c][3] if c in AREAS else 'Other'] += n
        top = ar.most_common(1)
        v['mapFacts'] = [{'n': n0(tot), 't': 'frozen orders with a delivery postcode'}, {'n': str(len(ar)), 't': 'postcode areas reached'},
                         {'n': pc(nat['Scotland'], tot) or '0%', 't': f'of orders go to Scotland ({nat["Scotland"]})'},
                         {'n': n0(top[0][1]) if top else '0', 't': f'orders to {AREAS.get(top[0][0], (top[0][0],))[0]} ({top[0][0]}), the top area' if top else 'no orders yet'}]
        v['hasMap'] = tot > 0

        v['dm'] = self.demographics(md, mp, sd, nat, tot, has, note)
        v['chart'] = self.chart(kind, a, b, pa, pb)
        d1 = chg(cur['on'], prev['on']) if has else ('', GREY)
        if kind == 'daily': v['head'] = {'v': g0(cur['on']), 'd': d1[0], 'dc': d1[1], 't': (f'on {"the same days last week" if partial else "the week before" if key in ("lw", "wb") else "the 4 weeks before"} ({g0(prev["on"])})' if has else 'online')}
        else:
            d1 = chg(cur['tot'], prev['tot']) if has else ('', GREY)
            v['head'] = {'v': g0(cur['tot']), 'd': d1[0], 'dc': d1[1], 't': (f'on the month before ({g0(prev["tot"])})' if has else 'all channels')}
        v['isDaily'] = kind == 'daily'
        v['auto'] = self.say(key, short, cur, prev, has, sd, sp, md, rows, vd, vp, kd, aov, spa, spp, partial)
        v['_n'] = dict(cur=cur, prev=prev, orders=sd['n'], ret=(md['value'] / md['spend'] if md['spend'] else 0), conv=(vd['f'][3] / vd['f'][0] * 100 if vd['f'][0] else 0), ram=sd['ram'])
        return v

    def adx(self, a, b, cur, prev, md, mp, vd, vp, has, was_tail=''):
        """Everything on ad spend for one view: the page opens it from the Ad spend card. By ad, by day, by audience, return."""
        x2 = lambda v, s: f'{v / s:.2f}×' if s else ''
        meta = bool(md['ads'])
        spend = cur['ad']
        o = {'has': spend > 0 or meta, 'meta': meta, 'range': rl(a, b), 'metaRange': rl(md['frm'], md['to']) if meta else ''}
        sheet = spend - md['spend']          # the part of the card that is Matt's weekly figure (weeks before Meta starts) or days Meta holds outside the weeks counted
        if not o['has']: o['note'] = 'No ad spend in this view.'
        elif not meta: o['note'] = f"Meta holds nothing for this view. The {g0(spend)} is Matt's weekly Marketing figure (RTG KPI sheet, Profitability tab), so there is no split by ad or audience."
        elif abs(sheet) >= 1: o['note'] = (f"The card shows {g2(spend)}: {g2(md['spend'])} from Meta ({o['metaRange']})" + (f" and {g2(sheet)} from Matt's weekly Marketing figure for the weeks before Meta starts." if sheet > 0 else
                                           f", less {g2(-sheet)} that Meta spent before its first full week, which the card leaves to Matt's weekly figure."))
        else: o['note'] = f"Meta ads account, {o['metaRange']}. Spend matches the Ad spend card."
        spa = cur['on'] / cur['ad'] if cur['ad'] else 0
        spp = prev['on'] / prev['ad'] if prev['ad'] else 0
        mr, mrp = (md['value'] / md['spend'] if md['spend'] else 0), (mp['value'] / mp['spend'] if mp['spend'] else 0)
        cpp, cppp = (md['spend'] / md['purch'] if md['purch'] else 0), (mp['spend'] / mp['purch'] if mp['purch'] else 0)
        was = lambda t: f'was {t}{was_tail}' if has else ''
        c0 = chg(cur['ad'], prev['ad'], good_up=None) if has else ('', GREY)
        c1 = chg(md['value'], mp['value']) if has and mp['value'] else ('', GREY)
        c2 = chg(mr, mrp) if has and mrp and mr else ('', GREY)
        c3 = chg(spa, spp) if has and spp and spa else ('', GREY)
        c4 = chg(cpp, cppp, good_up=False) if has and cppp and cpp else ('', GREY)
        o['tiles'] = [
            {'label': 'Ad spend', 'value': g2(spend), 'd': c0[0], 'dc': c0[1], 'sub': was(g2(prev['ad'])) if prev['ad'] else ''},
            {'label': 'Sales Meta credits', 'value': g0(md['value']) if meta else 'No Meta data', 'd': c1[0], 'dc': c1[1], 'sub': '. '.join(t for t in [plural(md['purch'], 'purchase') if meta else '', was(g0(mp['value'])) if mp['value'] else ''] if t)},
            {'label': "Return, Meta's count", 'value': x2(md['value'], md['spend']) or 'No Meta data', 'd': c2[0], 'dc': c2[1], 'sub': '. '.join(t for t in [was(f'{mrp:.2f}×') if mrp else '', 'Sales credited ÷ spend'] if t)},
            {'label': 'Online sales per £1 of ads', 'value': g2(spa) if spa else 'No ads', 'd': c3[0], 'dc': c3[1], 'sub': '. '.join(t for t in [was(g2(spp)) if spp else '', 'All online sales ÷ spend'] if t)},
            {'label': 'Cost per purchase', 'value': g2(cpp) if cpp else ('No purchases' if meta else 'No Meta data'), 'd': c4[0], 'dc': c4[1], 'sub': '. '.join(t for t in [was(g2(cppp)) if cppp else '', "Meta's count"] if t)},
            {'label': 'Ad views and clicks', 'value': n0(md['impr']) if meta else 'No Meta data', 'd': '', 'dc': GREY, 'sub': (f'{plural(md["clicks"], "link click")}, {pc(md["clicks"], md["impr"], 2) or "0%"} of views') if meta else ''}]

        # by ad
        rows = []
        mxs = max((e['spend'] for e in md['ads'].values()), default=0)
        for raw, e in sorted(md['ads'].items(), key=lambda kv: -kv[1]['spend']):
            if e['spend'] < 0.005 and not e['purch']: continue
            pe = mp['ads'].get(raw)
            live = self.meta_last is not None and raw in self.adlast and self.adlast[raw] >= self.meta_last - DAY
            rows.append({'name': ad_name(raw, self.alias), 'raw': raw, 'camp': e['camp'] or '', 'spend': g2(e['spend']), 'share': pc(e['spend'], md['spend']) or '0%', 'w': pc(e['spend'], mxs, 1) or '0%',
                         'impr': n0(e['impr']), 'clicks': n0(e['clicks']), 'ctr': pc(e['clicks'], e['impr'], 2) or '', 'cpc': g2(e['spend'] / e['clicks']) if e['clicks'] else '', 'atc': n0(e['atc']),
                         'purch': n0(e['purch']), 'cpp': g2(e['spend'] / e['purch']) if e['purch'] else '', 'sales': g0(e['value']), 'ret': x2(e['value'], e['spend']),
                         'ran': rl(e['first'], e['last']), 'days': plural((e['last'] - e['first']).days + 1, 'day'), 'st': badge('RUNNING', 'green') if live else badge('STOPPED ' + dl(self.adlast.get(raw, e['last'])).upper(), 'grey'),
                         'was': (f'was {g2(pe["spend"])}, {pe["value"] / pe["spend"]:.2f}×' if has and pe and pe['spend'] >= 0.5 else ('new in this view' if has and mp['ads'] else ''))})
        o['ads'] = rows
        # Paid ads: the marketing dashboard layout (Matt x Mike weekly, 18 Dec 2026): name as set up in Meta (the naming
        # convention), purpose (the campaign objective), CPC, CTR, ThruPlay, results and ROAS. Results follow the purpose.
        OBJ = {'OUTCOME_SALES': ('Sales', 'purchases'), 'OUTCOME_ENGAGEMENT': ('Engagement', 'ThruPlays'), 'OUTCOME_AWARENESS': ('Awareness', 'ThruPlays'),
               'OUTCOME_TRAFFIC': ('Traffic', 'link clicks'), 'OUTCOME_LEADS': ('Leads', 'purchases'), 'OUTCOME_APP_PROMOTION': ('App', 'link clicks')}
        paid = []
        for raw, e in sorted(md['ads'].items(), key=lambda kv: -kv[1]['spend']):
            if e['spend'] < 0.005 and not e['purch']: continue
            pur, unit = OBJ.get(e['obj'], (e['obj'].replace('OUTCOME_', '').capitalize() if e['obj'] else 'Not known', 'purchases'))
            res = e['purch'] if unit == 'purchases' else e['thru'] if unit == 'ThruPlays' else e['clicks']
            live = self.meta_last is not None and raw in self.adlast and self.adlast[raw] >= self.meta_last - DAY
            paid.append({'name': ad_name(raw, self.alias), 'raw': raw, 'adset': e['adset'] or '', 'camp': e['camp'] or '', 'purpose': pur,
                         'st': badge('RUNNING', 'green') if live else badge('STOPPED', 'grey'), 'spend': g2(e['spend']), 'impr': n0(e['impr']),
                         'cpc': g2(e['spend'] / e['clicks']) if e['clicks'] else '', 'ctr': pc(e['clicks'], e['impr'], 2) or '',
                         'thru': n0(e['thru']) if e['thru'] else '', 'thrupc': pc(e['thru'], e['plays'], 0) if e['plays'] else '',
                         'res': f'{n0(res)} {unit if res != 1 else unit[:-1]}', 'cpr': g2(e['spend'] / res) if res else '', 'roas': x2(e['value'], e['spend']) if e['value'] else ''})
        o['paid'] = paid
        o['paidTot'] = {'n': plural(len(paid), 'ad'), 'spend': g2(md['spend']), 'impr': n0(md['impr']), 'cpc': g2(md['spend'] / md['clicks']) if md['clicks'] else '',
                        'ctr': pc(md['clicks'], md['impr'], 2) or '', 'thru': n0(md['thru']) if md['thru'] else '', 'thrupc': pc(md['thru'], md['plays'], 0) if md['plays'] else '',
                        'purch': plural(md['purch'], 'purchase'), 'roas': x2(md['value'], md['spend']) if md['value'] else ''}
        o['paidNote'] = ('CPC and CTR use link clicks. ThruPlay % is ThruPlays out of 3 second video plays. Results follow the purpose: purchases for sales ads, '
                         'ThruPlays for engagement ads. ROAS is the sales Meta credits to the ad, divided by spend.')
        o['adTot'] = {'spend': g2(md['spend']), 'impr': n0(md['impr']), 'clicks': n0(md['clicks']), 'ctr': pc(md['clicks'], md['impr'], 2) or '', 'cpc': g2(md['spend'] / md['clicks']) if md['clicks'] else '', 'atc': n0(md['atc']),
                      'purch': n0(md['purch']), 'cpp': g2(cpp) if cpp else '', 'sales': g0(md['value']), 'ret': x2(md['value'], md['spend']), 'n': plural(len(rows), 'ad')}
        o['camps'] = [{'name': nm, 'ads': plural(len(c['ads']), 'ad'), 'spend': g2(c['spend']), 'share': pc(c['spend'], md['spend']) or '0%', 'purch': n0(c['purch']), 'sales': g0(c['value']), 'ret': x2(c['value'], c['spend']),
                       'cpp': g2(c['spend'] / c['purch']) if c['purch'] else ''} for nm, c in sorted(md['camps'].items(), key=lambda kv: -kv[1]['spend']) if c['spend'] >= 0.005 or c['purch']]

        # by day (by week when the view is longer than 5 weeks)
        n = (b - a).days + 1
        if n <= 35: bins = [(a + i * DAY, a + i * DAY) for i in range(n)]; unit = 'day'
        else:
            bins = []; w = a
            while w <= b: e = min(monday(w) + 6 * DAY, b); bins.append((w, e)); w = e + DAY
            unit = 'week'
        drows, ch = [], {'labels': [], 'long': [], 'spend': [], 'meta': [], 'on': []}
        T = [0.0, 0, 0, 0, 0.0, 0.0, 0, 0.0]
        for x, y in bins:
            sp = on = 0.0; orders = 0; m = [0.0, 0, 0, 0, 0.0]
            d = x
            while d <= y:
                if d in self.S: sp += self.S[d]['ad']; on += self.S[d]['on']; orders += self.S[d]['ono']
                if d in self.adday:
                    for i in range(5): m[i] += self.adday[d][i]
                d += DAY
            if not drows and sp < 0.005 and not on and not m[0] and len(bins) > 7: continue      # a long view: start at the first week with anything in it
            from_sheet = sp > 0.004 and m[0] < 0.005
            if m[0] > 0.004: sp = m[0]            # a row shows what Meta spent that day; the note above the tiles explains any gap to the card
            lab = f'{WD[x.weekday()]} {dl(x)}' if unit == 'day' else (f'Week of {dl(x)}' if x.weekday() == 0 else f'{dl(x)} to {dl(y)}')
            drows.append({'k': lab, 'spend': g2(sp), 'impr': n0(m[1]) if m[1] else '', 'clicks': n0(m[2]) if m[2] else '', 'purch': n0(m[3]) if (m[0] or m[3]) else '', 'msales': g0(m[4]) if (m[0] or m[4]) else '',
                          'mret': x2(m[4], m[0]), 'on': g0(on), 'orders': n0(orders), 'per': g2(on / sp) if sp > 0.004 else '', 'note': "Matt's sheet" if from_sheet else '', 'bg': '#FFFFFF'})
            for i, val in enumerate((sp, m[1], m[2], m[3], m[4], on, orders, m[0])): T[i] += val
            ch['labels'].append((f'{WD[x.weekday()]} {x.day}' if n <= 7 else dl(x))); ch['long'].append(lab); ch['spend'].append(round(sp, 2)); ch['meta'].append(round(m[4])); ch['on'].append(round(on))
        o['days'] = drows; o['unit'] = unit; o['dayChart'] = ch
        o['dayTot'] = {'spend': g2(T[0]), 'impr': n0(T[1]), 'clicks': n0(T[2]), 'purch': n0(T[3]), 'msales': g0(T[4]), 'mret': x2(T[4], T[7]), 'on': g0(T[5]), 'orders': n0(T[6]), 'per': g2(T[5] / T[0]) if T[0] > 0.004 else ''}
        live = [r for r in drows if r['spend'] != '£0.00']
        o['dayNote'] = (f'{len(live)} of {plural(len(drows), unit)} had ad spend. ' if drows else '') + 'Purchases and sales credited are Meta\'s count. Online sales and orders are every Shopify frozen order that ' + unit + ', whatever brought the buyer in.'

        # by audience
        ages = ['18-24', '25-34', '35-44', '45-54', '55-64', '65+']
        aname = lambda t: t.replace('-', ' to ').replace('65+', '65 and over')
        gname = {'female': 'Women', 'male': 'Men', 'unknown': 'Gender not known'}
        SP = sum(e[0] for e in md['demo'].values()); IM = sum(e[1] for e in md['demo'].values()); PU = sum(e[2] for e in md['demo'].values())
        def arow(name, e, pe=None):
            return {'name': name, 'spend': g2(e[0]), 'share': pc(e[0], SP) or '0%', 'w': pc(e[0], SP, 1) or '0%', 'see': pc(e[1], IM) or '0%', 'impr': n0(e[1]), 'purch': n0(e[2]), 'buyp': pc(e[2], PU) or '0%', 'bw': pc(e[2], PU, 1) or '0%',
                    'sales': g0(e[3]), 'ret': x2(e[3], e[0]) if e[0] >= 1 else '', 'cpp': g2(e[0] / e[2]) if e[2] else '', 'was': (f'was {pe[3] / pe[0]:.2f}×' if has and pe and pe[0] >= 20 else '')}
        def fold(dd, f):
            out = {}
            for (ag, ge), e in dd.items():
                t = out.setdefault(f(ag, ge), [0.0, 0, 0, 0.0])
                for i in range(4): t[i] += e[i]
            return out
        grp = sorted(md['demo'].items(), key=lambda kv: (-kv[1][0], -kv[1][1]))
        o['aud'] = [arow(f'{gname.get(ge, ge.capitalize())}, {aname(ag)}' if ge != 'unknown' else f'{aname(ag)}, gender not known', e, mp['demo'].get((ag, ge))) for (ag, ge), e in grp if e[0] >= 0.005 or e[1] or e[2]]
        fa, fpa = fold(md['demo'], lambda ag, ge: ag), fold(mp['demo'], lambda ag, ge: ag)
        fg, fpg = fold(md['demo'], lambda ag, ge: ge), fold(mp['demo'], lambda ag, ge: ge)
        o['audAge'] = [arow(aname(ag), fa[ag], fpa.get(ag)) for ag in ages + sorted(k for k in fa if k not in ages) if ag in fa and (fa[ag][0] >= 0.005 or fa[ag][1])]
        o['audGen'] = [arow(gname.get(ge, ge.capitalize()), fg[ge], fpg.get(ge)) for ge in ('female', 'male', 'unknown') if ge in fg and (fg[ge][0] >= 0.005 or fg[ge][1])]
        o['audTot'] = {'spend': g2(SP), 'impr': n0(IM), 'purch': n0(PU), 'sales': g0(sum(e[3] for e in md['demo'].values())), 'ret': x2(sum(e[3] for e in md['demo'].values()), SP), 'cpp': g2(SP / PU) if PU else ''}
        o['hasAud'] = bool(md['demo'])
        best = max((r for r in grp if r[1][0] >= 20), key=lambda kv: kv[1][3] / kv[1][0], default=None)
        most = grp[0] if grp else None
        nm = lambda kv: (f'{gname.get(kv[0][1], kv[0][1])} {aname(kv[0][0])}' if kv[0][1] != 'unknown' else f'{aname(kv[0][0])}, gender not known')
        o['audSay'] = ' '.join(t for t in [
            (f'Most of the money goes to {nm(most)}: {g0(most[1][0])}, {pc(most[1][0], SP)} of spend, for {plural(most[1][2], "purchase")}.' if most and SP else ''),
            (f'Best return among groups with £20 or more spent: {nm(best)} at {best[1][3] / best[1][0]:.2f}×.' if best and best[1][3] else '')] if t)
        rt = sum(md['reg'].values()); rmx = max(md['reg'].values(), default=0)
        o['audNat'] = [{'name': k, 'see': pc(q, rt) or '0%', 'impr': n0(q), 'w': pc(q, rmx, 1) or '0%'} for k, q in md['reg'].most_common(8)]

        # return, three ways
        paid = vd['src'].get('Meta paid social', [0, 0, 0.0]); ppaid = vp['src'].get('Meta paid social', [0, 0, 0.0])
        sr, srp = (paid[2] / md['spend'] if md['spend'] and vd['ok'] else 0), (ppaid[2] / mp['spend'] if mp['spend'] and vp['ok'] else 0)
        o['ret'] = [
            {'name': "Meta's own count", 'value': x2(md['value'], md['spend']) or 'No Meta data', 'was': was(f'{mrp:.2f}×') if mrp else '', 'fig': (f'{g0(md["value"])} credited on {g2(md["spend"])} of spend, {plural(md["purch"], "purchase")}' if meta else ''),
             'how': 'Meta counts a sale when someone saw or clicked an ad in the days before buying. It reads high.'},
            {'name': 'Shopify last click', 'value': (f'{sr:.2f}×' if vd['ok'] and md['spend'] else 'Not in for this view'), 'was': was(f'{srp:.2f}×') if srp else '', 'fig': (f'{g0(paid[2])} from {plural(paid[1], "order")} that arrived from a paid Meta link, whole shop, {rl(vd["frm"], vd["to"])}' if vd['ok'] else ''),
             'how': 'Shopify only counts the order when the last click before buying was the ad. It reads low.'},
            {'name': 'All online sales', 'value': (g2(spa) + ' per £1') if spa else 'No ads', 'was': was(g2(spp)) if spp else '', 'fig': f'{g0(cur["on"])} of online frozen sales on {g2(spend)} of ads' if spend else '',
             'how': 'Every online frozen sale ÷ ad spend, whatever brought the buyer in. This is the Sales per £1 of ads card.'}]
        o['retFacts'] = [t for t in [
            f'Cost per purchase, Meta\'s count: {g2(cpp)}' + (f' (was {g2(cppp)})' if has and cppp else '') + '.' if cpp else '',
            f'Ad spend per online order, all orders: {g2(spend / cur["ono"])}' + (f' (was {g2(prev["ad"] / prev["ono"])})' if has and prev['ono'] and prev['ad'] else '') + '.' if cur['ono'] and spend else '',
            f'Ads were {pc(spend, cur["on"])} of online sales' + (f' (was {pc(prev["ad"], prev["on"])})' if has and prev['on'] and prev['ad'] else '') + '.' if cur['on'] and spend else '',
            f'Meta credited {pc(md["value"], cur["on"])} of online sales to the ads.' if meta and cur['on'] and md['value'] else '',
            f'Of {plural(md["clicks"], "link click")}, {n0(md["lpv"])} loaded the shop, {n0(md["atc"])} added to cart and {n0(md["purch"])} bought, by Meta\'s count.' if meta and md['clicks'] else ''] if t]
        return o

    def ad_weeks(self):
        """Ad spend and return week by week (last 12 weeks and the week to date), the same for every view."""
        cm = monday(self.today); out = []
        for i in range(12, -1, -1):
            w = cm - 7 * i * DAY
            e = min(w + 6 * DAY, self.asof)
            if w > self.asof or w + 6 * DAY < self.first: continue
            t = self.agg(w, e); m = [0.0, 0, 0, 0, 0.0]
            d = w
            while d <= e:
                if d in self.adday:
                    for j in range(5): m[j] += self.adday[d][j]
                d += DAY
            if not t['ad'] and not t['on']: continue
            if m[0] > 0.004: t['ad'] = m[0]
            out.append({'k': dl(w) + (' (so far)' if w == cm else ''), 'spend': g2(t['ad']), 'on': g0(t['on']), 'orders': n0(t['ono']), 'per': g2(t['on'] / t['ad']) if t['ad'] > 0.004 else '',
                        'msales': g0(m[4]) if m[0] else '', 'mret': f'{m[4] / m[0]:.2f}×' if m[0] else '', 'purch': n0(m[3]) if m[0] else '', 'cpp': g2(m[0] / m[3]) if m[3] else '',
                        'src': '' if (m[0] or not t['ad']) else "Matt's sheet", '_per': (t['on'] / t['ad'] if t['ad'] > 0.004 else None)})
        mx = max((r['_per'] or 0 for r in out), default=0)
        for r in out: r['w'] = f'{(r["_per"] or 0) / mx * 100:.1f}%' if mx else '0%'; r.pop('_per')
        return out

    def demographics(self, md, mp, sd, nat, tot, has, onote):
        ages = ['18-24', '25-34', '35-44', '45-54', '55-64', '65+']
        aname = lambda x: x.replace('-', ' to ').replace('65+', '65 and over')
        dm = {'has': bool(md['demo']), 'note': rl(md['frm'], md['to']) if md['ads'] else '', 'onote': onote}
        g = lambda dd, gen=None, age=None, i=1: sum(v[i] for (a, s), v in dd.items() if (gen is None or s == gen) and (age is None or a == age))
        P, I, SP = g(md['demo'], i=2), g(md['demo'], i=1), g(md['demo'], i=0)
        dm['purch'] = n0(P)
        out = {}
        for key, gen in (('all', None), ('f', 'female'), ('m', 'male')):
            ti, tp = g(md['demo'], gen, i=1), g(md['demo'], gen, i=2)
            rows = [(aname(a), g(md['demo'], gen, a, 1) / ti * 100 if ti else 0, g(md['demo'], gen, a, 2) / tp * 100 if tp else 0, g(md['demo'], gen, a, 2)) for a in ages]
            mx = max([max(r[1], r[2]) for r in rows] + [1])
            out[key] = [{'age': r[0], 'see': f'{r[1]:.0f}%', 'buy': f'{r[2]:.0f}%', 'sw': f'{r[1] / mx * 100:.1f}%', 'bw': f'{r[2] / mx * 100:.1f}%', 'n': n0(r[3])} for r in rows]
        dm['ages'] = out
        groups = []
        for a in ages:
            for gen, gl in (('female', 'Women'), ('male', 'Men')):
                e = md['demo'].get((a, gen), [0, 0, 0, 0])
                pe = mp['demo'].get((a, gen), [0, 0, 0, 0])
                groups.append(dict(name=f'{gl} {aname(a)}', spend=e[0], impr=e[1], buy=e[2], val=e[3], pbuy=pe[2]))
        groups.sort(key=lambda x: (-x['buy'], -x['impr']))
        PP = g(mp['demo'], i=2)
        top = groups[0] if groups and P else None
        seen = max(groups, key=lambda x: x['impr']) if groups and I else None
        fw, mw = g(md['demo'], 'female', i=2), g(md['demo'], 'male', i=2)
        pfw = g(mp['demo'], 'female', i=2)
        mid = sum(g(md['demo'], None, a, 2) for a in ('25-34', '35-44'))
        pmid = sum(g(mp['demo'], None, a, 2) for a in ('25-34', '35-44'))
        dm['hero'] = {'label': 'Biggest group buying', 'value': top['name'] if top else 'No purchases yet', 'd': f'{top["buy"] / P * 100:.0f}% of purchases' if top else '',
                      'sub': (f'({top["buy"]} of {P})' + (f'. Was {top["pbuy"] / PP * 100:.0f}%' if has and PP else '')) if top else ''}
        dm['cards'] = [
            {'label': 'Who buys, by gender', 'value': f'{fw / P * 100:.0f}% women' if P else 'No data', 'sub': (f'{mw / P * 100:.0f}% men' + (f'. Women were {pfw / PP * 100:.0f}%' if has and PP else '')) if P else ''},
            {'label': 'Aged 25 to 44', 'value': f'{mid / P * 100:.0f}%' if P else 'No data', 'sub': 'of purchases' + (f'. Was {pmid / PP * 100:.0f}%' if has and PP else '')},
            {'label': 'Biggest group seeing the ads', 'value': seen['name'] if seen else 'No data', 'sub': f'{seen["impr"] / I * 100:.0f}% of ad views, {seen["spend"] / SP * 100:.0f}% of spend' if seen and SP else ''},
            {'label': 'First time buyers', 'value': pc(sd['new'], sd['n']) or 'No data', 'sub': f'{sd["new"]} of {sd["n"]} online orders, Shopify' if sd['n'] else ''}]
        dm['prim'] = [{'rank': str(i + 1), 'name': x['name'], 'buyp': pc(x['buy'], P) or '0%', 'see': pc(x['impr'], I) or '0%', 'w': pc(x['buy'], P) or '0%'} for i, x in enumerate(groups[:3])]
        dm['primT'] = pc(sum(x['buy'] for x in groups[:3]), P) or '0%'
        dm['tab'] = [{'rank': str(i + 1), 'name': x['name'], 'see': pc(x['impr'], I) or '0%', 'spend': g0(x['spend']), 'buy': n0(x['buy']), 'buyp': pc(x['buy'], P) or '0%', 'sales': g0(x['val']),
                      'ret': f'{x["val"] / x["spend"]:.1f}×' if x['spend'] >= 1 else '', 'bg': '#FFF7F1' if i < 3 else '#FFFFFF', 'fw': 700 if i < 3 else 500} for i, x in enumerate(groups)]
        ui, up_ = g(md['demo'], 'unknown', i=1), g(md['demo'], 'unknown', i=2)
        fi, mi = g(md['demo'], 'female', i=1), g(md['demo'], 'male', i=1)
        pct = lambda x, t: f'{x / t * 100:.1f}%' if t else '0%'
        dm['gen'] = [{'name': 'See the ads', 'f': pc(fi, I) or '0%', 'm': pc(mi, I) or '0%', 'fw': pct(fi, I), 'mw': pct(mi, I), 'uw': pct(ui, I)},
                     {'name': 'Buy', 'f': pc(fw, P) or '0%', 'm': pc(mw, P) or '0%', 'fw': pct(fw, P), 'mw': pct(mw, P), 'uw': pct(up_, P)}]
        rt = sum(md['reg'].values())
        rows = [(nm, md['reg'].get(nm, 0) / rt * 100 if rt else 0, nat.get(nm, 0) / tot * 100 if tot else 0, nat.get(nm, 0)) for nm in ('England', 'Scotland', 'Wales', 'Northern Ireland')]
        mx = max([max(r[1], r[2]) for r in rows] + [1])
        dm['nat'] = [{'name': r[0], 'see': f'{r[1]:.0f}%' if rt else 'n/a', 'buy': f'{r[2]:.0f}%', 'n': n0(r[3]), 'sw': f'{r[1] / mx * 100:.1f}%', 'bw': f'{r[2] / mx * 100:.1f}%'} for r in rows]
        return dm

    def chart(self, kind, a, b, pa, pb):
        """Numbers only: the page draws it."""
        if kind == 'daily':
            n = (b - a).days + 1
            if self.today - a < 7 * DAY and n < 7: n = 7      # current week: show the whole week's axis
            days = [a + i * DAY for i in range(n)]
            S = self.S
            done = lambda d: d <= self.asof
            return {'kind': 'daily', 'keys': [d.isoformat() for d in days], 'labels': [f'{WD[d.weekday()]} {d.day}' if n <= 7 else dl(d) for d in days], 'long': [f'{WD[d.weekday()]} {dl(d)}' for d in days],
                    'on': [round(S[d]['on']) if done(d) and d in S else (0 if done(d) else None) for d in days],
                    'prev': [(round(S[pa + i * DAY]['on']) if (pa + i * DAY) in S else 0) if (pa and self.shop_start and pa >= self.shop_start) else None for i in range(n)],
                    'ads': [round(S[d]['ad']) if done(d) and d in S else (0 if done(d) else None) for d in days], 'prevLabel': 'Same weekday, week before' if n <= 7 else 'Same day, 4 weeks before'}
        if kind == 'weekly':
            ws = []; w = monday(a)
            if w < a: w += 7 * DAY
            while w <= b: ws.append((w, min(w + 6 * DAY, self.asof))); w += 7 * DAY
            if a.weekday() != 0: ws.insert(0, (a, min(monday(a) + 6 * DAY, b)))
            bins = [(f'{dl(x)}', x.isoformat(), self.agg(x, min(y, b))) for x, y in ws]
            long = [f'Week of {dl(x)}' for x, y in ws]
        else:
            bins, long = [], []; y, m = a.year, a.month
            while (y, m) <= (b.year, b.month):
                s = max(a, datetime.date(y, m, 1)); e = min(b, (datetime.date(y + (m == 12), m % 12 + 1, 1) - DAY))
                bins.append((MON[m - 1] + (f" '{str(y)[2:]}" if (m == 1 or not bins) else ''), f'{y}-{m:02d}', self.agg(s, e))); long.append(f'{MONTHS[m - 1]} {y}')
                y, m = y + (m == 12), m % 12 + 1
        return {'kind': 'bars', 'keys': [x[1] for x in bins], 'labels': [x[0] for x in bins], 'long': long, 'on': [round(x[2]['on']) for x in bins], 're': [round(x[2]['re']) for x in bins],
                'b2': [round(x[2]['b2']) for x in bins], 'ads': [round(x[2]['ad']) for x in bins], 'unit': 'week' if kind == 'weekly' else 'month'}

    def say(self, key, short, cur, prev, has, sd, sp, md, ads, vd, vp, kd, aov, spa, spp, partial):
        """Plain statements of what happened. No advice."""
        F, W, N = [], [], []
        updown = lambda c, p: ('rose' if c > p else 'fell') + f' {abs((c - p) / p * 100):.0f}%' if p else ''
        when = {'cur': 'so far this week', 'lw': 'last week'}.get(key, 'in ' + short if not short.startswith('the ') and not short.startswith('last') else short)
        if has:
            p = (cur['tot'] - prev['tot']) / prev['tot'] * 100
            lead = max((('online', cur['on'] - prev['on']), ('restaurants', cur['re'] - prev['re']), ('B2B', cur['b2'] - prev['b2'])), key=lambda x: abs(x[1]))
            b = f'Sales are {"up" if p > 0 else "down"} {abs(p):.0f}%' + (f', led by {lead[0]}.' if (lead[1] > 0) == (p > 0) else '.') if abs(p) >= 0.5 else 'Sales are level.'
            parts = [f'Total frozen sales reached {g0(cur["tot"])} (was {g0(prev["tot"])}).']
            if prev['on']: parts.append(f'Online {updown(cur["on"], prev["on"])} to {g0(cur["on"])} on {plural(cur["ono"], "order")}.')
            if prev['re']: parts.append(f'Restaurants {updown(cur["re"], prev["re"])} to {g0(cur["re"])}.')
            if prev['b2'] or cur['b2']: parts.append(f'B2B was {g0(cur["b2"])} (was {g0(prev["b2"])}).' if not partial else '')
            F.append({'b': b, 't': ' '.join(x for x in parts if x)})
        else:
            F.append({'b': f'{g0(cur["tot"])} of frozen sales {when}.', 't': f'Online {g0(cur["on"])} on {plural(cur["ono"], "order")}, restaurants {g0(cur["re"])} on {plural(cur["reu"], "ramen")}, B2B {g0(cur["b2"])}.'})
        if sd['ram']:
            tf = sd['flav'].most_common(1)[0]
            whole = cur['onp'] <= sd['ram']
            F.append({'b': f'{n0(max(cur["onp"], sd["ram"]))} ramens sold online.', 't': (f'{"Up" if cur["onp"] > prev["onp"] else "Down"} from {n0(prev["onp"])}. ' if has and prev['onp'] and prev['onp'] != cur['onp'] else '') +
                      (f'{tf[0]} was {n0(tf[1])} of them ({pc(tf[1], sd["ram"])}).' if whole else f'Of the {n0(sd["ram"])} since {dl(sd["frm"])}, {tf[0]} was {n0(tf[1])} ({pc(tf[1], sd["ram"])}).')})
        if cur['ad'] and has and prev['ad'] and prev['on']:
            ga, gs = (cur['ad'] - prev['ad']) / prev['ad'] * 100, (cur['on'] - prev['on']) / prev['on'] * 100
            b = 'Ads grew faster than sales.' if ga > gs + 1 else ('Sales grew faster than ads.' if gs > ga + 1 else 'Ads and sales moved together.')
            F.append({'b': b, 't': f'Ad spend {updown(cur["ad"], prev["ad"])} to {g0(cur["ad"])} while online sales {updown(cur["on"], prev["on"])}. Each £1 of ads came with {g2(spa)} of online sales' + (f', {"up" if spa > spp else "down"} from {g2(spp)}.' if spp else '.')})
            (N if ga > gs + 1 else W).append({'b': b[:-1], 't': f'Spend {ga:+.0f}%, online sales {gs:+.0f}%. {g2(spa)} back per £1' + (f', was {g2(spp)}.' if spp else '.')})
        elif cur['ad']:
            F.append({'b': f'{g0(cur["ad"])} spent on ads.', 't': f'Each £1 of ads came with {g2(spa)} of online sales.'})
        big = [x for x in ads if x['_s'] >= 30]
        if big:
            best = max(big, key=lambda x: x['_r']); worst = min(big, key=lambda x: x['_r'])
            rest = [x['_r'] for x in big if x is not best]
            F.append({'b': f'{best["name"]} has the highest return.', 't': f'{best["ret"]} on {g0(best["_s"])} of spend, by Meta\'s count.' + (f' The other ads sit between {min(rest):.1f}× and {max(rest):.1f}×.' if len(rest) > 1 else '')})
            W.append({'b': f'{best["name"]} is the best ad running', 't': f'{g0(best["_s"])} spent, {plural(best["_p"], "purchase")}, {g0(best["_v"])} of sales: {best["_r"]:.1f}× in {plural(best["_days"], "day")}.'})
            if worst is not best: N.append({'b': f'{worst["name"]} has the lowest return', 't': f'{g0(worst["_s"])} spent, {plural(worst["_p"], "purchase")}, {g0(worst["_v"])} of sales: {worst["_r"]:.1f}×.'})
            for x in big:
                if x['_pr'] is None or x is best or x is worst: continue
                if x['_r'] < x['_pr'] * 0.75: N.append({'b': f'{x["name"]} has faded', 't': f'Return fell from {x["_pr"]:.1f}× to {x["_r"]:.1f}× while its spend went from {g0(x["_ps"])} to {g0(x["_s"])}.'})
                elif x['_r'] > x['_pr'] * 1.25: W.append({'b': f'{x["name"]} improved', 't': f'Return rose from {x["_pr"]:.1f}× to {x["_r"]:.1f}× on {g0(x["_s"])} of spend.'})
        zero = [x for x in ads if x['_s'] >= 30 and x['_p'] == 0]
        if zero: N.append({'b': f'{plural(len(zero), "ad")} spent with no purchase', 't': ', '.join(f'{x["name"]} ({g0(x["_s"])})' for x in zero) + '.'})
        if has and vd['ok'] and vp['ok'] and vd['f'][0] and vp['f'][0]:
            c, p = vd['f'][3] / vd['f'][0] * 100, vp['f'][3] / vp['f'][0] * 100
            if abs(c - p) >= 0.1: (W if c > p else N).append({'b': 'More visitors are buying' if c > p else 'Fewer visitors are buying', 't': f'{c:.1f}% of shop visits ended in a purchase, {"up" if c > p else "down"} from {p:.1f}% (whole shop).'})
        if has and prev['ono'] and cur['ono'] != prev['ono']:
            p = (cur['ono'] - prev['ono']) / prev['ono'] * 100
            (W if p > 0 else N).append({'b': f'Online orders {"up" if p > 0 else "down"} {abs(p):.0f}%', 't': f'{n0(cur["ono"])} orders against {n0(prev["ono"])}.'})
        if has and aov and prev['ono']:
            pa = prev['on'] / prev['ono']
            if abs(aov - pa) >= 0.5: (W if aov > pa else N).append({'b': 'Order value rose' if aov > pa else 'Order value slipped', 't': f'Average online order {g2(aov)}, was {g2(pa)}.'})
        if has and sd['n'] and sp['n']:
            c, p = sd['ret'] / sd['n'] * 100, sp['ret'] / sp['n'] * 100
            if abs(c - p) >= 2: (W if c > p else N).append({'b': 'More buyers came back' if c > p else 'Fewer buyers came back', 't': f'{c:.0f}% of online orders were from returning buyers, was {p:.0f}%.'})
        if has and prev['re'] and abs(cur['re'] - prev['re']) >= 1:
            (W if cur['re'] > prev['re'] else N).append({'b': f'Restaurant sales {"up" if cur["re"] > prev["re"] else "down"}', 't': f'{g0(cur["re"])} at the tills on {plural(cur["reu"], "ramen")}, was {g0(prev["re"])}.'})
        if kd['zero']: N.append({'b': f'{plural(kd["zero"], "ramen")} rung through at £0.00', 't': f'{pc(kd["zero"], kd["units"])} of the {n0(kd["units"])} ramens rung through restaurant tills took no money.'})
        for f, w, d in self.stock_flags(): N.append({'b': f'{f} {w}', 't': d})
        return {'findings': F[:4], 'working': W[:5], 'notWorking': N[:6]}

    # ----- stock -----
    def factory_counts(self):
        """The "Frozen ramen factory count" form (21 Dec 2026, Michael): one row per count, newest last.
        Columns: timestamp, date counted, counted by, Hell, Black Garlic, Tori Paitan, Laksa, Vegan (portions)."""
        rows = ((self.rtg or {}).get('tabs') or {}).get('factory') or []
        out = []
        for i, r in enumerate(rows[1:]):
            r = list(r) + [''] * 8
            d = uk(r[1]) or uk(r[0])
            if not d or d > self.today or all(blank(x) for x in r[3:8]): continue
            out.append({'d': d, 'i': i, 'by': str(r[2] or '').strip(), 'Hell Ramen': num(r[3]), 'Black Garlic Tonkotsu': num(r[4]), 'Tori Paitan': num(r[5]),
                        'Chicken Laksa': num(r[6]), 'Vegan Ramen': num(r[7])})
        return sorted(out, key=lambda x: (x['d'], x['i']))

    def stock(self):
        """Warehouse: VDepot weekly count on Matt's RTG KPI sheet (tab vdepot). Factory: the factory count form (21 Dec 2026).
        Matt's Input tab "Stock Level" is no longer read as factory stock: it is not a factory count (Michael, 21 Dec)."""
        tabs = (self.rtg or {}).get('tabs') or {}
        vd = [r for r in (tabs.get('vdepot') or [])[1:] if r and uk(r[0])]
        out = {uk(r[0]): r for r in (tabs.get('output') or [])[1:] if r and uk(r[0])}
        fc = self.factory_counts()
        form = (self.cfg.get('stock') or {}).get('factory_form', '')
        l4a, l4b = monday(self.today) - 28 * DAY, monday(self.today) - DAY
        sd = self.shop_detail(l4a, l4b)
        lw = self.agg(monday(self.today) - 7 * DAY, monday(self.today) - DAY)
        last = fc[-1] if fc else None
        flavs = FLAVS + (['Vegan Ramen'] if last and last['Vegan Ramen'] > 0 else [])
        wk = {f: sd['flav'].get(f, 0) / 4 for f in flavs}
        wh = {f: 0 for f in flavs}; fa = {f: 0 for f in flavs}; wdate = fdate = None; boxes = None
        if vd:
            r = list(vd[-1]) + [''] * 8; wdate = uk(r[0])
            wh.update({'Hell Ramen': num(r[1]), 'Black Garlic Tonkotsu': num(r[2]), 'Tori Paitan': num(r[3]), 'Chicken Laksa': num(r[7])}); boxes = num(r[4])
        if last:
            fdate = last['d']; fa = {f: last[f] for f in flavs}
        fold = bool(fdate and (self.today - fdate).days > 14)
        W, Fc = sum(wh.values()), sum(fa.values()); use = sum(wk.values())
        self._stock = dict(wh=wh, fa=fa, wk=wk, wdate=wdate, fdate=fdate, flavs=flavs, fold=fold)
        rows = []
        for f in flavs:
            t = wh[f] + fa[f]; wl = t / wk[f] if wk[f] else None
            if not fdate: st = badge('NO FACTORY COUNT', 'grey')
            else: st = badge('OUT', 'red') if t == 0 else badge('LOW', 'red') if (wl is not None and wl < 2) else badge('MOVE STOCK', 'amber') if (wk[f] and wh[f] < wk[f] and fa[f] > 0) else badge('OK', 'green')
            rows.append({'name': f, 'wh': n0(wh[f]), 'fa': n0(fa[f]) if fdate else 'Not counted', 'tot': n0(t), 'wk': n0(wk[f]), 'left': f'{wl:.1f}' if (wl is not None and fdate) else '', 'st': st})
        tgt = (self.cfg.get('stock') or {}).get('target', 400)
        cover = (W + Fc) / use if (use and fdate) else None
        if fdate: fcard = {'label': 'In the factory', 'b': badge('OLD COUNT', 'amber') if fold else badge('UNDER TARGET', 'amber') if Fc < tgt else badge('OK', 'green'), 'value': n0(Fc), 'unit': 'portions',
                           'l1': f'Factory count of {dl(fdate)}' + (f' by {last["by"]}' if last['by'] else ''), 'l2': f'Target {n0(tgt)} in stock'}
        else: fcard = {'label': 'In the factory', 'b': badge('NOT COUNTED', 'grey'), 'value': 'Not counted', 'unit': '', 'l1': 'No factory count yet', 'l2': 'Fill in the factory count form every Monday'}
        s = {'has': bool(vd or fc),
             'cards': [
                 {'label': 'In the warehouse', 'b': badge('LOW', 'red') if (use and W < 2 * use) else badge('OK', 'green'), 'value': n0(W), 'unit': 'portions', 'l1': f'VDepot, counted {dl(wdate)}' if wdate else 'No count yet',
                  'l2': ', '.join(f'{f.replace(" Tonkotsu", "").replace(" Ramen", "").replace("Chicken ", "")} {n0(wh[f])}' for f in sorted(FLAVS, key=lambda x: wh[x])[:2])},
                 fcard,
                 {'label': 'Total in hand', 'b': (badge('TIGHT', 'amber') if (cover is not None and cover < 4) else badge('OK', 'green')) if fdate else badge('WAREHOUSE ONLY', 'grey'), 'value': n0(W + Fc), 'unit': 'portions',
                  'l1': f'Online is using about {n0(use)} a week', 'l2': f'About {cover:.0f} weeks of cover' if cover is not None else ('Factory not counted, so cover is not worked out' if not fdate else '')},
                 {'label': 'Delivery boxes', 'b': badge('LOW', 'red') if (boxes is not None and lw['ono'] and boxes < 2 * lw['ono']) else badge('OK', 'green'), 'value': n0(boxes or 0), 'unit': 'boxes',
                  'l1': f'{n0(lw["ono"])} online orders last week', 'l2': (f'About {boxes / lw["ono"]:.1f} weeks of boxes' if (boxes is not None and lw['ono']) else '')}],
             'rows': rows, 'foot': {'wh': n0(W), 'fa': n0(Fc) if fdate else 'Not counted', 'tot': n0(W + Fc), 'wk': n0(use), 'left': f'{cover:.1f}' if cover is not None else ''},
             'tableNote': f'Portions. Weekly sales are the online average of the last 4 full weeks ({rl(l4a, l4b)}). Weeks left use warehouse plus factory.',
             'foot2': (f'Warehouse is the VDepot count of {dl(wdate)}. ' if wdate else '') +
                      (f'Factory is the factory count form of {dl(fdate)}' + (', more than two weeks old' if fold else '') + '. ' if fdate else 'Factory: no count on the factory count form yet. ') +
                      'Restaurant and B2B demand is on top of the online figure. Stock is a count on a day, so the view picked above does not change this page.',
             'form': form, 'fold': fold, 'fdate': fdate.isoformat() if fdate else None, 'wdate': wdate.isoformat() if wdate else None,
             'factory': [{'k': dl(x['d']), 'v': round(sum(x[f] for f in FLAVS + ['Vegan Ramen']))} for x in fc[-13:]], 'target': tgt,
             'toMake': (lambda r: f'The sheet asks for {n0(num(r[7]))} to be made in the week of {dl(monday(fdate))}.' if r and len(r) > 7 and num(r[7]) > 0 else '')(out.get(monday(fdate))) if fdate else '',
             'wh': [{'k': dl(uk(r[0])), 'bg': n0(num((list(r) + [''] * 8)[2])), 'hell': n0(num(r[1])), 'tori': n0(num((list(r) + [''] * 8)[3])), 'laksa': n0(num((list(r) + [''] * 8)[7])), 'box': n0(num((list(r) + [''] * 8)[4]))} for r in reversed(vd[-6:])],
             'ice': (lambda r: f'Ice packs are not being counted: the sheet shows {n0(num(r[5]))}.' if len(r) > 5 and num(r[5]) < 0 else '')(vd[-1]) if vd else ''}
        fl = self.stock_flags()
        s['alert'] = {'b': ' and '.join(f for f, w, d in fl) + (' is ' if len(fl) == 1 else ' are ') + ('out of stock.' if all(w == 'is out of stock' for f, w, d in fl) else 'running low.'), 't': ' '.join(d for f, w, d in fl)} if fl else None
        s['badge'] = str(sum(1 for r in rows if r['st']['t'] not in ('OK', 'NO FACTORY COUNT'))) if rows else ''
        s['flags'] = [{'flavour': f, 'what': w, 'detail': d} for f, w, d in fl]
        return s

    def stock_flags(self):
        """Low stock: under 2 weeks of cover, warehouse plus factory, at the online rate of the last 4 full weeks (Michael, 21 Dec:
        same rule as the LOW badge). Only when both counts exist, so a missing factory count never reads as out of stock."""
        st = getattr(self, '_stock', None)
        if not st or not (st['wdate'] and st['fdate']): return []
        o = []
        for f in st['flavs']:
            t = st['wh'][f] + st['fa'][f]; wk = st['wk'][f]
            where = f'{n0(st["wh"][f])} at the warehouse on {dl(st["wdate"])}, {n0(st["fa"][f])} at the factory on {dl(st["fdate"])}.'
            if t == 0: o.append((f, 'is out of stock', f'{f}: {where} Online sold about {n0(wk)} a week over the last 4 weeks.'))
            elif wk and t / wk < 2: o.append((f, 'is running low', f'{f}: {where} About {t / wk:.1f} weeks left at {n0(wk)} a week.'))
        return o

    # ----- profitability -----
    def profit_col(self, a, b, partial=False):
        t = self.agg(a, b)
        costs = [r for w, r in self.weeks.items() if a <= w <= b]
        cogs, lab, var = (sum(r[k] for r in costs) for k in ('cogs', 'labour', 'var'))
        ws = [w for w in self.weeks if a <= w <= b and w <= self.asof]
        costs_in = bool(ws) and all(self.weeks[w]['costs_in'] for w in ws)
        var_in = bool(ws) and all(self.weeks[w]['var_in'] for w in ws)
        ram = t['onp'] + t['reu']
        profit = t['tot'] - cogs - lab - var - t['ad']
        per = dict(s=(t['on'] + t['re']) / ram, v=var / ram, a=t['ad'] / ram) if ram else None
        b2b_in = all(self.weeks.get(w, {}).get('b2b_in') for w in ws) if ws else False
        return dict(t, b2b_in=b2b_in, cogs=cogs, lab=lab, var=var, profit=profit, margin=(profit / t['tot'] * 100 if t['tot'] else None), ram=ram, per=per, star=not (costs_in and var_in) or self.meta_first is None, costs_in=costs_in, var_in=var_in,
                    partial=partial, a=a, b=b)

    def profit_view(self, cols, unit, title, note, total_label):
        """cols: [(key, label, sub, a, b, partial)]"""
        C = [self.profit_col(a, b, p) for k, l, s, a, b, p in cols]
        heads = [{'k': k, 'label': l, 'sub': s} for k, l, s, a, b, p in cols]
        def row(name, f, fmt, hint='', bold=False, good_up=True, tot=None, star=False, nin=None, delta=True):
            cells = []
            for i, c in enumerate(C):
                if nin and nin(c):
                    cells.append({'v': 'not in', 'd': '', 'dc': GREY, 'fs': '12px', 'c': '#64748B'}); continue
                x = f(c); px = f(C[i - 1]) if i and not (nin and nin(C[i - 1])) else None
                d, dc = ('', GREY)
                if delta and x is not None and px is not None and i and abs(x - px) > 1e-9: d, dc = chg(x, px, good_up=good_up) if (px and px > 0) else ('', GREY)
                cells.append({'v': ('' if x is None else fmt(x)) + ('*' if (star and c['star'] and x is not None) else ''), 'd': d, 'dc': dc, 'fs': '13px', 'c': '#0F172A' if (x is None or x >= 0) else RED})
            tv = tot(C) if tot else None
            return {'name': name, 'hint': hint, 'fw': 700 if bold else 500, 'bg': '#FAF7F3' if bold else '#FFFFFF', 'cells': cells, 'total': {'v': '' if tv is None else fmt(tv), 'd': '', 'dc': GREY}}
        S = lambda k: (lambda cs: sum(c[k] for c in cs))
        raw = [row('Online', lambda c: c['on'], g0, tot=S('on')), row('Restaurants', lambda c: c['re'], g0, tot=S('re')), row('B2B and other', lambda c: c['b2'], g0, tot=S('b2'), nin=lambda c: c['partial'] and not c['b2b_in']),
               row('Total sales', lambda c: c['tot'], g0, bold=True, tot=S('tot')), row('Ramens sold', lambda c: c['ram'], n0, hint='online and restaurants', tot=S('ram')),
               row('Food cost', lambda c: c['cogs'], g0, good_up=None, tot=S('cogs'), nin=lambda c: not c['costs_in']), row('Labour', lambda c: c['lab'], g0, good_up=None, tot=S('lab'), nin=lambda c: not c['costs_in']),
               row('Variables', lambda c: c['var'], g0, good_up=None, tot=S('var'), nin=lambda c: not c['var_in']),
               row('Ads', lambda c: c['ad'], g0, good_up=None, tot=S('ad')), row('Profit after ads', lambda c: c['profit'], g0, bold=True, tot=S('profit'), star=True),
               row('Margin', lambda c: c['margin'], lambda x: f'{x:.0f}%', tot=lambda cs: (sum(c['profit'] for c in cs) / sum(c['tot'] for c in cs) * 100 if sum(c['tot'] for c in cs) else None), star=True, delta=False)]
        pr = lambda k: (lambda c: c['per'][k] if c['per'] else None)
        # Food cost, Labour and Profit per ramen are added on the page: Matt's costing per ramen is in static.json
        per = [row('Sales', pr('s'), g2), row('Variables', pr('v'), g2, good_up=None, nin=lambda c: not c['var_in']), row('Ads', pr('a'), g2, good_up=None)]
        pern = [([round(c['per']['s'], 4), round(c['per']['v'], 4), round(c['per']['a'], 4)] if c['per'] else None) for c in C]
        panels = {}
        for i, ((k, l, s, a, b, p), c) in enumerate(zip(cols, C)):
            q = C[i - 1] if i else None
            st = '*' if c['star'] else ''
            diff = c['profit'] - q['profit'] if q else None
            cards = [{'label': 'Sales', 'value': g0(c['tot']), 'd': chg(c['tot'], q['tot'])[0] if q else '', 'dc': chg(c['tot'], q['tot'])[1] if q else GREY, 'sub': f'was {g0(q["tot"])}' if q else ''},
                     {'label': 'Margin', 'value': (f'{c["margin"]:.0f}%' + st) if c['margin'] is not None else 'No sales', 'd': '', 'dc': GREY, 'sub': f'was {q["margin"]:.0f}%' if q and q['margin'] is not None else ''},
                     {'label': 'Profit per ramen sold', 'value': 'No ramens', 'd': '', 'dc': GREY, 'sub': f'{n0(c["ram"])} ramens, B2B left out', 'st': st, 'i': i},
                     {'label': 'Ads as a share of sales', 'value': pc(c['ad'], c['tot']) or 'No sales', 'd': '', 'dc': GREY, 'sub': '. '.join(x for x in [f'{g0(c["ad"])} of ads', (f'Was {pc(q["ad"], q["tot"])}' if q and q['tot'] else '')] if x)}]
            bar = []
            if c['tot'] > 0 and c['profit'] >= 0:
                for nm, val, col in (('Food cost', c['cogs'], '#1E293B'), ('Labour', c['lab'], '#64748B'), ('Variables', c['var'], '#F7B58F'), ('Ads', c['ad'], '#0E7490'), ('Profit', c['profit'], '#E94E1B')):
                    bar.append({'name': nm, 'w': f'{val / c["tot"] * 100:.1f}%', 'p': f'{val / c["tot"] * 100:.0f}p', 'v': g0(val) + (' (not in yet)' if nm == 'Variables' and not c['var_in'] else ''), 'c': col})
            facts = [f'Orders: {n0(c["ono"])} online, {n0(c["reu"])} ramens in restaurants, {n0(c["b2o"])} B2B.']
            if c['partial']: facts.append(f'{unit.capitalize()} so far, to {dl(self.asof)}.')
            if self.meta_first is None: facts.append('* Meta ad spend is not in yet, so ads read low and profit reads high.')
            if not c['costs_in']: facts.append(f"* Matt's costs are not on the sheet yet for this {unit}, so profit reads high until they are in.")
            elif not c['var_in']: facts.append(f"* Variables are not on Matt's sheet yet for this {unit}, so profit reads high until they are in.")
            if c['tot'] > 0 and c['profit'] < 0: facts.append('Costs were higher than sales: the factory made stock that sold in later weeks.')
            panels[k] = {'title': (f'Week of {l}' if unit == 'week' else l) + (' (so far)' if c['partial'] else ''), 'sub': f'Change on the {unit} before', 'profit': g0(c['profit']) + st,
                         'pd': (f'{"up" if diff >= 0 else "down"} {g0(abs(diff))}' if diff is not None else ''), 'pdc': (LGREEN if diff >= 0 else LRED) if diff is not None else LGREY,
                         'pwas': f'was {g0(q["profit"])}' if q else '', 'cards': cards, 'bar': bar, 'hasBar': bool(bar), 'facts': facts, 'from': a.isoformat(), 'to': b.isoformat()}
        return {'heads': heads, 'raw': raw, 'per': per, 'hasPer': True, 'perH': 'Per ramen sold, online and restaurants', 'total': total_label, 'title': title, 'note': note, 'panels': panels, 'unit': unit, 'pern': pern}

    def profit(self, views):
        cm = monday(self.today)
        wcols = []
        for i in range(7, -1, -1):
            w = cm - 7 * i * DAY
            if w > self.asof: continue
            wcols.append((w.isoformat(), dl(w), 'so far' if w == cm else '', w, min(w + 6 * DAY, self.asof), w == cm))
        mcols = []
        start = self.sheet_first or self.first
        y, m = start.year, start.month
        while (y, m) <= (self.asof.year, self.asof.month):
            a = datetime.date(y, m, 1); b = datetime.date(y + (m == 12), m % 12 + 1, 1) - DAY
            part = b > self.asof
            mcols.append((f'{y}-{m:02d}', MONTHS[m - 1] + (f' {y}' if y != self.asof.year else ''), 'so far' if part else '', a, min(b, self.asof), part))
            y, m = y + (m == 12), m % 12 + 1
        mcols = mcols[-12:]
        P = {'views': {
            'wk': self.profit_view(wcols, 'week', 'Week by week', "Sales match the Overview. Costs are Matt's raw weekly figures, in the week the factory made the stock.", f'{len(wcols)} weeks'),
            'mon': self.profit_view(mcols, 'month', 'Month by month', "Calendar months. Costs are Matt's raw weekly figures, in the month the factory made the stock: a month takes the weeks that start in it.", f'{len(mcols)} months')},
            'map': {}}
        wk = {c[0] for c in wcols}; mk = {c[0] for c in mcols}
        last_w = wcols[-2][0] if len(wcols) > 1 else wcols[-1][0]
        for v in views:
            k = v['k']
            if k == 'cur': P['map'][k] = ['wk', wcols[-1][0]]
            elif k == 'wb': P['map'][k] = ['wk', wcols[-3][0] if len(wcols) > 2 else last_w]
            elif k in ('lw', 'l4w'): P['map'][k] = ['wk', last_w]
            elif k.startswith('m') and k[1:] in mk: P['map'][k] = ['mon', k[1:]]
            else: P['map'][k] = ['mon', mcols[-1][0]]
        return P

    # ----- tasks -----
    def tasks(self):
        out = {}
        pj = (self.asana or {}).get('projects') or {}
        cut = self.today - 45 * DAY
        for key, p in pj.items():
            rows, st = [], dict(total=0, done=0, overdue=0, nodate=0, soon=0)
            for t in p.get('tasks') or []:
                st['total'] += 1
                due = D(t['d']) if t.get('d') else None
                if t['c']:
                    st['done'] += 1
                    if not t.get('ca') or D(t['ca']) < cut: continue
                    status, col, order = 'DONE', 'green', (3, t.get('ca') or '')
                elif due and due < self.today: status, col, order = 'OVERDUE', 'red', (0, t['d']); st['overdue'] += 1
                elif due and due <= self.today + 7 * DAY: status, col, order = 'DUE SOON', 'amber', (1, t['d']); st['soon'] += 1
                elif due: status, col, order = 'OPEN', 'grey', (1, t['d'])
                else: status, col, order = 'NO DATE', 'grey', (2, t['n']); st['nodate'] += 1
                o = (t.get('o') or '').split(' ')[0]
                if '@' in o: o = o.split('@')[0].split('.')[0].capitalize()
                rows.append({'name': t['n'], 'url': t.get('u') or p['url'], 'owner': o or 'Nobody', 'section': t.get('s') or '', 'due': dl(due) if due else 'No date', 'done': bool(t['c']), 'status': status,
                             'bg': BADGE[col][0], 'fg': BADGE[col][1], '_o': order})
            rows.sort(key=lambda r: (r['_o'][0], r['_o'][1] if r['_o'][0] != 3 else ''), reverse=False)
            done_rows = sorted([r for r in rows if r['done']], key=lambda r: r['_o'][1], reverse=True)
            rows = [r for r in rows if not r['done']] + done_rows
            for r in rows: r.pop('_o')
            n_open = st['total'] - st['done']
            out[key] = {'name': p['name'], 'who': p['who'], 'url': p['url'], 'tasks': rows,
                        'stats': {'open': str(n_open), 'total': str(st['total']), 'done': str(st['done']), 'donePct': pc(st['done'], st['total']) or '0%', 'overdue': str(st['overdue']), 'nodate': str(st['nodate'])},
                        'doneNote': f'Done list shows the {len(done_rows)} finished since {dl(cut)}, of {st["done"]} in total.'}
        return {'has': bool(out), 'proj': out, 'pulled': (self.asana or {}).get('pulled', '')}

    def targets(self, lw, l4w, lastmonth):
        """Where we are now, as numbers. The targets themselves are private (static.json) and are set against these on the page."""
        n = lw['_n']
        c = self.profit_col(monday(self.today) - 28 * DAY, monday(self.today) - DAY)
        u = (lastmonth['_n']['cur']['onp'] + lastmonth['_n']['cur']['reu']) if lastmonth else None
        return {'orders_week': n['cur']['ono'], 'units_month': u, 'units_label': lastmonth['short'] if lastmonth else '', 'ad_return': round(n['ret'], 2) if n['ret'] else None,
                'conversion': round(n['conv'], 2) if n['conv'] else None, 'margin4': (f'{c["margin"]:.0f}%' + ('*' if c['star'] else '')) if c['margin'] is not None else None}

    def events(self):
        """Ads going live and stopping, read off the Meta feed. Hand kept events are added on the page from static.json."""
        ev = []
        per = {}
        for x in self.ads:
            e = per.setdefault(x[3], dict(spend=0.0, first=None, last=None))
            e['spend'] += x[4]
            if x[4] > 0: e['first'] = e['first'] or x[0]; e['last'] = x[0]
        for raw, e in per.items():
            if e['spend'] < 30 or not e['first']: continue
            nm = ad_name(raw, self.alias)
            if e['first'] > self.meta_first: ev.append({'d': e['first'].isoformat(), 't': f'{nm} ad live'})
            if e['last'] < self.meta_last - 2 * DAY: ev.append({'d': (e['last'] + DAY).isoformat(), 't': f'{nm} ad stopped'})
        return sorted(ev, key=lambda x: x['d'])

    # ----- everything -----
    def run(self):
        t, asof = self.today, self.asof
        cm = monday(t)
        wdl = WDL[asof.weekday()]
        stock = self.stock()      # first: the views quote the stock flags
        V = []
        if asof >= cm: V.append(self.view('cur', 'Current week', f'w/c {dl(cm)}, to {WD[asof.weekday()]}', cm, asof, cm - 7 * DAY, asof - 7 * DAY, 'daily', 'this week so far', f' by {wdl} last week'))
        else: V.append(self.view('cur', 'Current week', f'w/c {dl(cm)}, no full day yet', cm, cm - DAY, None, None, 'daily', 'this week so far'))
        V.append(self.view('lw', 'Last week', f'w/c {dl(cm - 7 * DAY)}', cm - 7 * DAY, cm - DAY, cm - 14 * DAY, cm - 8 * DAY, 'daily', 'last week'))
        V.append(self.view('wb', 'Week before', f'w/c {dl(cm - 14 * DAY)}', cm - 14 * DAY, cm - 8 * DAY, cm - 21 * DAY, cm - 15 * DAY, 'daily', f'the week of {dl(cm - 14 * DAY)}'))
        V.append(self.view('l4w', 'Last 4 weeks', f'{rl(cm - 28 * DAY, cm - DAY)}', cm - 28 * DAY, cm - DAY, cm - 56 * DAY, cm - 29 * DAY, 'daily', 'the last 4 weeks'))
        months = []
        y, m = t.year, t.month
        while True:
            y, m = (y - 1, 12) if m == 1 else (y, m - 1)
            a = datetime.date(y, m, 1); b = datetime.date(y + (m == 12), m % 12 + 1, 1) - DAY
            if b < self.first: break
            py, pm = (y - 1, 12) if m == 1 else (y, m - 1)
            pa = datetime.date(py, pm, 1)
            mv = self.view(f'm{y}-{m:02d}', f'{MONTHS[m - 1]} {y}', 'full month', a, b, pa, a - DAY, 'weekly', MONTHS[m - 1])
            months.append(mv); V.append(mv)
        V.append(self.view('ytd', 'Year to date', f'from 1 Jan {asof.year}', datetime.date(asof.year, 1, 1), asof, None, None, 'monthly', 'this year'))
        V.append(self.view('all', 'All time', f'from {dly(self.first)}', self.first, asof, None, None, 'monthly', 'all time'))
        lw = next(v for v in V if v['k'] == 'lw'); l4 = next(v for v in V if v['k'] == 'l4w')
        targets = self.targets(lw, l4, months[0] if months else None)
        prof = self.profit(V)
        for v in V:
            v.update(v.pop('auto')); v.pop('_n')
        fresh = []
        def chip(name, last, auto=True, note='', word='to '):
            ok = last is not None and last >= asof - (0 if auto else 13) * DAY
            fresh.append({'t': f'{name}: ' + (f'{word}{dl(last)}' if last else 'waiting for the first pull') + note, 'c': GREEN if ok else '#B45309'})
        chip('Shopify', max((x['d'] for x in self.orders), default=None))
        chip('Restaurants (Kobas tills)', self.kto)
        if self.meta_first is None: fresh.append({'t': 'Meta ads: waiting for the Windsor key in GitHub', 'c': '#B45309'})
        else: chip('Meta ads', self.meta_last, note='' if (self.meta or {}).get('auto') else ', daily pull not on yet')
        wk = [w for w, r in self.weeks.items() if r['b2b_in'] and w <= asof and (r['o_shop'] or r['o_sites'] or r['o_other'] or r['s_other'])]
        chip("B2B, costs, stock (Matt's sheet)", max(wk) if wk else None, auto=False, word='week of ')
        return {'schema': 1, 'generated_at': datetime.datetime.now(UK).strftime('%Y-%m-%d %H:%M'), 'stamp': datetime.datetime.now(UK).strftime('%-d %b %Y, %H:%M') + ' UK', 'asof': asof.isoformat(),
                'pills': [{'k': v['k'], 'label': v['label'], 'sub': v['sub']} for v in V], 'views': [v['k'] for v in V], 'v': {v['k']: v for v in V},
                'stock': stock, 'tasks': self.tasks(), 'now': targets, 'profit': prof, 'events': self.events(), 'fresh': fresh, 'adWeeks': self.ad_weeks()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--today'); ap.add_argument('--plain', help='also write the data in the clear to this path (tests only, never commit it)')
    a = ap.parse_args()
    today = D(a.today) if a.today else datetime.datetime.now(UK).date()
    feeds, status = {}, {}
    for k in FEEDS:
        feeds[k] = fz_crypt.load(os.path.join(HERE, k + '.json'))
        status[k] = {'in': feeds[k] is not None, 'at': (feeds[k] or {}).get('generated_at') or (feeds[k] or {}).get('pulled')}
        plain = os.path.join(HERE, k + '.json')      # a plain copy left from before the tab went private: lock it away
        if feeds[k] is not None and os.path.exists(plain) and os.environ.get('FROZEN_STATE_SECRET', '').strip(): fz_crypt.save(plain, feeds[k])
    cfg = json.load(open(os.path.join(HERE, 'config.json'), encoding='utf-8'))
    B = Build(today, feeds, cfg)
    data = B.run()
    # 21 Dec 2026 (Michael): no password on the tab, so Matt can open it from the Hub link. The data is published in the clear.
    out = os.path.join(HERE, 'data.json'); json.dump(data, open(out + '.tmp', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':')); os.replace(out + '.tmp', out)
    if a.plain: json.dump(data, open(a.plain, 'w'), ensure_ascii=False)
    # status.json is public on purpose: no figures, only whether each feed arrived, so a broken run can be seen from outside
    json.dump({'ok': True, 'built': data['generated_at'], 'asof': data['asof'], 'views': len(data['views']), 'feeds': status}, open(os.path.join(HERE, 'status.json'), 'w'), indent=1)
    print(f'### Frozen ramen tab built {data["generated_at"]} UK: {len(data["views"])} views, to {data["asof"]}')
    for k, s in status.items(): print(f'- {k}: {"in" if s["in"] else "MISSING"} ({s["at"]})')


if __name__ == '__main__':
    try: main()
    except Exception as e:
        import traceback
        tb = traceback.format_exc()
        json.dump({'ok': False, 'at': datetime.datetime.now(UK).strftime('%Y-%m-%d %H:%M'), 'error': f'{type(e).__name__}: {e}'[:600], 'where': tb.strip().split('\n')[-3][:300]}, open(os.path.join(HERE, 'status.json'), 'w'), indent=1)
        raise
