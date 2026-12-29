"""Operations SoT (16/12/2026, Michael): one Google Sheet he owns that holds a nightly copy of everything Operations runs on,
so the data sits in his Drive whoever owns the source.
Sheet: sites.json sources.ops_sot.id, shared with the service account as Editor (GOOGLE_SERVICE_ACCOUNT_JSON, write scope).
Tabs, each fully rewritten every run (a tab that fails keeps last night's copy; this script never fails the nightly):
  README            run time, row counts, where each tab comes from, anything that failed
  PPM               every planned maintenance and statutory item per site, from site_cc/data/<site>/ppm.json (Ross's Facilities app)
  PPM by region     items, overdue, % in date per region and per site
  Maintenance       open and closed jobs per site, from site_cc/data/<site>/maint.json (Maintenance Log form)
  Compliance sheets the regional Site Compliance Tracker lines per site (compliance.json), the fallback record
  Delivery issues   the Delivery Issues sheet, Sheet1, as logged
  Broth factory     the factory Refractometer form responses
  Food quality checks  the Random Dish Food Quality Check results from the Site CC Food Quality tab (29/12/2026), read through the
                    web app site_cc/FoodQuality.gs (op=list, runs as Michael, so the results sheet needs no sharing). Site TEST and voided checks left out.
                    The same rows are also saved as data/food_quality/checks.json, the published copy the team's Claude reads
  App <table>       every table of the Facilities app database, as it is (login, password, token and session columns left out)
Usage: export_ops_sot.py --root OPS_ROOT [--dry] [--db maintenance.db] [--fq list.json] [--xlsx out.xlsx]
  --dry builds the tabs and prints the counts without touching Google; --xlsx also saves them as a workbook; --fq reads a saved op=list answer instead of the web app."""
import argparse,datetime,glob,json,os,re,sqlite3,sys,time,urllib.request
HERE=os.path.dirname(os.path.abspath(__file__))
ap=argparse.ArgumentParser();ap.add_argument('--root',default=os.path.join(HERE,'..','..'))
ap.add_argument('--dry',action='store_true');ap.add_argument('--db');ap.add_argument('--fq');ap.add_argument('--xlsx')
A=ap.parse_args()
CFG=json.load(open(os.path.join(HERE,'..','sites.json')));SITES=CFG['sites'];SRC=CFG['sources']
SOT=(SRC.get('ops_sot') or {}).get('id')
DELIV=(SRC.get('delivery_issues') or {}).get('id');REFR=(SRC.get('refractometer') or {}).get('id')
DATA=os.path.join(HERE,'..','data');TODAY=datetime.date.today();NOW=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
TABS={};NOTES=[];FAIL=[]
def J(p):
    try:return json.load(open(p))
    except Exception:return {}
def live():
    return [c for c,v in SITES.items() if v.get('live')]
def cell(v):
    if v is None:return ''
    if isinstance(v,(int,float)):return v
    if isinstance(v,bytes):return f'({len(v)} bytes)'
    s=str(v);return s if len(s)<=4000 else s[:3990]+' (cut)'

# ---------------------------------------------------------------- PPM (Facilities app, already pulled per site)
def ppm():
    rows=[['Site','Name','Region','Item','Contractor','Next due','Every (months)','Last done','Status','Days overdue','Source','Link']]
    reg={};per={}
    for c in live():
        d=J(os.path.join(DATA,c,'ppm.json'));S=SITES[c]
        for it in d.get('items') or []:
            it=list(it)+['']*(7-len(it));due=it[2] or ''
            try:dd=datetime.date.fromisoformat(due)
            except ValueError:dd=None
            od=(TODAY-dd).days if dd and dd<TODAY else 0
            st='No date' if not dd else 'Overdue' if od else 'Due in 6 weeks' if (dd-TODAY).days<=42 else 'In date'
            rows.append([c,S.get('name',''),S.get('cluster',''),it[0],it[1] or '',due,it[3] or '',it[5] or '',st,od or '',it[4] or '',it[6] or ''])
            for k,b in ((S.get('cluster',''),reg),(c,per)):
                x=b.setdefault(k,[0,0]);x[0]+=1;x[1]+=1 if od else 0
    TABS['PPM']=rows
    pct=lambda n,o:round(100*(n-o)/n,1) if n else ''
    r2=[['Region or site','Items','Overdue','% in date','As of '+TODAY.isoformat()]]
    tn=sum(v[0] for v in reg.values());to=sum(v[1] for v in reg.values())
    r2.append(['All sites',tn,to,pct(tn,to),''])
    for k in sorted(reg):r2.append([k or '(no region)',reg[k][0],reg[k][1],pct(*reg[k]),''])
    r2.append(['','','','',''])
    for c in sorted(per,key=lambda c:(SITES[c].get('cluster',''),c)):r2.append([c+' '+SITES[c].get('name',''),per[c][0],per[c][1],pct(*per[c]),SITES[c].get('cluster','')])
    TABS['PPM by region']=r2
    NOTES.append(['PPM',len(rows)-1,"Ross's Facilities app, through site_cc/data/<site>/ppm.json"])

def maint():
    rows=[['Site','Name','Region','Logged','Job','Urgency','Status','Open?','Logged by','Carried out by','Completed','Cost','Notes','Picture']]
    for c in live():
        d=J(os.path.join(DATA,c,'maint.json'));S=SITES[c]
        for op,L in (('Open',d.get('open') or []),('Closed',d.get('done') or [])):
            for x in L:
                rows.append([c,S.get('name',''),S.get('cluster',''),x.get('d') or '',x.get('t') or '',x.get('pri') or '',x.get('st') or '',op,
                             x.get('by') or '',x.get('who') or '',x.get('comp') or '',x.get('cost') if x.get('cost') is not None else '',x.get('note') or '',x.get('pic') or ''])
    TABS['Maintenance']=rows;NOTES.append(['Maintenance',len(rows)-1,'Maintenance Log form, through site_cc/data/<site>/maint.json (open jobs and the last 30 days closed)'])

def comp():
    rows=[['Site','Name','Region','Item','Owner','Last done','Every (months)','Note','Tracker','Pulled']]
    for c in live():
        d=J(os.path.join(DATA,c,'compliance.json'));S=SITES[c]
        for it in d.get('items') or []:
            it=list(it)+['']*(5-len(it));rows.append([c,S.get('name',''),S.get('cluster',''),it[0],it[1],it[2],it[3],it[4],d.get('src',''),d.get('pulled') or ''])
    TABS['Compliance sheets']=rows;NOTES.append(['Compliance sheets',len(rows)-1,'Regional Site Compliance Tracker sheets (fallback record; the Facilities app is the record)'])

# ---------------------------------------------------------------- Google sheets read as they are
_svc=None
def svc():
    global _svc
    if _svc is None:
        from google.oauth2 import service_account
        from googleapiclient.discovery import build
        cred=service_account.Credentials.from_service_account_info(json.loads(os.environ['GOOGLE_SERVICE_ACCOUNT_JSON']),
                                                                   scopes=['https://www.googleapis.com/auth/spreadsheets'])
        _svc=build('sheets','v4',credentials=cred,cache_discovery=False).spreadsheets()
    return _svc
def call(req):
    for i in range(6):
        try:return req.execute()
        except Exception as e:
            st=getattr(getattr(e,'resp',None),'status',0)
            if st in (429,500,502,503) and i<5:time.sleep(15*(i+1));continue
            raise
def read(sid,rng):
    return call(svc().values().get(spreadsheetId=sid,range=rng,valueRenderOption='FORMATTED_VALUE')).get('values',[])
def copy_sheet(tab,sid,rng,why,keep=None):
    if not sid:FAIL.append(f'{tab}: no source id in sites.json');return
    try:
        v=read(sid,rng)
        if keep:v=[r[:keep] for r in v]
        if len(v)<2:raise ValueError('source came back empty')
        TABS[tab]=v;NOTES.append([tab,len(v)-1,why])
    except Exception as e:FAIL.append(f'{tab}: {str(e)[:160]}')

# ---------------------------------------------------------------- Random dish food quality checks (Site CC Food Quality tab)
FQ_QS=['c1','c2','c3','i1','i2','i3','p1','p2','p3','a1','a2','a3','l1','l2','l3','t1','t2','t3','o1'];FQ_RL={'P':'Pass','N':'Needs improvement','F':'Fail','X':'N/A'}
FQ_SKIP={'TEST'}      # test site, never a result (Michael 29/12/2026); voided checks are left out as well
def fq_rows():
    if A.fq:return json.load(open(A.fq,encoding='utf-8'))
    m=re.search(r"var FQ_API='([^']*)',FQ_KEY='([^']*)'",open(os.path.join(HERE,'..','src.html'),encoding='utf-8').read())
    if not m or not m.group(1):raise RuntimeError('FQ_API not set in src.html')
    for i in range(3):
        try:
            with urllib.request.urlopen(m.group(1)+'?key='+m.group(2)+'&op=list',timeout=120) as r:return json.load(r)
        except Exception:
            if i==2:raise
            time.sleep(20)
def fq_publish(rows,out):
    # 29/12/2026 (Michael: "a copy that is visible for Claude teams"): the same rows as a published file, next to the other feeds the
    # team's Claude reads with no login (raw.githubusercontent.com/makiramen/ops/main/data/food_quality/checks.json). Rewritten only on a good read.
    H=rows[0];K=['drawn_uk','submitted_uk','site','name','region','dish','category','auditor','chef','position','status','score','result','fails','needs_improvement',
                 'actions','open_actions','comments','photos']+FQ_QS+['id']
    L=[dict(zip(K,r)) for r in rows[1:]];per={}
    for x in L:
        b=per.setdefault(x['site'],{'site':x['site'],'name':x['name'],'region':x['region'],'submitted':0,'in_progress':0,'meets_standard':0,'needs_improvement':0,'below_standard':0,'open_actions':0,'last_submitted_uk':'','_s':[]})
        b['open_actions']+=x['open_actions'] or 0
        if x['status']!='Submitted':b['in_progress']+=1;continue
        b['submitted']+=1;b['last_submitted_uk']=x['submitted_uk']
        if isinstance(x['score'],(int,float)):b['_s'].append(x['score'])
        r=str(x['result']).lower();b['meets_standard' if r.startswith('meets') else 'needs_improvement' if r.startswith('needs') else 'below_standard']+=1
    for b in per.values():v=b.pop('_s');b['average_score']=round(sum(v)/len(v),1) if v else None
    d={'what':'Random Dish Food Quality Check results from the Site Control Centre Food Quality tab (Sophie Wang\'s check). One entry per drawn dish. Site TEST and voided checks are left out.',
       'how_to_read':'status Submitted = a finished check with score (0 to 100) and result; In progress = a dish drawn and not yet submitted, no score. 92+ with no fail meets standard; 80+ with overall quality not failed needs improvement; otherwise below standard. c1..o1 are the 19 questions (Pass, Needs improvement, Fail, N/A). Times are UK, day/month/year. Never estimate a figure that is not here.',
       'generated_utc':NOW,'source':'Google Sheet "Random Dish Food Quality Checks (Site CC)", tab Checks, through site_cc/FoodQuality.gs','left_out':out,
       'count':len(L),'by_site':sorted(per.values(),key=lambda b:b['site']),'checks':L}
    p=os.path.join(A.root,'data','food_quality','checks.json');os.makedirs(os.path.dirname(p),exist_ok=True)
    json.dump(d,open(p,'w',encoding='utf-8'),ensure_ascii=False,indent=1);print(f'food quality: published copy {len(L)} checks -> data/food_quality/checks.json')
def fq():
    j=fq_rows()
    if not j.get('ok') or not isinstance(j.get('rows'),list):raise RuntimeError('web app answered '+str(j.get('error') or 'no rows'))
    try:
        from zoneinfo import ZoneInfo
        UK=ZoneInfo('Europe/London')
    except Exception:UK=datetime.timezone.utc
    def uk(t):
        try:return datetime.datetime.fromisoformat(str(t).replace('Z','+00:00')).astimezone(UK).strftime('%d/%m/%Y %H:%M')
        except Exception:return ''
    txt=lambda v:("'"+v if v and v[0] in '=+-@' else v)      # same guard as the results sheet
    rows=[['Drawn at (UK)','Submitted at (UK)','Site','Name','Region','Dish','Category','Auditor','Chef','Position','Status','Score %','Result','Fails','Needs improvement',
           'Corrective actions','Open actions','Comments','Photos']+[q.upper() for q in FQ_QS]+['ID']]
    out=0
    for r in j['rows']:
        if not isinstance(r,dict):continue
        c=str(r.get('site') or '');st=r.get('status')
        if c.upper() in FQ_SKIP or st=='void':out+=1;continue
        S=SITES.get(c) or {};sub=st=='submitted';a=r.get('a') or {};acts=r.get('acts') or []
        rows.append([uk(r.get('at')),uk(r.get('sub')) if r.get('sub') else '',c,S.get('name',''),S.get('cluster',''),txt(str(r.get('dish') or '')),str(r.get('cat') or ''),txt(str(r.get('aud') or '')),txt(str(r.get('chef') or '')),str(r.get('pos') or ''),
            'Submitted' if sub else 'In progress',(r.get('score') if isinstance(r.get('score'),(int,float)) else '') if sub else '',str(r.get('result') or '') if sub else '',
            txt('; '.join(str(x) for x in r.get('fails') or [])),txt('; '.join(str(x) for x in r.get('ni') or [])),
            txt('; '.join(f"{x.get('t','')} ({x.get('o') or 'no owner'}{', due '+x['due'] if x.get('due') else ''}, {'done' if x.get('s')=='done' else 'open'})" for x in acts if isinstance(x,dict))),
            sum(1 for x in acts if isinstance(x,dict) and x.get('s')!='done'),txt(str(r.get('sum') or '')),
            ' '.join('https://drive.google.com/file/d/'+str(i)+'/view' for k in (r.get('ph') or {}) for i in (r['ph'][k] or []))]
            +[FQ_RL.get((a.get(q) or {}).get('r'),'') for q in FQ_QS]+[str(r.get('id') or '')])
    TABS['Food quality checks']=rows      # header only until the first real check: the tab is there from day one
    fq_publish(rows,out)
    NOTES.append(['Food quality checks',len(rows)-1,'Random Dish Food Quality Checks (Site CC), tab Checks, through the Food Quality web app. One row per drawn dish; an In progress row is a dish drawn and not yet submitted. Left out: site TEST and voided checks ('+str(out)+' this run)'])

# ---------------------------------------------------------------- Facilities app database, every table
HIDE_T=re.compile(r'user|login|session|token|alembic|sqlite_|migrat|auth|password|secret|api_?key',re.I)
HIDE_C=re.compile(r'pass|hash|token|secret|salt|api_?key|session',re.I)
def fetch_db():
    if A.db:return A.db
    tok=os.environ.get('PYTHONANYWHERE_TOKEN','').strip()
    if not tok:raise RuntimeError('no PYTHONANYWHERE_TOKEN')
    cache=os.path.join(os.environ.get('SCC_CACHE') or '/tmp','facilities_maintenance.db')
    if os.path.exists(cache) and time.time()-os.path.getmtime(cache)<3*3600:return cache
    req=urllib.request.Request('https://eu.pythonanywhere.com/api/v0/user/rossmward/files/path/home/rossmward/mysite/maintenance.db',headers={'Authorization':'Token '+tok})
    with urllib.request.urlopen(req,timeout=60) as r:b=r.read()
    if not b.startswith(b'SQLite format 3'):raise RuntimeError(f'download is not a SQLite file ({len(b)} bytes)')
    open(cache,'wb').write(b);return cache
def app_tables():
    try:db=sqlite3.connect(fetch_db())
    except Exception as e:FAIL.append(f'Facilities app database: {str(e)[:160]}');return
    names=[r[0] for r in db.execute("select name from sqlite_master where type='table' order by name")]
    skipped=[]
    for t in names:
        if HIDE_T.search(t):skipped.append(t);continue
        try:
            cols=[r[1] for r in db.execute(f'PRAGMA table_info("{t}")')]
            keep=[c for c in cols if not HIDE_C.search(c)]
            if not keep:skipped.append(t);continue
            q=', '.join(f'"{c}"' for c in keep)
            rows=[keep]+[[cell(v) for v in r] for r in db.execute(f'select {q} from "{t}" limit 20000')]
            tab=('App '+t)[:90];TABS[tab]=rows
            NOTES.append([tab,len(rows)-1,'Facilities app table '+t+(' (columns left out: '+', '.join(c for c in cols if c not in keep)+')' if len(keep)<len(cols) else '')])
        except Exception as e:FAIL.append(f'App {t}: {str(e)[:120]}')
    if skipped:NOTES.append(['(not copied)','', 'Facilities app tables left out on purpose (logins and sessions): '+', '.join(skipped)])

# ---------------------------------------------------------------- write
def write():
    meta=call(svc().get(spreadsheetId=SOT,fields='sheets.properties(sheetId,title,gridProperties)'))
    have={s['properties']['title']:s['properties'] for s in meta.get('sheets',[])}
    order=['README']+[t for t in TABS if t!='README']
    for tab in order:
        rows=TABS[tab];w=max(len(r) for r in rows);rows=[list(r)+['']*(w-len(r)) for r in rows]
        try:
            if tab not in have:
                r=call(svc().batchUpdate(spreadsheetId=SOT,body={'requests':[{'addSheet':{'properties':{'title':tab,'gridProperties':{'rowCount':max(len(rows)+50,100),'columnCount':max(w,8),'frozenRowCount':1}}}}]}))
                have[tab]=r['replies'][0]['addSheet']['properties']
            else:
                g=have[tab].get('gridProperties',{});need=[]
                if g.get('rowCount',0)<len(rows):need.append({'appendDimension':{'sheetId':have[tab]['sheetId'],'dimension':'ROWS','length':len(rows)-g.get('rowCount',0)+50}})
                if g.get('columnCount',0)<w:need.append({'appendDimension':{'sheetId':have[tab]['sheetId'],'dimension':'COLUMNS','length':w-g.get('columnCount',0)}})
                if need:call(svc().batchUpdate(spreadsheetId=SOT,body={'requests':need}))
            call(svc().values().clear(spreadsheetId=SOT,range=f"'{tab}'",body={}))
            for i in range(0,len(rows),5000):
                call(svc().values().update(spreadsheetId=SOT,range=f"'{tab}'!A{i+1}",valueInputOption='RAW',body={'values':rows[i:i+5000]}))
            print(f'ops sot: {tab} {len(rows)-1} rows')
        except Exception as e:print(f'!! ops sot: {tab} not written ({str(e)[:160]}); last copy kept')

def readme():
    r=[['Operations SoT','','']]
    r+=[['A nightly copy of everything Operations runs on. Do not type in this sheet: every tab is rewritten each night.','',''],
        ['Last run',NOW,''],['','',''],['Tab','Rows','Where it comes from']]+NOTES
    if FAIL:r+=[['','',''],['Not refreshed this run (last copy kept)','','']]+[[f,'',''] for f in FAIL]
    TABS['README']=r

def main():
    for f in (ppm,maint,comp):
        try:f()
        except Exception as e:FAIL.append(f'{f.__name__}: {str(e)[:160]}')
    if not A.dry:
        copy_sheet('Delivery issues',DELIV,"'Sheet1'!A1:H",'Delivery Issues, Maki Ramen Group, Sheet1 (as logged; dates are month/day/year)',keep=8)
        copy_sheet('Broth factory',REFR,"'Form Responses 1'!A1:F",'Factory Refractometer Reading form (column F is the reading after ice)',keep=6)
    if A.fq or not A.dry:
        try:fq()
        except Exception as e:FAIL.append(f'Food quality checks: {str(e)[:160]}')
    if A.db or not A.dry:app_tables()
    readme()
    for t,v in TABS.items():print(f'  {t}: {len(v)-1} rows')
    for f in FAIL:print('  !!',f)
    if A.xlsx:
        import openpyxl
        wb=openpyxl.Workbook();wb.remove(wb.active)
        for t in ['README']+[t for t in TABS if t!='README']:
            ws=wb.create_sheet(t[:31])
            for r in TABS[t]:ws.append([cell(v) for v in r])
            ws.freeze_panes='A2'
        wb.save(A.xlsx)
    if A.dry:return
    if not SOT:print('ops sot: no sources.ops_sot.id in sites.json, nothing written');return
    write()

try:main()
except Exception as e:print('!! ops sot: run failed, sheet left as it was:',str(e)[:200])
sys.exit(0)
