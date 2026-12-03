"""Group promotions feed for the AM Control Centre Promotions tab (30/11/2026, Michael: marketing promotions on the AM CC).
Source: the marketing team's "2026-2027 MAKI & RAMEN OFFICIAL CALENDAR" sheet (sites.json sources.marketing_calendar),
read with the service account. Primary read is the Events tab (one row per promotion: Event ID, Event, Category, Start, End,
Sites, Details, Dates confirmed?, Lead, Memo link, Asana link, Notes). If that tab is missing or empty, the per site
promos.json files (the month grid, pull_promos.py) are merged instead, so the tab never goes blank.
Writes site_cc/data/promos_group.json (already inside the nightly commit path). Corporate sites only: franchise sites
are never listed here. Keeps the last good file on any failure.
03/12/2026 (Michael): entries that are on the month grid but not on the Events tab yet (pull_promos.py marks them grid_only in
the per site feeds) are added after the Events rows, flagged grid_only, so nothing on the calendar is missing from the tab.
Usage: build_promos_group.py [--out FILE] [--csv EVENTS.csv] [--check]"""
import argparse,csv,datetime,glob,json,os,re,sys
from common import sites,save,sheet_values,HERE
ap=argparse.ArgumentParser();ap.add_argument('--out',default=os.path.join(HERE,'..','data','promos_group.json'))
ap.add_argument('--csv');ap.add_argument('--check',action='store_true');ap.add_argument('--data',default=os.path.join(HERE,'..','data'))
A=ap.parse_args()
S=sites();SITES=S['sites'];SRC=S['sources'].get('marketing_calendar') or {}
CORP=[c for c,v in SITES.items() if not v.get('franchise')]
LIVE=[c for c in CORP if SITES[c].get('live')]
# site names as the marketing team writes them -> corporate site codes (same map as pull_promos.py, franchise left out)
ALIAS={'meadowhall':['M14'],'sheffield':['M14'],'fountainbridge':['M3'],'bath street':['M6'],'bath st':['M6'],'newcastle':['M12'],'aberdeen':['M13'],
 'metrocentre':['M15'],'metro centre':['M15'],'manchester':['M9'],'leeds':['M10'],'leicester':['M11'],'nottingham':['M16'],'lakeside':['M17'],'soho':['M18'],
 'shoreditch':['M19'],'southampton':['M20'],'birmingham':['M21'],'nicolson':['M1'],'st james':['M7'],'sjq':['M7'],'renfield':['M8'],'ikigai':['IKI2'],
 'maki nori':['MakiNori'],'glasgow':['M6','M8'],'edinburgh (m3)':['M3'],'edinburgh':['M1','M3','M7','IKI2'],
 'london':['M18','M19','M17'],'scotland':['M1','M3','M6','M7','M8','IKI2','M13'],'west richmond':[],'online':[]}
ALL_RE=re.compile(r'\ball\s+(sites|locations|customers|branches)\b',re.I)
def codes(txt):
    t=' '+(txt or '').lower()+' '
    if ALL_RE.search(t) or not t.strip():return 'ALL'
    out=[]
    for k in sorted(ALIAS,key=len,reverse=True):
        if k in t:
            t=t.replace(k,' ')
            for c in ALIAS[k]:
                if c in LIVE and c not in out:out.append(c)
    return out
def isod(v):
    v=(v or '').strip()[:10]
    for f in ('%Y-%m-%d','%d/%m/%Y','%d/%m/%y'):
        try:return datetime.datetime.strptime(v,f).date().isoformat()
        except ValueError:pass
    return None
def clean(s):return re.sub(r'\s+',' ',re.sub('\\s*[\u2013\u2014]\\s*',': ',s or '')).strip()   # no dashes on the page
def from_events(rows):
    h=[re.sub(r'[^a-z]','',x.lower()) for x in rows[0]]
    col=lambda *n:next((i for i,x in enumerate(h) if x in n),None)
    I={k:col(*v) for k,v in {'id':('eventid','id'),'name':('event','name','promotion'),'cat':('category','type'),'start':('start',),'end':('end',),
        'sites':('sites',),'details':('details',),'conf':('datesconfirmed',),'lead':('lead','owner'),'memo':('memolink',),'asana':('asanalink',),'notes':('notes',)}.items()}
    if I['name'] is None or I['start'] is None:return []
    g=lambda r,k:(r[I[k]].strip() if I[k] is not None and I[k]<len(r) else '')
    out=[]
    for r in rows[1:]:
        st=isod(g(r,'start'))
        if not g(r,'name') or not st:continue
        sc=codes(g(r,'sites'))
        out.append({'id':g(r,'id'),'name':clean(g(r,'name')),'type':clean(g(r,'cat')) or 'Promotion','start':st,'end':isod(g(r,'end')) or st,
            'sites':sc,'sites_text':clean(g(r,'sites')) or 'All sites','details':clean(g(r,'details')),'confirmed':g(r,'conf').lower()!='no',
            'lead':clean(g(r,'lead')),'memo':g(r,'memo'),'asana':g(r,'asana'),'notes':clean(g(r,'notes'))})
    return out
def from_grid(only_extra=False):
    M={}
    for p in sorted(glob.glob(os.path.join(A.data,'*','promos.json'))):
        c=p.split(os.sep)[-2]
        if c not in CORP:continue
        try:d=json.load(open(p))
        except Exception:continue
        for i in d.get('items',[]):
            if only_extra and not i.get('grid_only'):continue
            k=(i['start'],i.get('end'),i['name']);e=M.setdefault(k,{'i':i,'c':[]})
            if i.get('scope')=='site' and c in LIVE:e['c'].append(c)
    out=[]
    for (st,en,name),e in M.items():
        i=e['i'];allsites=i.get('scope')!='site'
        out.append({'id':'','name':clean(name),'type':i.get('type') or 'Promotion','start':st,'end':en or st,'sites':'ALL' if allsites else e['c'],
            'sites_text':('All sites'+(' (no site named in the calendar)' if i.get('assumed_all') else '')) if allsites else ', '.join(SITES[c]['name'] for c in e['c']),'details':clean(i.get('offer','').replace(' · whole month, no dates in the calendar','').replace('whole month, no dates in the calendar','')),'confirmed':i.get('confirmed','no dates in the calendar' not in i.get('offer','')),'grid_only':bool(i.get('grid_only')),
            'lead':'','memo':i.get('link',''),'asana':'','notes':''})
    return out
src='';items=[]
try:
    rows=list(csv.reader(open(A.csv,encoding='utf-8'))) if A.csv else (sheet_values(SRC['id'],"'Events'!A1:L400") if SRC.get('id') else [])
    if rows:items=from_events(rows);src='Events tab'
except Exception as e:print('promos group: Events tab read failed:',str(e)[:200])
grid=from_grid()
extra=from_grid(True) if items else []
if items and extra:items+=extra;src+=f' + {len(extra)} on the month grid only'
if not items:items=grid;src='month grid (per site feeds)'
if not items:sys.exit('promos group: nothing read; last good file kept')
today=datetime.date.today().isoformat()
items.sort(key=lambda x:(x['start'],x['name']))
out={'src':'2026-2027 MAKI & RAMEN OFFICIAL CALENDAR (marketing team sheet), '+src,'sheet':SRC.get('id'),'pulled':datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M')+'Z',
     'layout':src,'events_ahead':sum(1 for i in items if i['end']>=today),'grid_ahead':0,'grid_only':sum(1 for i in items if i.get('grid_only') and i['end']>=today),
     'sites':{c:{'name':SITES[c]['name'],'cluster':SITES[c].get('cluster','')} for c in LIVE},'items':items,
     'note':'sites = ALL or a list of live corporate site codes. confirmed false = dates not confirmed by marketing. Franchise sites are never listed.'}
if A.check:
    print(src,len(items),'events_ahead',out['events_ahead'],'grid_ahead',out['grid_ahead'])
    [print(' ',i['start'],i['end'],'GRID' if i.get('grid_only') else '    ',i['type'],'|',i['name'],'|',i['sites'] if i['sites']=='ALL' else ','.join(i['sites'])) for i in items];sys.exit(0)
save(A.out,out);print(f'promos group: {len(items)} rows ({src})')
