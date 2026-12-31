"""Product availability (OO3 KR 1, NSO3 KR 5): log of items set Sold Out on the Kobas tills.
Kobas keeps no history of this, but the Customer App (makiramen.kobas.co.uk) shows the live state, and its menu call is
public (no login): /api/stock/item/?filterBy[till_menu_id][eq]=<menu>&structure[]=cic returns every item on a menu with
stock_item_stock_counts = [{venue_id, stock_count}]. stock_count 0 = Sold Out on the till (Admin > Set Sold Out), a number
above 0 = a countdown still running. /api/venue/all gives each venue's menu id. Found 29/12/2026 (Michael: "there has to be
a way"). Read only: this never writes to Kobas.
Each run appends the poll time to data/soldout/<YYYY-MM-DD>.json and stores the full state only when it changed since the
last stored state, so the files stay small. data/soldout/items.json keeps item id -> [name, category].
Usage: soldout_poll.py [--print]"""
import json,os,sys,time,datetime,urllib.request,urllib.parse
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)));OUT=os.path.join(ROOT,'data','soldout')
BASE='https://makiramen.kobas.co.uk/api/'
def get(path):
    for i in range(3):
        try:
            rq=urllib.request.Request(BASE+path,headers={'User-Agent':'Mozilla/5.0 (maki-ops soldout log)','Accept':'application/json'})
            return json.load(urllib.request.urlopen(rq,timeout=90))
        except Exception as e:
            err=e;time.sleep(5*(i+1))
    raise err
def state():
    venues=[v for v in get('venue/all') if v.get('menuid')]
    menus={};items={}
    # 31/12/2026 (Michael: trim the run cost): the menus are read 4 at a time (was one after another, about 75 seconds). Same calls, same result.
    from concurrent.futures import ThreadPoolExecutor
    def menu(m):
        q=urllib.parse.quote('filterBy[till_menu_id][eq]',safe='')+f'={m}&'+urllib.parse.quote('structure[]',safe='')+'=cic&limit=3000&offset=0'
        return get('stock/item/?'+q)
    ids=sorted({v['menuid'] for v in venues})
    with ThreadPoolExecutor(1 if os.environ.get('SOLDOUT_SERIAL')=='1' else 4) as ex:got=list(ex.map(menu,ids))
    for m,rows in zip(ids,got):
        menus[m]=rows
        for x in rows:items[str(x['id'])]=[x.get('name'),x.get('stock_item_category_name')]
    st={}
    for v in venues:
        rows=menus[v['menuid']];out=[]
        for x in rows:
            for c in x.get('stock_item_stock_counts') or []:
                if c.get('venue_id')==v['id'] and c.get('stock_count') is not None:out.append([x['id'],c['stock_count']])
        st[str(v['id'])]={'name':v.get('name'),'menu':v['menuid'],'menu_n':len(rows),'out':sorted(out)}
    return st,items
def main():
    os.makedirs(OUT,exist_ok=True)
    st,items=state();now=datetime.datetime.now(datetime.timezone.utc)
    p=os.path.join(OUT,now.strftime('%Y-%m-%d')+'.json')
    day=json.load(open(p)) if os.path.exists(p) else {'src':'Kobas Customer App menu call, stock_item_stock_counts (0 = Sold Out on the till)','polls':[],'changes':[]}
    last=day['changes'][-1]['venues'] if day['changes'] else None
    if last is None:      # first poll of the day: compare with the last state of the newest earlier day, still store it (a day file stands alone)
        pass
    t=now.strftime('%Y-%m-%dT%H:%M:%SZ');day['polls'].append(t)
    if st!=last:day['changes'].append({'t':t,'venues':st})
    json.dump(day,open(p,'w'),separators=(',',':'),ensure_ascii=False)
    ip=os.path.join(OUT,'items.json');old=json.load(open(ip)) if os.path.exists(ip) else {}
    old.update(items);json.dump(old,open(ip,'w'),indent=0,ensure_ascii=False,sort_keys=True)
    so=sum(1 for v in st.values() for o in v['out'] if o[1]==0);cd=sum(1 for v in st.values() for o in v['out'] if o[1]>0)
    print(f"sold out log {t}: {len(st)} venues, {so} items sold out, {cd} on a countdown, {'state stored' if st!=last else 'no change'}")
    if '--print' in sys.argv:
        for k,v in sorted(st.items(),key=lambda kv:-sum(1 for o in kv[1]['out'] if o[1]==0)):print(f"  {v['name']}: {sum(1 for o in v['out'] if o[1]==0)} of {v['menu_n']} sold out")
if __name__=='__main__':main()
