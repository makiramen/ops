#!/usr/bin/env python3
"""pull_shopify_visits.py: shop visits for the Frozen ramen tab (funnel and where orders came from), 18 Dec 2026.

Same read only Shopify app as pull_shopify_frozen.py (scope read_reports). Three ShopifyQL reads over the last 60 days,
by Shopify's own day, merged into the visits feed so the history grows on its own. Whole shop, no personal data.
  days      {date: [visits, added to cart, reached checkout, bought]}
  src       {date: {source: [visits, visits that bought]}}
  sales_src {date: {source: [orders, total sales]}}
The file is left as it was on any failure.
"""
import datetime, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fz_crypt  # noqa: E402
from pull_shopify_frozen import token, http, SHOP, API, UK, log  # noqa: E402
OUT = os.path.join(HERE, 'visits.json')


def bucket(ref, src, med):
    s, m, r = (src or '').lower(), (med or '').lower(), (ref or '').lower()
    if 'paid' in m or 'cpc' in m or (s in ('meta', 'facebook', 'fb', 'ig', 'instagram') and 'paid' in m): return 'Meta paid social'
    if 'klaviyo' in s or m == 'email': return 'Klaviyo email'
    if r == 'search' or s in ('google', 'bing'): return 'Search'
    if r == 'social' or s in ('ig', 'instagram', 'facebook', 'tiktok', 'meta'): return 'Organic social'
    if r in ('direct', '') and not s: return 'Direct or unknown'
    return 'Other'


def ql(tok, q):
    body = json.dumps({'query': 'query($q: String!) { shopifyqlQuery(query: $q) { tableData { rows } parseErrors } }', 'variables': {'q': q}}).encode()
    j = http(f'https://{SHOP}/admin/api/{API}/graphql.json', body, {'Content-Type': 'application/json', 'X-Shopify-Access-Token': tok})
    if j.get('errors'): raise RuntimeError(json.dumps(j['errors'])[:500])
    r = j['data']['shopifyqlQuery']
    if r.get('parseErrors'): raise RuntimeError('ShopifyQL: ' + json.dumps(r['parseErrors'])[:500])
    return (r.get('tableData') or {}).get('rows') or []


def history(tok):
    """Weekly online frozen sales for the whole life of the shop (pack lines after returns, plus shipping), so the weeks before
    the 60 day order window are Shopify's own figures. build_frozen.py uses them only for weeks before the orders feed starts."""
    from build_frozen import bundle, monday
    n = lambda v: float(v or 0)
    day = lambda r: datetime.date.fromisoformat(str(r['day'])[:10])
    until = (datetime.datetime.now(UK).date() - datetime.timedelta(days=1)).isoformat()
    W = {}
    for r in ql(tok, f"FROM sales SHOW net_items_sold, net_sales WHERE product_title CONTAINS 'ack' GROUP BY day, product_title SINCE 2025-12-01 UNTIL {until} ORDER BY day LIMIT 20000"):
        nm, size, parts = bundle(r['product_title']); w = W.setdefault(monday(day(r)).isoformat(), [0, 0.0, 0, 0]); q = int(n(r['net_items_sold']))
        w[2] += q * size; w[3] += q; w[1] += n(r['net_sales'])
    for r in ql(tok, f"FROM sales SHOW orders WHERE product_title CONTAINS 'ack' GROUP BY day SINCE 2025-12-01 UNTIL {until} ORDER BY day LIMIT 5000"):
        W.setdefault(monday(day(r)).isoformat(), [0, 0.0, 0, 0])[0] += int(n(r['orders']))
    for r in ql(tok, f"FROM sales SHOW shipping_charges GROUP BY day SINCE 2025-12-01 UNTIL {until} ORDER BY day LIMIT 5000"):
        w = monday(day(r)).isoformat()
        if w in W: W[w][1] += n(r['shipping_charges'])
    if len(W) < 4: raise RuntimeError('Shopify history came back almost empty, file left as it was')
    fz_crypt.save(os.path.join(HERE, 'history.json'), {'schema': 1, 'generated_at': datetime.datetime.now(UK).strftime('%Y-%m-%d %H:%M'),
                  'source': 'Shopify analytics, frozen pack lines after returns plus shipping, by week', 'weeks': {k: [v[0], round(v[1], 2), v[2], v[3]] for k, v in sorted(W.items())}})
    print(f'- Shopify history: {len(W)} weeks from {min(W)}')


def main():
    tok = token()
    old = fz_crypt.load(OUT) or {}
    days, src, ssrc = dict(old.get('days', {})), dict(old.get('src', {})), dict(old.get('sales_src', {}))
    n = lambda v: float(v or 0)
    rows = ql(tok, 'FROM sessions SHOW sessions, sessions_with_cart_additions, sessions_that_reached_checkout, sessions_that_completed_checkout GROUP BY day SINCE -60d UNTIL today ORDER BY day LIMIT 1000')
    for r in rows:
        days[str(r['day'])[:10]] = [int(n(r['sessions'])), int(n(r['sessions_with_cart_additions'])), int(n(r['sessions_that_reached_checkout'])), int(n(r['sessions_that_completed_checkout']))]
    fresh = {}
    for r in ql(tok, 'FROM sessions SHOW sessions, sessions_that_completed_checkout GROUP BY day, referrer_source, utm_source, utm_medium SINCE -60d UNTIL today ORDER BY day LIMIT 10000'):
        t = fresh.setdefault(str(r['day'])[:10], {}).setdefault(bucket(r.get('referrer_source'), r.get('utm_source'), r.get('utm_medium')), [0, 0])
        t[0] += int(n(r['sessions'])); t[1] += int(n(r['sessions_that_completed_checkout']))
    src.update(fresh)
    fresh = {}
    for r in ql(tok, 'FROM sales SHOW orders, total_sales GROUP BY day, order_referrer_source, order_utm_source, order_utm_medium SINCE -60d UNTIL today ORDER BY day LIMIT 10000'):
        t = fresh.setdefault(str(r['day'])[:10], {}).setdefault(bucket(r.get('order_referrer_source'), r.get('order_utm_source'), r.get('order_utm_medium')), [0, 0.0])
        t[0] += int(n(r['orders'])); t[1] = round(t[1] + n(r['total_sales']), 2)
    ssrc.update(fresh)
    try: history(tok)
    except Exception as e: log('history: FAILED', str(e)[:300]); print(f'- Shopify history: failed, kept as it was ({str(e)[:120]})')
    ds = sorted(days)
    fz_crypt.save(OUT, {'schema': 1, 'generated_at': datetime.datetime.now(UK).strftime('%Y-%m-%d %H:%M'), 'first': ds[0] if ds else None, 'last': ds[-1] if ds else None,
                        'source': 'Shopify analytics (ShopifyQL), whole shop, Shopify day', 'days': days, 'src': src, 'sales_src': ssrc})
    print(f'- Shopify visits: {len(rows)} days read, {len(days)} in the file ({ds[0] if ds else None} to {ds[-1] if ds else None})')


if __name__ == '__main__':
    ST = os.path.join(HERE, 'visits_status.json')   # last run's outcome, readable without the Actions log (never holds a secret or a figure)
    at = datetime.datetime.now(UK).strftime('%Y-%m-%d %H:%M')
    try:
        main(); json.dump({'ok': True, 'at': at}, open(ST, 'w'))
    except Exception as e:
        # soft fail: the tab still builds without visits, and a red run would email Michael twice a day for nothing
        json.dump({'ok': False, 'at': at, 'error': f'{type(e).__name__}: {e}'[:900]}, open(ST, 'w'))
        denied = 'ACCESS_DENIED' in str(e)
        print('- Shopify visits: ' + ('the app needs Level 2 customer data access in the Shopify Dev Dashboard (name, email, phone) before Shopify lets it read analytics' if denied else f'failed, kept as they were ({str(e)[:160]})'))
