#!/usr/bin/env python3
"""pull_shopify_frozen.py: online frozen ramen orders from Shopify for the Marketing Hub Frozen ramen tab (18 Dec 2026, Michael).

App "Marketing Hub Frozen Ramen" (Dev Dashboard, read only: orders, products, customers, reports), installed on makiramen.
Token: client credentials grant with SHOPIFY_CLIENT_ID (below) and the Actions secret SHOPIFY_CLIENT_SECRET.
The app can only read the last 60 days of orders, so every run re-reads that window and MERGES it into shopify.json:
orders already in the file and now outside the window are kept, so the history grows on its own from here.
Weeks before the file's first order come from Matt's RTG KPI sheet (rtg.json), Michael's ruling.

Frozen = line items whose title contains "pack" (the 15 bundles). Cook book and gift cards are left out.
No names, emails or addresses are written (customer data access on the app: orders and address only, granted 18 Dec 2026). Postcodes are kept as outward code counts per week only.

shopify.json:
  orders  {order name: [date (UK), frozen_sales, shipping, refunded, new 1/0, cancelled 1/0, [[title, qty, line sales], ...], discount]}
          frozen_sales = frozen lines after discounts; shipping counted only when every line is frozen
  areas   {week (Monday): {outward code: orders}}
"""
import datetime, json, os, re, sys, time, urllib.request, urllib.parse, urllib.error
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fz_crypt  # noqa: E402
OUT = os.path.join(HERE, 'shopify.json')
SHOP = 'makiramen.myshopify.com'
CLIENT_ID = '1808d1e626cb7962b8062fb29987929c'
API = '2026-10'
UK = ZoneInfo('Europe/London')
FROZEN = re.compile(r'pack', re.I)


def log(*a): print(*a, file=sys.stderr, flush=True)


def http(url, data=None, headers=None, tries=4):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers=headers or {})
            with urllib.request.urlopen(req, timeout=60) as r: return json.load(r)
        except urllib.error.HTTPError as e:
            last = f'{e.code} {e.read()[:300]!r}'
            if e.code in (400, 401, 403, 404): break
        except Exception as e: last = repr(e)
        time.sleep(3 * (i + 1))
    raise RuntimeError(f'{url.split("?")[0]}: {last}')


def token():
    sec = os.environ.get('SHOPIFY_CLIENT_SECRET', '').strip()
    if not sec: log('SHOPIFY_CLIENT_SECRET not set'); sys.exit(30)
    body = urllib.parse.urlencode({'grant_type': 'client_credentials', 'client_id': CLIENT_ID, 'client_secret': sec}).encode()
    j = http(f'https://{SHOP}/admin/oauth/access_token', body, {'Content-Type': 'application/x-www-form-urlencoded', 'Accept': 'application/json'})
    log('token ok, scopes:', j.get('scope'))
    return j['access_token']


Q = '''query($q: String!, $after: String) { orders(first: 100, after: $after, query: $q, sortKey: CREATED_AT) {
  pageInfo { hasNextPage endCursor }
  nodes { name createdAt cancelledAt test
    totalShippingPriceSet { shopMoney { amount } } totalRefundedSet { shopMoney { amount } }
    customer { numberOfOrders } shippingAddress { zip countryCodeV2 }
    lineItems(first: 50) { nodes { title quantity discountedTotalSet { shopMoney { amount } } originalTotalSet { shopMoney { amount } } } } } } }'''


def main():
    tok = token()
    today = datetime.datetime.now(UK).date()
    since = (today - datetime.timedelta(days=59)).isoformat()
    old = fz_crypt.load(OUT) or {'orders': {}, 'areas': {}}
    orders = dict(old.get('orders', {})); areas = {k: dict(v) for k, v in old.get('areas', {}).items()}
    seen_area = set(old.get('area_orders', []))
    after, n, kept = None, 0, 0
    while True:
        body = json.dumps({'query': Q, 'variables': {'q': f'created_at:>={since}', 'after': after}}).encode()
        j = http(f'https://{SHOP}/admin/api/{API}/graphql.json', body, {'Content-Type': 'application/json', 'X-Shopify-Access-Token': tok})
        if j.get('errors'): raise RuntimeError(json.dumps(j['errors'])[:600])
        o = j['data']['orders']
        for x in o['nodes']:
            n += 1
            if x.get('test'): continue
            lines = x['lineItems']['nodes']
            fz = [l for l in lines if FROZEN.search(l['title'])]
            if not fz: continue
            kept += 1
            day = datetime.datetime.fromisoformat(x['createdAt'].replace('Z', '+00:00')).astimezone(UK).date().isoformat()
            amt = lambda s: float((s or {}).get('shopMoney', {}).get('amount') or 0)
            sales = round(sum(amt(l['discountedTotalSet']) for l in fz), 2)
            ship = round(amt(x['totalShippingPriceSet']), 2) if len(fz) == len(lines) else 0.0
            cust = x.get('customer') or {}
            new = 1 if str(cust.get('numberOfOrders') or '1') in ('0', '1') else 0
            disc = round(max(0.0, sum(amt(l.get('originalTotalSet')) for l in fz) - sales), 2)
            orders[x['name']] = [day, sales, ship, round(amt(x['totalRefundedSet']), 2), new, 1 if x.get('cancelledAt') else 0,
                                 [[l['title'], l['quantity'], round(amt(l['discountedTotalSet']), 2)] for l in fz], disc]
            ad = x.get('shippingAddress') or {}
            if x['name'] not in seen_area and ad.get('zip') and (ad.get('countryCodeV2') or 'GB') == 'GB':
                z = ad['zip'].strip().upper().replace(' ', '')
                out = z[:-3] if len(z) > 4 else z
                d = datetime.date.fromisoformat(day); wk = (d - datetime.timedelta(days=d.weekday())).isoformat()
                areas.setdefault(wk, {}); areas[wk][out] = areas[wk].get(out, 0) + 1; seen_area.add(x['name'])
        if not o['pageInfo']['hasNextPage']: break
        after = o['pageInfo']['endCursor']
    days = sorted(v[0] for v in orders.values())
    outd = {'schema': 1, 'generated_at': datetime.datetime.now(UK).strftime('%Y-%m-%d %H:%M'), 'window_from': since,
            'first': days[0] if days else None, 'last': days[-1] if days else None,
            'source': 'Shopify Admin API, orders with a frozen pack line, UK dates', 'orders': orders, 'areas': areas, 'area_orders': sorted(seen_area)}
    fz_crypt.save(OUT, outd)   # private: encrypted at rest (fz_crypt.py)
    wk = {}
    for name, (day, s, sh, rf, nw, cx, it, *_) in orders.items():
        if cx: continue
        d = datetime.date.fromisoformat(day); k = (d - datetime.timedelta(days=d.weekday())).isoformat()
        t = wk.setdefault(k, [0, 0.0]); t[0] += 1; t[1] += s + sh - rf
    print(f'### Shopify frozen: {n} orders read since {since}, {kept} with a frozen pack, {len(orders)} in the file ({outd["first"]} to {outd["last"]})\n')
    print('| week | orders | sales incl. shipping, after refunds |\n|---|---|---|')
    for k in sorted(wk)[-9:]: print(f'| {k} | {wk[k][0]} | £{wk[k][1]:,.2f} |')


if __name__ == '__main__':
    ST = os.path.join(HERE, 'shopify_status.json')   # last run's outcome, so a failure can be read without the Actions log (never holds a secret)
    try:
        main(); json.dump({'ok': True, 'at': datetime.datetime.now(UK).strftime('%Y-%m-%d %H:%M')}, open(ST, 'w'))
    except SystemExit as e:
        json.dump({'ok': False, 'at': datetime.datetime.now(UK).strftime('%Y-%m-%d %H:%M'), 'error': f'exit {e.code}: secret missing' if e.code == 30 else f'exit {e.code}'}, open(ST, 'w')); raise
    except Exception as e:
        json.dump({'ok': False, 'at': datetime.datetime.now(UK).strftime('%Y-%m-%d %H:%M'), 'error': str(e)[:900]}, open(ST, 'w')); raise
