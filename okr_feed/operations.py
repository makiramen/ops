"""2027 OKR feeder, Operations: reads Ross's Ops Command snapshot scorecard (MakiManc/ops, data/ops_command/snapshot_<date>.json,
scorecard.rows keyed objective + kr) and maps it to the 2027 Operations Input rows. Writes data/okr_feed/operations_<YYYY-MM>.json.
No sheet write here (write_operations.py does that). Sheet shared with the service account 21/12/2026.
The snapshot still uses the 2026 Operations KR numbering, so every line is mapped by snapshot code AND checked against a word
in the snapshot row's own text. If Ross renumbers a row, that line is held, never fed from the wrong row.
Usage: operations.py 2026-12 [--snapshot path/to/snapshot.json]"""
import json,os,sys,urllib.request
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW='https://raw.githubusercontent.com/MakiManc/ops/main/data/ops_command/'
# 2027 row -> (snapshot objective, kr, word that must be in the snapshot row text, how the value is taken, note)
MAP={
 'OO2 KR 1':('OO2','KR1','ppm','value','PPM jobs completed on time, Facilities app (Michael 21/12: this figure, not the in date one)'),
 'OO2 KR 2':('OO2','KR2','repeat','repeat','Repeat issues in the month, Facilities app (same asset, same issue within 60 days). Michael 28/12: no repeats = 100, any repeat = 0'),
 'OO2 KR 4':('OO2','KR4','statutory','value','Statutory items in date, Facilities app, counted (not the app headline). 5 star passes, food safety and maintenance breaches are not in this figure yet'),
 'OO2 KR 5':('OO2','KR5','contact','now','Sites with a contact on the Maintenance Contact List. Today only, the snapshot keeps no history'),
 'OO3 KR 2':('OO3','KR4','in-full','value','Issue free delivery rate (Michael 21/12: counts as OTIF)'),
 'OO3 KR 3':('OO3','KR1','delivery issues','value','Supplier issue forms in the month (GetCompliant). Michael 28/12: target 10 a month'),
 'OO3 KR 4':('OO3','KR2','price change','spike2w','Price spikes that stuck (Michael 28/12): a pack price up 10% or more in a weekly Kobas price report and still unchanged more than 2 weeks later, counted in the month it passes the 2 week mark. Re-specs (100% or more) left out'),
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
 'OO4 KR 1':'Snapshot reads this from the typed 2026 log. Logistics log starts with AYLA in January',
 'OO4 KR 4':'Snapshot reads this from the typed 2026 sheet. Needs the Hubdoc to supplier issues match',
}
def load(path=None):
    if path:return json.load(open(path))
    get=lambda n:json.load(urllib.request.urlopen(urllib.request.Request(RAW+n,headers={'User-Agent':'okr-feeder'}),timeout=60))
    return get(f"snapshot_{get('snapshot_index.json')['latest']}.json")
def stuck_spikes(snap,ym,pct=10.0,hold=14):
    """Michael 28/12/2026: a price spike is a change that sticks over 2 weeks. Built from the price trails in the snapshot
    (supply.price_settled / price_flux / price_suspect, each item = one pack of one ingredient). A rise of pct or more on one
    report date counts when the price is still unchanged more than `hold` days later (reports are weekly, so that is the next
    two reports). It is counted in the month the 2 week mark falls in, so the month figure is final once the report three
    weeks after the rise has been read. Returns (count, list) or (None, why)."""
    import datetime,collections
    D=datetime.date.fromisoformat;sp=snap.get('supply') or {}
    if not sp.get('price_newest_report'):return None,'no price report in the snapshot'
    newest=D(sp['price_newest_report']);items={}
    for k in ('price_settled','price_flux','price_suspect'):
        for x in sp.get(k) or []:
            if x.get('trail') and not x.get('duplicate_line'):items.setdefault(x['id'],x)
    if not items:return None,'no price trails in the snapshot'
    out=[]
    for x in items.values():
        days=collections.OrderedDict()
        for e in sorted(x['trail'],key=lambda e:e['d']):days.setdefault(e['d'],[]).append(e)
        ds=list(days)
        for i,d in enumerate(ds):
            old,new=days[d][0].get('old'),days[d][-1].get('new')
            if not old or not new:continue
            mv=(new-old)/old*100
            if mv<pct or mv>=100:continue
            mark=D(d)+datetime.timedelta(hold)
            if mark.isoformat()[:7]!=ym:continue
            nxt=D(ds[i+1]) if i+1<len(ds) else None
            if (nxt and (nxt-D(d)).days>hold) or (not nxt and (newest-D(d)).days>hold):
                out.append({'item':x.get('item'),'pack':x.get('pack'),'supplier':x.get('supplier_canon') or x.get('supplier'),'rose':d,'pct':round(mv,1),'old':old,'new':new})
    return len(out),sorted(out,key=lambda a:-a['pct'])
def build(ym,snap):
    sc=snap['scorecard'];rows={(r['objective'],r['kr']):r for r in sc['rows']};out={}
    for code,(o,k,word,how,note) in MAP.items():
        r=rows.get((o,k));L={'from':f'{o} {k}','note':note,'value':None,'display':None,'held':''}
        if not r or word not in (r.get('text') or '').lower():L['held']=f'snapshot row {o} {k} missing or renamed, not fed';out[code]=L;continue
        if how=='spike2w':
            n,det=stuck_spikes(snap,ym)
            if n is None:L['held']=det
            else:L['value']=n;L['display']=f"{n} stuck over 2 weeks (snapshot's one week count: {next((x.get('value') for x in (r.get('months') or []) if x['m']==ym),'n/a')})";L['items']=det
            out[code]=L;continue
        m=next((x for x in (r.get('months') or []) if x['m']==ym),None)
        if how=='now':m=r if ym==sc['month'] else None
        if not m:L['held']='no figure for this month in the snapshot';out[code]=L;continue
        v=m.get('score') if how=='score' else m.get('value');L['display']=m.get('display')
        if how=='repeat' and v is not None:
            v=100 if v==0 else 0
        if v is None and not L['held']:L['held']='not measured yet this month'
        L['value']=v;out[code]=L
    for code,why in HELD.items():out[code]={'from':'','note':why,'value':None,'display':None,'held':'no feed'}
    # product availability: the sold out log (soldout.py), not the snapshot
    import soldout;pv,pn,ph=soldout.line(ym);out['OO3 KR 1']={'from':'data/soldout','note':pn or ph,'value':pv,'display':None,'held':ph}
    return {'month':ym,'snapshot':snap.get('pull_date'),'snapshot_generated':snap.get('generated_at'),'source':'MakiManc/ops data/ops_command snapshot scorecard','lines':dict(sorted(out.items()))}
if __name__=='__main__':
    ym=sys.argv[1];p=sys.argv[sys.argv.index('--snapshot')+1] if '--snapshot' in sys.argv else None
    D=build(ym,load(p));json.dump(D,open(os.path.join(ROOT,'data','okr_feed',f'operations_{ym}.json'),'w'),indent=1,ensure_ascii=False)
    print(f"Operations {ym} (snapshot {D['snapshot']}):",sum(1 for l in D['lines'].values() if l['value'] is not None),'lines with a figure,',sum(1 for l in D['lines'].values() if l['value'] is None),'blank')
    for c,l in D['lines'].items():print(f"  {c}: {'' if l['value'] is None else l['value']} {('('+l['display']+')') if l['display'] else ''} {('HELD: '+l['held']) if l['held'] else ''}")
