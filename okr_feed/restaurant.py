"""2027 OKR feeder, build 1: Restaurant (Scotland, North, South).
Reads only files already in this repo (site_cc/data/<site>/*.json and data/all_sites_wc_*.json), so it runs in the cloud with the Mac off.
Writes data/okr_feed/restaurant_<YYYY-MM>.json: one figure per Auto KR per region for the month (month to date for the current month).
It does NOT write to any Google Sheet. The sheet writer is a separate step that runs only after Michael's yes.

Rulings (Michael, 21/12/2026): Mapal = compliance %; variance = pooled (each site week's absolute % weighted by its sales, KR stays within 5%);
Google = the month's reviews; a shut day carries no target; H&S and fire = site_cc ppm.json items in date (not the AMs' manual trackers);
Ikigai 2 judged alone on SPH; Maki Nori out; franchise separate; returning = members with 2+ visits in the month (data/okr_feed/trifft_<month>.json, built by pull_trifft.py);
daily data wherever it exists, weekly data counts in the month of the week's Monday; regional figures are pooled, not averaged.
Usage: python3 okr_feed/restaurant.py 2026-11 [--sites]"""
import json,os,sys,glob,datetime,collections
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
J=lambda *p:json.load(open(os.path.join(ROOT,*p)))
def jtry(*p):
    try:return J(*p)
    except Exception:return None
REG={'Scotland & Newcastle':'Scotland','North England & Midlands':'North','South England':'South'}
OUT_SITES={'MakiNori'}          # closed for good, removed completely
SPH_ALONE={'IKI2'}              # judged alone on a flat 22.50
def sites():
    S=J('site_cc','sites.json')['sites']
    return {k:REG[v['cluster']] for k,v in S.items() if v.get('cluster') in REG and not v.get('franchise') and k not in OUT_SITES}
def monday(d):
    d=datetime.date.fromisoformat(d);return (d-datetime.timedelta(d.weekday())).isoformat()
def pool(pairs):
    """weighted mean of (value, weight) pairs, None safe"""
    p=[(v,w) for v,w in pairs if v is not None and w]
    return sum(v*w for v,w in p)/sum(w for _,w in p) if p else None
def site_month(code,ym):
    D='site_cc','data',code
    o={'code':code};inm=lambda d:d[:7]==ym
    dly=jtry(*D,'daily.json') or {}
    days={d:r for d,r in dly.items() if inm(d)}
    o['days']=len(days)
    o['sales']=sum(r[0] for r in days.values())
    o['target']=sum(r[1] or 0 for r in days.values());o['days_no_target']=sum(1 for r in days.values() if not r[1])
    o['covers']=sum(r[2] or 0 for r in days.values())
    o['sph_num']=sum((r[3] or 0)*(r[2] or 0) for r in days.values() if r[3]);o['sph_den']=sum((r[2] or 0) for r in days.values() if r[3])
    o['labour']=sum(r[0]*r[6]/100 for r in days.values() if r[6] is not None);o['labour_sales']=sum(r[0] for r in days.values() if r[6] is not None)
    # last year, same calendar days shifted 364 days (same weekday)
    ly=(jtry(*D,'ly.json') or {}).get('d',{})
    lyd=[ly.get((datetime.date.fromisoformat(d)-datetime.timedelta(364)).isoformat()) for d in days]
    o['ly_days']=sum(1 for x in lyd if x);o['ly_sales']=sum(x[0] for x in lyd if x);o['ly_covers']=sum(x[1] for x in lyd if x);o['ly_delivery']=sum((x[2] or 0) for x in lyd if x)
    dl=(jtry(*D,'delivery.json') or {}).get('d',{})
    o['delivery']=sum((dl[d][1] or 0) for d in days if d in dl)
    # like for like (Michael 21/12): a day counts only if the site had delivery sales on the same weekday last year; a site with no base stays out
    lyv=lambda d:((ly.get((datetime.date.fromisoformat(d)-datetime.timedelta(364)).isoformat()) or [0,0,0])[2] or 0)
    o['delivery_like']=sum((dl[d][1] or 0) for d in days if d in dl and lyv(d)>0);o['ly_delivery_like']=sum(lyv(d) for d in days if d in dl and lyv(d)>0)
    o['delivery_like_days']=sum(1 for d in days if d in dl and lyv(d)>0)
    # weekly figures (week counts in the month of its Monday)
    W=jtry(*D,'weekly.json') or {};k=W.get('k',[]);ix={n:i for i,n in enumerate(k)}
    wk=[r for r in W.get('main',[]) if inm(r[0])]
    g=lambda r,n:r[ix[n]] if n in ix and ix[n]<len(r) else None
    o['waste']=sum(g(r,'waste') or 0 for r in wk if g(r,'waste') is not None and g(r,'sales'));o['waste_sales']=sum(g(r,'sales') or 0 for r in wk if g(r,'waste') is not None and g(r,'sales'))
    fv=[abs(g(r,'fv')) for r in wk if g(r,'fv') is not None];dv=[abs(g(r,'dv')) for r in wk if g(r,'dv') is not None]
    o['fv']=sum(fv)/len(fv) if fv else None;o['dv']=sum(dv)/len(dv) if dv else None
    o['fv_in']=None if not fv else all(x<=5 for x in fv);o['dv_in']=None if not dv else all(x<=5 for x in dv)
    # pooled variance: each stocktake week's absolute % weighted by that week's sales
    for n in('fv','dv'):
        ww=[(abs(g(r,n)),g(r,'sales')) for r in wk if g(r,n) is not None and g(r,'sales')]
        o[n+'_num']=sum(a*b for a,b in ww);o[n+'_den']=sum(b for _,b in ww)
    wl=jtry(*D,'labour.json') or {}
    o['ml_labour']=sum(v[1] or 0 for d,v in wl.get('d',{}).items() if inm(d) and v[1]);
    o['ml_sales']=sum(g(r,'sales') or 0 for r in wk if (wl.get('d',{}).get(r[0]) or [0,0])[1])
    # Google reviews dated in the month
    R=jtry(*D,'reviews.json') or {};rv=[r for r in R.get('r',[]) if inm(r['d'])]
    o['rev_n']=len(rv);o['rev_sum']=sum(r['s'] for r in rv)
    neg=[r for r in rv if r['s']<=3]
    o['neg_n']=len(neg);o['neg_service']=sum(1 for r in neg if any(i[0] in('service','speed') for i in r.get('i',[])))
    o['neg_food']=sum(1 for r in neg if any(i[0]=='food' for i in r.get('i',[])))
    # Deliveroo: weekly hub rows (rating, open, prep, inaccurate, rider wait), weighted by orders
    dk={n:i for i,n in enumerate(W.get('dk',[]))}
    dw=[r for r in W.get('droo',[]) if inm(r[0])]
    h=lambda r,n:r[dk[n]] if n in dk and dk[n]<len(r) else None
    for n in ('r','open','prep','inacc','rider'):
        o['droo_'+n]=pool((h(r,n),h(r,'orders') or 0) for r in dw)
    o['droo_orders']=sum(h(r,'orders') or 0 for r in dw);o['droo_sales']=sum(h(r,'sales') or 0 for r in dw)
    # Mapal weekly compliance: [week, on time %, open deviations, flag, compliance %, done, total]
    mc=[r for r in (jtry(*D,'mcomp.json') or {}).get('w',[]) if inm(r[0])]
    o['mapal_done']=sum(r[5] or 0 for r in mc if r[6]);o['mapal_total']=sum(r[6] or 0 for r in mc if r[6])
    o['mapal_ontime']=pool((r[1],r[6] or 0) for r in mc)
    # Mapal forms in the month: [date, form, score %, ...]
    F=collections.defaultdict(list)
    for r in (jtry(*D,'mapal.json') or {}).get('f',[]):
        if inm(r[0]) and r[2] is not None:F[r[1]].append(r[2])
    o['forms']={k:[round(sum(v)/len(v),1),len(v)] for k,v in F.items()}
    # who submitted each form in the month (for the cross audits: an audit only counts as cross when the other side did it)
    o['form_by']={}
    for r in (jtry(*D,'mapal.json') or {}).get('f',[]):
        if inm(r[0]):o['form_by'].setdefault(r[1],[]).append(str(r[7] or ''))
    # H&S and fire compliance: site_cc ppm.json (Mapal certs plus Facilities app). item = [name, contractor, NEXT DUE, months, note, last done, link]
    # in date = next due on or after the month end (today for the running month). No next due date = not in date.
    end=(datetime.date.fromisoformat(ym+'-01')+datetime.timedelta(32)).replace(day=1)-datetime.timedelta(1)
    ref=min(end,datetime.date.today()).isoformat()
    it=(jtry(*D,'ppm.json') or {}).get('items',[])
    o['comp_total']=len(it);o['comp_ok']=sum(1 for x in it if x[2] and str(x[2])[:10]>=ref)
    o['comp_late']=[x[0] for x in it if not(x[2] and str(x[2])[:10]>=ref)]
    return o
def region(rows,ym,reg_name=None):
    s=lambda k,f=None:sum((r[k] or 0) for r in rows if (f is None or f(r)))
    pct=lambda a,b:round(a/b*100,2) if b else None
    core=[r for r in rows if r['code'] not in SPH_ALONE]
    o={}
    o['RO1 KR 1 Sales vs target %']=pct(s('sales',lambda r:r['target']),s('target'))
    o['RO1 KR 2 SPH']=round(s('sph_num',lambda r:r in core)/s('sph_den',lambda r:r in core),2) if s('sph_den',lambda r:r in core) else None
    o['RO1 KR 3 Delivery growth vs last year % (KPI sheets / cash up, all platforms, like for like)']=round((s('delivery_like')/s('ly_delivery_like')-1)*100,1) if s('ly_delivery_like') else None
    o['(delivery: sites with a base last year)']=f"{sum(1 for r in rows if r['delivery_like_days'])} of {len(rows)}"
    o['RO2 KR 1 Operational wage %']=pct(s('labour'),s('labour_sales'))
    f=[r for r in rows if r['fv_in'] is not None];d=[r for r in rows if r['dv_in'] is not None]
    o['RO2 KR 5 Food variance, pooled %']=round(s('fv_num')/s('fv_den'),2) if s('fv_den') else None
    o['(food variance: sites inside 5%)']=f"{sum(r['fv_in'] for r in f)} of {len(f)}"
    o['RO2 KR 6 Wastage % of sales']=pct(s('waste'),s('waste_sales'))
    o['RO2 KR 7 Drinks variance, pooled %']=round(s('dv_num')/s('dv_den'),2) if s('dv_den') else None
    o['(drinks variance: sites inside 5%)']=f"{sum(r['dv_in'] for r in d)} of {len(d)}"
    o['RO3 KR 1 Google rating (month reviews)']=round(s('rev_sum')/s('rev_n'),2) if s('rev_n') else None
    o['RO3 KR 1 reviews counted']=s('rev_n')
    o['RO3 KR 3 Service share of negatives %']=pct(s('neg_service'),s('neg_n'))
    o['RO4 KR 2 Food share of negatives %']=pct(s('neg_food'),s('neg_n'))
    o['negatives counted']=s('neg_n')
    for n,lab in(('r','RO5 KR 1 Deliveroo rating'),('open','RO5 KR 3 Open rate %'),('prep','RO5 KR 4 Prep minutes'),('inacc','RO5 KR 5 Inaccurate %'),('rider','RO5 KR 6 Rider wait %')):
        v=pool((r['droo_'+n],r['droo_orders']) for r in rows);o[lab]=round(v,2) if v is not None else None
    o['RO6 KR 1 Mapal compliance %']=pct(s('mapal_done'),s('mapal_total'))
    v=pool((r['mapal_ontime'],r['mapal_total']) for r in rows);o['(Mapal on time %, not the KR)']=round(v,1) if v is not None else None
    # cross audits (Michael 28/12: both are the hygiene checks): AM audits BOH = BOH Hygiene Check, EC audits FOH = Monthly FOH Audit; share of sites with the form done in the month
    for form,lab in(('Food quality check','RO4 KR 1 Food quality check %'),('BOH Hygiene Check','RO4 KR 5 Hygiene audit %'),('BOH Hygiene Check','RO3 KR 5 Cross audit, AM audits BOH: sites done %'),('Monthly FOH Audit','RO4 KR 6 Cross audit, EC audits FOH: sites done %')):
        have=[r for r in rows if form in r['forms']]
        if 'sites done' in lab:
            side=AMS if 'AM audits' in lab else ECS
            done=[r for r in rows if any(n.startswith(side) for n in r['form_by'].get(form,[]))]
            o[lab]=pct(len(done),len(rows));o['('+lab.split(':')[0][9:].lower()+': sites with the form from anyone)']=f"{len([r for r in rows if form in r['form_by']])} of {len(rows)}"
        else:
            v=pool((r['forms'][form][0],r['forms'][form][1]) for r in have);o[lab]=round(v,1) if v is not None else None
            o[lab+' sites with a form']=f'{len(have)} of {len(rows)}'
    o['RO6 KR 2 H&S and fire items in date %']=pct(s('comp_ok'),s('comp_total'))
    o['(H&S items in date)']=f"{s('comp_ok')} of {s('comp_total')}"
    T=((jtry('data','okr_feed',f'trifft_{ym}.json') or {}).get('regions') or {}).get(reg_name) or {}
    o['RO3 KR 6 Returning customers in app %']=T.get('pct')
    o['(returning: members 2+ visits of members)']=f"{T.get('returning')} of {T.get('members')}" if T else None
    o['_sites']=[r['code'] for r in rows];o['_sales']=round(s('sales'),2);o['_covers']=s('covers')
    return o
# Mapal submitter names (first name, then initial) by side, for the cross audits
AMS=('Ka H','Inka','Amy T','Oisin','Óisín','Nichakorn','Ziang','Lincoln')
ECS=('Sophie','Mateusz','Matt P','Man Fai','Penny','Remy','Srawut')
def run(ym):
    S=sites();rows={c:site_month(c,ym) for c in S}
    out={'month':ym,'built':datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),'regions':{},'sites':rows,'ikigai2_sph':None}
    for reg in ('Scotland','North','South'):
        out['regions'][reg]=region([rows[c] for c in S if S[c]==reg],ym,reg)
    i=rows.get('IKI2')
    if i and i['sph_den']:out['ikigai2_sph']=round(i['sph_num']/i['sph_den'],2)
    return out
if __name__=='__main__':
    ym=sys.argv[1];o=run(ym)
    os.makedirs(os.path.join(ROOT,'data','okr_feed'),exist_ok=True)
    json.dump(o,open(os.path.join(ROOT,'data','okr_feed',f'restaurant_{ym}.json'),'w'),indent=1,default=str)
    R=o['regions'];keys=[k for k in R['Scotland'] if not k.startswith('_')]
    print(ym,'Ikigai 2 SPH',o['ikigai2_sph'])
    for k in keys:print(f"{k:62s} {str(R['Scotland'][k]):>10} {str(R['North'][k]):>10} {str(R['South'][k]):>10}")
    for r in R:print(r,R[r]['_sites'],R[r]['_sales'],R[r]['_covers'])
    if '--sites' in sys.argv:
        for c,r in o['sites'].items():print(c,r['days'],round(r['sales']),r['covers'],r['days_no_target'],r['ly_days'],r['rev_n'],r['droo_orders'],r['mapal_total'],r['comp_total'],r['forms'])
