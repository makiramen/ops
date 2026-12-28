"""2027 OKR feeder: writes the franchise blocks onto the 2027 BD Input (franchise sits with BD, Michael 21/12/2026).
Tab "Franchise" holds 2027 (one column per month); months before 2027 go to the hidden tab "Franchise TEST".
The whole tab is rebuilt from data/okr_feed/franchise_<month>.json on every run, so nothing is typed there and nothing
else on the sheet is touched. Block per site: block score, then Target / Minimum / ACTUAL / Score for each fed line.
Usage: write_franchise.py [--dry]     env GOOGLE_SERVICE_ACCOUNT_JSON"""
import json,os,sys,glob,datetime
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from write_sheets import svc,ROOT
from write_fn import FN
SID=FN['BD'][0];MN='Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()
def table(months,files,title):
    lab=[f"{MN[int(m[5:])-1]}-{m[2:4]}" for m in months];B=lambda:['']*len(months)
    rows=[[title],['One block per franchise site, scored on the same lines, targets and floors as the corporate sites. Fed automatically from the cash up, Google reviews and Mapal: nothing is typed here. Franchise sites are in no regional or group figure.'],
          ['Site','Code','KR','Row']+lab]
    eff=B();codes=[];names={};krs={}
    for i,m in enumerate(months):
        F=files.get(m)
        if not F:continue
        eff[i]='' if F.get('score') is None else F['score']
        for c,s in F['sites'].items():
            if c not in codes:codes.append(c)
            names[c]=s['name']
            for k,l in s['lines'].items():krs.setdefault(c,{})[k]=l['kr']
    rows.append(['ALL FRANCHISE','BDO2 KR 5','Franchise operational efficiency (average of the block scores): 90% target, 81% floor','Score']+eff)
    for c in codes:
        rows.append([]);bs=B();ob={}
        for i,m in enumerate(months):
            s=(files.get(m) or {}).get('sites',{}).get(c)
            if s:
                bs[i]='' if s['block_score'] is None else s['block_score']
                for o,v in s['objectives'].items():ob.setdefault(o,B())[i]=v
        rows.append([f'{c} {names[c]}','','BLOCK SCORE (objectives weighted 25 / 25 / 15 / 15 / 10 / 10, over the objectives with a fed line)','Score']+bs)
        for o in sorted(ob):rows.append([c,o,'Objective score','Score']+ob[o])
        for k in sorted(krs[c],key=lambda x:(x[:3],int(x.split()[-1]))):
            g={n:B() for n in('target','minimum','actual','score')}
            for i,m in enumerate(months):
                l=((files.get(m) or {}).get('sites',{}).get(c) or {}).get('lines',{}).get(k)
                if l:
                    for n in g:g[n][i]='' if l[n] is None else l[n]
            if not any(x!='' for x in g['actual']):continue      # a line with no figure in any month is not shown
            rows.append([c,k,krs[c][k],'Target']+g['target']);rows.append(['','','','Minimum']+g['minimum']);rows.append(['','','','ACTUAL']+g['actual']);rows.append(['','','','Score']+g['score'])
    return rows
def run(dry=False):
    files={os.path.basename(f)[10:17]:json.load(open(f)) for f in glob.glob(os.path.join(ROOT,'data','okr_feed','franchise_20*.json'))}
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%d/%m/%Y %H:%M UTC')
    tabs={'Franchise':([f'2027-{i:02d}' for i in range(1,13)],False),'Franchise TEST':(sorted(m for m in files if m<'2027'),True)}
    S=None if dry else svc()
    for tab,(months,hidden) in tabs.items():
        if not months:continue
        if tab=='Franchise TEST' and datetime.date.today().year>=2027:continue
        rows=table(months,files,f'{tab.upper()} blocks: {"2027" if not hidden else "test months before 2027, scored on the January 2027 lines"}. Last feed {stamp}')
        w=max(len(r) for r in rows);rows=[r+['']*(w-len(r)) for r in rows]
        print(f'{tab}: {len(rows)} rows, months with figures: {[m for m in months if m in files]}')
        if dry:continue
        from googleapiclient.errors import HttpError
        try:
            meta=S.get(spreadsheetId=SID,fields='sheets.properties').execute()
            have={s['properties']['title']:s['properties'] for s in meta['sheets']}
            if tab not in have:
                S.batchUpdate(spreadsheetId=SID,body={'requests':[{'addSheet':{'properties':{'title':tab,'hidden':hidden,'index':2,'gridProperties':{'rowCount':400,'columnCount':max(16,w),'frozenRowCount':3,'frozenColumnCount':4}}}}]}).execute()
            S.values().clear(spreadsheetId=SID,range=f"'{tab}'!A1:Z400").execute()
            S.values().update(spreadsheetId=SID,range=f"'{tab}'!A1",valueInputOption='RAW',body={'values':rows}).execute()
            back=S.values().get(spreadsheetId=SID,range=f"'{tab}'!A1:D400").execute().get('values',[])
            if len(back)!=len(rows):raise SystemExit(f'{tab}: read back has {len(back)} rows, wrote {len(rows)}')
        except HttpError as e:
            if e.resp.status in(403,404):print(f'{tab} HELD: the service account cannot edit the 2027 BD Input. Nothing written.');return
            raise
if __name__=='__main__':run('--dry' in sys.argv)
