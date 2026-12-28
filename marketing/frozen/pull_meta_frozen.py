#!/usr/bin/env python3
"""pull_meta_frozen.py: Meta ads for the Frozen ramen tab, from the frozen ads account through Windsor (18 Dec 2026).

Account 1170051062013618 ("Maki & Ramen Frozen Ramen"). Needs the Actions secret WINDSOR_API_KEY (Windsor, API key of the
account the Hub uses). Without it the script says so and leaves the feed as it is, so the rest of the tab still builds.
Every run re-reads the last 35 days and merges them into the feed (Meta restates recent days), older days are kept.
  ads    [[date, campaign, adset, ad, spend, impressions, link clicks, purchases, purchase value, add to cart, landing page views,
          3 second video plays, ThruPlays, all clicks, campaign objective]]   (last four added 21 Dec 2026 for the Paid ads window)
  demo   [[date, age, gender, spend, impressions, purchases, purchase value]]
  region [[date, nation, impressions]]
"""
import datetime, json, os, sys, time, urllib.parse, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fz_crypt  # noqa: E402
OUT = os.path.join(HERE, 'meta.json')
ACCOUNT = '1170051062013618'
START = '2026-10-29'   # Windsor holds this account from here


def get(key, fields, d0, d1):
    q = urllib.parse.urlencode({'api_key': key, 'date_from': d0, 'date_to': d1, 'fields': ','.join(['account_id'] + fields), 'select_accounts': ACCOUNT})
    last = None
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request('https://connectors.windsor.ai/facebook?' + q, headers={'Accept': 'application/json'}), timeout=300) as r:
                j = json.load(r)
            rows = j.get('data') if isinstance(j, dict) else j
            if not isinstance(rows, list): raise RuntimeError(str(j)[:300])
            return [x for x in rows if str(x.get('account_id') or ACCOUNT).replace('act_', '') == ACCOUNT]
        except Exception as e:
            last = repr(e).replace(key, '***'); time.sleep(10 * (i + 1))
    raise RuntimeError('Windsor: ' + last)


def main():
    key = os.environ.get('WINDSOR_API_KEY', '').strip()
    if not key:
        print('- Meta ads: WINDSOR_API_KEY is not set in GitHub, feed left as it was'); return 0
    old = fz_crypt.load(OUT) or {}
    today = datetime.date.today()
    full = not old.get('ads') or any(len(r) < 15 for r in old['ads'])   # 21 Dec: older rows lack ThruPlay and objective, read them again once
    d0 = START if full else max(START, (today - datetime.timedelta(days=35)).isoformat())
    d1 = today.isoformat()
    f = lambda v: float(v or 0)
    keep = lambda rows: [r for r in rows if r[0] < d0]
    ads = keep(old.get('ads', [])) + [[r['date'], r.get('campaign') or '', r.get('adset_name') or '', r.get('ad_name') or '', round(f(r.get('spend')), 2), int(f(r.get('impressions'))),
            int(f(r.get('link_clicks'))), int(f(r.get('actions_purchase'))), round(f(r.get('action_values_purchase')), 2), int(f(r.get('actions_add_to_cart'))), int(f(r.get('actions_landing_page_view'))),
            int(f(r.get('actions_video_view'))), int(f(r.get('video_thruplay_watched_actions_video_view'))), int(f(r.get('clicks'))), r.get('campaign_objective') or '']
           for r in get(key, ['date', 'campaign', 'adset_name', 'ad_name', 'spend', 'impressions', 'link_clicks', 'actions_purchase', 'action_values_purchase', 'actions_add_to_cart', 'actions_landing_page_view',
                                 'actions_video_view', 'video_thruplay_watched_actions_video_view', 'clicks', 'campaign_objective'], d0, d1)]
    demo = keep(old.get('demo', [])) + [[r['date'], r.get('age') or 'Unknown', r.get('gender') or 'unknown', round(f(r.get('spend')), 2), int(f(r.get('impressions'))), int(f(r.get('actions_purchase'))), round(f(r.get('action_values_purchase')), 2)]
            for r in get(key, ['date', 'age', 'gender', 'spend', 'impressions', 'actions_purchase', 'action_values_purchase'], d0, d1)]
    region = keep(old.get('region', [])) + [[r['date'], r.get('region') or 'Unknown', int(f(r.get('impressions')))] for r in get(key, ['date', 'region', 'impressions'], d0, d1)]
    if not ads: raise RuntimeError('Windsor returned no ad rows, feed left as it was')
    ds = sorted({r[0] for r in ads})
    fz_crypt.save(OUT, {'schema': 1, 'generated_at': datetime.datetime.utcnow().strftime('%Y-%m-%d %H:%MZ'), 'source': 'Meta ads account ' + ACCOUNT + ' through Windsor',
                        'first': ds[0], 'last': ds[-1], 'auto': True, 'ads': sorted(ads), 'demo': sorted(demo), 'region': sorted(region)})
    print(f'- Meta ads: {len(ads)} ad days, {ds[0]} to {ds[-1]}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
