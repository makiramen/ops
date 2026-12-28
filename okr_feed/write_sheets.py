"""2027 OKR feeder: writes the Restaurant figures into the three regional Input sheets (hidden AUTO tab, feed_01 to feed_12).
Approved by Michael 21/12/2026 (build it, test it first, gather data from now).
Safety rules:
 - Only the feed cell of the month is written, only on rows whose key matches and whose mode is Auto. Nothing else on the sheet is touched.
 - The AUTO layout is checked first (key in A, mode in F, feed_01.. in J..U). If it moved, nothing is written and the run fails loudly.
 - Every write is read back and compared.
 - A month before 2027 has no feed column: it goes to a hidden tab "FEED TEST" instead (the test, and the December 2026 dry run).
   That tab also shows the exact cell each figure will land in from January, so the mapping is proven without touching a live cell.
Usage: write_sheets.py 2026-12 [--dry]     env GOOGLE_SERVICE_ACCOUNT_JSON (site-cc-reader, editor on the three sheets)"""
import json,os,sys,datetime
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHEETS={'Scotland':('1SM-SLAO6Af2b6KdtuGB0R-pP_CaVniN5UbTVBWFNF3I','RSCTO'),'North':('1GQC_IaCPoVdyPqr8pXGVKfYK88Jw-n6IA9UmXKIn_Tk','RNRTO'),'South':('12mXb5euvRcTaI1L9u3XU3kkU1vUPVq4iu-eWSbVNdPc','RSTHO')}
# feeder label prefix -> KR code suffix. RO1 KR 3 = delivery growth on the KPI sheet (cash up) figure both years (Michael 21/12: go backwards with the KPI sheets).
# Not fed on purpose: RO2 KR 3 and KR 4 (food and drinks split, tabled),
# RO4 KR 7 (Level 2, tabled). RO3 KR 5 and RO4 KR 6 (cross audits) fed from 28/12/2026: sites with the Mapal form done in the month.
FED=['RO1 KR 1','RO1 KR 2','RO1 KR 3','RO2 KR 1','RO2 KR 5','RO2 KR 6','RO2 KR 7','RO3 KR 1 Google','RO3 KR 3','RO3 KR 5','RO3 KR 6','RO4 KR 1','RO4 KR 2','RO4 KR 5','RO4 KR 6',
     'RO5 KR 1','RO5 KR 3','RO5 KR 4','RO5 KR 5','RO5 KR 6','RO6 KR 1','RO6 KR 2']
def same(a,b):
    try:return abs(float(a)-float(b))<1e-9
    except (TypeError,ValueError):return str(a)==str(b)
COL=lambda i:(chr(64+i//26) if i>=26 else '')+chr(65+i%26)   # 0 based column index -> letter
def figures(reg,ym):
    R=json.load(open(os.path.join(ROOT,'data','okr_feed',f'restaurant_{ym}.json')))['regions'][reg];out={}
    for p in FED:
        ks=[k for k in R if k.startswith(p) and 'sites with' not in k and 'counted' not in k]
        if len(ks)!=1:raise SystemExit(f'{reg}: feeder label for {p} not unique: {ks}')
        v=R[ks[0]]
        # ruling 3 Dec: fewer than 15 negative reviews in the region in the month = green
        if p in('RO3 KR 3','RO4 KR 2') and (R.get('negatives counted') or 0)<15:v=0
        out[' '.join(p.split()[:3]).replace('RO','',1)]=(ks[0],v)   # '1 KR 1' -> joined to the region prefix below
    return out
def svc():
    from google.oauth2 import service_account
    from googleapiclient.discovery import build
    # the Sheets API allows 60 reads a minute for one account: every call retries with a growing wait when it is told to slow down
    from googleapiclient import http as _h
    if not getattr(_h.HttpRequest,'_okr_retry',False):
        _orig=_h.HttpRequest.execute
        def _exec(self,http=None,num_retries=7):return _orig(self,http=http,num_retries=num_retries)
        _h.HttpRequest.execute=_exec;_h.HttpRequest._okr_retry=True
    cred=service_account.Credentials.from_service_account_info(json.loads(os.environ['GOOGLE_SERVICE_ACCOUNT_JSON']),scopes=['https://www.googleapis.com/auth/spreadsheets'])
    return build('sheets','v4',credentials=cred,cache_discovery=False).spreadsheets()
def plan(auto,reg,pre,figs,m):
    """rows to write: (key, label, value, cell or None, reason)"""
    h=auto[0]
    if h[0]!='key' or h[5]!='mode' or h[9:21]!=[f'feed_{i:02d}' for i in range(1,13)]:raise SystemExit(f'{reg}: AUTO tab layout changed, nothing written')
    rows={r[0]:(i+1,(r+['']*6)[5]) for i,r in enumerate(auto) if r};out=[]
    for suf,(label,v) in figs.items():
        key=f'{reg}|{pre}{suf}'
        if key not in rows:out.append((key,label,v,None,'key not on the AUTO tab'));continue
        n,mode=rows[key]
        out.append((key,label,v,f'AUTO!{COL(9+m-1)}{n}' if mode=='Auto' else None,'' if mode=='Auto' else f'row is {mode}, not written'))
    return out
def run(ym,dry=False,rehearse=False):
    # rehearse: the full live path on the January cells (write, read back), then the cells are cleared and BS2 restored. For testing before 2027 only.
    y,m=int(ym[:4]),int(ym[5:]);live=y==2027 or rehearse
    if rehearse:
        if y==2027:raise SystemExit('rehearse is for months before 2027 only')
        m=1
    S=None if dry and not os.environ.get('GOOGLE_SERVICE_ACCOUNT_JSON') else svc()
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M UTC');log={'month':ym,'run':stamp,'mode':'live' if live else 'test tab','regions':{}}
    for reg,(sid,pre) in SHEETS.items():
        figs=figures(reg,ym)
        auto=S.values().get(spreadsheetId=sid,range='AUTO!A1:U80').execute().get('values',[])
        P=plan(auto,reg,pre,figs,m if live else 1)
        if live:
            data=[{'range':c,'values':[['' if v is None else v]]} for k,l,v,c,why in P if c]+[{'range':'AUTO!BS2','values':[[stamp]]}]
            if not dry:
                old=(S.values().get(spreadsheetId=sid,range='AUTO!BS2').execute().get('values') or [['']])[0][0]
                if rehearse and any((b.get('values') or [['']])[0][0]!='' for b in S.values().batchGet(spreadsheetId=sid,ranges=[d['range'] for d in data[:-1]]).execute()['valueRanges']):raise SystemExit(f'{reg}: January cells are not empty, rehearsal refused')
                S.values().batchUpdate(spreadsheetId=sid,body={'valueInputOption':'RAW','data':data}).execute()
                back=S.values().batchGet(spreadsheetId=sid,ranges=[d['range'] for d in data[:-1]],valueRenderOption='UNFORMATTED_VALUE').execute()['valueRanges']
                bad=[(d['range'],d['values'][0][0],(b.get('values') or [['']])[0][0]) for d,b in zip(data,back) if not same(d['values'][0][0],(b.get('values') or [['']])[0][0])]
                if rehearse:
                    S.values().batchClear(spreadsheetId=sid,body={'ranges':[d['range'] for d in data[:-1]]}).execute()
                    S.values().update(spreadsheetId=sid,range='AUTO!BS2',valueInputOption='RAW',body={'values':[[old]]}).execute()
                    left=[b for b in S.values().batchGet(spreadsheetId=sid,ranges=[d['range'] for d in data[:-1]]).execute()['valueRanges'] if b.get('values')]
                    if left:raise SystemExit(f'{reg}: rehearsal cells not cleared {left}')
                if bad:raise SystemExit(f'{reg}: read back differs {bad}')
        else:
            rows=[['key','feeder line','month','value','written (UTC)','cell this lands in from January (feed_01)','note']]+[[k,l,ym,'' if v is None else v,stamp,c or '',why] for k,l,v,c,why in P]
            if not dry:
                meta=S.get(spreadsheetId=sid,fields='sheets.properties.title').execute()
                if 'FEED TEST' not in [s['properties']['title'] for s in meta['sheets']]:
                    S.batchUpdate(spreadsheetId=sid,body={'requests':[{'addSheet':{'properties':{'title':'FEED TEST','hidden':True,'gridProperties':{'rowCount':60,'columnCount':8}}}}]}).execute()
                S.values().clear(spreadsheetId=sid,range="'FEED TEST'!A1:H60").execute()
                S.values().update(spreadsheetId=sid,range="'FEED TEST'!A1",valueInputOption='RAW',body={'values':rows}).execute()
                back=S.values().get(spreadsheetId=sid,range="'FEED TEST'!A1:D60",valueRenderOption='UNFORMATTED_VALUE').execute().get('values',[])
                if len(back)!=len(rows) or any(not same(a[3] if len(a)>3 else '',b[3]) for a,b in zip(back[1:],rows[1:])):raise SystemExit(f'{reg}: FEED TEST read back differs')
        log['regions'][reg]=[{'key':k,'value':v,'cell':c,'note':why} for k,l,v,c,why in P]
        print(reg,'REHEARSAL (written, read back, cleared)' if rehearse else 'live' if live else 'test tab',sum(1 for x in P if x[3]),'cells,',sum(1 for x in P if not x[3]),'held');[print('  held',x[0],x[4]) for x in P if not x[3]]
    if not dry and not rehearse:json.dump(log,open(os.path.join(ROOT,'data','okr_feed',f'write_log_{ym}.json'),'w'),indent=1)
    return log
if __name__=='__main__':run(sys.argv[1],'--dry' in sys.argv,'--rehearse' in sys.argv)
