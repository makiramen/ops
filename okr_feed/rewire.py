"""2027 OKR Input sheets: one off housekeeping before go live (Michael 21/12 and 28/12/2026). Safe to run again: it only
changes what is not already done. For each Input sheet it
 1. sets the mode to Auto on the rows the feeder now feeds (FLIP below),
 2. for every Auto row whose ACTUAL line on the hidden function tab still reads the typed cell on '2027 OKRS', points it
    at the feed (AUTO feed_01..12) and turns the typed cell on '2027 OKRS' into a read out of that line (so an Auto row
    shows the fed figure and a typed demo number cannot sit over it),
 3. with --clear-demo (refused from 2027 on): clears the January demo numbers, both the feed_01 cells of Auto rows and the
    typed January cells of Manual rows, and the demo banner.
Every change is printed. --dry prints the plan and writes nothing.
Usage: rewire.py [--dry] [--clear-demo] [Sheet ...]     env GOOGLE_SERVICE_ACCOUNT_JSON"""
import os,sys,re,datetime
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from write_sheets import svc,COL,SHEETS
from write_fn import FN
ALL={**{k:v[0] for k,v in SHEETS.items()},**{k:v[0] for k,v in FN.items()}}
PRE={k:v[1] for k,v in SHEETS.items()}
# rows that become Auto because the feeder now carries them
FLIP={**{r:[f'{r}|{PRE[r]}4 KR 1',f'{r}|{PRE[r]}4 KR 5',f'{r}|{PRE[r]}6 KR 2'] for r in SHEETS},   # food quality, hygiene audit (Mapal forms), H&S in date
      'BD':['BD|BDO2 KR 5'],'Finance':[],'HR':[],'Marketing':[],'Frozen Ramen':[],'North Star':[],'Operations':[]}
def one(name,sid,S,dry,clear):
    from googleapiclient.errors import HttpError
    try:
        got=S.values().batchGet(spreadsheetId=sid,ranges=['AUTO!A1:U90',"'2027 OKRS'!A1:M400"],valueRenderOption='FORMULA').execute()['valueRanges']
    except HttpError as e:
        if e.resp.status in(403,404):print(f'{name} HELD: the service account cannot open this sheet');return
        raise
    auto=got[0].get('values',[]);vis=got[1].get('values',[])
    h=auto[0]
    if h[0]!='key' or h[1]!='tab' or h[5]!='mode' or h[9]!='feed_01':print(f'{name}: AUTO layout not as expected, left alone');return
    tab=auto[1][1];hid=S.values().get(spreadsheetId=sid,range=f"'{tab}'!A1:P400",valueRenderOption='FORMULA').execute().get('values',[])
    V=lambda r,c:(vis[r-1][c] if r-1<len(vis) and c<len(vis[r-1]) else '')
    data=[];clears=[];said=[]
    rows={r[0]:i+1 for i,r in enumerate(auto) if r}
    for k in FLIP.get(name,[]):
        if k not in rows:said.append(f'  flip: {k} not on the AUTO tab');continue
        if auto[rows[k]-1][5]=='Manual':data.append({'range':f'AUTO!F{rows[k]}','values':[['Auto']]});auto[rows[k]-1][5]='Auto';said.append(f'  mode Manual to Auto: {k}')
    hrow={}
    for i,r in enumerate(hid):
        if r and r[0] and len(r)>3 and r[3] in('Target','Range high'):hrow[r[0]]=i+1      # 'Range high' = the in range lines (broth)
    for n,r in enumerate(auto[1:],start=2):
        r=r+['']*10;code=r[2];mode=r[5]
        if mode not in('Auto','Manual') or code not in hrow:continue
        a=hrow[code]+2
        if a-1>=len(hid) or hid[a-1][3]!='ACTUAL':said.append(f'  {code}: ACTUAL row not where expected, left alone');continue
        f=str(hid[a-1][4]) if len(hid[a-1])>4 else ''
        m=re.search(r"'2027 OKRS'!([CH])(\d+):[CH](\d+)",f)
        if mode=='Auto':
            if m:
                c,r0,r1=m.group(1),int(m.group(2)),int(m.group(3));lab='L' if c=='C' else 'M';ci=2 if c=='C' else 7
                if V(r0-2,11 if c=='C' else 12)!=code:said.append(f'  {code}: label cell {lab}{r0-2} does not hold the code, left alone');continue
                data.append({'range':f"'{tab}'!E{a}:P{a}",'values':[[f'=IF(AUTO!{COL(9+i)}{n}="","",AUTO!{COL(9+i)}{n})' for i in range(12)]]})
                clears.append(f"'2027 OKRS'!{c}{r0}:{c}{r1}")
                data.append({'range':f"'2027 OKRS'!{c}{r0}",'values':[[f'=IF(${lab}{r0-2}="","",TRANSPOSE(INDEX(\'{tab}\'!$E:$P,MATCH(${lab}{r0-2},\'{tab}\'!$A:$A,0)+2,0)))']]})
                said.append(f'  {code}: now reads the feed (was typed at {c}{r0}, typed value there: {V(r0,ci)!r})')
            if clear and r[9]!='':clears.append(f'AUTO!J{n}');said.append(f'  {code}: January demo {r[9]!r} cleared from the feed cell')
        elif clear and m:
            c,r0=m.group(1),int(m.group(2));ci=2 if c=='C' else 7
            if V(r0,ci)!='' and not str(V(r0,ci)).startswith('='):clears.append(f"'2027 OKRS'!{c}{r0}");said.append(f'  {code}: typed January demo {V(r0,ci)!r} cleared')
    if clear and len(hid)>2 and hid[2] and 'DEMO' in str(hid[2][0]).upper():clears.append(f"'{tab}'!A3");said.append('  demo banner cleared')
    print(f'{name}: {len(said)} change(s)'+(' (dry run)' if dry else ''));[print(x) for x in said]
    if dry or not(data or clears):return
    if clears:S.values().batchClear(spreadsheetId=sid,body={'ranges':clears}).execute()
    if data:S.values().batchUpdate(spreadsheetId=sid,body={'valueInputOption':'USER_ENTERED','data':data}).execute()
    # check: no error cells on the function tab after the change
    chk=S.values().get(spreadsheetId=sid,range=f"'{tab}'!A1:P400").execute().get('values',[])
    bad=[(i+1,c) for i,r in enumerate(chk) for c in r if isinstance(c,str) and c.startswith('#')]
    vchk=S.values().get(spreadsheetId=sid,range="'2027 OKRS'!A1:M400").execute().get('values',[])
    bad+=[('2027 OKRS',i+1,c) for i,r in enumerate(vchk) for c in r if isinstance(c,str) and c.startswith('#')]
    print(f'  {name}: error cells after the change: {bad if bad else "none"}')
    if bad:raise SystemExit(f'{name}: error cells after rewire')
if __name__=='__main__':
    dry='--dry' in sys.argv;clear='--clear-demo' in sys.argv;want=[x for x in sys.argv[1:] if not x.startswith('--')]
    if clear and datetime.date.today()>=datetime.date(2027,1,1):raise SystemExit('clear-demo is refused from 2027 on: the January cells hold real numbers')
    S=svc()
    for name,sid in ALL.items():
        if not want or name in want:one(name,sid,S,dry,clear)
