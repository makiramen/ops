"""2027 OKR feeder: product availability (NSO3 KR 5 on the North Star, OO3 KR 1 on Operations).
Source: data/soldout/<date>.json, the log soldout_poll.py keeps of items set Sold Out on the Kobas tills (read from the
public Customer App menu call every 30 minutes; Kobas itself keeps no history).
Rule (Michael 29/12/2026): the target is 100%, so an item switched off even once in the month counts as unavailable. No
allowance for items a site never sells and leaves switched off: they count until they are switched back on or taken off
that site's menu in Kobas. A countdown that has not reached zero does not count.
Figure = items never seen Sold Out in the month over items on the site's menu, pooled over the corporate sites.
Left out: franchise (West End, Manchester NQ, O2 Arena, Braehead), Maki NORI and Maki Leith (closed), Maki NE1 (the new Maki Newcastle, a
corporate site, not a franchise: no trade on Kobas yet, add 65 to Scotland when it opens). Ikigai South Bridge is not on the Customer App, so it has no reading.
Writes data/okr_feed/soldout_<YYYY-MM>.json. Usage: soldout.py 2027-01"""
import json,os,sys,glob,datetime
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REGION={3:'Scotland',5:'Scotland',9:'Scotland',43:'Scotland',47:'Scotland',27:'Scotland',28:'Scotland',41:'Scotland',
        2:'North',13:'North',24:'North',37:'North',42:'North',61:'North',
        49:'South',51:'South',58:'South',60:'South'}
def run(ym):
    o={'month':ym,'built':datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),'value':None}
    files=sorted(glob.glob(os.path.join(ROOT,'data','soldout',ym+'-*.json')))
    V={};polls=0;days=0
    for p in files:
        d=json.load(open(p));polls+=len(d.get('polls',[]));days+=1 if d.get('changes') else 0
        for c in d.get('changes',[]):
            for vid,s in c['venues'].items():
                if int(vid) not in REGION:continue
                v=V.setdefault(int(vid),{'name':s['name'],'menu_n':0,'off':set()})
                v['menu_n']=max(v['menu_n'],s['menu_n']);v['off']|={i for i,n in s['out'] if n==0}
    if not V:o['held']='No sold out log for this month yet (the log started 29/12/2026)';return o
    names=json.load(open(os.path.join(ROOT,'data','soldout','items.json'))) if os.path.exists(os.path.join(ROOT,'data','soldout','items.json')) else {}
    pct=lambda off,n:round((n-off)/n*100,2) if n else None
    o['venues']={v['name']:{'region':REGION[k],'menu_items':v['menu_n'],'switched_off':len(v['off']),'pct':pct(len(v['off']),v['menu_n']),
                            'items':sorted((names.get(str(i)) or [str(i)])[0] for i in v['off'])} for k,v in sorted(V.items(),key=lambda kv:kv[1]['name'])}
    o['regions']={}
    for r in ('Scotland','North','South'):
        vs=[v for k,v in V.items() if REGION[k]==r];n=sum(v['menu_n'] for v in vs);off=sum(len(v['off']) for v in vs)
        o['regions'][r]={'menu_items':n,'switched_off':off,'pct':pct(off,n),'sites':len(vs)}
    n=sum(v['menu_n'] for v in V.values());off=sum(len(v['off']) for v in V.values())
    o.update(value=pct(off,n),menu_items=n,switched_off=off,sites=len(V),polls=polls,days_logged=days,first_day=os.path.basename(files[0])[:10],last_day=os.path.basename(files[-1])[:10])
    return o
def line(ym):
    """(value, note, held) for the feeder"""
    p=os.path.join(ROOT,'data','okr_feed',f'soldout_{ym}.json')
    if not os.path.exists(p):return None,'','Product availability: no sold out log read for this month'
    o=json.load(open(p))
    if o.get('value') is None:return None,'','Product availability: '+o.get('held','no figure')
    R=o['regions'];reg=', '.join(f"{r} {R[r]['pct']}" for r in R if R[r]['pct'] is not None)
    return o['value'],(f"Items never switched off (Sold Out) on the Kobas tills over items on the menu, {o['sites']} corporate sites pooled: {o['switched_off']} of {o['menu_items']} "
            f"switched off at least once. By region: {reg}. Log from {o['first_day']} to {o['last_day']}, {o['polls']} readings. Michael 29/12: one switch off in the month counts"),''
if __name__=='__main__':
    ym=sys.argv[1];o=run(ym);json.dump(o,open(os.path.join(ROOT,'data','okr_feed',f'soldout_{ym}.json'),'w'),indent=1,ensure_ascii=False)
    if o['value'] is None:print(f"product availability {ym}: HELD: {o['held']}")
    else:
        print(f"product availability {ym}: {o['value']}% ({o['switched_off']} of {o['menu_items']} items switched off at least once, {o['sites']} sites, {o['polls']} readings over {o['days_logged']} days)")
        for r,x in o['regions'].items():print(f"  {r}: {x['pct']}% ({x['switched_off']} of {x['menu_items']})")
        for n,x in sorted(o['venues'].items(),key=lambda kv:kv[1]['pct']):print(f"    {n}: {x['pct']}% ({x['switched_off']} of {x['menu_items']})")
