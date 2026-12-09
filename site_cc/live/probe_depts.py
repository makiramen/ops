"""Read-only probe (09/12/2026, Michael: hide BOH from Individuals): who sits in which department on Rotas > Hours Worked.
Dumps to branch kobas-probe. Names leave as first name + surname initial only. Changes nothing in Kobas."""
import os, sys, re, json, datetime
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import pull_live as PL
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
k = PL.Kobas()
if not k.login(): sys.exit(30)
mon = datetime.date.today() - datetime.timedelta(datetime.date.today().weekday() + 7)
R = k.s.get(PL.BASE + '/data/rota/past', params={'include-current-week': 1}, timeout=120).json()
res = {'week': mon.isoformat(), 'sites': {}}
def skel(h):
    h = re.sub(r'(\b(?!class\b)[\w-]+)="[^"]*"', r'\1="_"', h)
    return re.sub(r'>([^<>]+)<', lambda m: '>[T%d]<' % len(m.group(1).strip()) if m.group(1).strip() else '><', h)
for site in ('M7', 'M18'):
    vid = PL.V[site]
    rid = next((x['id'] for x in R if x['venueid'] == vid and str(x['rotadate'])[:10] == mon.isoformat()), None)
    S = res['sites'][site] = {'vid': str(vid), 'rid': rid, 'deps': {}}
    if not rid: continue
    for dep in PL.DEPTS:
        t = k.s.post(PL.BASE + f'/rotas/index.php?m=fullhours&iRotaID={rid}&venueid={vid}', data={'department': dep}, timeout=120).text
        rows = [seg for seg in t.split('<tr')[1:] if re.search(r'staff_\d+_day_', seg)]
        names = []
        for seg in rows:
            m = re.search(r'<a[^>]*>(.*?)</a>', seg, re.S)
            names.append(PL.who(PL.txt(m.group(1))) if m else None)
        S['deps'][dep] = {'rows': len(rows), 'first_a': names, 'skel': skel(rows[0])[:2500] if rows else None, 'len': len(t)}
json.dump(res, open(os.path.join(out, 'depts_probe.json'), 'w'), indent=1)
