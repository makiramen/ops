"""Read-only check (15/12/2026) of the till split rule: builds one finished day with the new pull_live.build() and sets it beside
the day already on file (old rule). Counts only. Dumps to branch kobas-probe. Changes nothing in Kobas."""
import os, sys, json, datetime
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, '..')
sys.path.insert(0, os.path.join(ROOT, 'site_cc', 'live'))
import archive_upsell as AU
PL = AU.PL
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
k = PL.Kobas()
if not k.login(): sys.exit(30)
now = datetime.datetime.now(PL.UK).replace(tzinfo=None); res = {}
for ds in ('2026-12-12', '2026-12-11'):
    day = datetime.date.fromisoformat(ds); old = json.load(open(os.path.join(ROOT, 'data', 'upsell', 'days', ds + '.json')))['sites']
    for s in ('M18', 'M13', 'M7', 'M17', 'M9', 'M12', 'M19'):
        try:
            o = PL.build(s, day, now, k); c = AU.compact(o) or {}; p = old.get(s) or {}
            f = lambda v: {'site_bills': v.get('t'), 'site_upsells': sum(v.get('u') or []), 'mains': v.get('m'), 'pairs': v.get('pr'), 'covers': v.get('c'), 'sales': v.get('s'),
                           'people': len(v.get('srv') or []), 'person_bills': sum(r[5] for r in v.get('srv') or []), 'person_upsells': sum(sum(r[1:5]) + r[10] for r in v.get('srv') or [])}
            res[ds + ' ' + s] = {'old': f(p), 'new': f(c), 'splits': o.get('splits'), 'flags': len(o.get('flags') or [])}
        except Exception as e: res[ds + ' ' + s] = {'error': repr(e)[:200]}
        print(ds, s, json.dumps(res[ds + ' ' + s]), flush=True)
json.dump(res, open(os.path.join(out, 'split_rule_check.json'), 'w'), indent=1)
