"""2027 OKR feeder: delivery (the delivery SOT numbers). Reads only repo files, writes data/okr_feed/delivery_<YYYY-MM>.json.
Rulings (Michael, 21/12/2026):
 - Deliveroo sales = the figure on the control centres: Deliveroo Tax Invoice, Total Order Value (site_cc weekly.json, droo sales). Not the dashboard GMV.
 - Regional delivery line = Deliveroo plus Slerp this year against last year's delivery, target +20%. Slerp was not live last year, so it is pure growth.
 - A site with no base last year stays out of the growth figure until it has one (like for like).
 - Slerp on its own = month on month growth (average weekly paid revenue, so a 5 week month is not flattered).
 - Hungry Panda: typed for now (Matt is working on the source). Franchise listings are not in the corporate figures.
A week counts in the month of its Monday, same as the Restaurant feeder. Only weeks whose Deliveroo invoice figure has landed are counted.
Slerp: marketing/data.json > slerp.dayStores = [day, store, orders, paid revenue] (aggregates only, no customer data).
Usage: python3 okr_feed/delivery.py 2026-11"""
import json,os,sys,datetime,collections
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import restaurant as R
SLERP={'Aberdeen':'M13','Bath Street':'M6','Birmingham':'M21','Fountainbridge':'M3','Lakeside':'M17','Leeds':'M10','Leicester':'M11','Manchester':'M9','Meadowhall':'M14',
       'Metrocentre':'M15','Newcastle':'M12','Nicolson Street':'M1','Nottingham':'M16','Renfield':'M8','Shoreditch':'M19','Soho':'M18','Southampton':'M20'}
D=datetime.date.fromisoformat;W7=datetime.timedelta(7)
def droo(code):
    W=R.jtry('site_cc','data',code,'weekly.json') or {};dk={n:i for i,n in enumerate(W.get('dk',[]))}
    o={r[0]:(r[dk['sales']],r[dk['orders']]) for r in W.get('droo',[]) if dk and r[dk['sales']] is not None}
    # 29/12/2026 (Michael: backdate Deliveroo growth): weeks before the control centre series starts come from the Partner Hub statements
    for w,v in ((R.jtry('data','okr_feed','deliveroo_base_2026.json') or {}).get('sites',{}).get(code,{})).items():o.setdefault(w,(v[0],v[1]))
    return o
def slerp():
    s=(R.jtry('marketing','data.json') or {}).get('slerp') or {};out=collections.defaultdict(dict);unk=collections.Counter()
    for d,store,o,v in s.get('dayStores',[]):
        if store in SLERP:out[SLERP[store]][d]=(v,o)
        else:unk[store]+=v
    days=[x[0] for x in s.get('dayStores',[])]
    return out,(min(days) if days else None),(max(days) if days else None),dict(unk)
def prev(ym):
    y,m=int(ym[:4]),int(ym[5:]);return f'{y-1}-12' if m==1 else f'{y}-{m-1:02d}'
def run(ym):
    S=R.sites();SL,s0,s1,unk=slerp();DR={c:droo(c) for c in S}
    allw=sorted({w for c in DR for w in DR[c]})
    weeks=lambda m:[w for w in allw if w[:7]==m]
    wk=weeks(ym);pw=weeks(prev(ym))
    def mondays(m):   # Slerp does not wait for the Deliveroo invoice: every whole week of the month inside the Slerp data
        d=D(m+'-01');d+=datetime.timedelta((7-d.weekday())%7);out=[]
        while d.isoformat()[:7]==m:out.append(d.isoformat());d+=W7
        return out
    swk=mondays(ym);spw=mondays(prev(ym))
    def slerp_weeks(c,ws):
        t=o=0.0;n=0
        for w in ws:
            days=[(D(w)+datetime.timedelta(i)).isoformat() for i in range(7)]
            if s0 and days[0]>=s0 and days[-1]<=s1:   # only whole weeks inside the Slerp data
                n+=1
                for d in days:
                    v=SL.get(c,{}).get(d)
                    if v:t+=v[0];o+=v[1]
        return t,o,n
    sites={}
    for c in S:
        cur=[DR[c][w] for w in wk if w in DR[c]]
        ly=[(w,DR[c].get((D(w)-52*W7).isoformat())) for w in wk if w in DR[c]]
        like=[(DR[c][w][0],b[0]) for w,b in ly if b]
        lst=slerp_weeks(c,[w for w,b in ly if b])[0]
        st,so,sn=slerp_weeks(c,swk);pt,po,pn=slerp_weeks(c,spw)
        sites[c]={'region':S[c],'droo_sales':round(sum(x[0] for x in cur),2),'droo_orders':sum(x[1] or 0 for x in cur),'droo_weeks':len(cur),
                  'droo_like_this':round(sum(a for a,_ in like),2),'droo_like_last_year':round(sum(b for _,b in like),2),'like_weeks':len(like),'slerp_like_this':round(lst,2),
                  'slerp_sales':round(st,2),'slerp_orders':int(so),'slerp_weeks':sn,'slerp_prev_sales':round(pt,2),'slerp_prev_weeks':pn}
    def roll(rows):
        s=lambda k:sum(r[k] for r in rows);o={'deliveroo_sales':round(s('droo_sales'),2),'slerp_sales':round(s('slerp_sales'),2)}
        o['delivery_total']=round(o['deliveroo_sales']+o['slerp_sales'],2)
        lk=[r for r in rows if r['like_weeks']]
        o['like_for_like_sites']=len(lk);o['last_year_base']=round(sum(r['droo_like_last_year'] for r in lk),2)
        # this year on the same sites and weeks: their Deliveroo plus their Slerp
        ty=sum(r['droo_like_this']+r['slerp_like_this'] for r in lk)
        o['growth_vs_last_year_pct']=round((ty/o['last_year_base']-1)*100,1) if o['last_year_base'] else None
        o['deliveroo_growth_vs_last_year_pct']=round((sum(r['droo_like_this'] for r in lk)/o['last_year_base']-1)*100,1) if o['last_year_base'] else None
        sw=max((r['slerp_weeks'] for r in rows),default=0);pw_=max((r['slerp_prev_weeks'] for r in rows),default=0)
        o['slerp_weekly_avg']=round(s('slerp_sales')/sw,2) if sw else None;o['slerp_prev_weekly_avg']=round(s('slerp_prev_sales')/pw_,2) if pw_ else None
        o['slerp_growth_month_on_month_pct']=round((o['slerp_weekly_avg']/o['slerp_prev_weekly_avg']-1)*100,1) if sw and pw_ and o['slerp_prev_weekly_avg'] else None
        return o
    out={'month':ym,'built':datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),'weeks':wk,'slerp_data':[s0,s1],'slerp_stores_not_mapped':unk,
         'regions':{g:roll([v for v in sites.values() if v['region']==g]) for g in('Scotland','North','South')},'group':roll(list(sites.values())),'sites':sites,
         'hungry_panda':'typed on the BD Input sheet until the source is confirmed'}
    return out
if __name__=='__main__':
    ym=sys.argv[1];o=run(ym);os.makedirs(os.path.join(ROOT,'data','okr_feed'),exist_ok=True)
    json.dump(o,open(os.path.join(ROOT,'data','okr_feed',f'delivery_{ym}.json'),'w'),indent=1)
    print(ym,'weeks',o['weeks'],'Slerp data',o['slerp_data'],'not mapped',o['slerp_stores_not_mapped'])
    ks=list(o['group'])
    for k in ks:print(f"{k:36s}"+''.join(f"{str(o['regions'][g][k]):>12}" for g in('Scotland','North','South'))+f"{str(o['group'][k]):>12}")
