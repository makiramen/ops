"""Promotions feed (promos.json) for one site, from the marketing team's "2026-2027 MAKI & RAMEN OFFICIAL CALENDAR" sheet.
Sheet id in sites.json sources.marketing_calendar, read with the service account (share as Viewer with site-cc-reader).
Layout (Becca's sheet, 20/10/2026): row 1 = MONTH then one column per month (a "2027" marker column starts the next year);
row 2 = PROMOTIONS; one free text cell per promotion under each month, e.g.
  "Slerp 50% Off First Order Promo - Wave 3 Launch\n30/10\nNewcastle, Meadowhall, Birmingham"
  "BLACK FRIDAY: Deliveroo\n30% off - Black Garlic Tonkotsu\n... Meadowhall ... 20-30/11/26"
Each cell is parsed for dates (dd/mm, dd/mm-dd/mm, dd-dd/mm, optional /yy) and site names. A cell with no site named,
or "All sites" / "All Locations", covers every site. Rows from KEY downwards are ignored.
Also accepts a plain table (header row Start, End, Promotion, Type, Sites, ...) if the sheet is ever rebuilt that way.
03/12/2026 (Michael): the sheet's Events tab (one row per event: Event ID, Event, Category, Start, End, Sites, Details,
Dates confirmed?, Lead, Memo link, Asana link, Notes) is now the first read: its rows carry explicit sites, dates and the memo and
Asana links. Anything on the month grid that is NOT on the Events tab yet (marketing add to the grid first) is kept as well, marked
grid_only; a grid only cell naming no site is taken as all sites. If the Events tab cannot be read the month grid alone is used, as before.
Keeps the last good file on any failure. Usage: pull_promos.py --site M14 --data DIR [--check] [--csv FILE]"""
import argparse,csv,datetime,json,os,re,sys
from common import site,save,sheet_values
ap=argparse.ArgumentParser();ap.add_argument('--site',required=True);ap.add_argument('--data',required=True)
ap.add_argument('--check',action='store_true');ap.add_argument('--csv');ap.add_argument('--events-csv')
A=ap.parse_args()
S,C=site(A.site);SRC=S['sources'].get('marketing_calendar') or {}
P=os.path.join(A.data,'promos.json')
if not SRC.get('id') and not A.csv:
    save(P,{'src':'Marketing calendar: not configured','pulled':None,'items':[]});print(f'promos {A.site}: no marketing_calendar in sites.json');sys.exit(0)
rows=list(csv.reader(open(A.csv,encoding='utf-8'))) if A.csv else sheet_values(SRC['id'],SRC.get('range','A1:Z60'))
if not rows:sys.exit('marketing calendar: empty read; last good file kept')
MON={m:i+1 for i,m in enumerate(['january','february','march','april','may','june','july','august','september','october','november','december'])}
# site name aliases as the marketing team writes them -> site codes. A city with several sites maps to all of them.
ALIAS={'meadowhall':['M14'],'sheffield':['M14'],'fountainbridge':['M3'],'bath street':['M6'],'bath st':['M6'],'newcastle':['M12'],'aberdeen':['M13'],
 'metrocentre':['M15'],'metro centre':['M15'],'manchester':['M9'],'leeds':['M10'],'leicester':['M11'],'nottingham':['M16'],'lakeside':['M17'],'soho':['M18'],
 'shoreditch':['M19'],'southampton':['M20'],'birmingham':['M21'],'nicolson':['M1'],'st james':['M7'],'sjq':['M7'],'renfield':['M8'],'ikigai':['IKI2'],
 'maki nori':['MakiNori'],'nori':['MakiNori'],'glasgow':['M6','M8'],'edinburgh':['M1','M3','M7','IKI2'],'edin ':['M1','M3','M7','IKI2'],'edin m3':['M3'],
 'london':['M18','M19','MakiNori','M17'],'scotland':['M1','M3','M6','M7','M8','IKI2','M13'],'west end':[],
 'the o2':['MAF3'],'o2 arena':['MAF3'],' o2 ':['MAF3'],'byres road':['MAF1'],'west end':['MAF1'],'northern quarter':['MAF2'],' nq ':['MAF2'],'braehead':['MAF4'],'edinburgh (m3)':['M3']}   # 11/11/2026: MAF3 franchise, named only; 'london' stays corporate sites
ALL_RE=re.compile(r'all\s+(sites|locations|customers|branches)',re.I)
D1=re.compile(r'(\d{1,2})/(\d{1,2})\s*-\s*(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?')   # 15/11-31/12, 28/09-12/10
D2=re.compile(r'(\d{1,2})\s*-\s*(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?')              # 20-30/11/26, 07-18/12/26
D3=re.compile(r'(?<![\d/])(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?(?![\d/])')           # 31/10, 10/10
def yr(y,default):
    if not y:return default
    y=int(y);return y+2000 if y<100 else y
D4=re.compile(r'(\d{1,2})(?:st|nd|rd|th)?\s*(?:-|to)\s*(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?(january|february|march|april|may|june|july|august|september|october|november|december)',re.I)  # 15th-28th of February
def iso(d,m,y):
    import calendar
    try:return datetime.date(y,m,min(d,calendar.monthrange(y,m)[1])).isoformat()   # 31/04 in the sheet = end of April
    except ValueError:return None
def parse_dates(txt,year):
    m=D4.search(txt)
    if m:
        mo=MON[m.group(3).lower()];return iso(int(m.group(1)),mo,year),iso(int(m.group(2)),mo,year),m
    m=D1.search(txt)
    if m:
        y=yr(m.group(5),year);return iso(int(m.group(1)),int(m.group(2)),y),iso(int(m.group(3)),int(m.group(4)),y if int(m.group(4))>=int(m.group(2)) else y+1),m
    m=D2.search(txt)
    if m:
        y=yr(m.group(4),year);return iso(int(m.group(1)),int(m.group(3)),y),iso(int(m.group(2)),int(m.group(3)),y),m
    m=D3.search(txt)
    if m:
        s=iso(int(m.group(1)),int(m.group(2)),yr(m.group(3),year));return s,s,m
    return None,None,None
def sites_in(txt):
    t=' '+txt.lower()+' ';out=[]
    if ALL_RE.search(t):return 'ALL',True
    for k in sorted(ALIAS,key=len,reverse=True):   # longest alias first, and it consumes its text ("edin m3" beats "edin ")
        if k in t:
            t=t.replace(k,' ')
            for c in ALIAS[k]:
                if c not in out:out.append(c)
    return (out if out else 'ALL'),bool(out)
def has_site_or_date(line):
    l=' '+line.lower()+' '
    return bool(D3.search(line) or ALL_RE.search(l) or any(k in l for k in ALIAS))
def kind(txt):
    t=txt.lower()
    if 'deliveroo' in t:return 'Deliveroo'
    if 'slerp' in t:return 'Slerp'
    if 'opening' in t:return 'Event / New opening'
    if 'event' in t or 'workshop' in t or 'night' in t:return 'Event'
    if 'cook book' in t or 'cookbook' in t or 'pre order' in t:return 'E-commerce'
    if 'b2b' in t:return 'B2B'
    return 'Promotion'
items=[]
h=[re.sub(r'[^a-z]','',x.lower()) for x in rows[0]]
if 'start' in h and ('promotion' in h or 'name' in h):
    # plain table fallback
    col=lambda *n:next((i for i,x in enumerate(h) if x in n),None)
    I={'start':col('start'),'end':col('end'),'name':col('promotion','name'),'type':col('type'),'sites':col('sites'),'channel':col('channel'),'offer':col('offermechanic','offer'),'owner':col('owner'),'status':col('status'),'notes':col('notes'),'link':col('link')}
    def g(r,k):return (r[I[k]] if I[k] is not None and I[k]<len(r) else '').strip()
    def isod(v):
        for f in ('%Y-%m-%d','%d/%m/%Y','%d/%m/%y'):
            try:return datetime.datetime.strptime(v.strip(),f).date().isoformat()
            except ValueError:pass
    for r in rows[1:]:
        if not g(r,'name') or g(r,'status').lower() in ('cancelled','canceled'):continue
        sc,named=sites_in(g(r,'sites'))
        if sc!='ALL' and A.site not in sc and g(r,'sites').upper()!='ALL':
            if A.site.lower() not in g(r,'sites').lower():continue
        st=isod(g(r,'start'))
        if st:items.append({'start':st,'end':isod(g(r,'end')) if g(r,'end') else None,'name':g(r,'name'),'type':g(r,'type') or 'Promotion','sites':g(r,'sites') or 'ALL','scope':'site' if (sc!='ALL' or A.site.lower() in g(r,'sites').lower()) else ('all' if named or g(r,'sites').upper()=='ALL' else 'unnamed'),'offer':g(r,'offer'),'owner':g(r,'owner'),'notes':g(r,'notes'),'link':g(r,'link')})
    layout='table'
else:
    # Becca's month grid
    hdr=rows[0];year=None;cols=[]
    for ci,cell in enumerate(hdr):
        c=cell.strip().lower()
        if re.fullmatch(r'20\d\d',c):year=int(c);continue
        if c in MON:
            if year is None:year=datetime.date.today().year if MON[c]>=datetime.date.today().month-2 else datetime.date.today().year+1
            cols.append((ci,MON[c],year))
    if not cols:sys.exit('marketing calendar: no month columns in row 1, layout changed; last good file kept')
    # first year: the leftmost months are the current calendar year (the sheet starts October 2026, the 2027 marker comes later)
    first_year=min(y for _,_,y in cols)
    for r in rows[1:]:
        lab=(r[0] if r else '').strip().upper()
        if lab=='KEY':break
        for ci,mo,y in cols:
            txt=(r[ci] if ci<len(r) else '').strip()
            if not txt:continue
            st,en,m=parse_dates(txt,y)
            if not st:st=iso(1,mo,y);en=iso(1,mo+1,y) if mo<12 else iso(31,12,y);en=en and (datetime.date.fromisoformat(en)-datetime.timedelta(1)).isoformat() if mo<12 else en
            sc,named=sites_in(txt)
            if sc!='ALL' and A.site not in sc:continue
            lines=[x.strip() for x in txt.replace('\r','').split('\n') if x.strip()]
            nl=[];
            for x in lines:
                if nl and (has_site_or_date(x) or D4.search(x) or x.startswith('-')):break
                nl.append(x)
                if len(nl)==2 or (x==x.upper() and re.search('[A-Z]',x) and not x.endswith(':')):break   # 03/12/2026: an ALL CAPS line is the whole name
            name=' '.join(nl) if nl else txt
            name=D1.sub('',D2.sub('',D3.sub('',name))).strip(' :-,')
            if name==name.upper() and re.search('[A-Z]',name):   # 12 DAYS OF RAMEN - PAYOFF -> 12 Days of Ramen: Payoff
                name=' '.join(w.lower() if (k and w.lower() in ('of','for','the','and','on','a','in','with')) else w.capitalize() for k,w in enumerate(name.split())).replace(' - ',': ')
            rest=''
            for x in lines[len(nl):]:rest+=(' · '+x.lstrip('- ') if x.startswith('-') or not rest else ' '+x)
            rest=rest.strip(' ·')
            if not m:rest=(rest+' · ' if rest else '')+'whole month, no dates in the calendar' 
            if m:rest=re.sub(r'\s{2,}',' ',rest.replace(m.group(0),'')).strip(' ·,-')
            if rest.lower() in ('live','ends','starts','starts:'):rest=''
            rest=rest[:1].upper()+rest[1:]
            if re.search(r'launch|pre order|live on',txt,re.I) and st==en:en=None  # a launch is a start, not a one day event
            key=(name,st,en)
            if any((i['name'],i['start'],i['end'])==key for i in items):continue   # the same cell repeated in two month columns
            # 20/10/2026 (Michael): scope = site (names this site or its city), all (says all sites / all locations), unnamed (no site in the cell). The page shows site and all only.
            items.append({'start':st,'end':en,'name':name,'type':kind(txt),'sites':'ALL' if sc=='ALL' else ', '.join(sc),'scope':'site' if sc!='ALL' else ('all' if named else 'unnamed'),'offer':rest,'owner':'','notes':'' if named or sc=='ALL' else '','link':'','src':'grid','confirmed':bool(m)})
    layout='month grid'
# ---- 03/12/2026 (Michael): Events tab first; the month grid only adds what the Events tab does not have yet ----
def events_for_site(rows):
    h=[re.sub(r'[^a-z]','',x.lower()) for x in rows[0]]
    col=lambda *n:next((i for i,x in enumerate(h) if x in n),None)
    I={k:col(*v) for k,v in {'id':('eventid','id'),'name':('event','name','promotion'),'cat':('category','type'),'start':('start',),'end':('end',),'sites':('sites',),
        'details':('details',),'conf':('datesconfirmed',),'lead':('lead','owner'),'memo':('memolink',),'asana':('asanalink',),'notes':('notes',)}.items()}
    if I['name'] is None or I['start'] is None:return None,[]
    g=lambda r,k:(r[I[k]].strip() if I[k] is not None and I[k]<len(r) else '')
    def isod(v):
        for f in ('%Y-%m-%d','%d/%m/%Y','%d/%m/%y'):
            try:return datetime.datetime.strptime(v.strip()[:10],f).date().isoformat()
            except ValueError:pass
    allev=[];mine=[]
    for r in rows[1:]:
        st=isod(g(r,'start'))
        if not g(r,'name') or not st:continue
        en=isod(g(r,'end')) or st;nm=re.sub(r'\s+',' ',re.sub('\\s*[\u2013\u2014]\\s*',': ',g(r,'name'))).strip()
        allev.append({'name':nm,'start':st,'end':en})
        stx=g(r,'sites');sc,named=sites_in(stx) if stx else ('ALL',False)
        if sc!='ALL' and A.site not in sc:continue
        det=' · '.join(x for x in (g(r,'details'),g(r,'notes')) if x)
        mine.append({'start':st,'end':en,'name':nm,'type':g(r,'cat') or 'Promotion','sites':'ALL' if sc=='ALL' else ', '.join(sc),'scope':'site' if sc!='ALL' else ('all' if named else 'unnamed'),
            'offer':det,'owner':g(r,'lead'),'notes':'','link':g(r,'memo'),'memo':g(r,'memo'),'asana':g(r,'asana'),'id':g(r,'id'),'src':'events','confirmed':g(r,'conf').lower()!='no','sites_text':stx})
    return allev,mine
STOP={'the','and','for','off','live','all','promo','promotion','launch','site','sites','with','from','our'}
def toks(s):return {w for w in re.sub(r'[^a-z0-9% ]+',' ',s.lower()).split() if (len(w)>2 or w.isdigit()) and w not in STOP}
def on_events(g,allev):
    """True when a month grid entry is the same promotion as an Events row: most of the shorter name's words shared, dates overlapping (3 days of slack)."""
    a=toks(g['name']);gs=datetime.date.fromisoformat(g['start']);ge=datetime.date.fromisoformat(g['end'] or g['start']);sl=datetime.timedelta(3)
    for e in allev:
        b=toks(e['name'])
        if not a or not b:continue
        if len(a&b)/min(len(a),len(b))<0.6:continue
        if gs-sl<=datetime.date.fromisoformat(e['end']) and ge+sl>=datetime.date.fromisoformat(e['start']):return True
    return False
if layout=='month grid':
    allev=None
    try:
        erows=list(csv.reader(open(A.events_csv,encoding='utf-8'))) if A.events_csv else ([] if A.csv else sheet_values(SRC['id'],SRC.get('events_range',"'Events'!A1:L400")))
        if erows:allev,mine=events_for_site(erows)
    except Exception as e:print(f'promos {A.site}: Events tab not read ({str(e)[:160]}); month grid only')
    if allev:
        extra=[]
        for g in items:
            if on_events(g,allev):continue
            g['grid_only']=True
            if g['scope']=='unnamed':g['scope']='all';g['assumed_all']=True   # a grid only cell naming no site: taken as every site
            extra.append(g)
        items=mine+extra;layout='Events tab'+(f' + {len(extra)} month grid only' if extra else '')
items.sort(key=lambda x:(x['start'],x['name']))
out={'src':'2026-2027 MAKI & RAMEN OFFICIAL CALENDAR (marketing team sheet), service account read','pulled':datetime.date.today().isoformat(),'sheet':SRC.get('id'),'layout':layout,'items':items,
     'note':'One entry per promotion, event or campaign for this site. src events = a row of the Events tab (explicit sites, memo and Asana links); grid_only = on the month grid but not on the Events tab yet (dates and sites parsed from the free text cell; no site named = all sites, assumed_all). scope unnamed (Online and the like) is not shown on the page. end null = ongoing or no end given.'}
if A.check:
    old=json.load(open(P)) if os.path.exists(P) else {'items':[]}
    print(f'check: {len(items)} rows for {A.site}, stored {len(old["items"])}');[print(' ',i['start'],i['end'],i.get('src'),'GRID ONLY' if i.get('grid_only') else '',i['scope'],'|',i['name'],'|',i['sites'],'|',i['offer'][:90]) for i in items];sys.exit(0)
save(P,out);print(f'promos {A.site}: {len(items)} rows ({layout})')
