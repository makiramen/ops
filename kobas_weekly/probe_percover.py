"""14/12/2026 preview probe (Michael: league table by main + sushi over weeks and the month). Counts only, people keyed by initials."""
import os, sys, json, datetime, time
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'site_cc', 'live'))
os.environ['LIVE_NO_ACTUAL'] = '1'; os.environ.pop('LIVE_DEBUG', None)
import pull_live as PL
def _no(*a, **k): raise RuntimeError('not read')
PL.rota_today = _no
SITES = [s for s in 'M1,M3,M6,M7,M8,IKI2,M12,M13,M15,M9,M10,M11,M14,M16,M17,M18,M19,M20,M21'.split(',') if s in PL.V and s not in PL.FRANCHISE]
out = sys.argv[1]; now = datetime.datetime.now(PL.UK).replace(tzinfo=None); last = datetime.date(2026, 12, 13)
k = PL.Kobas()
if not k.login(): sys.exit(30)
R = {}; t0 = time.time()
for n in range(28):
    d = last - datetime.timedelta(n)
    if time.time() - t0 > 45 * 60: break
    def one(s):
        try:
            o = PL.build(s, d, now, k, {}); p = o['rung']['pair']
            return s, {'m': p.get('mains', 0), 'pr': p.get('pairs', 0), 't': p.get('bills', 0), 'srv': [[v['i'], v['bills'], v.get('mains', 0), v.get('pairs', 0)] for v in o.get('servers') or []]}
        except Exception as e: print('ERR', s, d, repr(e)[:200], file=sys.stderr); return s, None
    with ThreadPoolExecutor(4) as ex: R[d.isoformat()] = {s: v for s, v in ex.map(one, SITES) if v}
    print(d, len(R[d.isoformat()]), flush=True)
    json.dump(R, open(os.path.join(out, 'percover.json'), 'w'), separators=(',', ':'))
