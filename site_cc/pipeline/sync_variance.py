"""Keep the stock-take variance on the AM Control Centre weekly files current, so the Site CC pages (which mirror them) never sit
on a stale or blank figure. Runs at the top of every Site CC nightly, before pull_amcc.py. Added 30/11/2026 (Michael: "I just want
it working, show the correct ones not blanks").

Why: the weekly build freezes food / drinks variance on the day it runs. Kobas re-cuts the figure every night as counts are keyed,
and the Stocktake Variance sheet (Lincoln / Matt) is filled through the week, but nothing carried either into data/<SITE>_wc_*.json.

Rule per site, per figure (food, drinks), changed 01/12/2026 (Michael: "use the correct figure all the time and across all the
sites ... make sure they both match"):
  1. The Stocktake Variance sheet figure when it is keyed (it is keyed off the Kobas Stock Usage Comparison screen), for every week in the window.
  2. Otherwise Kobas's own Usage Variance % = (actual - theory usage) / actual usage, within 50% (blanks on older weeks, any figure on the latest).
  3. Otherwise the stored figure stays. A number is never replaced by a blank.
Where the sheet and the Kobas pull differ by more than 1 point the pair is written to site_cc/data/variance_mismatch.json and printed.
The efficiency score is recomputed with the builder's own function whenever food variance changes. Franchise sites are skipped.

Usage: python3 pipeline/sync_variance.py --root <ops repo root> [--weeks 3] [--dry]"""
import json,os,re,glob,argparse,datetime,sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from effscore import efficiency_score
ap=argparse.ArgumentParser();ap.add_argument('--root',required=True);ap.add_argument('--weeks',type=int,default=3);ap.add_argument('--dry',action='store_true')
ap.add_argument('--sheet-json',help='testing: a JSON of {week:{Food:{code:pct},Drinks:{code:pct}}} instead of the live sheet')
a=ap.parse_args()
DATA=os.path.join(a.root,'data')
SHEET_ID='1VhI1xowWARXNZQMXCoI0iHYbONgx49ImZRhpTJiPydM'   # Stocktake Variance Reports
HDR={'maki 1':'M1','maki 3':'M3','maki 6':'M6','maki 7':'M7','maki 8':'M8','maki 9':'M9','maki 10':'M10','ikigai 2':'IKI2','maki 11':'M11','maki 12':'M12',
     'maki 13':'M13','maki 14':'M14','maki 15':'M15','maki 16':'M16','maki 17':'M17','maki 18':'M18','maki 19':'M19','maki 20':'M20','maki 21':'M21'}
def num(x):
    try:return float(x)
    except Exception:return None
def read_sheet():
    """{week:{'food':{code:pct},'drinks':{code:pct}}}; {} if the sheet cannot be read (not shared with the service account yet)."""
    if a.sheet_json:
        j=json.load(open(a.sheet_json));N=lambda d:{k:v for k,v in d.items() if isinstance(v,(int,float))}
        return {w:{'food':N(v.get('Food',{})),'drinks':N(v.get('Drinks',{}))} for w,v in j.items()}
    out={}
    try:
        from common import sheet_values
        for tab,key in (('Food','food'),('Drinks','drinks')):
            rows=sheet_values(SHEET_ID,f"'{tab}'!A1:X400",'UNFORMATTED_VALUE')
            hi=next(i for i,r in enumerate(rows[:6]) if sum(1 for c in r if str(c).strip().lower() in HDR)>=5)
            cols={}
            for i,c in enumerate(rows[hi]):
                k=HDR.get(str(c).strip().lower())
                if k and k not in cols:cols[k]=i          # first match only: the Food tab repeats Maki 6 / Maki 8 further right
            for r in rows[hi+1:]:
                n=num(r[0]) if r else None
                if n is None or not 40000<n<60000:continue
                wk=(datetime.date(1899,12,30)+datetime.timedelta(days=int(n))).isoformat()
                for k,i in cols.items():
                    v=num(r[i]) if i<len(r) and str(r[i]).strip()!='' else None
                    if v is not None:out.setdefault(wk,{'food':{},'drinks':{}})[key][k]=round(v*100,2)
    except Exception as e:
        print(f'[sync_variance] Stocktake Variance sheet not readable ({type(e).__name__}: {str(e)[:120]}); Kobas only this run');return {}
    return out
def g(o,*p):
    for k in p:
        if not isinstance(o,dict):return None
        o=o.get(k)
    return o
def kobas_pct(K,code,lt):
    """Kobas's own Usage Variance %: (actual - theory usage) / actual usage, from the stored Stock Usage Comparison (any build vintage)."""
    u=g(K,'sites',code,'usage_comparison',lt);a,t=num(g(u,'actual_usage_gbp')),num(g(u,'theory_usage_gbp'))
    if a is not None and a<=0:return None   # 28/12/2026: zero or negative actual usage is not a real count (M16, M18 food w/c 21/12 read 0.0%)
    if g(u,'source')=='kobas lead type summary' and num(g(u,'variance_pct')) is not None:return num(g(u,'variance_pct'))   # Kobas's own line
    return round((a-t)/a*100,2) if a and t is not None else None
def pick(stored,kob,sh,latest):
    if sh is not None and abs(sh)<=50:return sh                       # the keyed figure, every week in the window
    if kob is not None and abs(kob)<=50 and (stored is None or latest):return kob
    return stored
MISMATCH=[];WK=''
def apply(site,code,K,S,latest):
    """Update one site block in place. Returns a list of change strings."""
    if site.get('franchise') or code=='MakiNori' or not isinstance(site.get('stock_take'),dict):return []   # Maki Nori closed for good (26/11/2026)
    st=site['stock_take'];ch=[]
    for key,kk in (('food','food_pct'),('drinks','drinks_pct')):
        old=g(st,key,'variance_pct');kob=kobas_pct(K,code,'food' if key=='food' else 'wet');sh=g(S,key,code);new=pick(old,kob,sh,latest)
        if sh is not None and kob is not None and abs(kob-sh)>1:MISMATCH.append(f'{WK} {code} {key}: sheet {sh} vs Kobas {kob}')
        if new!=old:
            st[key]={'variance_pct':new,'target':'±5%','within_band':abs(new)<=5};ch.append(f'{code} {key} {old} -> {new}')
    if not ch:return []
    blank=[k for k in ('food','drinks') if g(st,k,'variance_pct') is None]
    gaps=[x for x in site.get('gaps',[]) if not str(x).startswith('Stock-take')]
    if blank:gaps.append('Stock-take — %s variance not counted this week (not in Kobas or the Stocktake Variance sheet)'%' and '.join(blank))
    site['gaps']=gaps
    if site.get('efficiency_score') and any(' food ' in c for c in ch):
        k=site.get('kpis') or {}
        new=efficiency_score(g(k,'sales','actual'),g(k,'sales','target'),g(k,'sales','var_pct'),g(k,'food_pct','actual'),g(k,'wage_pct','actual'),
                             g(site,'reviews','week_avg_rating'),g(st,'food','variance_pct'),sph_cur=g(k,'sph','actual'),sph_prev=g(k,'sph','prev'),code=site.get('code'))
        if new and new!=site['efficiency_score']:
            if new['score']!=site['efficiency_score'].get('score'):ch.append(f"{code} score {site['efficiency_score'].get('score')} -> {new['score']}")
            site['efficiency_score']=new
    return ch
weeks=sorted({m.group(1) for f in glob.glob(os.path.join(DATA,'all_sites_wc_*.json')) for m in [re.search(r'_wc_(\d{4}-\d{2}-\d{2})\.json$',f)] if m})[-a.weeks:]
if not weeks:raise SystemExit('[sync_variance] no weekly files')
SH=read_sheet();total=0
for wk in weeks:
    kp=os.path.join(DATA,'kobas',f'wc_{wk}.json');K=json.load(open(kp)) if os.path.exists(kp) else {}
    S=SH.get(wk,{});latest=(wk==weeks[-1]);WK=wk
    for f in sorted(glob.glob(os.path.join(DATA,f'*_wc_{wk}.json'))):
        if os.path.basename(f).startswith('manifest_'):continue
        raw=open(f,encoding='utf-8').read();doc=json.loads(raw)
        if not isinstance(doc.get('sites'),dict):continue
        nl=raw.endswith('\n');asc=not any(ord(c)>127 for c in raw)
        if json.dumps(doc,ensure_ascii=asc,indent=2)+('\n' if nl else '')!=raw:
            print(f'[sync_variance] {os.path.basename(f)}: serialisation does not round-trip, left alone');continue
        ch=[]
        for code,site in doc['sites'].items():ch+=apply(site,code,K,S,latest)
        if ch:
            total+=1
            if not os.path.basename(f).startswith('all_sites'):print(f'[sync_variance] w/c {wk}:',*ch,sep=' | ')
            if not a.dry:open(f,'w',encoding='utf-8',newline='').write(json.dumps(doc,ensure_ascii=asc,indent=2)+('\n' if nl else ''))
seen=sorted(set(MISMATCH))
if SH and not a.dry:json.dump({'weeks':weeks,'mismatch':seen},open(os.path.join(a.root,'site_cc','data','variance_mismatch.json'),'w'),indent=1)
for m in seen:print('[sync_variance] MISMATCH',m)
print(f'[sync_variance] weeks {weeks}, sheet {"read" if SH else "not read"}, files changed: {total}{" (dry run)" if a.dry else ""}')
