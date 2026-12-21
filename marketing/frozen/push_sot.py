#!/usr/bin/env python3
"""push_sot.py: the Frozen Ramen SoT (18 Dec 2026, Michael). One Google Sheet he owns that holds a copy of everything the
Frozen ramen tab runs on, so the data sits in his Drive, readable by people and by Claude, whoever owns the source.

Sheet: "Frozen Ramen SoT" (config.json sot.id), owner michael@, private, shared with the Hub's service account as Editor.
Runs in frozen-kobas.yml right after build_frozen.py (05:40 and 12:10 UK, no Mac). Every tab is rewritten in full on every
run, so nothing typed into the sheet survives. It reads the same private feeds as the tab (fz_crypt) and the same sums
(build_frozen.Build), so the sheet and the tab cannot disagree.

Tabs
  README              what this is, when it was written, what each tab holds, the rules behind the figures
  DAILY               one row a day: online, restaurants, B2B, ad spend (the series every chart on the tab is drawn from)
  WEEKLY              one row a week: the same, plus Matt's costs, profit after ads and Meta's own count
  ADS BY AD           Meta, one row per day and ad
  ADS BY DAY          Meta, one row per day
  ADS BY AUDIENCE     Meta, one row per day, age and gender
  ADS BY NATION       Meta, ad views per day and nation
  SHOPIFY ORDERS      one row per online order with a frozen pack (no names, emails or addresses)
  SHOPIFY ITEMS       one row per pack line on those orders
  SHOP VISITS         Shopify visits per day: visited, added to cart, reached checkout, bought
  SHOP SOURCES        Shopify visits, orders and sales per day and source (last click)
  POSTCODES           online orders per week and postcode district
  RESTAURANTS         Kobas tills, one row per day, site and flavour
  RESTAURANTS WEEKLY  Kobas tills by week, for the weeks before the daily record starts
  STOCK               warehouse and factory portions by flavour, as on the Stock page
  TASKS               the two Asana projects
  MATT SHEET          Matt's RTG KPI Profitability tab, as it is

Writes sot_status.json beside it (public on purpose: tab names and row counts only, never a figure).
  GOOGLE_SERVICE_ACCOUNT_JSON=... python3 push_sot.py [--dry] [--today 2026-12-18] [--xlsx out.xlsx]
"""
import argparse, datetime, json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fz_crypt  # noqa: E402
import build_frozen as bf  # noqa: E402

UK = bf.UK
ORANGE = {'red': 0.914, 'green': 0.306, 'blue': 0.106}      # Maki orange #E94E1B
r2 = lambda x: round(float(x or 0), 2)


def fnum(t):
    try: return float(str(t).replace(',', '')) if '.' in str(t) else int(str(t).replace(',', ''))
    except ValueError: return t


def tabs(B, feeds, cfg):
    """[(title, rows, what it holds)]. First row of every data tab is the header."""
    S, asof, DAY = B.S, B.asof, bf.DAY
    out = []

    # DAILY: the one series behind the tab. Weekly figures from the sheets sit on the Monday of their week.
    rows = [['date', 'weekday', 'week_start', 'online_sales', 'online_orders', 'ramens_online', 'packs_online', 'restaurant_sales', 'restaurant_ramens', 'b2b_sales', 'b2b_orders',
             'total_sales', 'ad_spend', 'meta_spend', 'meta_purchases', 'meta_sales_credited', 'shop_visits', 'note']]
    d = B.first
    while d <= asof:
        v = S.get(d) or dict(on=0.0, ono=0, onp=0, onk=0, re=0.0, reu=0, b2=0.0, b2o=0, ad=0.0)
        m = B.adday.get(d) or [0.0, 0, 0, 0, 0.0]
        note = []
        if d.weekday() == 0:
            if B.shop_start is None or d < B.shop_start: note.append('online is the whole week (before the daily Shopify record)')
            if B.kstart is None or d < B.kstart: note.append('restaurants is the whole week (before the daily till record)')
            if B.meta_start is None or d < B.meta_start: note.append("ad spend is Matt's weekly figure")
            if v['b2']: note.append('B2B is the whole week')
        rows.append([d.isoformat(), bf.WD[d.weekday()], bf.monday(d).isoformat(), r2(v['on']), v['ono'], v['onp'], v['onk'], r2(v['re']), v['reu'], r2(v['b2']), v['b2o'],
                     r2(v['on'] + v['re'] + v['b2']), r2(v['ad']), r2(m[0]), m[3], r2(m[4]), (B.vdays.get(d) or [''])[0], '; '.join(note)])
        d += DAY
    out.append(('DAILY', rows, 'One row a day from the first frozen sale. The series every chart on the tab is drawn from.'))

    # WEEKLY: sales, Matt's costs, profit after ads, Meta's own count
    rows = [['week_start (Monday)', 'week_end', 'week_status', 'online_sales', 'online_orders', 'ramens_online', 'restaurant_sales', 'restaurant_ramens', 'b2b_sales', 'b2b_orders', 'total_sales',
             'ad_spend', 'online_sales_per_gbp_of_ads', 'meta_spend', 'meta_purchases', 'meta_sales_credited', 'meta_return', 'food_cost', 'labour', 'variables', 'profit_after_ads', 'margin_pct', 'costs_on_sheet']]
    w = bf.monday(B.first); cm = bf.monday(B.today)
    while w <= asof:
        e = min(w + 6 * DAY, asof)
        c = B.profit_col(w, e, w == cm)
        m = [0.0, 0, 0, 0, 0.0]; d = w
        while d <= e:
            if d in B.adday:
                for i in range(5): m[i] += B.adday[d][i]
            d += DAY
        rows.append([w.isoformat(), e.isoformat(), 'week to date' if w == cm else 'full week', r2(c['on']), c['ono'], c['onp'], r2(c['re']), c['reu'], r2(c['b2']), c['b2o'], r2(c['tot']),
                     r2(c['ad']), r2(c['on'] / c['ad']) if c['ad'] > 0.004 else '', r2(m[0]), m[3], r2(m[4]), r2(m[4] / m[0]) if m[0] > 0.004 else '',
                     r2(c['cogs']) if c['costs_in'] else '', r2(c['lab']) if c['costs_in'] else '', r2(c['var']) if c['var_in'] else '', r2(c['profit']), round(c['margin'], 1) if c['margin'] is not None else '',
                     'yes' if (c['costs_in'] and c['var_in']) else ('no variables' if c['costs_in'] else 'no')])
        w += 7 * DAY
    out.append(('WEEKLY', rows, "One row a week, Monday to Sunday. Costs are Matt's raw weekly figures, in the week the factory made the stock. Profit reads high when costs_on_sheet is not yes."))

    # Meta
    alias = cfg.get('ad_names') or {}
    rows = [['date', 'campaign', 'ad_set', 'ad (name in Ads Manager)', 'ad (name on the tab)', 'spend', 'ad_views', 'link_clicks', 'purchases', 'sales_credited', 'added_to_cart', 'landing_page_views',
             '3_second_video_plays', 'thruplays', 'all_clicks', 'campaign_objective']]
    for x in B.ads:
        x = list(x) + [0] * (14 - len(x)) + ([''] if len(x) < 15 else [])
        rows.append([x[0].isoformat(), x[1], x[2], x[3], bf.ad_name(x[3], alias), r2(x[4]), x[5], x[6], x[7], r2(x[8]), x[9], x[10], x[11], x[12], x[13], x[14]])
    out.append(('ADS BY AD', rows, "Meta, frozen ads account, one row per day and ad. Purchases and sales credited are Meta's own count."))
    rows = [['date', 'weekday', 'spend', 'ad_views', 'link_clicks', 'purchases', 'sales_credited', 'return', 'online_sales (Shopify)', 'online_orders (Shopify)']]
    for d in sorted(B.adday):
        m = B.adday[d]; v = S.get(d) or {}
        rows.append([d.isoformat(), bf.WD[d.weekday()], r2(m[0]), m[1], m[2], m[3], r2(m[4]), r2(m[4] / m[0]) if m[0] > 0.004 else '', r2(v.get('on', 0)), v.get('ono', 0)])
    out.append(('ADS BY DAY', rows, 'Meta, one row per day, with that day\'s Shopify frozen sales beside it.'))
    rows = [['date', 'age', 'gender', 'spend', 'ad_views', 'purchases', 'sales_credited']] + [[x[0].isoformat(), x[1], x[2], r2(x[3]), x[4], x[5], r2(x[6])] for x in B.demo]
    out.append(('ADS BY AUDIENCE', rows, 'Meta, one row per day, age band and gender.'))
    rows = [['date', 'nation', 'ad_views']] + [[x[0].isoformat(), x[1], x[2]] for x in B.region]
    out.append(('ADS BY NATION', rows, 'Meta, ad views per day and nation. Meta gives no spend or purchases by nation in this feed.'))

    # Shopify: every order in the file, cancelled ones flagged (the tab leaves them out)
    o = (feeds.get('shopify') or {}).get('orders') or {}
    rows = [['order', 'date (UK)', 'week_start', 'frozen_sales (after discounts)', 'shipping', 'refunded', 'total (sales + shipping - refunds)', 'discount', 'customer', 'cancelled', 'packs', 'ramens', 'what was in it']]
    items = [['order', 'date (UK)', 'pack (Shopify title)', 'pack (name on the tab)', 'qty', 'ramens', 'line_sales', 'cancelled']]
    for name, v in sorted(o.items(), key=lambda kv: (kv[1][0], kv[0])):
        day, sales, ship, ref, new, cx, its = v[:7]; disc = v[7] if len(v) > 7 else ''
        if bf.D(day) > asof: continue
        ram = sum(bf.bundle(t[0])[1] * t[1] for t in its); packs = sum(t[1] for t in its)
        rows.append([name, day, bf.monday(bf.D(day)).isoformat(), r2(sales), r2(ship), r2(ref), r2(sales + ship - ref), r2(disc) if disc != '' and disc is not None else '', 'new' if new else 'returning', 'yes' if cx else '',
                     packs, ram, ', '.join(f'{t[1]} x {t[0]}' for t in its)])
        for t in its:
            nm, size, _ = bf.bundle(t[0])
            items.append([name, day, t[0], nm, t[1], size * t[1], r2(t[2]) if len(t) > 2 else '', 'yes' if cx else ''])
    out.append(('SHOPIFY ORDERS', rows, 'One row per online order with a frozen pack. No names, emails or addresses. Cancelled orders are listed and flagged; the tab leaves them out.'))
    out.append(('SHOPIFY ITEMS', items, 'One row per pack line on those orders.'))
    rows = [['date', 'visited_the_shop', 'added_to_cart', 'reached_checkout', 'bought']] + [[d.isoformat()] + list(B.vdays[d])[:4] for d in sorted(B.vdays)]
    out.append(('SHOP VISITS', rows, 'Shopify, whole shop, per day.'))
    rows = [['date', 'source', 'visits', 'visits_that_bought', 'orders', 'sales']]
    for d in sorted(set(B.vsrc) | set(B.vsales)):
        a, b = B.vsrc.get(d) or {}, B.vsales.get(d) or {}
        for k in sorted(set(a) | set(b)):
            x, y = a.get(k) or [0, 0], b.get(k) or [0, 0.0]
            rows.append([d.isoformat(), k, x[0], x[1] if len(x) > 1 else '', y[0], r2(y[1])])
    out.append(('SHOP SOURCES', rows, 'Shopify last click, whole shop: where visits and orders came from, per day.'))
    rows = [['week_start (Monday)', 'postcode_district', 'orders']] + [[w.isoformat(), oc, n] for w in sorted(B.areas) for oc, n in sorted(B.areas[w].items())]
    out.append(('POSTCODES', rows, 'Online frozen orders per week and UK postcode district. No full postcodes are kept.'))

    # Kobas
    rows = [['date', 'week_start', 'site_code', 'site', 'till item', 'flavour', 'ramens', 'gross (as rung, VAT included)', 'net']]
    for x in B.kd:
        if x[0] > asof: continue
        fl = B.kflav.get(x[2], x[2]); fl = bf.KOBAS_FLAV.get(fl, fl)
        rows.append([x[0].isoformat(), bf.monday(x[0]).isoformat(), x[1], B.ksites.get(x[1], x[1]), x[2], fl, x[3], r2(x[4]), r2(x[5]) if len(x) > 5 else ''])
    out.append(('RESTAURANTS', rows, 'Kobas tills, Frozen Ramen category, one row per day, site and flavour.'))
    rows = [['week_start (Monday)', 'site_code', 'site', 'till item', 'flavour', 'ramens', 'gross (as rung, VAT included)', 'net', 'ramens_at_zero', 'on the tab']]
    for x in B.kw:
        fl = B.kflav.get(x[2], x[2]); fl = bf.KOBAS_FLAV.get(fl, fl)
        rows.append([x[0].isoformat(), x[1], B.ksites.get(x[1], x[1]), x[2], fl, x[3], r2(x[4]), r2(x[5]) if len(x) > 5 else '', x[6] if len(x) > 6 else '',
                     'weekly figure used' if not (B.kstart and x[0] >= B.kstart) else 'daily rows used instead'])
    out.append(('RESTAURANTS WEEKLY', rows, 'Kobas tills by week and site, from the first week on record.'))

    # stock, tasks, Matt's sheet
    st = B.stock()
    rows = [['flavour', 'warehouse_portions', 'factory_portions', 'total', 'online_use_a_week', 'weeks_left', 'status']] + [[r['name']] + [fnum(r[k]) for k in ('wh', 'fa', 'tot', 'wk', 'left')] + [r['st']['t']] for r in st.get('rows') or []]
    rows += [[''], [st.get('tableNote', '')], [st.get('foot2', '')], [''], ['Factory counts (Frozen ramen factory count form)'],
             ['date_counted', 'counted_by', 'Hell Ramen', 'Black Garlic Tonkotsu', 'Tori Paitan', 'Chicken Laksa', 'Vegan Ramen']]
    rows += [[x['d'].isoformat(), x['by']] + [x[f] for f in ('Hell Ramen', 'Black Garlic Tonkotsu', 'Tori Paitan', 'Chicken Laksa', 'Vegan Ramen')] for x in B.factory_counts()]
    out.append(('STOCK', rows, 'Portions by flavour, as on the Stock page of the tab.'))
    rows = [['project', 'task', 'owner', 'section', 'due', 'done', 'completed_on', 'link']]
    for p in ((feeds.get('asana') or {}).get('projects') or {}).values():
        for t in p.get('tasks') or []:
            rows.append([p['name'], t['n'], t.get('o') or '', t.get('s') or '', t.get('d') or '', 'yes' if t['c'] else '', t.get('ca') or '', t.get('u') or ''])
    out.append(('TASKS', rows, 'Every task in the Ramen To Gyo and Frozen Ramen Marketing Asana projects.'))
    prof = (((feeds.get('rtg') or {}).get('tabs') or {}).get('profitability')) or [['not pulled yet']]
    out.append(('MATT SHEET', [list(r) for r in prof], "Matt's RTG KPI sheet, Profitability tab, copied as it is (B2B, costs, his marketing figure)."))
    return out


def readme(T, B, feeds, sid):
    now = datetime.datetime.now(UK).strftime('%Y-%m-%d %H:%M') + ' UK'
    at = lambda k: ((feeds.get(k) or {}).get('generated_at') or (feeds.get(k) or {}).get('pulled') or 'not pulled yet')
    r = [['Frozen Ramen SoT'],
         ['DO NOT EDIT. This sheet is rewritten automatically twice a day. Anything typed here is overwritten.'],
         [''],
         ['Sheet last written', now],
         ['Figures run to', B.asof.isoformat(), 'Yesterday, UK. Today is never in: it is not a full day yet.'],
         ['First frozen sale on record', B.first.isoformat()],
         [''],
         ['WHAT THIS IS'],
         ['Purpose', 'One copy, in Michael\'s Drive, of everything the Frozen ramen tab of the Marketing Hub runs on. Read it, filter it, point Claude at it.'],
         ['The tab', 'https://makiramen.github.io/ops/marketing/ (Frozen ramen, password locked)'],
         ['Refresh', '05:40 and 12:10 UK time every day, right after the tab is built. Runs in the cloud, no laptop needed.'],
         ['Owner', 'Michael Salvador. Built and maintained by Claude. Private: shared only with the service account that writes it.'],
         [''],
         ['WHERE EACH FIGURE COMES FROM', 'Last pulled', 'Rule'],
         ['Online (Shopify)', at('shopify'), 'Orders with a frozen pack, UK day, frozen lines after discounts plus shipping, less refunds (on the order\'s own day), cancelled orders left out.'],
         ['Restaurants (Kobas tills)', at('kobas'), 'Frozen Ramen category, pounds as rung through, VAT included.'],
         ["B2B, costs, stock (Matt's RTG KPI sheet)", at('rtg'), 'B2B is Sales Other by week. Costs are Labour, COGS and Variables in the week the factory made the stock.'],
         ['Ads (Meta, through Windsor)', at('meta'), "Frozen ads account. Weeks before Meta starts use Matt's Marketing column."],
         ['Shop visits (Shopify)', at('visits'), 'Whole shop, last click source.'],
         ['Tasks (Asana)', at('asana'), 'Ramen To Gyo and Frozen Ramen Marketing projects.'],
         ['Weeks', '', 'Monday to Sunday. A weekly figure from a sheet sits on that week\'s Monday in DAILY, so a calendar month takes the weeks that start in it.'],
         [''],
         ['THE TABS', 'Rows', 'What it holds']]
    r += [[t, max(len(rows) - 1, 0), why] for t, rows, why in T]
    r += [[''], ['GOOD TO KNOW'],
          ["Meta's purchases and sales credited are Meta's own count: it counts a sale when someone saw or clicked an ad in the days before buying, so it reads high. Shopify last click (SHOP SOURCES, Meta paid social) reads low. The truth sits between."],
          ['DAILY and WEEKLY are the same sums the tab shows, so they match it to the pound. The other tabs are the raw rows behind them.'],
          ['No customer names, emails, addresses or full postcodes are held anywhere in this sheet.']]
    return r


def push(sid, T):
    from google.oauth2 import service_account
    from googleapiclient.discovery import build as gbuild
    cred = service_account.Credentials.from_service_account_info(json.loads(os.environ['GOOGLE_SERVICE_ACCOUNT_JSON']), scopes=['https://www.googleapis.com/auth/spreadsheets'])
    svc = gbuild('sheets', 'v4', credentials=cred, cache_discovery=False).spreadsheets()

    def call(req):
        for i in range(6):
            try: return req.execute()
            except Exception as e:
                code = getattr(getattr(e, 'resp', None), 'status', 0)
                if str(code) in ('429', '500', '502', '503') and i < 5: time.sleep(15 * (i + 1)); continue
                raise
    props = lambda: {s['properties']['title']: s['properties'] for s in call(svc.get(spreadsheetId=sid, fields='sheets.properties'))['sheets']}
    have, want = props(), [t[0] for t in T]
    add = [{'addSheet': {'properties': {'title': t}}} for t in want if t not in have]
    if add: call(svc.batchUpdate(spreadsheetId=sid, body={'requests': add})); have = props()
    reqs = [{'deleteSheet': {'sheetId': p['sheetId']}} for t, p in have.items() if t not in want]      # the blank Sheet1 the file was born with
    width = lambda rows: max([len(r) for r in rows] + [3])
    for i, (t, rows, _) in enumerate(T):
        data = t != 'README'
        reqs.append({'updateSheetProperties': {'properties': {'sheetId': have[t]['sheetId'], 'index': i, 'gridProperties': {'rowCount': max(len(rows) + 20, 60), 'columnCount': width(rows), 'frozenRowCount': 1 if data else 0}},
                                               'fields': 'index,gridProperties.rowCount,gridProperties.columnCount,gridProperties.frozenRowCount'}})
    call(svc.batchUpdate(spreadsheetId=sid, body={'requests': reqs}))
    for t, rows, _ in T:
        call(svc.values().clear(spreadsheetId=sid, range=f"'{t}'", body={}))
        for i in range(0, len(rows), 10000):
            call(svc.values().update(spreadsheetId=sid, range=f"'{t}'!A{i + 1}", valueInputOption='RAW', body={'values': rows[i:i + 10000]}))
    bold = lambda s, r0, r1, c1, bg=None, size=None, fg=None: {'repeatCell': {'range': {'sheetId': s, 'startRowIndex': r0, 'endRowIndex': r1, 'startColumnIndex': 0, 'endColumnIndex': c1},
        'cell': {'userEnteredFormat': dict({'textFormat': dict({'bold': True}, **({'fontSize': size} if size else {}), **({'foregroundColorStyle': {'rgbColor': fg}} if fg else {}))}, **({'backgroundColorStyle': {'rgbColor': bg}} if bg else {}))},
        'fields': 'userEnteredFormat.textFormat' + (',userEnteredFormat.backgroundColorStyle' if bg else '')}}
    px = lambda s, a, b, n: {'updateDimensionProperties': {'range': {'sheetId': s, 'dimension': 'COLUMNS', 'startIndex': a, 'endIndex': b}, 'properties': {'pixelSize': n}, 'fields': 'pixelSize'}}
    white = {'red': 1, 'green': 1, 'blue': 1}
    fm = []
    for t, rows, _ in T:
        s = have[t]['sheetId']
        if t == 'README':
            fm += [bold(s, 0, 1, 3, ORANGE, 14, white), bold(s, 1, 2, 3), px(s, 0, 1, 290), px(s, 1, 2, 330), px(s, 2, 3, 760)]
            fm += [bold(s, i, i + 1, 3) for i, r in enumerate(rows) if i > 1 and r and r[0] and r[0].isupper() and len(r[0]) > 3]
        else:
            fm += [bold(s, 0, 1, width(rows), ORANGE, None, white), px(s, 0, width(rows), 150)]
            if t == 'MATT SHEET': fm.append(px(s, 0, width(rows), 110))
    call(svc.batchUpdate(spreadsheetId=sid, body={'requests': fm}))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--dry', action='store_true'); ap.add_argument('--today'); ap.add_argument('--xlsx')
    a = ap.parse_args()
    cfg = json.load(open(os.path.join(HERE, 'config.json'), encoding='utf-8'))
    sid = (cfg.get('sot') or {}).get('id')
    feeds = {k: fz_crypt.load(os.path.join(HERE, k + '.json')) for k in bf.FEEDS}
    today = bf.D(a.today) if a.today else datetime.datetime.now(UK).date()
    B = bf.Build(today, feeds, cfg)
    T = tabs(B, feeds, cfg)
    T = [('README', readme(T, B, feeds, sid), '')] + T
    clean = lambda v: '' if v is None else (v if isinstance(v, (int, float, str)) else str(v))
    T = [(t, [[clean(c) for c in r] for r in rows], why) for t, rows, why in T]
    counts = {t: max(len(rows) - 1, 0) for t, rows, _ in T if t != 'README'}
    if a.xlsx:
        import openpyxl
        wb = openpyxl.Workbook(); wb.remove(wb.active)
        for t, rows, _ in T:
            ws = wb.create_sheet(t[:31])
            for r in rows: ws.append(r)
        wb.save(a.xlsx)
    if a.dry:
        for t, n in counts.items(): print(f'- {t}: {n} rows')
        return
    if not sid: raise RuntimeError('config.json has no sot.id')
    if not os.environ.get('GOOGLE_SERVICE_ACCOUNT_JSON', '').strip(): raise RuntimeError('GOOGLE_SERVICE_ACCOUNT_JSON is not set')
    push(sid, T)
    print(f'### Frozen Ramen SoT written {datetime.datetime.now(UK).strftime("%Y-%m-%d %H:%M")} UK: {len(T)} tabs')
    for t, n in counts.items(): print(f'- {t}: {n} rows')
    return counts


if __name__ == '__main__':
    ST = os.path.join(HERE, 'sot_status.json')
    at = lambda: datetime.datetime.now(UK).strftime('%Y-%m-%d %H:%M')
    try:
        c = main()
        if c is not None: json.dump({'ok': True, 'at': at(), 'tabs': c}, open(ST, 'w'), indent=1)
    except Exception as e:
        json.dump({'ok': False, 'at': at(), 'error': f'{type(e).__name__}: {e}'[:600]}, open(ST, 'w'), indent=1)
        raise
