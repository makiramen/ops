"""Site Control Centre build. Data free: every figure comes from a feed file.
Usage: python3 build.py [--data DIR] [--out DIR] [--today YYYY-MM-DD]
Writes site_control_centre.html (artifact body), Site_Control_Centre_full.html (standalone, offline) and build_log.json.
A build that fails a check writes nothing, so the last good page stays live."""
import json,re,os,sys,datetime,argparse
ap=argparse.ArgumentParser();ap.add_argument('--data',default='.');ap.add_argument('--out',default='.');ap.add_argument('--today');ap.add_argument('--site')
A=ap.parse_args()
TODAY=datetime.date.fromisoformat(A.today) if A.today else datetime.date.today()
P=lambda f:os.path.join(A.data,f)
J=lambda f:json.load(open(P(f)))
R=lambda f:open(P(f)).read().strip()
def JD(f,d):
    try:return J(f)
    except Exception:return d
# Site config (sites.json): code, names, cluster, AM / DAM, league tier and which feeds exist for this site
SJ=json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'sites.json')))
CODE=A.site or JD('weekly.json',{}).get('site') or 'M14'
if CODE not in SJ['sites']:sys.exit(f'BUILD FAILED, nothing written: {CODE} not in sites.json')
SC=SJ['sites'][CODE];TIERS=SJ.get('tiers') or {}
TN=[] if SC.get('franchise') else [k for k,v in TIERS.items() if CODE in v]   # franchise (MAF3): never in a Maki League tier
SITE={'code':CODE,'name':SC['name'],'label':SC.get('label') or CODE,'cluster':SC.get('cluster',''),'od':SC.get('od',''),'am':SC.get('am',''),'dam':SC.get('dam',''),
      'tier':TN[0] if TN else None,'tiers':TIERS,'dec':(SJ.get('clusters') or {}).get(SC.get('cluster'),{}).get('dec',''),'sph':SC.get('sph',22),'gm':None,'tierSites':TIERS[TN[0]] if TN else [],'compTab':SC.get('compliance_tab'),
      'has':{'delivery':SC.get('delivery',True)!=False,'loyalty':bool(SC.get('loyalty_venue')),'mapal':bool(SC.get('mapal_location')),'broth':bool(SC.get('broth_label')),'comp':bool(SC.get('compliance_tab'))},
      'sites':[],'franchise':bool(SC.get('franchise')),'sphTab':bool(SC.get('sph_tab'))}   # 08/10/2026 (Michael): no site switcher on the page, a site sees only itself. 11/11/2026: franchise true (MAF3) = no league, no efficiency score, no fleet or cluster aggregate, FRANCHISE badge

# Weekly KPI rows and Deliveroo weekly (pull_amcc.py writes weekly.json)
W=J('weekly.json');main=W['main'];droo=W['droo']
D={r[0]:r for r in droo} if SC.get('delivery',True)!=False else {}  # no delivery site (sites.json delivery:false): no Deliveroo rows
DB=J('droo_backfill.json')  # Deliveroo backfill 01/10/2026: ops fill gaps only; Tax Invoice sales replace the row (orders, GMV, AOV)
for wc,v in DB['ops'].items():
    r=D.get(wc)
    if not r:continue
    for i,x in enumerate(v):
        if r[1+i] is None and x is not None:r[1+i]=x
for wc,(n,g) in DB['inv'].items():
    r=D.get(wc)
    if not r:continue
    if r[7] is None or r[8] is None:r[7]=g;r[8]=n;r[9]=round(g/n,2)
K=W['k'];WK=[]
R100=lambda v:100.0 if isinstance(v,(int,float)) and not isinstance(v,bool) and 99<=v<100 else v  # 26/11/2026 (Michael): Deliveroo open hours 99%+ shown as 100% on the page; data files keep the raw figure
ML=J('ml_weekly.json')['w']  # Mona Lisa weekly gap fill: stored values win
for r in main:
    o=dict(zip(K,r));d=D.get(r[0],[r[0]]+[None]*9)
    m=ML.get(r[0])
    if m:
        for k in ('sales','target','wage','hours','waste'):
            if o.get(k) is None and m.get(k) is not None:o[k]=m[k]
    o['d']=dict(zip(W['dk'][1:],d[1:]))
    if 'open' in o['d']:o['d']['open']=R100(o['d']['open'])  # 26/11/2026 (Michael): Deliveroo open hours 99%+ shown as 100%
    WK.append(o)
# 13/10/2026 (Michael): the week in progress is a week on the page too ("this week"), built week to date from the daily cash up.
# Sales, target, covers, SPH and wage % (sales weighted) are week to date; everything weekly only (food cost, hours, waste, league, efficiency) stays
# n/a until the week closes. The last closed week is "last week" and keeps the KPI sheet and sign off.
_mon=TODAY-datetime.timedelta(TODAY.weekday())
if not WK or _mon.isoformat()>WK[-1]['wc']:   # 11/11/2026: a brand new site with no closed week at source (MAF3 before the AM CC carries it) still gets this week, so the page renders instead of failing on an empty week list
    _dl=JD('daily.json',{});_days=[k for k in sorted(_dl) if k>=_mon.isoformat() and k<=TODAY.isoformat()]
    _s=sum((_dl[k][0] or 0) for k in _days);_t=sum((_dl[k][1] or 0) for k in _days);_c=sum((_dl[k][2] or 0) for k in _days)
    _lw=[(k,_dl[k]) for k in _days if _dl[k][6] is not None and _dl[k][0]];_wg=round(sum(v[6]*v[0] for k,v in _lw)/sum(v[0] for k,v in _lw),2) if _lw else None
    _o={k:None for k in K};_o.update(wc=_mon.isoformat(),sales=round(_s,2) if _days else None,target=round(_t,2) if _days else None,covers=_c if _days else None,
        sph=round(_s/_c,2) if _c else None,wage=_wg,open=True,wtd=len(_days),d=dict(zip(W['dk'][1:],[None]*(len(W['dk'])-1))))
    WK.append(_o)

# GM/HC and AM meeting notes
N=J('notes.json');out={}
for k,v in N.items():
    items=[]
    for s in v['i']:
        if re.search(r'disciplinary|Gemma',s,re.I):continue
        s=s.replace(' \u2014 ',': ').replace('\u2014',', ').replace('\u2013','-')
        s=re.sub(r'^Region-wide \(North England & Midlands\): ','Region: ',s)
        items.append(s)
    out[k]={'i':items,'a':v['a']}

# Freshness: every feed gets an as-of date and a maximum age in days
def d10(s):
    try:return datetime.date.fromisoformat(str(s)[:10])
    except Exception:return None
def wkend(keys):
    ks=[k for k in keys if d10(k)];return d10(max(ks))+datetime.timedelta(6) if ks else None
def kobas(s):
    m=re.search(r'(\d{1,2}) ([A-Z][a-z]{2})',s or '')
    if not m:return None
    d=datetime.datetime.strptime(f"{m.group(1)} {m.group(2)} {TODAY.year}",'%d %b %Y').date()
    return d if d<=TODAY else d.replace(year=d.year-1)
MP=JD('mapal.json',{'f':[],'to':None,'src':'Mapal forms not pulled yet'})
RI=JD('revintel.json',{'r':[],'tax':{},'praise':{},'ann':{},'built':None,'to':None,'src':'Reviews Intelligence not pulled yet'})
SITE['gm']=SC.get('gm') or RI.get('gm')   # sites.json gm wins (Michael 08/10: M7 GM is Rory Ferguson)
ACTS=JD('actions.json',[])+JD('amcc_actions.json',[])
# Asana sync (pull_asana.py writes asana.json): link each action to its task, Completed in Asana = Completed here, tasks made in Asana show too
AS=JD('asana.json',{});AT={t['gid']:t for t in AS.get('tasks',[])};AMAP=AS.get('map',{})
ANAMES={k.lower():v for k,v in ((SJ['sources'].get('asana') or {}).get('names') or {}).items()}
for t in AS.get('tasks',[]):
    if t.get('o') and t['o'].lower() in ANAMES:t['o']=ANAMES[t['o'].lower()]  # email shown as a name
for a in ACTS:
    g=AMAP.get(str(a['id']))
    if g and g in AT:
        t=AT[g];a['gid']=g;a['ag']=1
        if t['c']:a['s']='closed';a['ca']=t.get('ca')
        if t.get('d'):a['d']=t['d']
    elif g:a['s']='removed'  # 20/10/2026 (Michael): the task was deleted in Asana, so the action comes off the page
    elif (a.get('wc') or '')<(SJ['sources'].get('asana') or {}).get('from','9999'):a['loc']=1  # before the Asana go live: page only
LINKED=set(AMAP.values())
for t in AS.get('tasks',[]):
    if t['gid'] in LINKED:continue
    a={'id':'as'+t['gid'],'gid':t['gid'],'ag':1,'t':t['t'],'o':t.get('o') or 'Unassigned','d':t.get('d'),'src':'Asana','wc':t.get('cr')}
    if t['c']:a['s']='closed';a['ca']=t.get('ca')
    ACTS.append(a)
# Clean start 06/10/2026 (Michael, 08/10): no action or compliance history from before sources.cutoff shows on the page
CUT=(SJ.get('sources') or {}).get('cutoff') or '0000'
ACTS=[a for a in ACTS if (a.get('wc') or a.get('d') or '9999')>=CUT and a.get('s')!='removed']
MCOMP=JD('mcomp.json',{'w':[],'chain':[],'to':None,'src':'Mapal compliance not pulled yet'})
CUTW=(datetime.date.fromisoformat(CUT)-datetime.timedelta(datetime.date.fromisoformat(CUT).weekday())).isoformat() if CUT!='0000' else '0000'
MCOMP['w']=[w for w in MCOMP.get('w',[]) if str(w[0])>=CUTW];MCOMP['chain']=[c for c in MCOMP.get('chain',[]) if str(c[0])>=CUTW]
SITE['asana']={'hook':(SJ['sources'].get('asana') or {}).get('webapp'),'on':bool(AS),'k':(SJ['sources'].get('asana') or {}).get('key') or ''}  # 10/12/2026: shared key sent with every call to the web app
_gr=SJ['sources'].get('google_reply') or {};SITE['gk']=_gr.get('key') or '';SITE['greply']=_gr.get('webapp') if (not _gr.get('sites') or CODE in _gr['sites']) else None  # 13/10/2026: Apps Script that posts review replies to Google
MT=JD('maint.json',{'pulled':None,'open':[],'done':[],'recap':{'items':[]},'n':{}});PPM=JD('ppm.json',{'asof':None,'items':[]})
dly=J('daily.json');cov=J('covers.json');dlv=J('delivery.json') if SC.get('delivery',True)!=False else {'d':{}};
DD=JD('droo_daily.json',{'src':'Deliveroo daily not pulled yet','to':None,'d':{},'w':{}}) if SC.get('delivery',True)!=False else {'src':'Deliveroo daily: no delivery at this site','to':None,'d':{},'w':{}}  # pull_deliveroo_daily.py
def _dd100(DD):
    for tk,kk in (('d','k'),('w','wk')):
        ks=DD.get(kk) or [];tb=DD.get(tk) or {}
        if 'open_pct' not in ks:continue
        ix=ks.index('open_pct')
        for r in tb.values():
            if isinstance(r,list) and len(r)>ix:r[ix]=R100(r[ix])
_dd100(DD)
br=J('broth.json');rv=J('reviews.json');loy=J('loyalty.json')
BUD=JD('budget.json',{'src':'Budget burn not pulled yet','pulled':None,'as_at':None,'cap':None,'ledger':{},'wk':{}});PRM=JD('promos.json',{'src':'Marketing calendar not pulled yet','pulled':None,'items':[]})  # 20/10/2026 (Michael): Budget burn on Stock & Cost, Marketing tab
# 21/10/2026 (Michael): promo briefs from the marketing Drive, matched to this site; the page shows only those in play, click for the full brief
try:
    _pb=json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'pipeline','promo_briefs.json'),encoding='utf-8'))
    PRM['briefs']=[x for x in _pb.get('items',[]) if x.get('sites') and ('ALL' in x['sites'] or CODE in x['sites'])];PRM['briefs_read']=_pb.get('read')
except Exception as _e:
    print('promo briefs not read:',_e);PRM['briefs']=[]
# 11/11/2026 (Michael): the AM Control Centre dictates the broth spec. Site CC reads the spec from the latest AM CC Broth tab file (data/broth/broth_wc_*.json, pork = Tonkotsu, chicken = Tori Paitan), no amber band; sites.json broth_spec is only a fallback if no AM CC file is found
import glob as _glob
_amb=sorted(_glob.glob(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),'data','broth','broth_wc_*.json')))
_ams=None
for _f in reversed(_amb):
    try:
        _s=json.load(open(_f,encoding='utf-8')).get('spec') or {}
        if _s.get('pork') and _s.get('chicken'):_ams=_s;break
    except Exception as _e:print('AM CC broth spec not read from',_f,_e)
if _ams:br['spec']={'tk':_ams['pork'],'tp':_ams['chicken'],'tka':None,'tpa':None}
else:
    print('WARNING: no AM CC broth spec found, falling back to sites.json broth_spec')
    _bs=SJ['sources'].get('broth_spec')
    if _bs:br['spec']={'tk':_bs['tk']['g'],'tp':_bs['tp']['g'],'tka':_bs['tk'].get('a'),'tpa':_bs['tp'].get('a')}
LY=JD('ly.json',{'src':'Auto Cash Up, Raw Data 2 (last year)','pulled':None,'from':None,'to':None,'d':{}})  # pull_cashup_ly.py: last year's days for the year on year comparison
mx=lambda o:max(o) if o else None
FEEDS=[  # name, as of, max age days
 ('Weekly KPIs',wkend([r[0] for r in main]),9),('Deliveroo weekly',wkend([r[0] for r in droo]),9),
 ('Daily cash up',d10(mx(dly)),2),('Covers',d10(mx(cov['d'])),2),('Delivery sales',d10(mx(dlv['d'])),2),('Deliveroo daily',d10(DD.get('to')),2),
 ('Labour budget',wkend(J('labour.json')['d']),9),('Efficiency',wkend(J('eff.json')),9),('Estate ladder',wkend(J('effall.json')),9),
 ('Broth',d10(br.get('to')),2),('Budget burn',d10(BUD.get('through')),3),('Marketing calendar',d10(PRM.get('pulled')),3),('Last year',d10(LY.get('pulled')),3),('Google reviews',d10(rv.get('built')),2),('Loyalty',d10(loy.get('to')),2),
 ('Key lines',kobas(J('keyline.json').get('pulled')),2),('Meeting notes',wkend(N)+datetime.timedelta(2) if N else None,10),('Reviews intelligence',d10(RI.get('built')),3),('Mapal compliance',d10(JD('mcomp.json',{}).get('to')),9),
 ('Compliance',d10(J('compliance.json').get('pulled')),8),('Team',d10(J('team.json').get('pulled')),8),('Sales mix',d10(JD('mix.json',{}).get('pulled')),3),('EOTM',d10(J('eotm.json').get('pulled')),35),('Mapal forms',d10(MP.get('to')),3),('Maintenance',d10(MT.get('pulled')),2),('PPM schedule',d10(PPM.get('asof')),35),('Asana actions',d10(AS.get('pulled')),2)]
# Feeds that do not exist for this site (no source in sites.json) are n/a, not late
NA={'Deliveroo weekly':not SITE['has']['delivery'],'Delivery sales':not SITE['has']['delivery'],'Deliveroo daily':not SITE['has']['delivery'],'Loyalty':not SITE['has']['loyalty'],'Broth':not SITE['has']['broth'],'Mapal forms':not SITE['has']['mapal'],'Mapal compliance':not SITE['has']['mapal'],'Compliance':not J('compliance.json').get('pulled'),'Last year':not LY.get('d'),'Budget burn':not BUD.get('ledger'),'Marketing calendar':not PRM.get('pulled'),
    'Efficiency':SITE['franchise'],'Estate ladder':SITE['franchise'],'Team':not J('team.json').get('pulled'),'Sales mix':not JD('mix.json',{}).get('pulled'),'Key lines':not J('keyline.json').get('pulled'),'EOTM':not J('eotm.json').get('pulled'),'PPM schedule':not PPM.get('items'),'Asana actions':not (SC.get('asana_section') and AS)}
LOG=[];STALE=[]
for n,asof,mx in FEEDS:
    if NA.get(n) and (asof is None or n in ('Deliveroo weekly','Delivery sales','Deliveroo daily') or (SITE['franchise'] and n in ('Efficiency','Estate ladder'))):LOG.append({'feed':n,'asof':None,'status':'n/a'});continue
    age=(TODAY-asof).days if asof else None
    st='missing' if asof is None else ('stale' if age>mx else 'ok')
    LOG.append({'feed':n,'asof':asof.isoformat() if asof else None,'age_days':age,'max_days':mx,'status':st})
    if st!='ok':STALE.append([n,asof.strftime('%d/%m') if asof else 'n/a'])

C=lambda o:json.dumps(o,ensure_ascii=False,separators=(',',':'))
# 13/11/2026 (Michael x Remy): hours worked per day from the nightly Kobas pull (data/kobas/wc_*.json), for cost per labour hour and sales per labour hour
import glob as _g
KH={}
for _f in sorted(_g.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','data','kobas','wc_*.json'))):
    try:
        for _d,_v in ((json.load(open(_f)).get('sites') or {}).get(CODE) or {}).get('days',{}).items():
            _l=(_v or {}).get('labour') or {};_h=_l.get('hours')
            if _h:KH[_d]=[round(_h,2),_l.get('hours_foh') or None,_l.get('hours_boh') or None]   # total, FOH, BOH (FOH and BOH from Rotas > Hours Worked)
    except Exception:pass
T={'__TODAY__':TODAY.isoformat(),'__WK__':json.dumps(WK,separators=(',',':')),'__STAND__':R('stand.json'),'__EALL__':R('effall.json'),
   '__EFF__':R('eff.json').replace(' \u2014 ',', ').replace('\u2014',', '),'__LOY__':R('loyalty.json'),'__MIX__':C(JD('mix.json',{})),'__COV__':R('covers.json'),'__DEL__':C(dlv),'__DROO__':C(DD),
   '__ACTS__':C(ACTS),'__COMP__':C(J('compliance.json')),'__TEAM__':C(J('team.json')),'__GAPS__':C(J('gaps.json')),'__DAILY__':R('daily.json'),
   '__KL__':C(J('keyline.json')),'__BROTH__':C(br),'__LY__':C(LY),'__REV__':R('reviews.json'),'__LAB__':R('labour.json'),'__KH__':C(KH),'__EOTM__':C(J('eotm.json')),'__NOTES__':C(out),'__MAPAL__':C(MP).replace(' \u2014 ',', ').replace('\u2014',', ').replace('\u2013','-'),'__MCOMP__':C(MCOMP),'__RI__':C(RI).replace(' \u2014 ',', ').replace('\u2014',', ').replace('\u2013','-'),'__SITE__':C(SITE),'__MAINT__':C(MT).replace(' \u2014 ',', ').replace('\u2014',', ').replace('\u2013','-'),'__PPM__':C(PPM),'__BUD__':C(BUD).replace(' \u2014 ',', ').replace('\u2014',', ').replace('\u2013',' to '),'__PROMO__':C(PRM).replace(' \u2014 ',', ').replace('\u2014',', ').replace('\u2013','-')}
s=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'src.html')).read()
ND=lambda v:v.replace(' \u2014 ',', ').replace('\u2014',', ').replace('\u2013','-')  # feed text (reviews, notes, actions) never brings a dash in
import sys as _s;_s.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','builders'))
from usage_beacon import LOG_URL as _logurl  # 20/10/2026: the gate posts 'entered' rows (position, no names) to the same Area Room log sheet as the beacon
T['__LOGURL__']=_logurl
# 14/12/2026: the shared 2027 OKR bands (repo root okr_targets.js) are inlined so every site page carries them
T['__OKR__']=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','okr_targets.js')).read()
for k,v in T.items():s=s.replace(k,ND(v))

# Stale feed bar: shows only when a feed is late, Maki orange, never hides the data
if STALE:
    s+=('\n<div id="sccStale" style="position:fixed;left:12px;right:12px;bottom:12px;z-index:9999;background:#fff;border:2px solid #E94E1B;border-radius:10px;'
        'padding:8px 12px;font:600 12px/1.4 system-ui,sans-serif;color:#0f172a;box-shadow:0 4px 14px rgba(15,23,42,.15)">'
        '<span style="color:#E94E1B">Late data:</span> '+', '.join(f'{n} (last {d})' for n,d in STALE)+
        ' <button onclick="this.parentNode.remove()" style="float:right;border:0;background:none;color:#475569;cursor:pointer;font:inherit">Hide</button></div>\n')

# Checks: no dashes, no unfilled token. Fail closed.
bad=[]
if '\u2014' in s or '\u2013' in s:bad.append('dash in output')
left=sorted(set(re.findall(r'__[A-Z]{2,8}__',s)))
if left:bad.append('unfilled tokens '+','.join(left))
if bad:sys.exit('BUILD FAILED, nothing written: '+'; '.join(bad))

os.makedirs(A.out,exist_ok=True)
def wr(f,t):
    p=os.path.join(A.out,f);open(p+'.tmp','w').write(t);os.replace(p+'.tmp',p)
wr('site_control_centre.html',s)
wr('t.js',s.split('<script>')[1].split('</script>')[0])
full='<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">\n'+s.split('</style>')[0]+'</style>\n</head>\n<body>\n'+s.split('</style>',1)[1]+'\n</body>\n</html>\n'
import sys as _s;_s.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','builders'))
from usage_beacon import inject as _beacon  # every page open logs a 'viewed' row to the Area Room log sheet (13/10/2026)
full=_beacon(full,'Site CC '+CODE)
wr('Site_Control_Centre_full.html',full)
wr('build_log.json',json.dumps({'site':CODE,'name':SITE['name'],'built':datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%MZ'),'today':TODAY.isoformat(),'feeds':LOG,'stale':len(STALE)},indent=1))
print('built',len(s),'stale feeds:',len(STALE),[x[0] for x in STALE])
