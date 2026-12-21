"""Delivery SOT (Google Sheet 'Delivery SOT', BD folder): rebuilt on every run from repo files. Michael 21/12/2026.
Tabs: Combined (month by region), Deliveroo (weekly invoice sales by site), Slerp (weekly paid revenue by site), Hungry Panda (typed, never overwritten), Read me.
Usage: write_delivery_sot.py [--dry]   env GOOGLE_SERVICE_ACCOUNT_JSON (site-cc-reader, editor on the sheet)"""
import json,os,sys,datetime
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import restaurant as R,delivery as DL
SID='1ebel-YU3D8iqj6SPI83x0ATxtZUdnKT2E9DJOMMNVsA';START='2026-10'
def months():
    t=datetime.date.today();y,m=2026,10;out=[]
    while (y,m)<=(t.year,t.month):out.append(f'{y}-{m:02d}');m+=1;y,m=(y+1,1) if m==13 else (y,m)
    return out
def build():
    S=R.sites();codes=list(S);stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M UTC');n=lambda v:'' if v is None else v
    comb=[['Month','Region','Deliveroo sales £ (invoice)','Slerp sales £ (paid)','Hungry Panda £ (typed on its tab)','Deliveroo plus Slerp £','Last year base £ (like for like sites)','Sites with a base',
           'Growth vs last year %','Slerp weekly average £','Slerp growth month on month %','Deliveroo weeks counted','KPI sheet delivery £, like for like (all platforms, calendar month)','Same days last year £ (KPI sheets)','Growth vs last year % (KPI sheets, the OKR figure)','Sites with a base last year','Updated']]
    for ym in months():
        o=DL.run(ym)
        RS={c:R.site_month(c,ym) for c in S}
        def kpi(g):
            rows=[RS[c] for c in S if g=='Group' or S[c]==g];a=sum(r['delivery_like'] for r in rows);b=sum(r['ly_delivery_like'] for r in rows)
            return [round(a,2),round(b,2),round((a/b-1)*100,1) if b else '',sum(1 for r in rows if r['delivery_like_days'])]
        for g in('Scotland','North','South','Group'):
            r=o['group'] if g=='Group' else o['regions'][g]
            comb.append([ym,g,r['deliveroo_sales'],r['slerp_sales'],'',r['delivery_total'],n(r['last_year_base'] or None),r['like_for_like_sites'],n(r['growth_vs_last_year_pct']),
                         n(r['slerp_weekly_avg']),n(r['slerp_growth_month_on_month_pct']),len(o['weeks'])]+kpi(g)+[stamp])
    DR={c:DL.droo(c) for c in codes};wks=sorted({w for c in DR for w in DR[c]})
    droo=[['Week commencing (Monday)']+codes+['Total']]+[[w]+[n(DR[c].get(w,(None,))[0]) for c in codes]+[round(sum(DR[c][w][0] for c in codes if w in DR[c]),2)] for w in wks]
    SL,s0,s1,unk=DL.slerp();sl=[['Week commencing (Monday)']+codes+['Total']]
    if s0:
        d=datetime.date.fromisoformat(s0);d+=datetime.timedelta((7-d.weekday())%7)
        while (d+datetime.timedelta(6)).isoformat()<=s1:
            days=[(d+datetime.timedelta(i)).isoformat() for i in range(7)];row=[round(sum(SL.get(c,{}).get(x,(0,0))[0] for x in days),2) for c in codes]
            sl.append([d.isoformat()]+row+[round(sum(row),2)]);d+=datetime.timedelta(7)
    readme=[['Delivery SOT: one place for delivery sales. Rebuilt automatically several times a day. Do not type on Combined, Deliveroo or Slerp: it is overwritten.'],
            ['Deliveroo = Deliveroo Tax Invoice, Total Order Value, per site per week (the same figure as the control centres). Corporate sites only.'],
            ['Slerp = paid revenue per store from the Slerp Orders SoT, whole weeks only.'],
            ['Hungry Panda = typed on its own tab until the source is confirmed. Nothing overwrites that tab.'],
            ['A week counts in the month of its Monday. Deliveroo weeks appear once the invoice has landed.'],
            ['Growth vs last year = (Deliveroo plus Slerp this year) against Deliveroo last year, on sites that have a figure for the same week last year. Target +20%.'],
            ['The OKR growth figure (last columns of Combined) uses the KPI sheet / cash up delivery figure for both years, all platforms, on days where the site had delivery sales last year. The invoice based growth columns fill in from May 2027, when the invoice figure has a year of history.'],
            ['Slerp growth month on month uses the average week, so a five week month is not flattered.'],
            ['Last rebuilt: '+stamp]]
    return {'Combined':comb,'Deliveroo':droo,'Slerp':sl,'Read me':readme},[['Month','Site','Hungry Panda sales £','Typed by','Note']]
def run(dry=False):
    tabs,hp=build()
    if dry:
        for k,v in tabs.items():print(k,len(v),'rows');[print('  ',r[:13]) for r in v[:6]]
        return
    import write_sheets;S=write_sheets.svc()
    have={s['properties']['title']:s['properties']['sheetId'] for s in S.get(spreadsheetId=SID,fields='sheets.properties').execute()['sheets']}
    req=[{'addSheet':{'properties':{'title':t}}} for t in list(tabs)[:3]+['Hungry Panda','Read me'] if t not in have]
    if req:S.batchUpdate(spreadsheetId=SID,body={'requests':req}).execute()
    have={s['properties']['title']:s['properties']['sheetId'] for s in S.get(spreadsheetId=SID,fields='sheets.properties').execute()['sheets']}
    junk=[{'deleteSheet':{'sheetId':i}} for t,i in have.items() if t in('Sheet1',)]
    if junk:S.batchUpdate(spreadsheetId=SID,body={'requests':junk}).execute()
    for t,rows in tabs.items():
        S.values().clear(spreadsheetId=SID,range=f"'{t}'!A1:AZ2000").execute()
        S.values().update(spreadsheetId=SID,range=f"'{t}'!A1",valueInputOption='RAW',body={'values':rows}).execute()
    if not S.values().get(spreadsheetId=SID,range="'Hungry Panda'!A1:E1").execute().get('values'):
        S.values().update(spreadsheetId=SID,range="'Hungry Panda'!A1",valueInputOption='RAW',body={'values':hp}).execute()
    fmt=[{'repeatCell':{'range':{'sheetId':have[t],'startRowIndex':0,'endRowIndex':1},'cell':{'userEnteredFormat':{'textFormat':{'bold':True},'wrapStrategy':'WRAP'}},'fields':'userEnteredFormat(textFormat,wrapStrategy)'}} for t in('Combined','Deliveroo','Slerp','Hungry Panda')]
    fmt+=[{'updateSheetProperties':{'properties':{'sheetId':have[t],'gridProperties':{'frozenRowCount':1,'frozenColumnCount':1 if t!='Hungry Panda' else 0}},'fields':'gridProperties.frozenRowCount,gridProperties.frozenColumnCount'}} for t in('Combined','Deliveroo','Slerp','Hungry Panda')]
    S.batchUpdate(spreadsheetId=SID,body={'requests':fmt}).execute()
    back=S.values().get(spreadsheetId=SID,range="'Combined'!A1:C200",valueRenderOption='UNFORMATTED_VALUE').execute().get('values',[])
    if len(back)!=len(tabs['Combined']):raise SystemExit('Delivery SOT: Combined read back differs')
    print('Delivery SOT written:',{k:len(v) for k,v in tabs.items()})
if __name__=='__main__':run('--dry' in sys.argv)
