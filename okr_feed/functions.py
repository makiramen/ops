"""2027 OKR feeder: the function sheets other than Restaurant and Operations.
Builds data/okr_feed/<slug>_<YYYY-MM>.json for North Star, BD, Marketing, Frozen Ramen, HR and Finance from files already in
this repo (cloud only, Mac off). write_fn.py puts them on the Input sheets. Every Auto KR on each sheet is listed here: either
with a figure, or held with the reason, so nothing is silently missing.

Sources: site_cc/data/<site>/*.json (cash up, last year, loyalty, reviews, Mapal), data/upsell/days (eat in bills per site per
day), data/okr_feed/restaurant_/delivery_/trifft_/franchise_ files, marketing/data.json (hub), data/marketing_extra.json
(weekly follower totals and email rates), marketing/frozen/data.json (frozen ramen page), data/okr_feed/cash_ files (cash.py), data/marketing_extra_monthly.json
(month totals from Windsor and Klaviyo: email subscribers, city emails, Google Business Profile, TikTok, Instagram, GA4).
Rulings carried over from the Restaurant feeder (Michael 21/12/2026): pooled not averaged, Maki Nori out, franchise apart,
Ikigai 2 out of SPH, like for like = only days a site also traded last year, delivery like for like on the KPI sheet figure.
Usage: functions.py 2026-12"""
import json,os,sys,glob,re,datetime,collections
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import restaurant as R
ROOT=R.ROOT;D=datetime.date.fromisoformat;DAY=datetime.timedelta(1)
def prev(ym):
    y,m=int(ym[:4]),int(ym[5:]);return f'{y-1}-12' if m==1 else f'{y}-{m-1:02d}'
def month_end(ym):return (D(ym+'-01')+datetime.timedelta(32)).replace(day=1)-DAY
def L(value=None,note='',held='',**k):
    o={'value':value,'note':note,'held':held or ('' if value is not None else 'no figure for this month yet')};o.update(k);return o
HOLD=lambda why:{'value':None,'note':why,'held':why}
def cash_line(ym):
    """cash accuracy from data/okr_feed/cash_<month>.json (cash.py reads Finance's cash report, Summary tab)"""
    c=R.jtry('data','okr_feed',f'cash_{ym}.json')
    if not c:return HOLD('Cash accuracy: no read of the Finance cash report for this month')
    if c.get('value') is None:return HOLD('Cash accuracy: '+c.get('held','no figure'))
    return L(c['value'],f"100 minus the gap between cash banked (£{c['banked']:,.0f}, bank statement) and cash recorded on site (£{c['cash_in']:,.0f}, Kobas), group pooled, Finance cash report Summary tab. Gap {c['gap_pct']:+.2f}%. Sites with no deposit in the month: {', '.join(c['no_deposit']) or 'none'}")
def like_for_like(S,ym):
    """sales and covers on the days a site traded both this year and on the same weekday last year (364 days back)"""
    t=dict(sales=0.0,ly_sales=0.0,covers=0,ly_covers=0,sites=0)
    for c in S:
        dly=R.jtry('site_cc','data',c,'daily.json') or {};ly=(R.jtry('site_cc','data',c,'ly.json') or {}).get('d',{});hit=0
        for d,r in dly.items():
            if d[:7]!=ym or not r[0]:continue
            x=ly.get((D(d)-datetime.timedelta(364)).isoformat())
            if x and x[0]:t['sales']+=r[0];t['ly_sales']+=x[0];t['covers']+=r[2] or 0;t['ly_covers']+=x[1] or 0;hit=1
        t['sites']+=hit
    return t
def app_scans(S,ym):
    """% of eat in bills with an app scan: Trifft member bills / Kobas eat in bills (data/upsell/days 't'), on days where
    Trifft has rows, at sites that are on the app."""
    bills=collections.defaultdict(dict)
    for f in glob.glob(os.path.join(ROOT,'data','upsell','days',f'{ym}-*.json')):
        d=json.load(open(f))
        for c,v in d.get('sites',{}).items():bills[c][d['day']]=v.get('t') or 0
    loy={c:(R.jtry('site_cc','data',c,'loyalty.json') or {}) for c in S}
    live=collections.Counter()
    for c in S:
        for d,v in (loy[c].get('d') or {}).items():
            if d[:7]==ym:live[d]+=v[0]
    days={d for d,n in live.items() if n>0}
    mb=tb=sp=sl=0
    for c in S:
        if not loy[c].get('venue'):continue
        dly=R.jtry('site_cc','data',c,'daily.json') or {}
        for d in days:
            v=(loy[c].get('d') or {}).get(d)
            if v is None:continue
            if d in bills.get(c,{}):mb+=v[0];tb+=bills[c][d]
            if d in dly:sp+=v[2];sl+=dly[d][0]
    return dict(days=len(days),member_bills=mb,bills=tb,member_spend=round(sp,2),sales=round(sl,2))
def northstar(ym,RS,DL,TR):
    rows=list(RS['sites'].values());S=R.sites();s=lambda k,f=None:sum((r[k] or 0) for r in rows if f is None or f(r))
    core=[r for r in rows if r['code'] not in R.SPH_ALONE];o={}
    tg=s('target');o['NSO1 KR 1']=L(round(s('sales',lambda r:r['target'])/tg*100,2) if tg else None,'Group gross sales against the daily site targets on the cash up (Kobas), all corporate sites pooled, a shut day carries no target')
    o['NSO1 KR 3']=cash_line(ym)
    lf=like_for_like(S,ym)
    o['NSO1 KR 4']=L(round((lf['sales']/lf['ly_sales']-1)*100,2) if lf['ly_sales'] else None,f"Like for like sales vs the same weekdays last year, {lf['sites']} of {len(S)} sites with a base")
    o['NSO2 KR 1']=L(round(s('rev_sum')/s('rev_n'),2) if s('rev_n') else None,f"Google rating of the month's reviews, group ({s('rev_n')} reviews)")
    o['NSO2 KR 2']=L(round((lf['covers']/lf['ly_covers']-1)*100,2) if lf['ly_covers'] else None,f"Like for like covers vs the same weekdays last year, {lf['sites']} of {len(S)} sites with a base")
    a=app_scans(S,ym)
    o['NSO2 KR 3']=L(round(a['member_bills']/a['bills']*100,2) if a['bills'] else None,f"Trifft member bills over Kobas eat in bills, {a['days']} days with Trifft rows ({a['member_bills']} of {a['bills']})")
    o['NSO2 KR 4']=L(round((s('delivery_like')/s('ly_delivery_like')-1)*100,1) if s('ly_delivery_like') else None,f"Delivery vs last year on the KPI sheet (cash up) figure, like for like, {sum(1 for r in rows if r['delivery_like_days'])} of {len(rows)} sites with a base")
    den=sum(r['sph_den'] for r in core);o['NSO3 KR 1']=L(round(sum(r['sph_num'] for r in core)/den,2) if den else None,'SPH, group pooled, Ikigai 2 left out (judged alone)')
    o['NSO3 KR 4']=HOLD('Blended wage plus COGS needs the month COGS from the management accounts (typed), so the gate is typed with it')
    import soldout;pv,pn,ph=soldout.line(ym);o['NSO3 KR 5']=L(pv,pn) if pv is not None else HOLD(ph)
    mt=s('mapal_total');o['NSO4 KR 3']=L(round(s('mapal_done')/mt*100,2) if mt else None,'Mapal compliance %, all corporate sites pooled')
    return o,lf,a
def hr(ym,RS):
    rows=list(RS['sites'].values());mt=sum(r['mapal_total'] or 0 for r in rows)
    return {'HRO3 KR 1':L(round(sum(r['mapal_done'] or 0 for r in rows)/mt*100,2) if mt else None,'Mapal compliance %, all corporate sites pooled (the same figure as the North Star line)')}
def finance(ym):
    return {'FO3 KR 4':cash_line(ym)}
def bd(ym,RS,DL,FZ,FR):
    rows=list(RS['sites'].values());s=lambda k:sum((r[k] or 0) for r in rows);o={}
    g=(DL or {}).get('group') or {}
    o['BDO5 KR 1']=L(round((s('delivery_like')/s('ly_delivery_like')-1)*100,1) if s('ly_delivery_like') else None,'All platforms through the till (KPI sheets / cash up) vs the same weekdays last year, like for like')
    v=g.get('deliveroo_growth_vs_last_year_pct')
    o['BDO5 KR 2']=L(v,'Deliveroo invoice sales vs the same weeks last year') if v is not None else HOLD('No Deliveroo week in this month has a last year base yet (data/okr_feed/deliveroo_base_2026.json holds January 2026 on)')
    a,b=g.get('slerp_weekly_avg'),g.get('slerp_prev_weekly_avg')
    o['BDO5 KR 4']=L(round((a/b-1)*100,1) if a is not None and b else None,f'Slerp average weekly paid revenue vs the month before ({a} vs {b})')
    w=(FZ or {}).get('weeks') or []
    o['BDO4 KR 4']=L(round(sum(x['orders'] for x in w)/len(w),1) if w else None,f'Frozen ramen online orders (Shopify), average per week over {len(w)} week(s) of the month')
    if FR and FR.get('score') is not None:o['BDO2 KR 5']=L(FR['score'],f"Franchise operational efficiency: average of the franchise site block scores ({', '.join(f'{k} {v}' for k,v in FR['sites_scores'].items())})")
    else:o['BDO2 KR 5']=HOLD('Franchise blocks not built for this month')
    return o
MON=dict(zip('Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(),range(1,13)))
gbp=lambda t:float(re.sub(r'[^0-9.\-]','',str(t)) or 0)
def frozen_data(ym):
    F=R.jtry('marketing','frozen','data.json') or {}
    if not F:return None
    asof=D(F.get('asof') or datetime.date.today().isoformat());o={'weeks':[],'month':None}
    for x in F.get('adWeeks') or []:      # k = '30 Nov' (Monday of the week), newest last
        m=re.match(r'(\d+) (\w{3})',x.get('k',''))
        if not m:continue
        y=asof.year
        try:d=datetime.date(y,MON[m.group(2)],int(m.group(1)))
        except Exception:continue
        if d>asof:d=d.replace(year=y-1)
        if d.isoformat()[:7]==ym and d+6*DAY<=asof:o['weeks'].append({'week':d.isoformat(),'orders':int(gbp(x.get('orders'))),'online':gbp(x.get('on')),'spend':gbp(x.get('spend'))})
    v=(F.get('v') or {}).get('m'+ym)
    if v:
        c={x['label']:x['value'] for x in v.get('cards',[])};fn={x['label']:x for x in v.get('funnel',[])}
        o['month']={'online':gbp(c.get('Online sales')),'orders':int(gbp(c.get('Online orders'))),'spend':gbp(c.get('Ad spend')),'ret':gbp(c.get('Sales per £1 of ads')),
                    'conv':gbp(fn['Bought']['rate']) if 'Bought' in fn and fn['Bought'].get('rate') else None}
    return o
def frozen(ym,FZ):
    o={}
    if not FZ:return {k:HOLD('frozen ramen page data not found') for k in('RTGO1 KR 1','RTGO1 KR 2','RTGO1 KR 4')}
    m,w=FZ['month'],FZ['weeks']
    if m:
        o['RTGO1 KR 1']=L(m['conv'],'Shop conversion for the whole month: bought over visited the shop (Shopify)')
        o['RTGO1 KR 2']=L(m['online'],f"Online sales for the whole month (Shopify), {m['orders']} orders")
        o['RTGO1 KR 4']=L(m['ret'] or None,f"Online sales per £1 of ads for the whole month (ad spend £{m['spend']:,.0f})")
    else:
        on=sum(x['online'] for x in w);sp=sum(x['spend'] for x in w)
        o['RTGO1 KR 1']=HOLD('Shop conversion is published for whole months only: lands on the 1st')
        o['RTGO1 KR 2']=L(round(on,2) if w else None,f'Online sales so far (Shopify), the {len(w)} whole week(s) starting in the month. Replaced by the whole month figure on the 1st')
        o['RTGO1 KR 4']=L(round(on/sp,2) if sp else None,f'Online sales per £1 of ads so far ({len(w)} whole week(s), spend £{sp:,.0f})')
    return o
def mm_block(MM,ym,src):
    return ((MM.get(ym) or {}).get(src) or {})
def mm_days(b,ym):
    """(days counted, days in the month) of a monthly block, from its 'to' date"""
    n=month_end(ym).day
    try:return min(D(b['to']).day,n),n
    except Exception:return n,n
def three_months(MM,ym,src,val,floor=0):
    """Growth of the 3 months ending in ym against the same 3 months a year before, in %. A part month is compared with the
    same share of that month last year. Returns (pct, this, base) or (None, why)."""
    ms=[ym];[ms.insert(0,prev(ms[0])) for _ in range(2)];ly=lambda m:f"{int(m[:4])-1}{m[4:]}"
    cur=[mm_block(MM,m,src) for m in ms];base=[mm_block(MM,ly(m),src) for m in ms]
    if any(val(b) is None for b in cur):return None,'this year: '+', '.join(m for m,b in zip(ms,cur) if val(b) is None)+' not on file'
    miss=[ly(m) for m,b in zip(ms,base) if val(b) is None or val(b)<=floor]
    if miss:return None,'no usable last year figure for '+', '.join(miss)
    d,n=mm_days(cur[-1],ym);bd,bn=mm_days(base[-1],ly(ym))
    if bd<bn:return None,f'last year figure for {ly(ym)} is a part month'
    t=sum(val(b) for b in cur);b0=sum(val(b) for b in base[:-1])+val(base[-1])*d/n
    return round((t/b0-1)*100,2),round(t),round(b0)
def marketing_monthly(ym,o):
    """the lines fed from data/marketing_extra_monthly.json (month totals from Windsor and Klaviyo, written by the Monday cloud task)"""
    MM=(R.jtry('data','marketing_extra_monthly.json') or {}).get('months') or {};pm=prev(ym)
    if not MM.get(ym):return
    bud=mm_block(MM,ym,'budget').get('paid_media_gbp')
    if bud and o.get('MO5 KR 2',{}).get('value') is None:
        H=R.jtry('marketing','data.json') or {};sp=sum((x.get(k) or 0) for x in H.get('paid_daily') or [] if str(x.get('date'))[:7]==ym for k in('meta_spend','google_spend','tiktok_spend') if isinstance(x.get(k),(int,float)))
        o['MO5 KR 2']=L(round((sp-bud)/bud*100,2),f'Paid spend so far £{sp:,.0f} (Meta, Google, TikTok) against the month budget £{bud:,.0f} on the 2027 Admin x Marketing budget (Social Media plus Google Ads lines)')
    k=mm_block(MM,ym,'klaviyo')
    if k.get('new_email_subscribers') is not None:o['MO4 KR 2']=L(k['new_email_subscribers'],f"Profiles newly subscribed to email marketing in the month (Klaviyo), to {k.get('to')}")
    if k.get('city_campaigns') is not None:o['MO8 KR 3']=L(k['city_campaigns'],f"Email campaigns sent in the month to a city or site audience, not the master list ({k.get('campaigns')} campaigns in all)")
    act=lambda b:None if b.get('website_clicks') is None else (b.get('website_clicks') or 0)+(b.get('call_clicks') or 0)+(b.get('direction_requests') or 0)
    g,g0=mm_block(MM,ym,'gbp'),mm_block(MM,pm,'gbp')
    if act(g) is not None and act(g0):
        d,_=mm_days(g,ym);d0,_=mm_days(g0,pm)
        o['MO4 KR 3']=L(round((act(g)/d)/(act(g0)/d0)*100-100,2),f"Google Business Profile actions a day (website clicks, calls, direction requests): {act(g)/d:,.0f} over {d} day(s) against {act(g0)/d0:,.0f} the month before")
    t,t0=mm_block(MM,ym,'tiktok').get('followers_total_month_end'),mm_block(MM,pm,'tiktok').get('followers_total_month_end')
    if t and t0:o['MO6 KR 1']=L(round((t/t0-1)*100,2),f"TikTok followers {t:,} (to {mm_block(MM,ym,'tiktok').get('to')}) against {t0:,} at the end of the month before")
    eng=lambda b:None if b.get('likes') is None else (b.get('likes') or 0)+(b.get('comments') or 0)+(b.get('shares') or 0)
    for code,src,val,what,floor in(('MO6 KR 2','tiktok',eng,'TikTok likes, comments and shares',0),('MO7 KR 2','instagram',lambda b:b.get('total_interactions'),'Instagram interactions',0),
                                 ('MO7 KR 3','instagram',lambda b:b.get('views'),'Instagram views',0),('MO8 KR 1','ga4',lambda b:b.get('sessions'),'Website sessions (GA4)',20000),
                                 ('MO8 KR 5','klaviyo_ctr',None,'',0)):
        if src=='klaviyo_ctr':
            ms=[ym,pm,prev(pm)];ly=lambda m:f"{int(m[:4])-1}{m[4:]}"
            def ctr(months):
                b=[mm_block(MM,m,'klaviyo') for m in months]
                if any(x.get('emails_received') is None for x in b):return None
                if any(not x['emails_received'] for x in b):return 0
                return sum(x.get('unique_clicks') or 0 for x in b)/sum(x['emails_received'] for x in b)
            c,c0=ctr(ms),ctr([ly(m) for m in ms]);k1=mm_block(MM,ym,'klaviyo')
            now=f"Click rate this month {k1['unique_clicks']/k1['emails_received']*100:.2f}% ({k1['unique_clicks']:,} people clicked, {k1['emails_received']:,} emails received, campaigns and flows)" if k1.get('emails_received') else 'No emails on file for this month'
            if c and c0:o[code]=L(round((c/c0-1)*100,2),f'Email click rate (people who clicked over emails received, Klaviyo, campaigns and flows) {c*100:.2f}% over the 3 months to {ym} against {c0*100:.2f}% in the same 3 months last year. {now}')
            elif c is not None:o[code]=HOLD(f'{now}. Not scored yet: Klaviyo holds no email for one of the same 3 months last year (it starts in January 2026), so the first scored month is March 2027')
            continue
        r=three_months(MM,ym,src,val,floor)
        if r[0] is None:o[code]=HOLD(f'{what} vs the same 3 months last year: {r[1]}'+(' (TikTok only gives the last 60 days, so the base builds from November 2026)' if src=='tiktok' else ' (GA4 tracking gaps: under 20,000 sessions in the month)' if src=='ga4' else ''))
        else:o[code]=L(r[0],f'{what}, the 3 months to {ym}: {r[1]:,} against {r[2]:,} in the same 3 months last year (a part month is matched to the same share of last year)')
    a=mm_block(MM,ym,'ga4')
    if a.get('sessions'):o['MO8 KR 2']=L(round(a.get('engaged_sessions',0)/a['sessions']*100,2),f"GA4 engaged sessions over sessions in the month ({a.get('engaged_sessions',0):,} of {a['sessions']:,}), to {a.get('to')}")
def marketing(ym,RS,TR,lf,a):
    H=R.jtry('marketing','data.json') or {};X=(R.jtry('data','marketing_extra.json') or {}).get('weeks') or {};o={};end=month_end(ym);pend=month_end(prev(ym))
    o['MO1 KR 1']=L(round((lf['covers']/lf['ly_covers']-1)*100,2) if lf['ly_covers'] else None,f"Like for like covers vs the same weekdays last year, {lf['sites']} sites with a base (the North Star figure)")
    o['MO2 KR 1']=L(round(a['member_bills']/a['bills']*100,2) if a['bills'] else None,f"Trifft member bills over Kobas eat in bills, {a['days']} days with Trifft rows ({a['member_bills']} of {a['bills']})")
    reg=[v for k,v in ((TR or {}).get('regions') or {}).items() if k in('Scotland','North','South')];mem=sum(v['members'] for v in reg)
    o['MO2 KR 2']=L(round(sum(v['returning'] for v in reg)/mem*100,2) if mem else None,f"Members with 2 or more visits in the month over members with a visit, corporate sites ({sum(v['returning'] for v in reg)} of {mem})")
    rr=H.get('rr') or {};days=rr.get('days') or [];sg=rr.get('signups') or [];tot=(rr.get('members') or {}).get('total')
    inm=sum(n for d,n in zip(days,sg) if d[:7]==ym);since=sum(n for d,n in zip(days,sg) if d>=ym+'-01')
    if tot and days and any(d[:7]==ym for d in days):
        base=tot-since
        o['MO2 KR 3']=L(round(inm/base*100,2) if base>0 else None,f'New app sign ups in the month over the member base at the start of the month ({inm:,} on {base:,})')
        o['MO4 KR 1']=L(inm,'New Trifft sign ups in the month (Ramen Royalty daily sign ups)')
    else:
        o['MO2 KR 3']=HOLD('no Trifft sign up rows for this month in the marketing hub');o['MO4 KR 1']=HOLD('no Trifft sign up rows for this month in the marketing hub')
    o['MO2 KR 4']=L(round(a['member_spend']/a['sales']*100,2) if a['sales'] else None,f"Sales with a member on the bill over gross sales, on the {a['days']} days with Trifft rows")
    o['MO4 KR 2']=HOLD('New email subscribers (Klaviyo) are not in the hub: needs the monthly Klaviyo pull')
    o['MO4 KR 3']=HOLD('Google Business Profile actions: the hub only holds a rolling 28 day total, no month history yet')
    pd=[x for x in H.get('paid_daily') or [] if str(x.get('date'))[:7]==ym];spend=sum((x.get(k) or 0) for x in pd for k in('meta_spend','google_spend','tiktok_spend') if isinstance(x.get(k),(int,float)))
    bb=[x for x in H.get('budget_board') or [] if str(x.get('month'))[:7]==ym and x.get('channel')=='TOTAL'];bud=bb[0].get('budget_gbp') if bb else None
    if bud:o['MO5 KR 2']=L(round((spend-bud)/bud*100,2),f'Paid spend so far £{spend:,.0f} against the month budget £{bud:,.0f} (Meta, Google, TikTok)')
    else:o['MO5 KR 2']=HOLD(f'No paid media budget is set for this month on the budget board (spend so far £{spend:,.0f})')
    def tk_total(e):
        c=[(w,v['tiktok']['followers_total_end_of_week']) for w,v in X.items() if (v.get('tiktok') or {}).get('followers_total_end_of_week') and D(w)+6*DAY<=e]
        return max(c) if c else None
    t1,t0=tk_total(end),tk_total(pend)
    if t1 and t0 and t1[0]>t0[0] and D(t0[0])+6*DAY>pend-7*DAY:o['MO6 KR 1']=L(round((t1[1]/t0[1]-1)*100,2),f'TikTok followers {t1[1]:,} (week of {t1[0]}) against {t0[1]:,} at the end of the month before')
    else:o['MO6 KR 1']=HOLD('TikTok follower total at the end of the month before is not on file (weekly totals start 30 Nov 2026)')
    o['MO6 KR 2']=HOLD('Engagement vs the same 3 months last year: no last year TikTok history in the hub')
    tk=[x for x in H.get('content_library') or [] if x.get('platform')=='tiktok' and str(x.get('posted_at'))[:7]==ym]
    if tk:
        o['MO6 KR 3']=L(sum(1 for x in tk if (x.get('views') or 0)>=100000),f'TikTok videos posted in the month with 100k views or more ({len(tk)} posted)')
        fw=[(x['full_watch_rate'],x.get('views') or 0) for x in tk if isinstance(x.get('full_watch_rate'),(int,float))]
        v=R.pool(fw);o['MO6 KR 4']=L(round(v*100,2) if v is not None else None,f'Full watch rate of the TikTok videos posted in the month, weighted by views ({len(fw)} videos)')
    else:o['MO6 KR 3']=HOLD('no TikTok posts for this month in the content library');o['MO6 KR 4']=HOLD('no TikTok posts for this month in the content library')
    today=datetime.date.today()
    if ym in(today.isoformat()[:7],prev(today.isoformat()[:7])) and H.get('metaAds30'):
        names={x.get('ad_name') or '' for x in H['metaAds30']}
        ab=sorted(n for n in names if re.search(r'(^|[:_\- ])[ABCD]($|[:_\- ])|ABCD|A/B',n))
        o['MO6 KR 5']=L(len(ab),'Paid ads live in the last 30 days whose name carries an A, B, C or D test tag (Meta ad names)',items=ab)
    else:o['MO6 KR 5']=HOLD('Ad names are only on file for the last 30 days')
    ig=[(w,v['instagram']['followers_total']) for w,v in X.items() if (v.get('instagram') or {}).get('followers_total') and w[:7]<=ym and D(w)<=end and (D(w)+6*DAY).isoformat()[:7]>=ym]
    o['MO7 KR 1']=L(max(ig)[1],f'Instagram followers, total read in the week of {max(ig)[0]}') if ig else HOLD('no Instagram follower total on file for this month')
    o['MO7 KR 2']=HOLD('Engagement vs the same 3 months last year: no last year Instagram history in the hub')
    o['MO7 KR 3']=HOLD('Impressions vs the same 3 months last year: no last year Instagram history in the hub')
    o['MO8 KR 1']=HOLD('Sessions vs the same 3 months last year: the hub holds GA4 from May 2026 only, so the base starts in May 2027')
    o['MO8 KR 2']=HOLD('Website engagement rate (GA4) is not in the hub')
    o['MO8 KR 3']=HOLD('Targeted emails per city (Klaviyo) are not in the hub')
    em=[v['email'] for w,v in X.items() if w[:7]==ym and v.get('email') and v['email'].get('delivered')]
    o['MO8 KR 4']=L(round(sum(e['unique_opens'] for e in em)/sum(e['delivered'] for e in em)*100,2),f'Klaviyo campaign unique opens over delivered, the {len(em)} week(s) starting in the month') if em else HOLD('no email weeks on file for this month')
    o['MO8 KR 5']=HOLD('Click through rate vs the same 3 months last year: no last year email history on file')
    marketing_monthly(ym,o)
    return o
def run(ym):
    J=lambda n:R.jtry('data','okr_feed',n)
    RS=J(f'restaurant_{ym}.json') or R.run(ym);DL=J(f'delivery_{ym}.json');TR=J(f'trifft_{ym}.json');FR=J(f'franchise_{ym}.json');FZ=frozen_data(ym)
    ns,lf,a=northstar(ym,RS,DL,TR)
    out={'northstar':ns,'hr':hr(ym,RS),'finance':finance(ym),'bd':bd(ym,RS,DL,FZ,FR),'frozen':frozen(ym,FZ),'marketing':marketing(ym,RS,TR,lf,a)}
    built=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    for slug,lines in out.items():
        json.dump({'month':ym,'built':built,'lines':dict(sorted(lines.items()))},open(os.path.join(ROOT,'data','okr_feed',f'{slug}_{ym}.json'),'w'),indent=1,ensure_ascii=False)
    return out
if __name__=='__main__':
    ym=sys.argv[1];o=run(ym)
    for slug,lines in o.items():
        print(f"{slug} {ym}: {sum(1 for l in lines.values() if l['value'] is not None)} with a figure, {sum(1 for l in lines.values() if l['value'] is None)} held")
        for c,l in sorted(lines.items()):print(f"  {c}: {'' if l['value'] is None else l['value']}  {('HELD: '+l['held']) if l['value'] is None else l['note']}")
