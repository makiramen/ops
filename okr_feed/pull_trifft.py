"""2027 OKR feeder: returning customers in app (Trifft), from RAMEN_ROYALTY (AUTO) > DAILY VISITS.
Ruling (Michael, 21/12/2026): returning = members with 2 or more visits in the month.
Figure = members with 2+ visits in the month at the region's sites / members with 1+ visit there. Franchise venues are kept apart.
Writes data/okr_feed/trifft_<YYYY-MM>.json with COUNTS ONLY (no names, emails or member ids go into the repo).
Usage: pull_trifft.py 2026-12            (service account, env GOOGLE_SERVICE_ACCOUNT_JSON, as the nightly pulls)
       pull_trifft.py 2026-12 --json F   (F = a saved values.get reply, for testing)"""
import json,os,sys,collections
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0,os.path.join(ROOT,'site_cc','pipeline'))
REG={'Scotland & Newcastle':'Scotland','North England & Midlands':'North','South England':'South','Franchise':'Franchise'}
def run(ym,rows):
    S=json.load(open(os.path.join(ROOT,'site_cc','sites.json')));SRC=S['sources']['ramen_royalty']
    ven={v['loyalty_venue']:(k,REG.get(v.get('cluster'))) for k,v in S['sites'].items() if v.get('loyalty_venue')}
    h=[x.strip() for x in rows[0]];ix={n:i for i,n in enumerate(h)}
    for need in('date','venue','member_id'):
        if need not in ix:sys.exit(f'DAILY VISITS: column {need} missing, layout changed; last good file kept')
    site=collections.defaultdict(collections.Counter);reg=collections.defaultdict(collections.Counter);unk=collections.Counter();days=set()
    for r in rows[1:]:
        r=r+['']*(len(h)-len(r))
        if str(r[ix['date']])[:7]!=ym or not r[ix['member_id']]:continue
        if 'status' in ix and str(r[ix['status']]).strip().upper() not in('FINAL',''):continue
        v=r[ix['venue']].strip();days.add(str(r[ix['date']])[:10])
        if v not in ven:unk[v]+=1;continue
        code,rg=ven[v];site[code][r[ix['member_id']]]+=1;reg[rg][r[ix['member_id']]]+=1
    f=lambda c:{'members':len(c),'returning':sum(1 for n in c.values() if n>=2),'bills':sum(c.values()),'pct':round(sum(1 for n in c.values() if n>=2)/len(c)*100,2) if c else None}
    return {'month':ym,'src':'RAMEN_ROYALTY (AUTO), DAILY VISITS','days_with_rows':len(days),'first_day':min(days) if days else None,'last_day':max(days) if days else None,
            'regions':{k:f(c) for k,c in reg.items() if k},'sites':{k:f(c) for k,c in sorted(site.items())},'venues_not_mapped':dict(unk)}
if __name__=='__main__':
    ym=sys.argv[1]
    if '--json' in sys.argv:rows=json.load(open(sys.argv[sys.argv.index('--json')+1]))['values']
    else:
        from common import sheet_values
        S=json.load(open(os.path.join(ROOT,'site_cc','sites.json')));rows=sheet_values(S['sources']['ramen_royalty']['id'],"'DAILY VISITS'!A:O")
    o=run(ym,rows);os.makedirs(os.path.join(ROOT,'data','okr_feed'),exist_ok=True)
    json.dump(o,open(os.path.join(ROOT,'data','okr_feed',f'trifft_{ym}.json'),'w'),indent=1)
    print(ym,o['first_day'],o['last_day'],o['days_with_rows'],'days');[print(f' {k:10s}',v) for k,v in o['regions'].items()];print(' not mapped',o['venues_not_mapped'])
