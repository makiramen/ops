"""2027 OKR feeder: writes the Operations figures into the 2027 Operations Input (hidden AUTO tab, feed_01 to feed_12).
Same safety rules as write_sheets.py: only the month's feed cell, only on rows whose key matches and whose mode is Auto;
the AUTO layout is checked first; every write is read back. A month before 2027 goes to the hidden FEED TEST tab, which also
shows the cell each figure lands in from January and whether the row is still Manual (held).
If the service account is not an editor on the sheet yet, the run says so and stops without failing the Restaurant feed.
Usage: write_operations.py 2026-12 [--dry] [--rehearse]     env GOOGLE_SERVICE_ACCOUNT_JSON"""
import json,os,sys,datetime
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from write_sheets import svc,same,COL,ROOT
SID='1J6j5DstZIXuPrf2m9NdHfUMfTR5qxSAzHYGHvCfqAxs'
def plan(auto,lines,m):
    h=auto[0]
    if h[0]!='key' or h[5]!='mode' or h[9:21]!=[f'feed_{i:02d}' for i in range(1,13)]:raise SystemExit('Operations: AUTO tab layout changed, nothing written')
    rows={r[0]:(i+1,(r+['']*6)[5]) for i,r in enumerate(auto) if r};out=[]
    for code,L in lines.items():
        key=f'Operations|{code}';v=L['value']
        if L['held']=='no feed':continue
        if key not in rows:out.append((key,L['note'],v,None,'key not on the AUTO tab'));continue
        n,mode=rows[key];cell=f'AUTO!{COL(9+m-1)}{n}'
        why=L['held'] or ('' if mode=='Auto' else f'row is {mode}, not written')
        out.append((key,L['note'],v,cell if mode=='Auto' and v is not None else None,why,cell))
    return out
def run(ym,dry=False,rehearse=False):
    y,m=int(ym[:4]),int(ym[5:]);live=y==2027 or rehearse
    if rehearse:
        if y==2027:raise SystemExit('rehearse is for months before 2027 only')
        m=1
    lines=json.load(open(os.path.join(ROOT,'data','okr_feed',f'operations_{ym}.json')))['lines']
    S=svc();stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
    from googleapiclient.errors import HttpError
    try:auto=S.values().get(spreadsheetId=SID,range='AUTO!A1:U80').execute().get('values',[])
    except HttpError as e:
        if e.resp.status in(403,404):print('Operations HELD: the service account cannot open the 2027 Operations Input (not shared with it yet). Nothing written.');return
        raise
    P=plan(auto,lines,m if live else 1)
    if live:
        data=[{'range':x[3],'values':[[x[2]]]} for x in P if x[3]]
        if data and not dry:
            R=[d['range'] for d in data]
            if rehearse and any(b.get('values') for b in S.values().batchGet(spreadsheetId=SID,ranges=R).execute()['valueRanges']):print('Operations HELD: January cells still hold numbers (demo figures not cleared), rehearsal skipped. Nothing written.');return
            try:S.values().batchUpdate(spreadsheetId=SID,body={'valueInputOption':'RAW','data':data}).execute()
            except HttpError as e:
                if e.resp.status==403:print('Operations HELD: the service account can read but not edit the 2027 Operations Input. Nothing written.');return
                raise
            back=S.values().batchGet(spreadsheetId=SID,ranges=R,valueRenderOption='UNFORMATTED_VALUE').execute()['valueRanges']
            bad=[(d['range'],d['values'][0][0],(b.get('values') or [['']])[0][0]) for d,b in zip(data,back) if not same(d['values'][0][0],(b.get('values') or [['']])[0][0])]
            if rehearse:
                S.values().batchClear(spreadsheetId=SID,body={'ranges':R}).execute()
                if any(b.get('values') for b in S.values().batchGet(spreadsheetId=SID,ranges=R).execute()['valueRanges']):raise SystemExit('Operations: rehearsal cells not cleared')
            if bad:raise SystemExit(f'Operations: read back differs {bad}')
    else:
        rows=[['key','feeder line','month','value','written (UTC)','cell this lands in from January (feed_01)','note']]+[[x[0],x[1],ym,'' if x[2] is None else x[2],stamp,x[5] if len(x)>5 else '',x[4]] for x in P]
        if not dry:
            try:
                meta=S.get(spreadsheetId=SID,fields='sheets.properties.title').execute()
                if 'FEED TEST' not in [s['properties']['title'] for s in meta['sheets']]:
                    S.batchUpdate(spreadsheetId=SID,body={'requests':[{'addSheet':{'properties':{'title':'FEED TEST','hidden':True,'gridProperties':{'rowCount':60,'columnCount':8}}}}]}).execute()
            except HttpError as e:
                if e.resp.status==403:print('Operations HELD: the service account can read but not edit the 2027 Operations Input. Nothing written.');return
                raise
            S.values().clear(spreadsheetId=SID,range="'FEED TEST'!A1:H60").execute()
            S.values().update(spreadsheetId=SID,range="'FEED TEST'!A1",valueInputOption='RAW',body={'values':rows}).execute()
            back=S.values().get(spreadsheetId=SID,range="'FEED TEST'!A1:D60",valueRenderOption='UNFORMATTED_VALUE').execute().get('values',[])
            if len(back)!=len(rows) or any(not same(a[3] if len(a)>3 else '',b[3]) for a,b in zip(back[1:],rows[1:])):raise SystemExit('Operations: FEED TEST read back differs')
    print('Operations','REHEARSAL (written, read back, cleared)' if rehearse else 'live' if live else 'test tab',sum(1 for x in P if x[3]),'cells would write live,',sum(1 for x in P if not x[3]),'held');[print('  held',x[0],x[4]) for x in P if not x[3]]
    if not dry and not rehearse:json.dump({'month':ym,'run':stamp,'mode':'live' if live else 'test tab','rows':[{'key':x[0],'value':x[2],'cell':x[3],'note':x[4]} for x in P]},open(os.path.join(ROOT,'data','okr_feed',f'write_log_operations_{ym}.json'),'w'),indent=1)
if __name__=='__main__':run(sys.argv[1],'--dry' in sys.argv,'--rehearse' in sys.argv)
