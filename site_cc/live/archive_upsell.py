"""Upsell history for the AM Control Centre SPH tab (02/12/2026, Michael: "add the upsells we have on Site CC, see who is
upselling most items and how many bills have ramen on them, run the sites WoW, MoM and the last 13 weeks").

The Site CC Live tab only ever holds one day (branch live-data is force pushed). This keeps every finished day:
  data/upsell/days/<YYYY-MM-DD>.json   one file per trading day, every corporate site, servers keyed by initials
  data/upsell/names.json               site -> initials -> first name + surname initial (08/12/2026, Michael: attach names
                                       to who sold what; never a full surname, the repo is public)

It does not re-implement anything: each site and day is built by site_cc/live/pull_live.py build(), the same code and the
same rulings as the Live tab (eat in, staff tabs excluded, covers and sit in sales on the cash up basis once cashed up).
The wage side of build() is switched off here (no rota pages are read), so a 13 week backfill stays light on Kobas.

Usage: archive_upsell.py --root OPS_ROOT [--days 3] [--minutes 20]
  --days N      look back N finished days (3 for the daily run, 91 for the 13 week backfill)
  --minutes M   stop starting new days after M minutes; the next run carries on from where this one stopped
A day is pulled when its file is missing, or (last 3 days only) when a site's covers were not yet from the Cash Log,
or when it holds a server whose name is not in names.json yet (so one run with --days 91 names the whole history).
Env: KOBAS_COMPANY_ID / KOBAS_USERNAME / KOBAS_PASSWORD, LIVE_SITES.
"""
import os, sys, json, argparse, datetime, time
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pull_live as PL

DEFAULT_SITES = 'M1,M3,M6,M7,M8,IKI2,M12,M13,M15,M9,M10,M11,M14,M16,M17,M18,M19,M20,M21'
UK = ('still', 'spark', 'eda', 'kim')


def _no_rota(*a, **k): raise RuntimeError('not read for the upsell archive')
PL.rota_today = _no_rota            # wage % is not part of this archive: no rota or hours worked pages
os.environ['LIVE_NO_ACTUAL'] = '1'
os.environ.pop('LIVE_DEBUG', None)


def compact(o):
    """build() output -> the few numbers the SPH tab needs. None when the site rang nothing that day."""
    c = o.get('closed') or {}; rg = o.get('rung') or {}; u = rg.get('upsell') or {}; p = rg.get('pair') or {}
    if not p.get('bills'): return None
    return {'c': c.get('covers'), 'cs': 1 if c.get('covers_source') == 'cash log' else 0, 's': c.get('eat_in_sales'),
            'u': [u.get(k, 0) for k in UK] + [u.get('miso', 0)], 'b': p.get('bowls', 0), 'su': p.get('sushi', 0), 't': p.get('bills', 0),
            'rb': p.get('ramen_bills', 0), 'bb': p.get('both_bills', 0), 'm': p.get('mains', 0), 'pr': p.get('pairs', 0),      # 14/12/2026 (Michael): mains and main + sushi pairs, site and person (the last two srv columns); days on file from before are read again once ('v': 3)
            'srv': [[s['i']] + [s.get(k, 0) for k in UK] + [s.get('bills', 0), s.get('ramen_bills', 0), s.get('both_bills', 0), s.get('bowls', 0), s.get('sushi', 0), s.get('miso', 0), s.get('mains', 0), s.get('pairs', 0)]      # 09/12/2026 (Michael): miso soup is the 5th upsell; u[4] and the last srv column, older days have neither
                    for s in (o.get('servers') or [])]}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--root', required=True); ap.add_argument('--days', type=int, default=3)
    ap.add_argument('--minutes', type=float, default=20)
    # 14/12/2026 (Michael: SPH tab on MAF4): --franchise archives the franchise sites that carry the SPH tab (sites.json sph_tab) into
    # data/upsell/fdays/, apart from the corporate days so no corporate view can pick them up. Servers stay as till initials: no names
    # file is written for a franchise (their staff are the franchisee's employees; names wait for Michael's ruling).
    ap.add_argument('--franchise', action='store_true'); A = ap.parse_args(); F = A.franchise
    out = os.path.join(A.root, 'data', 'upsell', 'fdays' if F else 'days'); os.makedirs(out, exist_ok=True)
    now = datetime.datetime.now(PL.UK).replace(tzinfo=None)
    # yesterday is finished from 06:00 UK (the Live tab's own final pull is 06:30); before that the newest day is the day before
    last = now.date() - datetime.timedelta(1 if now.hour >= 6 else 2)
    sites = [s.strip() for s in (os.environ.get('LIVE_SITES') or DEFAULT_SITES).split(',') if s.strip()]
    sites = [s for s in sites if s in PL.V and s not in PL.FRANCHISE]
    if F:
        SJ = json.load(open(os.path.join(A.root, 'site_cc', 'sites.json')))['sites']
        sites = [c for c, v in SJ.items() if v.get('franchise') and v.get('sph_tab') and v.get('live') and c in PL.V]
        if not sites: print('upsell archive (franchise): no franchise site carries the SPH tab'); return 0
    nf = os.path.join(A.root, 'data', 'upsell', 'names.json')
    try: NAMES = {} if F else json.load(open(nf))
    except Exception: NAMES = {}
    tried = set(NAMES.pop('_tried', []))      # days already re-read for names: never pulled twice for that reason
    todo = []
    for n in range(max(1, A.days)):
        d = last - datetime.timedelta(n); f = os.path.join(out, d.isoformat() + '.json')
        if not os.path.exists(f): todo.append(d); continue
        try:
            SS = json.load(open(f)).get('sites', {})
            if n < 3 and any(not v.get('cs') for v in SS.values()): todo.append(d)
            elif not F and d.isoformat() not in tried and any(r[0] not in NAMES.get(s, {}) for s, v in SS.items() for r in v.get('srv') or []): todo.append(d)
        except Exception: todo.append(d)
    # 09/12/2026 (Michael: back log the miso soup in line with everything else): every day on file from before miso soup became
    # the 5th upsell is read again once, newest first, whatever --days says, and the time box stretches until they are done.
    mf = os.path.join(A.root, 'data', 'upsell', 'miso_backfill.json')
    try: mtried = set(json.load(open(mf)).get('tried', []))
    except Exception: mtried = set()
    miso = []
    for f in sorted(os.listdir(out), reverse=True):
        if not f.endswith('.json') or f[:10] in mtried: continue
        try:
            d = datetime.date.fromisoformat(f[:10])
            if d not in todo and any(len(v.get('u') or []) < 5 for v in json.load(open(os.path.join(out, f))).get('sites', {}).values()): miso.append(d)
        except Exception: pass
    # 10/12/2026 (Michael: comp tabs out, an upsell has to be paid for): every day on file from before that rule (no 'v': 2) is read
    # again once, newest first, the same way as the miso soup back log.
    for f in sorted(os.listdir(out), reverse=True):
        if not f.endswith('.json') or ('v2:' + f[:10]) in mtried: continue
        try:
            d = datetime.date.fromisoformat(f[:10])
            if d not in todo and d not in miso and (json.load(open(os.path.join(out, f))).get('v') or 1) < 2: miso.append(d)
        except Exception: pass
    # 14/12/2026 (Michael: main + sushi per cover as a percentage): every day on file from before mains and pairs were kept (no 'v': 3)
    # is read again once, newest first, the same way.
    for f in sorted(os.listdir(out), reverse=True):
        if not f.endswith('.json') or ('v3:' + f[:10]) in mtried: continue
        try:
            d = datetime.date.fromisoformat(f[:10])
            if d not in todo and d not in miso and (json.load(open(os.path.join(out, f))).get('v') or 1) < 3: miso.append(d)
        except Exception: pass
    # 15/12/2026 (Michael: a bill made only by a till split does not count for the person who did it): every day on file from
    # before that rule (no 'v': 4) is read again once, newest first, the same way.
    for f in sorted(os.listdir(out), reverse=True):
        if not f.endswith('.json') or ('v4:' + f[:10]) in mtried: continue
        try:
            d = datetime.date.fromisoformat(f[:10])
            if d not in todo and d not in miso and (json.load(open(os.path.join(out, f))).get('v') or 1) < 4: miso.append(d)
        except Exception: pass
    if miso: todo = sorted(set(todo) | set(miso), reverse=True); A.minutes = max(A.minutes, 25); print('back log (miso soup / paid only / mains and pairs / till splits):', len(miso), 'days to read again')
    if not todo: print('upsell archive: nothing to pull, newest day', last); return 0
    k = PL.Kobas()
    if not k.login(): print('LOGIN FAILED', file=sys.stderr); return 30
    t0 = time.time(); done = 0
    for d in todo:                                        # newest first
        if time.time() - t0 > A.minutes * 60: print('time box reached,', len(todo) - done, 'days left for the next run'); break
        def one(s):
            try:
                o = PL.build(s, d, now, k, {})
                for r in ([] if F else o.get('servers') or []):
                    if r.get('n'): NAMES.setdefault(s, {})[r['i']] = r['n']
                return s, compact(o)
            except Exception as e: print('ERR', s, d, repr(e)[:200], file=sys.stderr); return s, 'ERR'
        with ThreadPoolExecutor(4) as ex: res = list(ex.map(one, sites))
        errs = [s for s, o in res if o == 'ERR']; S = {s: o for s, o in res if o and o != 'ERR'}
        f = os.path.join(out, d.isoformat() + '.json')
        if errs and len(errs) > len(sites) / 2: print('SKIP', d, 'too many sites failed:', ','.join(errs), file=sys.stderr); done += 1; continue
        if errs and os.path.exists(f):                    # keep the sites a failed re-pull could not read
            try:
                for s, v in json.load(open(f)).get('sites', {}).items():
                    if s in errs: S[s] = v
            except Exception: pass
        json.dump({'day': d.isoformat(), 'v': 4, 'pulled': now.isoformat(timespec='minutes'), 'sites': S, 'errors': errs}, open(f, 'w'), separators=(',', ':'))
        if not errs: tried.add(d.isoformat())
        if d in miso: mtried.add(d.isoformat()); mtried.add('v2:' + d.isoformat()); mtried.add('v3:' + d.isoformat()); mtried.add('v4:' + d.isoformat()); json.dump({'tried': sorted(mtried)}, open(mf, 'w'), separators=(',', ':'))      # one go per day, so a day Kobas cannot give never loops
        if not F: json.dump({**{s: dict(sorted(v.items())) for s, v in sorted(NAMES.items())}, '_tried': sorted(tried)[-120:]}, open(nf, 'w'), separators=(',', ':'), ensure_ascii=False)
        done += 1
        print(d, 'sites', len(S), 'upsells', sum(sum(v['u']) for v in S.values()), 'ramen bills', sum(v['rb'] for v in S.values()), 'errors', errs or 'none', flush=True)
    return 0


if __name__ == '__main__': sys.exit(main())
