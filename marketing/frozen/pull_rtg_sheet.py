#!/usr/bin/env python3
"""pull_rtg_sheet.py: Matt's RTG KPI sheet (B2B, costs, stock) for the Frozen ramen tab, read with the Hub's reader
service account (GOOGLE_SERVICE_ACCOUNT_JSON; the sheet is shared with it as Viewer). Read only. Writes rtg.json with the
raw cell values of the tabs the tab needs; the generator does the reading. The file is left as it was on any failure."""
import datetime, json, os, sys
from google.oauth2 import service_account
from googleapiclient.discovery import build
HERE = os.path.dirname(os.path.abspath(__file__))
SHEET = '1VqzQFh0xrHMvguGV628lf4VTMCl4GX7OcMQ0_ennWmg'
TABS = {'profitability': "'Profitability '!A1:AI160", 'vdepot': "'vdepot'!A1:Z400", 'output': "'Output '!A1:AD80", 'input': "'Input'!A1:AX260"}
cred = service_account.Credentials.from_service_account_info(json.loads(os.environ['GOOGLE_SERVICE_ACCOUNT_JSON']),
                                                             scopes=['https://www.googleapis.com/auth/spreadsheets.readonly'])
svc = build('sheets', 'v4', credentials=cred, cache_discovery=False).spreadsheets()
out = {'schema': 1, 'generated_at': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%MZ'), 'sheet': SHEET, 'tabs': {}}
for k, rng in TABS.items():
    try:
        out['tabs'][k] = svc.values().get(spreadsheetId=SHEET, range=rng, valueRenderOption='UNFORMATTED_VALUE', dateTimeRenderOption='FORMATTED_STRING').execute().get('values', [])
    except Exception as e:
        print(f'rtg {k}: FAILED {str(e)[:300]}', file=sys.stderr); sys.exit(31)
    print(f'- RTG KPI {k}: {len(out["tabs"][k])} rows')
# 21 Dec 2026 (Michael): factory stock comes from the "Frozen ramen factory count" Google Form (owner michael@, responses
# sheet shared with this reader account). Matt's sheet has no factory count since May. A failure here never stops the rest.
FACTORY = '1ETERj_N4gQ7U_vU4cdUT_WP9Oeg7g8SrOUKsJW1N_io'
try:
    out['tabs']['factory'] = svc.values().get(spreadsheetId=FACTORY, range="'Form responses 1'!A1:H2000", valueRenderOption='UNFORMATTED_VALUE',
                                              dateTimeRenderOption='FORMATTED_STRING').execute().get('values', [])
    print(f'- Factory count form: {max(len(out["tabs"]["factory"]) - 1, 0)} counts')
except Exception as e:
    print(f'factory count form: FAILED {str(e)[:300]}', file=sys.stderr)
if len(out['tabs']['profitability']) < 20: print('profitability tab too short, file left as it was', file=sys.stderr); sys.exit(32)
sys.path.insert(0, HERE)
import fz_crypt  # noqa: E402
fz_crypt.save(os.path.join(HERE, 'rtg.json'), out)   # private: costs and profit, encrypted at rest
