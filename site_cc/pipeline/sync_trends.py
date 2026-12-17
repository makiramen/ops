"""Keep the AM Control Centre popup trend lines (sales, wage %, food %) complete for every live site. Runs in every Site CC run,
after sync_variance.py. Added 17/12/2026 (Michael: trend lines must update whenever the Site CC runs, every site).

The popup draws the 6 weeks ending on the selected week from data/all_sites_wc_*.json. The headline figures beside it come from the
per site data/<CODE>_wc_*.json. This copies sales, wage_pct and food_pct from the per site file into the all sites file wherever they
differ (or the site is missing), so a line can never disagree with its own tile. Sites come from sites.json, so a new site is included
by itself. A live site with no line is named and the step fails in the log. Also stamps site/last_run.json, which tells an open
AM Control Centre page to refresh itself.

Usage: python3 pipeline/sync_trends.py --root <ops repo root> [--weeks 6] [--dry]"""
import json,os,re,glob,argparse,datetime,sys
ap=argparse.ArgumentParser();ap.add_argument('--root',required=True);ap.add_argument('--weeks',type=int,default=6);ap.add_argument('--dry',action='store_true')
a=ap.parse_args();DATA=os.path.join(a.root,'data');KEYS=('sales','wage_pct','food_pct')
live=[k for k,v in json.load(open(os.path.join(a.root,'site_cc','sites.json'),encoding='utf-8'))['sites'].items() if v.get('live')]
weeks=sorted(m.group(1) for f in glob.glob(os.path.join(DATA,'all_sites_wc_*.json')) for m in [re.search(r'_wc_(\d{4}-\d{2}-\d{2})\.json$',f)] if m)[-a.weeks:]
line={c:{k:[] for k in KEYS} for c in live};fixed=0
for wk in weeks:
    p=os.path.join(DATA,f'all_sites_wc_{wk}.json');raw=open(p,encoding='utf-8').read();doc=json.loads(raw);ch=[]
    nl=raw.endswith('\n');asc=not any(ord(c)>127 for c in raw);dump=lambda:json.dumps(doc,ensure_ascii=asc,indent=2)+('\n' if nl else '')
    trip=dump()==raw
    for c in live:
        q=os.path.join(DATA,f'{c}_wc_{wk}.json')
        src=(json.load(open(q,encoding='utf-8')).get('sites') or {}).get(c) if os.path.exists(q) else None
        if src and trip:
            if c not in doc['sites']:doc['sites'][c]=src;ch.append(f'{c} added')
            for k in KEYS:
                n=(src.get('kpis') or {}).get(k);d=doc['sites'][c].setdefault('kpis',{})
                if n is not None and d.get(k)!=n:d[k]=n;ch.append(f'{c} {k}')
        for k in KEYS:line[c][k].append((((doc['sites'].get(c) or {}).get('kpis') or {}).get(k) or {}).get('actual'))
    if not trip:print(f'[sync_trends] w/c {wk}: serialisation does not round-trip, left alone')
    if ch:
        fixed+=1;print(f'[sync_trends] w/c {wk}:',*ch,sep=' | ')
        if not a.dry:open(p,'w',encoding='utf-8',newline='').write(dump())
bad=[f'{c} {k}' for c in live for k in KEYS if line[c][k][-1] is None or sum(v is not None for v in line[c][k])<2]
if not a.dry:json.dump({'built':datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%MZ')},open(os.path.join(a.root,'site','last_run.json'),'w'))
print(f'[sync_trends] {len(live)} live sites, weeks {weeks[0]} to {weeks[-1]}, files changed: {fixed}, lines missing: {", ".join(bad) or "none"}')
sys.exit(1 if bad else 0)
