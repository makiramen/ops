"""2027 OKR feeder, Operations: reads Ross's Ops Command snapshot scorecard (MakiManc/ops, data/ops_command/snapshot_<date>.json,
scorecard.rows keyed objective + kr) and maps it to the 2027 Operations Input rows. Writes data/okr_feed/operations_<YYYY-MM>.json.
No sheet write here (write_operations.py does that). Sheet shared with the service account 21/12/2026.
The snapshot still uses the 2026 Operations KR numbering, so every line is mapped by snapshot code AND checked against a word
in the snapshot row's own text. If Ross renumbers a row, that line is held, never fed from the wrong row.
Usage: operations.py 2026-12 [--snapshot path/to/snapshot.json]"""
import json,os,sys,urllib.request
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW='https://raw.githubusercontent.com/MakiManc/ops/main/data/ops_command/'
# 2027 row -> (snapshot objective, kr, word that must be in the snapshot row text, how the value is taken, note)
MAP={
 'OO2 KR 1':('OO2','KR1','ppm','value','PPM jobs completed on time, Facilities app (Michael 21/12: this figure, not the in date one)'),
 'OO2 KR 2':('OO2','KR2','repeat','repeat','Repeat issues in the month, Facilities app. 2026 base is 0 (Ross), so 0 repeats = 100, any repeat is held for a ruling'),
 'OO2 KR 4':('OO2','KR4','statutory','value','Statutory items in date, Facilities app, counted (not the app headline). 5 star passes, food safety and maintenance breaches are not in this figure yet'),
 'OO2 KR 5':('OO2','KR5','contact','now','Sites with a contact on the Maintenance Contact List. Today only, the snapshot keeps no history'),
 'OO3 KR 2':('OO3','KR4','in-full','value','Issue free delivery rate (Michael 21/12: counts as OTIF)'),
 'OO3 KR 3':('OO3','KR1','delivery issues','value','Supplier issue forms in the month (GetCompliant)'),
 'OO3 KR 4':('OO3','KR2','price change','value','Supplier lines up 10% or more in one weekly Kobas price report. Ross defines a spike as a change that sticks over 2 weeks: not the same count'),
 'OO3 KR 5':('OO3','KR5','audit','score','Supplier statement issued (Michael 21/12: counts as the audit). 100 by the 3rd, 50 by the 10th, 0 after'),
 'OO4 KR 2':('OO4','KR2','damaged','value','Issue forms matched as damaged in transit. The form has no damaged field, so 0 can be a gap'),
 'OO4 KR 3':('OO4','KR3','tracked','value','Kobas orders with a delivery received. Blank while the Kobas deliveries report is stale'),
 'OO5 KR 1':('OO5','KR1','pork','value','Mean after ice reading, tonkotsu, Factory Broth Readings'),
 'OO5 KR 2':('OO5','KR2','chicken','value','Mean after ice reading, chicken, Factory Broth Readings'),
 'OO5 KR 3':('OO5','KR3','stocktake','value','Mean absolute weekly variance, AA FACTORY stock take tab'),
 'OO5 KR 4':('OO5','KR4','compliance','value','GetCompliant scheduled tasks on time, AA Factory1'),
 'OO5 KR 5':('OO5','KR5','production orders','value','JFC POs plus closing inventory site orders completed in full'),
}
# rows with no feed, and why (shown in the output so nothing is silently missing)
HELD={
 'OO1 KR 1':'Factory management accounts, typed by Finance','OO1 KR 2':'Factory management accounts, typed by Finance',
 'OO1 KR 3':'Factory management accounts, typed by Finance','OO1 KR 4':'Factory management accounts, typed by Finance',
 'OO2 KR 3':'Snapshot reads this from the typed 2026 log. GMs log closures in the Facilities app from January, feed it from there',
 'OO3 KR 1':'No source: Kobas has no report of items switched off',
 'OO4 KR 1':'Snapshot reads this from the typed 2026 log. Logistics log starts with AYLA in January',
 'OO4 KR 4':'Snapshot reads this from the typed 2026 sheet. Needs the Hubdoc to supplier issues match',
}
def load(path=None):
    if path:return json.load(open(path))
    get=lambda n:json.load(urllib.request.urlopen(urllib.request.Request(RAW+n,headers={'User-Agent':'okr-feeder'}),timeout=60))
    return get(f"snapshot_{get('snapshot_index.json')['latest']}.json")
def build(ym,snap):
    sc=snap['scorecard'];rows={(r['objective'],r['kr']):r for r in sc['rows']};out={}
    for code,(o,k,word,how,note) in MAP.items():
        r=rows.get((o,k));L={'from':f'{o} {k}','note':note,'value':None,'display':None,'held':''}
        if not r or word not in (r.get('text') or '').lower():L['held']=f'snapshot row {o} {k} missing or renamed, not fed';out[code]=L;continue
        m=next((x for x in (r.get('months') or []) if x['m']==ym),None)
        if how=='now':m=r if ym==sc['month'] else None
        if not m:L['held']='no figure for this month in the snapshot';out[code]=L;continue
        v=m.get('score') if how=='score' else m.get('value');L['display']=m.get('display')
        if how=='repeat' and v is not None:
            if v==0:v=100
            else:L['held']=f'{v} repeat issue(s) against a 2026 base of 0: needs a ruling on how to score';v=None
        if v is None and not L['held']:L['held']='not measured yet this month'
        L['value']=v;out[code]=L
    for code,why in HELD.items():out[code]={'from':'','note':why,'value':None,'display':None,'held':'no feed'}
    return {'month':ym,'snapshot':snap.get('pull_date'),'snapshot_generated':snap.get('generated_at'),'source':'MakiManc/ops data/ops_command snapshot scorecard','lines':dict(sorted(out.items()))}
if __name__=='__main__':
    ym=sys.argv[1];p=sys.argv[sys.argv.index('--snapshot')+1] if '--snapshot' in sys.argv else None
    D=build(ym,load(p));json.dump(D,open(os.path.join(ROOT,'data','okr_feed',f'operations_{ym}.json'),'w'),indent=1,ensure_ascii=False)
    print(f"Operations {ym} (snapshot {D['snapshot']}):",sum(1 for l in D['lines'].values() if l['value'] is not None),'lines with a figure,',sum(1 for l in D['lines'].values() if l['value'] is None),'blank')
    for c,l in D['lines'].items():print(f"  {c}: {'' if l['value'] is None else l['value']} {('('+l['display']+')') if l['display'] else ''} {('HELD: '+l['held']) if l['held'] else ''}")
