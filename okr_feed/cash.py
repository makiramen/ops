"""2027 OKR feeder: cash accuracy (FO3 KR 4 on Finance, NSO1 KR 3 on the North Star).
Source: Finance's cash report (Monica), tab "Summary": one block per month, a row per site with Cash In (cash recorded on
site, from Kobas) and Cash Deposit (cash banked, from the bank statement). The same block the Finance Control Centre shows.
Shared with the feeder account as a viewer (Michael, 28/12/2026). Read only: this file never writes to the cash report.

Figure = 100 minus the gap between cash banked and cash recorded, as a % of cash recorded, group pooled (ruling 12/11/2026:
within 5% either way is on target, 15% is the floor; the Input sheets score it as 95 target, 90 floor).
Maki Nori, HQ and Admin rows are left out (Maki Nori removed completely, 21/12/2026). A month Finance has not filled in yet
(no Cash In on the block) is held, not scored.
Writes data/okr_feed/cash_<YYYY-MM>.json. Usage: cash.py 2026-11 [--file saved_values.json]   env GOOGLE_SERVICE_ACCOUNT_JSON"""
import json,os,sys,re,difflib,datetime
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# one cash report per year: add the new year's sheet here when Finance opens it (and share it with the feeder account)
REPORT={2026:'1MkP0rnABoUxEy3sNKtosUUtu8JIkZsEh4lcliQm37eM'}
MONTHS='January February March April May June July August September October November December'.split()
SKIP={'nori','hq','admin'}
def money(x):
    if isinstance(x,(int,float)):return float(x)
    s=str(x or '').strip();neg='(' in s;s=re.sub(r'[^0-9.]','',s)
    return (-float(s) if neg else float(s)) if s else 0.0
def month_of(cell):
    """'November', 'September 2026', 'Devember' (typed with a slip) -> month number, else None"""
    w=re.match(r'\s*([A-Za-z]{3,})',str(cell or ''))
    if not w:return None
    m=difflib.get_close_matches(w.group(1).capitalize(),MONTHS,1,0.8)
    return MONTHS.index(m[0])+1 if m else None
def blocks(v):
    """{month number: {'sites': {name: (cash in, deposit)}, 'total': (cash in, deposit) or None}}"""
    out={};i=0
    while i<len(v)-1:
        m=month_of(v[i][0]) if v[i] else None;h=[str(x).strip().lower() for x in v[i+1]] if m else []
        if not m or 'cash in' not in h or 'cash deposit' not in h:i+=1;continue
        ci,cd=h.index('cash in'),h.index('cash deposit');b={'sites':{},'total':None};j=i+2
        while j<len(v) and v[j] and str(v[j][0]).strip():
            r=v[j]+['']*(cd+1);n=str(r[0]).strip();pair=(money(r[ci]),money(r[cd]))
            if n.lower()=='total':b['total']=pair;break
            b['sites'][n]=pair;j+=1
        out.setdefault(m,b);i=j+1
    return out
def figure(b):
    s={n:p for n,p in b['sites'].items() if n.lower() not in SKIP};ci=sum(p[0] for p in s.values());cd=sum(p[1] for p in s.values())
    if ci<=0:return None
    inside=sorted(n for n,p in s.items() if p[0]>0 and abs(p[1]-p[0])/p[0]<=0.05)
    return dict(value=round(100-abs(cd-ci)/ci*100,2),cash_in=round(ci,2),banked=round(cd,2),gap=round(cd-ci,2),gap_pct=round((cd-ci)/ci*100,2),
                sites=len([1 for p in s.values() if p[0]>0]),sites_within_5=inside,no_deposit=sorted(n for n,p in s.items() if p[0]>0 and p[1]==0),
                sheet_total=b['total'])
def read(year):
    from write_sheets import svc
    from googleapiclient.errors import HttpError
    try:return svc().values().get(spreadsheetId=REPORT[year],range='Summary!A1:P400',valueRenderOption='UNFORMATTED_VALUE').execute().get('values',[])
    except HttpError as e:
        if e.resp.status in(403,404):return None
        raise
def run(ym,file=None):
    y,m=int(ym[:4]),int(ym[5:]);o={'month':ym,'built':datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),'value':None}
    if file:v=json.load(open(file))['values']
    elif y not in REPORT:v=None;o['held']=f'No {y} cash report is set up for the feeder yet (Finance opens one a year): needs the new sheet and a viewer share'
    else:
        v=read(y)
        if v is None:o['held']='The feeder account cannot open the Finance cash report (viewer share missing)'
    if v is not None:
        b=blocks(v).get(m)
        f=figure(b) if b else None
        if f:o.update(f)
        else:o['held']=f"Finance has not filled in {MONTHS[m-1]} on the cash report yet (done after the month closes)"
    p=os.path.join(ROOT,'data','okr_feed',f'cash_{ym}.json')
    # a month already on file with a figure is kept if today's read fails
    if o['value'] is None and os.path.exists(p) and json.load(open(p)).get('value') is not None and 'not filled' not in o.get('held',''):
        print(f"cash {ym}: read failed ({o.get('held')}), last good file kept");return json.load(open(p))
    json.dump(o,open(p,'w'),indent=1,ensure_ascii=False);return o
if __name__=='__main__':
    a=sys.argv[1:];o=run(a[0],a[a.index('--file')+1] if '--file' in a else None)
    if o['value'] is None:print(f"cash {o['month']}: HELD: {o['held']}")
    else:print(f"cash {o['month']}: accuracy {o['value']} (recorded £{o['cash_in']:,.2f}, banked £{o['banked']:,.2f}, gap {o['gap_pct']:+.2f}%), {len(o['sites_within_5'])} of {o['sites']} sites inside 5% on their own, no deposit in the month: {', '.join(o['no_deposit']) or 'none'}")
