"""2027 OKR feeder: franchise blocks. One block per franchise site (Michael 21/12/2026), scored on the same lines, targets
and floors as the corporate sites (Michael 16/12/2026), feeding only what exists for a franchise site. Kept apart from the
corporate fleet: nothing here goes into a regional or group figure. Returning customers are not counted for franchise.
Block score = the objectives weighted 25 / 25 / 15 / 15 / 10 / 10 like a region, over the objectives that have a fed line.
Franchise operational efficiency (BD, BDO2 KR 5) = the average of the block scores.
Reads site_cc/data/<site>/*.json through the Restaurant feeder's site_month(), and okr_feed/restaurant_targets.json.
Writes data/okr_feed/franchise_<YYYY-MM>.json. No sheet write here (write_franchise.py).
Usage: franchise.py 2026-12"""
import json,os,sys,datetime
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import restaurant as R
ROOT=R.ROOT;W={'RO1':25,'RO2':25,'RO3':15,'RO4':15,'RO5':10,'RO6':10}
def sites():
    S=R.J('site_cc','sites.json')['sites'];return {k:v for k,v in S.items() if v.get('franchise') and v.get('live')}
def score(a,t,m,better):
    """the Input sheet formula: 100 at target, 0 at the floor, straight line between; target = floor is hit or miss"""
    if a is None or t is None or m is None:return None
    if t==m:return 100 if (a<=t if better=='Lower' else a>=t) else 0
    return max(0,min(100,round((a-m)/(t-m)*100)))
def lines(r):
    pct=lambda a,b:round(a/b*100,2) if b else None;o={}
    o['RO1 KR 1']=pct(r['sales'],r['target']) if r['target'] else None
    o['RO1 KR 2']=round(r['sph_num']/r['sph_den'],2) if r['sph_den'] else None
    o['RO1 KR 3']=round((r['delivery_like']/r['ly_delivery_like']-1)*100,1) if r['ly_delivery_like'] else None
    o['RO2 KR 1']=pct(r['labour'],r['labour_sales'])
    o['RO2 KR 5']=round(r['fv_num']/r['fv_den'],2) if r['fv_den'] else None
    o['RO2 KR 6']=pct(r['waste'],r['waste_sales'])
    o['RO2 KR 7']=round(r['dv_num']/r['dv_den'],2) if r['dv_den'] else None
    o['RO3 KR 1']=round(r['rev_sum']/r['rev_n'],2) if r['rev_n'] else None
    # ruling 3 Dec: fewer than 15 negative reviews in the month = green
    o['RO3 KR 3']=None if not r['rev_n'] else (0 if r['neg_n']<15 else pct(r['neg_service'],r['neg_n']))
    o['RO4 KR 2']=None if not r['rev_n'] else (0 if r['neg_n']<15 else pct(r['neg_food'],r['neg_n']))
    f=r['forms']
    o['RO4 KR 1']=f['Food quality check'][0] if 'Food quality check' in f else None
    o['RO4 KR 5']=f['BOH Hygiene Check'][0] if 'BOH Hygiene Check' in f else None
    for n,c in(('r','RO5 KR 1'),('open','RO5 KR 3'),('prep','RO5 KR 4'),('inacc','RO5 KR 5'),('rider','RO5 KR 6')):
        v=r.get('droo_'+n);o[c]=round(v,2) if v is not None else None
    o['RO6 KR 1']=pct(r['mapal_done'],r['mapal_total'])
    o['RO6 KR 2']=pct(r['comp_ok'],r['comp_total'])
    return o
def live_targets():
    """the corporate lines, targets and floors as they stand on the 2027 Scotland Input today (so a changed target carries over
    to the franchise blocks); falls back to the copy in okr_feed/restaurant_targets.json when the sheet cannot be read"""
    P=os.path.join(ROOT,'okr_feed','restaurant_targets.json');old=json.load(open(P))
    if not os.environ.get('GOOGLE_SERVICE_ACCOUNT_JSON'):return old['lines']
    try:
        from write_sheets import svc,SHEETS
        v=svc().values().get(spreadsheetId=SHEETS['Scotland'][0],range='AUTO!A1:AS60',valueRenderOption='UNFORMATTED_VALUE').execute().get('values',[])
        h=v[0]
        if h[2]!='code' or h[8]!='better' or h[21]!='target_01' or h[33]!='minimum_01':raise ValueError('AUTO layout changed')
        num=lambda x:float(x) if isinstance(x,(int,float)) else None;T={}
        for r in v[1:]:
            r=r+['']*45
            if r[5] in('Auto','Manual'):T[str(r[2]).replace(SHEETS['Scotland'][1],'RO')]={'kr':r[3],'better':r[8],'unit':r[7],'target':[num(r[21+i]) for i in range(12)],'minimum':[num(r[33+i]) for i in range(12)]}
        if len(T)<20:raise ValueError('too few lines read')
        if T!=old['lines']:old['lines']=T;json.dump(old,open(P,'w'),indent=1,ensure_ascii=False);print('franchise: targets refreshed from the 2027 Scotland Input')
        return T
    except Exception as e:
        print('franchise: could not read the live targets, using the copy on file:',e);return old['lines']
def run(ym,T=None):
    T=T or live_targets();mi=int(ym[5:])-1 if ym[:4]=='2027' else 0   # a month before 2027 is scored on the January lines (test only)
    out={'month':ym,'built':datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),'scored_on':'2027-%02d'%(mi+1),'sites':{},'sites_scores':{},'score':None}
    for code,cfg in sites().items():
        r=R.site_month(code,ym);L=lines(r);rows={};obj={}
        for c,a in L.items():
            t=T[c];sc=score(a,t['target'][mi],t['minimum'][mi],t['better'])
            rows[c]={'kr':t['kr'],'better':t['better'],'target':t['target'][mi],'minimum':t['minimum'][mi],'actual':a,'score':sc}
            if sc is not None:obj.setdefault(c[:3],[]).append(sc)
        os_={k:round(sum(v)/len(v),2) for k,v in obj.items()};w=sum(W[k] for k in os_)
        block=round(sum(os_[k]*W[k] for k in os_)/w,2) if w else None
        out['sites'][code]={'name':cfg.get('label') or cfg.get('name'),'days':r['days'],'lines':rows,'objectives':os_,'block_score':block,'not_fed':[c for c,a in L.items() if a is None]}
        if block is not None:out['sites_scores'][code]=block
    if out['sites_scores']:out['score']=round(sum(out['sites_scores'].values())/len(out['sites_scores']),2)
    return out
if __name__=='__main__':
    ym=sys.argv[1];o=run(ym);json.dump(o,open(os.path.join(ROOT,'data','okr_feed',f'franchise_{ym}.json'),'w'),indent=1,ensure_ascii=False)
    print(f"Franchise {ym}: efficiency {o['score']} (block scores {o['sites_scores']}), scored on the {o['scored_on']} lines")
    for c,s in o['sites'].items():
        print(f"  {c} {s['name']}: block {s['block_score']}, objectives {s['objectives']}")
        for k,l in s['lines'].items():
            if l['actual'] is not None:print(f"     {k}: {l['actual']} (target {l['target']}, floor {l['minimum']}) = {l['score']}")
        print('     not fed:',', '.join(s['not_fed']) or 'none')
