#!/usr/bin/env python3
"""Should a daily tab finish set off a full Site Control Centre rebuild?

One rule, read by two places: the daily tab (before it wakes the Site CC, so it does not start a run that only skips)
and the Site CC nightly guard (for a chained start).

02/01/2027 Michael: only the Live tab needs to keep refreshing (it has its own job, every 15 minutes, and is not part of
this build). So a chained rebuild now happens only when
  first:   most site pages do not carry yesterday's cash up yet and the daily tab now does, or
  evening: it is 17:00 UK or later, nothing has been built since 17:00 UK, and the daily tab is newer than the last build
           (one catch up a day for cash ups filed after the 12:45 build).
The three fixed builds (05:30, 09:50, 12:45 UK, reliable scheduler) are not touched by this file.
Until 02/01/2027 the rule was: the daily tab carries yesterday and is newer than the last build (any hour).

Prints the reason to stderr and go=1 or go=0 to stdout. Exit code is always 0."""
import json, glob, sys, datetime as d
from zoneinfo import ZoneInfo
UK = ZoneInfo('Europe/London')

def decide(now, latest, gen, built, carried):
    """now: aware UK datetime. latest: day the daily tab carries. gen: when it was generated (UTC, YYYY-MM-DDTHH:MM).
    built: last Site CC build (UTC, same shape, '' if never). carried: the 'Daily cash up' day the middle site page has reached."""
    D = (now.date() - d.timedelta(days=1)).isoformat()
    new = latest >= D and gen > built
    first = carried < D
    five = now.replace(hour=17, minute=0, second=0, microsecond=0).astimezone(d.timezone.utc).strftime('%Y-%m-%dT%H:%M')
    evening = now.hour >= 17 and built < five
    go = new and (first or evening)
    why = ('first build with yesterday' if first else 'evening catch up') if go else \
          ('nothing new' if not new else 'pages already carry yesterday, next build is the fixed slot or the evening catch up')
    return go, why

def read(root='.'):
    def J(p):
        try: return json.load(open(p))
        except Exception: return {}
    ix = J(f'{root}/data/daily/daily_index.json'); latest = str(ix.get('latest', ''))
    gen = str(ix.get('_generated_at', ''))[:16]
    rl = str(J(f'{root}/data/daily/daily_reviews_index.json').get('latest', ''))
    if rl: gen = max(gen, str(J(f'{root}/data/daily/daily_reviews_{rl}.json').get('_generated_at', ''))[:16])
    built = ''; days = []
    for f in glob.glob(f'{root}/site/*/build_log.json'):
        j = J(f)
        try: built = max(built, j['built'][:16])
        except Exception: pass
        for x in j.get('feeds') or []:
            if x.get('feed') == 'Daily cash up' and x.get('asof'): days.append(str(x['asof']))
    # each site page reads its own cash up, so sites differ: take the day most pages have reached (the middle one)
    carried = sorted(days)[len(days) // 2] if days else ''
    return latest, gen, built, carried, rl

if __name__ == '__main__':
    try:
        latest, gen, built, carried, rl = read(sys.argv[1] if len(sys.argv) > 1 else '.')
        go, why = decide(d.datetime.now(UK), latest, gen, built, carried)
        print(f'daily tab carries {latest} (reviews {rl or "none"}) generated {gen}, Site CC last built {built or "never"} '
              f'with cash up to {carried or "none"}: ' + ('building' if go else 'skipping') + f' ({why})', file=sys.stderr)
    except Exception as e:      # never block a build on this file: fall back to building
        print(f'should_build failed ({e}), building', file=sys.stderr); go = True
    print('go=' + ('1' if go else '0'))
