"""SPH tab feed for the AM Control Centre (02/12/2026, Michael): data/sph/sph.json.

Reads only files already in the repo, no network:
  data/all_sites_wc_*.json         closed weeks: SPH (covers weighted avg spend) and covers per site
  data/kobas/wc_<this Monday>.json the week in progress, day by day (sit in gross / covers, the same SPH basis)
  data/upsell/days/*.json          upsell units, ramen bills and server initials per finished day (site_cc/live/archive_upsell.py)
  site_cc/sites.json               site names and clusters
  site_cc/data/<site>/ly.json      last year's daily cash up (sales, covers, delivery), for the year on year comparison

Rulings (Michael, 02/12/2026): SPH target is 23.50 now (OKR), then 25.50 (Apr 2027), then 28 (Jul 2027; ruled 03/12/2026, was 25 then 30). Sites run week on week, month on month and
over the last 13 weeks. A week belongs to the month its Monday falls in (same rule as the period view). Corporate sites only.
Usage: build_sph.py --root OPS_ROOT
"""
import argparse, datetime, glob, json, os, re

TARGET = {'now': 23.5, 'ladder': [23.5, 25.5, 28.0]}   # 09/12/2026, Michael: 2027 OKR steps are 23.50 Jan, 25.50 Apr, 28.00 Jul (was 25, 30)
KEEP_WEEKS = 26          # 13 shown, the rest so month on month always has two full months
UPS_WEEKS = 27         # last 13 + previous 13 + the week in progress
UK = ('still', 'spark', 'eda', 'kim')


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--root', required=True)
    ap.add_argument('--franchise', action='store_true')      # 14/12/2026 (Michael: SPH tab on MAF4): the same feed for franchise sites with sph_tab in sites.json -> data/sph/sph_f.json, from data/upsell/fdays and names_f.json. The corporate feed never carries a franchise.
    A = ap.parse_args(); R = A.root; F = A.franchise
    SJ = json.load(open(os.path.join(R, 'site_cc', 'sites.json')))
    meta = {c: v for c, v in SJ['sites'].items() if (v.get('franchise') and v.get('sph_tab') if F else not v.get('franchise'))}
    files = sorted(glob.glob(os.path.join(R, 'data', 'all_sites_wc_*.json')))[-KEEP_WEEKS:]
    weeks = [re.search(r'(\d{4}-\d{2}-\d{2})', os.path.basename(f)).group(1) for f in files]
    sph = {}; cov = {}; info = {}
    for wc, f in zip(weeks, files):
        for c, s in (json.load(open(f)).get('sites') or {}).items():
            if not isinstance(s, dict) or (s.get('franchise') and not F) or c not in meta: continue
            k = s.get('kpis') or {}; v = (k.get('sph') or {}).get('actual'); n = (k.get('covers') or {}).get('actual')
            if isinstance(v, (int, float)) and v > 0 and isinstance(n, (int, float)) and n > 0:
                sph.setdefault(c, {})[wc] = round(float(v), 2); cov.setdefault(c, {})[wc] = int(n)
            info[c] = {'cluster': s.get('cluster') or meta[c].get('cluster')}
    if F:      # weeks before the AM Control Centre carried the site (MAF4: before w/c 09/11/2026) come from the franchise KPI sheet feed (Matt's sheet, site_cc/data/<site>/weekly.json: covers, SPH)
        for c in meta:
            try: WJ = json.load(open(os.path.join(R, 'site_cc', 'data', c, 'weekly.json')))
            except Exception: continue
            for r in WJ.get('main') or []:
                if r[0] in weeks and r[0] not in sph.get(c, {}) and isinstance(r[4], (int, float)) and r[4] > 0 and isinstance(r[3], (int, float)) and r[3] > 0:
                    sph.setdefault(c, {})[r[0]] = round(float(r[4]), 2); cov.setdefault(c, {})[r[0]] = int(r[3])
            info.setdefault(c, {'cluster': meta[c].get('cluster')})
    # week in progress from the nightly Kobas pull
    wtd = None
    kf = sorted(glob.glob(os.path.join(R, 'data', 'kobas', 'wc_*.json')))
    if kf:
        K = json.load(open(kf[-1])); wc = K.get('week_commencing')
        if wc and (not weeks or wc > weeks[-1]):
            S = {}; last = None
            for c, s in (K.get('sites') or {}).items():
                if c not in meta: continue
                g = n = 0.0; dn = 0
                for day, d in (s.get('days') or {}).items():
                    if d and d.get('covers') and d.get('sit_in_gross'):
                        g += d['sit_in_gross']; n += d['covers']; dn += 1; last = max(last or day, day)
                if n: S[c] = {'sph': round(g / n, 2), 'cov': int(n), 'days': dn}
            if S: wtd = {'wc': wc, 'through': last, 'sites': S}
    # 08/12/2026 (Michael: show the previous year in SPH too). Last year = the same weekdays 52 weeks earlier (364 days back,
    # the Site CC rule), sit in sales per cover from the cash up: site_cc/data/<site>/ly.json d[date] = [sales, covers, delivery],
    # sit in = sales less delivery. A closed week needs 6 or more of its 7 days cashed up last year, otherwise no figure.
    LYD = {}
    for c in meta:
        try: LYD[c] = json.load(open(os.path.join(R, 'site_cc', 'data', c, 'ly.json'))).get('d') or {}
        except Exception: LYD[c] = {}
    def ly_of(c, dates, need):
        g = n = 0.0; k = 0
        for iso in dates:
            r = LYD.get(c, {}).get((datetime.date.fromisoformat(iso) - datetime.timedelta(364)).isoformat())
            if r and r[1] and r[0] - (r[2] or 0) > 0: g += r[0] - (r[2] or 0); n += r[1]; k += 1
        return (round(g / n, 2), int(n)) if n and k >= need else (None, None)
    def wk_days(wc): return [(datetime.date.fromisoformat(wc) + datetime.timedelta(i)).isoformat() for i in range(7)]
    lys = {c: [ly_of(c, wk_days(w), 6) if w in sph.get(c, {}) else (None, None) for w in weeks] for c in meta}
    if wtd:
        K = json.load(open(kf[-1]))
        for c, v in wtd['sites'].items():
            dd = [day for day, d in ((K.get('sites') or {}).get(c, {}).get('days') or {}).items() if d and d.get('covers') and d.get('sit_in_gross')]
            v['ly'], v['lyc'] = ly_of(c, dd, len(dd))      # the same days of the week last year, all of them or no figure
    # 08/12/2026 (Michael: Site CC SPH tab, yesterday and the same day last year): SPH day by day for the last two Kobas weeks,
    # dsph[day][site] = [sph, covers, last year sph, last year covers] (same weekday 364 days back)
    dsph = {}
    for f in kf[-2:]:
        try: K2 = json.load(open(f))
        except Exception: continue
        for c, s2 in (K2.get('sites') or {}).items():
            if c not in meta: continue
            for day, d in (s2.get('days') or {}).items():
                if d and d.get('covers') and d.get('sit_in_gross'):
                    l, lc = ly_of(c, [day], 1); dsph.setdefault(day, {})[c] = [round(d['sit_in_gross'] / d['covers'], 2), int(d['covers']), l, lc]
    # upsell days
    days = {}
    for f in sorted(glob.glob(os.path.join(R, 'data', 'upsell', 'fdays' if F else 'days', '*.json'))):
        try: d = json.load(open(f)); days[d['day']] = d.get('sites') or {}
        except Exception: continue
    def monday(iso):
        x = datetime.date.fromisoformat(iso); return (x - datetime.timedelta(x.weekday())).isoformat()
    uw = {}; srv = {}
    for day, S in days.items():
        wc = monday(day)
        for c, v in S.items():
            if c not in meta: continue
            a = uw.setdefault(wc, {}).setdefault(c, {'c': 0, 'u': [0, 0, 0, 0, 0], 'b': 0, 'su': 0, 't': 0, 'rb': 0, 'bb': 0, 'd': 0, 'm': 0, 'pr': 0, 'mk': 0})
            # 14/12/2026 (Michael: main + sushi per cover): m = mains, pr = main + sushi pairs, mk = days of the week that carry them (the page shows the % only when mk == d)
            if 'm' in v: a['m'] += v.get('m', 0); a['pr'] += v.get('pr', 0); a['mk'] += 1
            a['c'] += v.get('c') or 0; a['b'] += v.get('b', 0); a['su'] += v.get('su', 0); a['t'] += v.get('t', 0); a['rb'] += v.get('rb', 0); a['bb'] += v.get('bb', 0); a['d'] += 1
            for i in range(min(5, len(v['u']))): a['u'][i] += v['u'][i]      # u[4] = miso soup, from 09/12/2026
            P = srv.setdefault(wc, {}).setdefault(c, {})
            for r in v.get('srv') or []:
                p = P.setdefault(r[0], [0] * 12)      # column 10 = miso soup, from 09/12/2026; columns 11 and 12 = mains and main + sushi pairs, from 14/12/2026
                for i in range(min(12, len(r) - 1)): p[i] += r[1 + i]
    uweeks = sorted(uw)[-UPS_WEEKS:]
    # 08/12/2026 (Michael: attach names to who sold what): initials -> first name + surname initial, from the upsell archive
    try: NM = json.load(open(os.path.join(R, 'data', 'upsell', 'names_f.json' if F else 'names.json')))
    except Exception: NM = {}
    qr = lambda n: 'QR code' if re.match(r'(CIC(\s*\d|$)|restaurant\b)', n.strip(), re.I) else n      # 08/12/2026 (Michael): CIC is QR code payments, not a person
    seen = {}
    for w in uweeks:
        for c, P in srv.get(w, {}).items(): seen.setdefault(c, set()).update(P)
    last_days = sorted(days)[-21:]      # this week, last week and the week before, day by day
    # 09/12/2026 (Michael: hide everyone who is BOH from Individuals): data/upsell/depts.json (site_cc/live/pull_depts.py, Kobas rota departments).
    # A login is BOH when its name is BOH at its own site, or is on no list there and BOH (never FOH) somewhere else in the group.
    try: DP = (json.load(open(os.path.join(R, 'data', 'upsell', 'depts_f.json' if F else 'depts.json'))).get('sites') or {})
    except Exception: DP = {}
    allb = {n for m in DP.values() for n, v in m.items() if v == 'BOH'} - {n for m in DP.values() for n, v in m.items() if v == 'FOH'}
    def is_boh(c, n): return (DP.get(c) or {}).get(n) == 'BOH' or (n not in (DP.get(c) or {}) and n in allb)
    boh = {c: [i for i in sorted(I) if isinstance(NM.get(c), dict) and i in NM[c] and is_boh(c, NM[c][i])] for c, I in seen.items()}
    # a site is listed while it trades: a figure in the last closed week or in the week in progress (a closed site drops off)
    order = [c for c in meta if (weeks and weeks[-1] in sph.get(c, {})) or (wtd and c in wtd['sites'])]
    out = {
        'generated': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%MZ'), 'target': TARGET, 'weeks': weeks,
        'clusters': {} if F else {g: {'am': v.get('am'), 'dam': v.get('dam')} for g, v in (SJ.get('clusters') or {}).items()},
        'sites': [{'code': c, 'name': meta[c].get('name') or c, 'cluster': (info.get(c) or {}).get('cluster') or meta[c].get('cluster'),
                   'sph': [sph.get(c, {}).get(w) for w in weeks], 'cov': [cov.get(c, {}).get(w) for w in weeks],
                   'ly': [x[0] for x in lys[c]], 'lyc': [x[1] for x in lys[c]]} for c in order],
        'wtd': wtd,
        'dsph': {d: dsph[d] for d in sorted(dsph)},
        'ups': {'first': min(days) if days else None, 'last': max(days) if days else None, 'ndays': len(days),
                'weeks': {w: uw[w] for w in uweeks},
                'days': {d: {c: {k: v[k] for k in ('c', 'u', 'b', 'su', 't', 'rb', 'bb', 'm', 'pr') if k in v} for c, v in days[d].items() if c in meta} for d in last_days},
                'srv': {w: {c: [[i] + p for i, p in sorted(P.items(), key=lambda x: -sum(x[1][:4]))] for c, P in srv[w].items()} for w in uweeks},
                'boh': {c: v for c, v in boh.items() if v},
                'names': {c: {i: qr(NM[c][i]) for i in sorted(I) if i in NM.get(c, {})} for c, I in seen.items() if isinstance(NM.get(c), dict)},
                # 08/12/2026 (Michael: Individuals tab, This week and Last week show daily upsells): servers day by day for the last two weeks on file
                'srv_days': {d: {c: v.get('srv') or [] for c, v in days[d].items() if c in meta} for d in sorted(days) if monday(d) in uweeks[-2:]},
                'srv_day': ({c: v.get('srv') or [] for c, v in days[last_days[-1]].items() if c in meta} if last_days else {})},
    }
    dst = os.path.join(R, 'data', 'sph'); os.makedirs(dst, exist_ok=True); fp = os.path.join(dst, 'sph_f.json' if F else 'sph.json')
    try: old = json.load(open(fp))
    except Exception: old = None
    same = old is not None and {k: v for k, v in old.items() if k != 'generated'} == json.loads(json.dumps({k: v for k, v in out.items() if k != 'generated'}))
    if not same: json.dump(out, open(fp, 'w'), separators=(',', ':'))      # an unchanged feed is left alone: no commit, no Pages deploy
    print('sph_f.json:' if F else 'sph.json:', len(weeks), 'closed weeks', weeks[0] if weeks else None, 'to', weeks[-1] if weeks else None, '| sites', len(order),
          '| week in progress', wtd and (wtd['wc'], wtd['through']), '| upsell days', len(days), out['ups']['first'], 'to', out['ups']['last'])


if __name__ == '__main__': main()
