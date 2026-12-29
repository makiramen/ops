"""Who is back of house, for the Individuals view (09/12/2026, Michael: "hide everyone who is BOH, keep them hidden").

The till feed only carries a login and a name. Kobas Rotas > Hours Worked can be filtered by department, so this reads the
BackofHouse and FrontofHouse lists of this week's and last week's rota for every corporate site and writes
  <out>/depts.json   {"sites": {site: {"First S.": "BOH" | "FOH"}}}
Names are first name + surname initial only (public repo). A person on both lists counts as FOH (they do serve). The file
only ever grows: someone who left stays labelled, so old weeks stay clean. Read only, changes nothing in Kobas.

Usage: pull_depts.py OUT_DIR      Env: KOBAS_COMPANY_ID / KOBAS_USERNAME / KOBAS_PASSWORD, LIVE_SITES.
"""
import os, sys, re, json, datetime, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import pull_live as PL

DEFAULT_SITES = 'M1,M3,M6,M7,M8,IKI2,M12,M13,M15,M9,M10,M11,M14,M16,M17,M18,M19,M20,M21'


def names(k, vid, rid, dep):
    t = k.s.post(PL.BASE + f'/rotas/index.php?m=fullhours&iRotaID={rid}&venueid={vid}', data={'department': dep}, timeout=120).text
    if not re.search(r'<option[^>]*value="%s"[^>]*selected' % dep, t): raise RuntimeError('department filter not applied')
    out = set()
    for seg in t.split('<tr')[1:]:
        if not re.search(r'staff_\d+_day_', seg): continue
        m = re.search(r'<td[^>]*>\s*<strong[^>]*>(.*?)</strong>', seg, re.S)
        n = PL.who(PL.txt(m.group(1))) if m else ''
        if n and n not in ('?', 'QR code'): out.add(n)
    return out


def main():
    out = sys.argv[1]; os.makedirs(out, exist_ok=True); f = os.path.join(out, 'depts.json')
    try: D = json.load(open(f))
    except Exception: D = {}
    S = D.setdefault('sites', {})
    sites = [s.strip() for s in (os.environ.get('LIVE_SITES') or DEFAULT_SITES).split(',') if s.strip()]
    sites = [s for s in sites if s in PL.V and s not in PL.FRANCHISE]
    k = PL.Kobas()
    if not k.login(): print('depts: Kobas login failed'); return 30
    today = datetime.datetime.now(PL.UK).date(); mon = today - datetime.timedelta(today.weekday())
    R = k.s.get(PL.BASE + '/data/rota/past', params={'include-current-week': 1}, timeout=120).json()
    bad = []
    for site in sites:
        vid = PL.V[site]; boh, foh = set(), set()
        try:
            for wk in (mon, mon - datetime.timedelta(7)):
                rid = next((x['id'] for x in R if x['venueid'] == vid and str(x['rotadate'])[:10] == wk.isoformat()), None)
                if not rid: continue
                boh |= names(k, vid, rid, 'BackofHouse'); foh |= names(k, vid, rid, 'FrontofHouse'); time.sleep(0.5)
        except Exception as e: bad.append(f'{site}: {e}'); continue
        m = S.setdefault(site, {})
        for old in [x for x in m if x.endswith(')')]:      # names saved before the fix: shorten them, FOH wins as below
            v = m.pop(old); n = PL.who(old)
            if m.get(n) != 'FOH': m[n] = v
        for n in boh - foh: m[n] = 'BOH'
        for n in foh: m[n] = 'FOH'
    D['generated'] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
    json.dump(D, open(f, 'w'), ensure_ascii=False, indent=1, sort_keys=True)
    print('depts:', sum(1 for m in S.values() for v in m.values() if v == 'BOH'), 'BOH and', sum(1 for m in S.values() for v in m.values() if v == 'FOH'), 'FOH names across', len(S), 'sites' + ('; not read: ' + '; '.join(bad) if bad else ''))
    return 0


if __name__ == '__main__': sys.exit(main())
