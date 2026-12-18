"""Covers check named record: a PRIVATE Google Sheet (never this repo, which is public). Tabs Log and Bills.
The Log is what makes the pattern rule work across days: one row per person per day with at least one wrong table."""
import os, json, datetime
LOG_HEAD = ['Date', 'Region', 'Site', 'Server', 'Key (site | server)', 'Tables served', 'Covers keyed', 'Wrong tables (mistakes)', 'Guests not counted (misses)',
            'Short by 1', 'Short by 2 or more', 'No covers keyed', 'No covers keyed, 2+ guests', 'On pattern', 'Why']
BILL_HEAD = ['Date', 'Region', 'Site', 'Receipt #', 'Time', 'Table', 'Server', 'Covers keyed', 'Mains', 'Sushi sets', 'Missed', 'Strength', 'Bill (sub-total)', 'Mains ordered']


def _svc():
    from google.oauth2 import service_account
    from googleapiclient.discovery import build
    cred = service_account.Credentials.from_service_account_info(json.loads(os.environ['GOOGLE_SERVICE_ACCOUNT_JSON']), scopes=['https://www.googleapis.com/auth/spreadsheets'])
    return build('sheets', 'v4', credentials=cred, cache_discovery=False).spreadsheets()


def _ensure(svc, sid):
    have = {s['properties']['title'] for s in svc.get(spreadsheetId=sid, fields='sheets.properties.title').execute()['sheets']}
    for tab, head in (('Log', LOG_HEAD), ('Bills', BILL_HEAD)):
        if tab not in have:
            svc.batchUpdate(spreadsheetId=sid, body={'requests': [{'addSheet': {'properties': {'title': tab}}}]}).execute()
            svc.values().update(spreadsheetId=sid, range=f"'{tab}'!A1", valueInputOption='RAW', body={'values': [head]}).execute()


def history(sid, day, window):
    """-> ({key: [{'date', 'events', 'misses'}]} for the window days before `day`, already_logged)."""
    svc = _svc(); _ensure(svc, sid)
    rows = svc.values().get(spreadsheetId=sid, range="'Log'!A2:O").execute().get('values', [])
    lo = (day - datetime.timedelta(window - 1)).isoformat(); d = day.isoformat(); H = {}; logged = False
    for r in rows:
        r = r + [''] * (15 - len(r))
        if r[0] == d: logged = True
        if lo <= r[0] < d:
            try: H.setdefault(r[4], []).append({'date': r[0], 'events': int(r[7] or 0) + int(r[12] or 0), 'misses': int(r[8] or 0)})
            except ValueError: pass
    return H, logged


def append(sid, day, res, cfg):
    import rules
    svc = _svc(); _ensure(svc, sid); d = day.isoformat()
    reg = lambda s: next((r for r, c in cfg['regions'].items() if s in c), '')
    log = [[d, reg(p['site']), p['site'], p['server'], p['key'], p['tables'] + p['blank'], p['keyed'], p['mistakes'], p['misses'], p['single'], p['big'], p['blank'], p['blank2'],
            'Yes' if p['listed'] else 'No', '; '.join(p['why'])] for p in sorted(res['people'], key=lambda p: (p['site'], p['server']))]
    bills = []
    for p in res['people']:
        for b in p['bills']:
            agg = {}
            for q, n, _ in b['items']:
                if rules.classify(n) in ('main', 'kids'): agg[n] = agg.get(n, 0) + q
            bills.append([d, reg(b['site']), b['site'], b['receipt'], b['time'], b['tab'] or '', b['server'], '' if b['covers'] is None else b['covers'], b['mains'], b['sets'],
                          b['short'], b['flag'], b['subtotal'] or 0, ', '.join(f'{q} {n}' for n, q in agg.items())])
    for tab, rows in (('Log', log), ('Bills', bills)):
        if rows: svc.values().append(spreadsheetId=sid, range=f"'{tab}'!A1", valueInputOption='RAW', insertDataOption='INSERT_ROWS', body={'values': rows}).execute()
    return len(log), len(bills)


def sent(sid, day):
    svc = _svc()
    have = {s['properties']['title'] for s in svc.get(spreadsheetId=sid, fields='sheets.properties.title').execute()['sheets']}
    if 'Runs' not in have: return False
    rows = svc.values().get(spreadsheetId=sid, range="'Runs'!A2:B").execute().get('values', [])
    return any(r and r[0] == day.isoformat() for r in rows)


def mark_sent(sid, day, what):
    svc = _svc()
    have = {s['properties']['title'] for s in svc.get(spreadsheetId=sid, fields='sheets.properties.title').execute()['sheets']}
    if 'Runs' not in have:
        svc.batchUpdate(spreadsheetId=sid, body={'requests': [{'addSheet': {'properties': {'title': 'Runs'}}}]}).execute()
        svc.values().update(spreadsheetId=sid, range="'Runs'!A1", valueInputOption='RAW', body={'values': [['Trading day', 'Emailed (UTC)', 'What went out']]}).execute()
    svc.values().append(spreadsheetId=sid, range="'Runs'!A1", valueInputOption='RAW', insertDataOption='INSERT_ROWS',
                        body={'values': [[day.isoformat(), datetime.datetime.utcnow().isoformat(timespec='seconds') + 'Z', what]]}).execute()
