#!/usr/bin/env python3
"""push_sheet.py: mirrors marketing/promotions/data.json (the Kobas feed) into a Google Sheet, so people and their
Claude can read it without touching JSON. Runs right after pull_promotions.py in promotions-kobas.yml (twice a day).

Sheet: "KOBAS DATA (AUTO): item sales and till discounts", in Drive > MARKETING SOURCE OF TRUTH.
The sheet is rewritten in full on every run. Never edit it by hand: edits are overwritten.

  GOOGLE_SERVICE_ACCOUNT_JSON=... python3 push_sheet.py --data marketing/promotions/data.json [--dry]
"""
import argparse, datetime, json, os, re, sys

SHEET = '1SWpi6FZk-YLd_QZsWB8harggLUwhTU8NJORMjmniX7w'
LOYALTY = re.compile(r'welcome|\(app\)|trif+t|^loyalty\b|happy birthday', re.I)
ORANGE = {'red': 1.0, 'green': 0.545, 'blue': 0.239}
T_README, T_LOY, T_DISC, T_ITEM = 'README', 'LOYALTY REWARDS', 'TILL DISCOUNTS', 'ITEM SALES'


def week_end(mon, d):
    if mon == d.get('partial') and d.get('partial_to'): return d['partial_to']
    return (datetime.date.fromisoformat(mon) + datetime.timedelta(days=6)).isoformat()


def build(d):
    W, S = d['weeks'], d['sites']
    status = lambda w: 'week to date' if w == d.get('partial') else 'full week'
    disc, loy, items = [], [], []
    for si in sorted(d.get('dcells', {}), key=int):
        code, name = S[int(si)][1], S[int(si)][2]
        for wi in sorted(d['dcells'][si], key=int):
            w = W[int(wi)]
            for di, uses, val in d['dcells'][si][wi]:
                dn = d['discounts'][di]
                row = [w, week_end(w, d), status(w), code, name, dn, uses, val]
                disc.append(row)
                if LOYALTY.search(dn): loy.append(row)
    for si in sorted(d.get('cells', {}), key=int):
        code, name = S[int(si)][1], S[int(si)][2]
        for wi in sorted(d['cells'][si], key=int):
            w = W[int(wi)]
            for ii, qty, gross in d['cells'][si][wi]:
                it = d['items'][ii]
                items.append([w, week_end(w, d), status(w), code, name, it[0], it[1], qty, gross])
    key = lambda r: (r[0], r[3], r[5])
    disc.sort(key=key); loy.sort(key=key); items.sort(key=key)
    hd = ['week_start (Monday)', 'week_end', 'week_status', 'site_code', 'site_name']
    now = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
    full = [w for w in W if w != d.get('partial')]
    readme = [
        ['KOBAS DATA (AUTO): item sales and till discounts'],
        ['DO NOT EDIT. This sheet is rewritten automatically twice a day. Anything typed here is overwritten.'],
        [''],
        ['Sheet last written', now],
        ['Kobas last pulled (UK time)', d.get('generated_at', '')],
        ['Data covers', '%s to %s' % (W[0], d.get('partial_to') or week_end(W[-1], d))],
        ['Latest full week (Mon to Sun)', '%s to %s' % (full[-1], week_end(full[-1], d)) if full else ''],
        ['Current week to date', ('%s to %s' % (d['partial'], d['partial_to'])) if d.get('partial') else 'none'],
        [''],
        ['WHAT THIS IS'],
        ['Source', 'Kobas Cloud (the till system). Two Kobas reports per venue per week: All Item Sales, and Discounts.'],
        ['Refresh', 'Twice a day, at 09:05 and 15:05 UK time (13:05 and 19:05 Dubai in winter, one hour earlier in Dubai during UK summer time). Runs in the cloud, no laptop needed.'],
        ['Grain', 'One row per site, per week (Monday to Sunday), per item or per discount. Weekly only: no daily figures, no customer level data.'],
        ['Late edits', 'The current week and the last two full weeks are pulled again on every run. Older weeks are final.'],
        ['Owner', 'Michael Salvador. Built and maintained by Claude. Questions: michael@makiramen.com'],
        [''],
        ['THE TABS', 'Rows', 'What it holds'],
        [T_LOY, len(loy), 'Start here for loyalty. Only the loyalty, app and welcome reward discounts rung through the till (welcome rewards, points rewards, birthday, Trifft back up buttons, older welcome offers). A subset of TILL DISCOUNTS.'],
        [T_DISC, len(disc), 'Every till discount: lunch deals, promos, staff, loyalty, everything.'],
        [T_ITEM, len(items), 'Every menu item sold. Large tab: filter by week or site.'],
        [''],
        ['THE COLUMNS'],
        ['week_start (Monday)', 'First day of the week, always a Monday (YYYY-MM-DD).'],
        ['week_end', 'Last day covered. Sunday for a full week; for the current week, the last day pulled.'],
        ['week_status', '"full week" or "week to date". Do not compare a week to date against a full week.'],
        ['site_code, site_name', 'Maki site code (M1, M3 ...) and name. IKI2 is Ikigai Ramen, NORI is Maki Nori (closed Nov 2026).'],
        ['discount', 'The discount name exactly as it is set up on the Kobas till.'],
        ['uses', 'How many times the discount was rung through in that site and week.'],
        ['value_gbp', 'Total value discounted, in pounds, rounded to the nearest pound.'],
        ['item, category', 'Menu item name and its Kobas category. Rows starting "of which" or "Modifier" are options inside another item, not extra sales.'],
        ['qty', 'Units sold.'],
        ['gross_gbp', 'Gross sales in pounds (VAT included), rounded to the nearest pound.'],
        [''],
        ['GOOD TO KNOW'],
        ['Loyalty runs on Kobas and Trifft at the same time. Trifft (the app) records who claimed and redeemed a reward. Kobas records what staff rang through the till. The two can differ.'],
        ['Kobas discount names are not identical to Trifft voucher names. Example: Trifft "Free Drink: Welcome Rewards App!" is the Kobas discount "Free Drink: Welcome Reward App!".'],
        ['The same data as one file (JSON): https://makiramen.github.io/ops/marketing/promotions/data.json'],
        ['Dashboards built on this: https://makiramen.github.io/ops/marketing/ (Promotions tab, and the Kobas till figures on the Loyalty tab).'],
        ['The Trifft side lives in the Ramen Royalty tracker: https://docs.google.com/spreadsheets/d/1BU8Shqe4PajaoUfqvEFY_KVcNNzAZ-BIMq5AE-xcvkE'],
    ]
    return [
        (T_README, readme, None),
        (T_LOY, [hd + ['discount', 'uses', 'value_gbp']] + loy, 8),
        (T_DISC, [hd + ['discount', 'uses', 'value_gbp']] + disc, 8),
        (T_ITEM, [hd + ['item', 'category', 'qty', 'gross_gbp']] + items, 9),
    ]


def push(tabs):
    from google.oauth2 import service_account
    from googleapiclient.discovery import build as gbuild
    cred = service_account.Credentials.from_service_account_info(json.loads(os.environ['GOOGLE_SERVICE_ACCOUNT_JSON']),
                                                                 scopes=['https://www.googleapis.com/auth/spreadsheets'])
    svc = gbuild('sheets', 'v4', credentials=cred, cache_discovery=False).spreadsheets()
    meta = svc.get(spreadsheetId=SHEET, fields='sheets.properties').execute()
    have = {s['properties']['title']: s['properties'] for s in meta['sheets']}
    want = [t[0] for t in tabs]
    reqs = [{'addSheet': {'properties': {'title': t}}} for t in want if t not in have]
    if reqs:
        svc.batchUpdate(spreadsheetId=SHEET, body={'requests': reqs}).execute()
        meta = svc.get(spreadsheetId=SHEET, fields='sheets.properties').execute()
        have = {s['properties']['title']: s['properties'] for s in meta['sheets']}
    reqs = [{'deleteSheet': {'sheetId': p['sheetId']}} for t, p in have.items() if t not in want]
    for i, (t, rows, ncol) in enumerate(tabs):
        sid = have[t]['sheetId']; nc = ncol or 3; nr = max(len(rows) + 5, 50)
        reqs.append({'updateSheetProperties': {'properties': {'sheetId': sid, 'index': i, 'gridProperties': {'rowCount': nr, 'columnCount': nc, 'frozenRowCount': 1 if ncol else 0}},
                                               'fields': 'index,gridProperties.rowCount,gridProperties.columnCount,gridProperties.frozenRowCount'}})
    svc.batchUpdate(spreadsheetId=SHEET, body={'requests': reqs}).execute()
    for t, rows, ncol in tabs:
        svc.values().clear(spreadsheetId=SHEET, range="'%s'" % t).execute()
        for i in range(0, len(rows), 20000):
            svc.values().update(spreadsheetId=SHEET, range="'%s'!A%d" % (t, i + 1), valueInputOption='RAW', body={'values': rows[i:i + 20000]}).execute()
        print('sheet', t, len(rows) - (1 if ncol else 0), 'rows', file=sys.stderr)
    bold = lambda sid, r0, r1, c1, bg=None, size=None: {'repeatCell': {'range': {'sheetId': sid, 'startRowIndex': r0, 'endRowIndex': r1, 'startColumnIndex': 0, 'endColumnIndex': c1},
        'cell': {'userEnteredFormat': dict({'textFormat': dict({'bold': True}, **({'fontSize': size} if size else {}))}, **({'backgroundColorStyle': {'rgbColor': bg}} if bg else {}))},
        'fields': 'userEnteredFormat.textFormat' + (',userEnteredFormat.backgroundColorStyle' if bg else '')}}
    fm = []
    for t, rows, ncol in tabs:
        sid = have[t]['sheetId']
        if ncol:
            fm.append(bold(sid, 0, 1, ncol, ORANGE))
            fm.append({'updateDimensionProperties': {'range': {'sheetId': sid, 'dimension': 'COLUMNS', 'startIndex': 5, 'endIndex': 6}, 'properties': {'pixelSize': 300}, 'fields': 'pixelSize'}})
            fm.append({'updateDimensionProperties': {'range': {'sheetId': sid, 'dimension': 'COLUMNS', 'startIndex': 0, 'endIndex': 5}, 'properties': {'pixelSize': 130}, 'fields': 'pixelSize'}})
        else:
            fm.append(bold(sid, 0, 1, 3, ORANGE, 14)); fm.append(bold(sid, 1, 2, 3))
            for r, row in enumerate(rows):
                if r > 1 and len(row) >= 1 and row[0].isupper() and len(row[0]) > 3 and (len(row) == 1 or row[0] == 'THE TABS'): fm.append(bold(sid, r, r + 1, 3))
            fm.append({'updateDimensionProperties': {'range': {'sheetId': sid, 'dimension': 'COLUMNS', 'startIndex': 0, 'endIndex': 1}, 'properties': {'pixelSize': 240}, 'fields': 'pixelSize'}})
            fm.append({'updateDimensionProperties': {'range': {'sheetId': sid, 'dimension': 'COLUMNS', 'startIndex': 1, 'endIndex': 2}, 'properties': {'pixelSize': 330}, 'fields': 'pixelSize'}})
            fm.append({'updateDimensionProperties': {'range': {'sheetId': sid, 'dimension': 'COLUMNS', 'startIndex': 2, 'endIndex': 3}, 'properties': {'pixelSize': 700}, 'fields': 'pixelSize'}})
    svc.batchUpdate(spreadsheetId=SHEET, body={'requests': fm}).execute()


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--data', required=True); ap.add_argument('--dry', action='store_true')
    a = ap.parse_args()
    tabs = build(json.load(open(a.data, encoding='utf-8')))
    if a.dry:
        for t, rows, _ in tabs: print(t, len(rows), rows[1][:9] if len(rows) > 1 else '')
    else:
        push(tabs)
