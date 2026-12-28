"""2027 OKR feeder: writes one function's figures into its 2027 Input sheet (hidden AUTO tab, feed_01 to feed_12).
One writer for every function sheet (Operations, North Star, BD, Marketing, Frozen Ramen, HR, Finance). The three regional
sheets keep write_sheets.py. Same safety rules: only the month's feed cell, only on rows whose key matches and whose mode is
Auto; the AUTO layout is checked first; every write is read back. A month before 2027 goes to the hidden FEED TEST tab,
which also shows the cell each figure lands in from January and whether a row is still Manual (held).
If the service account cannot open or edit a sheet, the run says so and carries on with the other sheets.
A push to the okr-feeder-test branch rehearses the live path: the January cells are written, read back and cleared again.
Reads data/okr_feed/<slug>_<YYYY-MM>.json = {'lines': {code: {'value': n or None, 'held': '', 'note': ''}}}.
Usage: write_fn.py 2026-12 [Function ...] [--dry] [--rehearse]     env GOOGLE_SERVICE_ACCOUNT_JSON"""
import json,os,sys,datetime
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from write_sheets import svc,same,COL,ROOT
# function (= the tab name in AUTO column B) -> (sheet id, file slug)
FN={'Operations':('1J6j5DstZIXuPrf2m9NdHfUMfTR5qxSAzHYGHvCfqAxs','operations'),
    'North Star':('1dr2J_gIbF9zCQKYDaIAbFPYGywi0zSngw_Wvy4rU5HY','northstar'),
    'BD':('1qJh9PHocyuAF38jhjyW6H6zqc0_vILtfCA_d5UqTyhQ','bd'),
    'Marketing':('1FBSLulZ4EsCb4HogJguSczylAgaDd61D5G0cZOSA-lU','marketing'),
    'Frozen Ramen':('1rfJSMtI1JncSkVMVGZA3v0paL0oSmGWN12XUfutzlOo','frozen'),
    'HR':('1kVAWtKIAgt1ffLoYYPKr4gNiILghgWf8sVJ_iFyLRb4','hr'),
    'Finance':('1A1q_mVdTbwmR6f2Y98TbAXUwGSXF8u6RrWq8mnnBkFY','finance')}
def plan(fn,auto,lines,m):
    h=auto[0]
    if h[0]!='key' or h[5]!='mode' or h[9:21]!=[f'feed_{i:02d}' for i in range(1,13)]:raise SystemExit(f'{fn}: AUTO tab layout changed, nothing written')
    rows={r[0]:(i+1,(r+['']*6)[5]) for i,r in enumerate(auto) if r};out=[]
    for code,L in lines.items():
        key=f'{fn}|{code}';v=L.get('value')
        if L.get('held')=='no feed':continue
        if key not in rows:out.append((key,L.get('note',''),v,None,'key not on the AUTO tab',''));continue
        n,mode=rows[key];cell=f'AUTO!{COL(9+m-1)}{n}'
        why=L.get('held') or ('' if mode=='Auto' else f'row is {mode}, not written')
        out.append((key,L.get('note',''),v,cell if mode=='Auto' and v is not None else None,why,cell))
    return out
def one(fn,ym,S,dry,rehearse):
    from googleapiclient.errors import HttpError
    sid,slug=FN[fn];p=os.path.join(ROOT,'data','okr_feed',f'{slug}_{ym}.json')
    if not os.path.exists(p):print(f'{fn}: no figures file for {ym}, skipped');return
    y,m=int(ym[:4]),int(ym[5:]);live=y==2027 or rehearse
    if rehearse:m=1
    lines=json.load(open(p))['lines'];stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
    try:auto=S.values().get(spreadsheetId=sid,range='AUTO!A1:U90').execute().get('values',[])
    except HttpError as e:
        if e.resp.status in(403,404):print(f'{fn} HELD: the service account cannot open the 2027 {fn} Input (not shared with it yet). Nothing written.');return
        raise
    P=plan(fn,auto,lines,m if live else 1)
    try:
        if live:
            data=[{'range':x[3],'values':[[x[2]]]} for x in P if x[3]]
            if data and not dry:
                R=[d['range'] for d in data]
                if rehearse and any(b.get('values') for b in S.values().batchGet(spreadsheetId=sid,ranges=R).execute()['valueRanges']):print(f'{fn} HELD: January cells still hold numbers, rehearsal skipped. Nothing written.');return
                old=(S.values().get(spreadsheetId=sid,range='AUTO!BS2').execute().get('values') or [['']])[0][0]
                S.values().batchUpdate(spreadsheetId=sid,body={'valueInputOption':'RAW','data':data+[{'range':'AUTO!BS2','values':[[stamp]]}]}).execute()
                back=S.values().batchGet(spreadsheetId=sid,ranges=R,valueRenderOption='UNFORMATTED_VALUE').execute()['valueRanges']
                bad=[(d['range'],d['values'][0][0],(b.get('values') or [['']])[0][0]) for d,b in zip(data,back) if not same(d['values'][0][0],(b.get('values') or [['']])[0][0])]
                if rehearse:
                    S.values().batchClear(spreadsheetId=sid,body={'ranges':R}).execute()
                    S.values().update(spreadsheetId=sid,range='AUTO!BS2',valueInputOption='RAW',body={'values':[[old]]}).execute()
                    if any(b.get('values') for b in S.values().batchGet(spreadsheetId=sid,ranges=R).execute()['valueRanges']):raise SystemExit(f'{fn}: rehearsal cells not cleared')
                if bad:raise SystemExit(f'{fn}: read back differs {bad}')
        else:
            rows=[['key','feeder line','month','value','written (UTC)','cell this lands in from January (feed_01)','note']]+[[x[0],x[1],ym,'' if x[2] is None else x[2],stamp,x[5],x[4]] for x in P]
            if not dry:
                meta=S.get(spreadsheetId=sid,fields='sheets.properties.title').execute()
                if 'FEED TEST' not in [s['properties']['title'] for s in meta['sheets']]:
                    S.batchUpdate(spreadsheetId=sid,body={'requests':[{'addSheet':{'properties':{'title':'FEED TEST','hidden':True,'gridProperties':{'rowCount':80,'columnCount':8}}}}]}).execute()
                S.values().clear(spreadsheetId=sid,range="'FEED TEST'!A1:H80").execute()
                S.values().update(spreadsheetId=sid,range="'FEED TEST'!A1",valueInputOption='RAW',body={'values':rows}).execute()
                back=S.values().get(spreadsheetId=sid,range="'FEED TEST'!A1:D80",valueRenderOption='UNFORMATTED_VALUE').execute().get('values',[])
                if len(back)!=len(rows) or any(not same(a[3] if len(a)>3 else '',b[3]) for a,b in zip(back[1:],rows[1:])):raise SystemExit(f'{fn}: FEED TEST read back differs')
    except HttpError as e:
        if e.resp.status==403:print(f'{fn} HELD: the service account can read but not edit the 2027 {fn} Input. Nothing written.');return
        raise
    print(fn,'REHEARSAL (written, read back, cleared)' if rehearse else 'live' if live else 'test tab',sum(1 for x in P if x[3]),'cells would write live,',sum(1 for x in P if not x[3]),'held');[print('  held',x[0],x[4]) for x in P if not x[3]]
    if not dry and not rehearse:json.dump({'month':ym,'run':stamp,'mode':'live' if live else 'test tab','rows':[{'key':x[0],'value':x[2],'cell':x[3],'note':x[4]} for x in P]},open(os.path.join(ROOT,'data','okr_feed',f'write_log_{slug}_{ym}.json'),'w'),indent=1)
def run(ym,fns=None,dry=False,rehearse=False):
    if rehearse and ym[:4]=='2027':raise SystemExit('rehearse is for months before 2027 only')
    S=svc()
    for fn in fns or list(FN):one(fn,ym,S,dry,rehearse)
if __name__=='__main__':
    a=[x for x in sys.argv[1:] if not x.startswith('--')];run(a[0],a[1:] or None,'--dry' in sys.argv,'--rehearse' in sys.argv)
