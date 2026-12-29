"""Post the live files to the Google door (Ops Live Door) so the site pages can read them once ops is private.
Usage: python3 post_door.py <dir>. Needs LIVE_DOOR_URL and LIVE_DOOR_KEY. Never fails the job: prints what happened and exits 0."""
import os, sys, json, glob
def main():
    url, key = os.environ.get('LIVE_DOOR_URL', '').strip(), os.environ.get('LIVE_DOOR_KEY', '').strip()
    if not url or not key:
        print('door: no URL or key set, skipped'); return
    files = {}
    for p in sorted(glob.glob(os.path.join(sys.argv[1], '*.json'))):
        t = open(p, encoding='utf-8').read()
        try: json.loads(t)
        except Exception: print('door: not JSON, left out', os.path.basename(p)); continue
        files[os.path.basename(p)[:-5]] = t
    if not files:
        print('door: nothing to post'); return
    import requests
    for attempt in (1, 2):
        try:
            r = requests.post(url, data=json.dumps({'key': key, 'files': files}), headers={'Content-Type': 'text/plain'}, timeout=90)
            j = r.json()
            print('door: posted %d files, saved %s, refused %s' % (len(files), j.get('saved'), j.get('refused')) if j.get('ok') else 'door: refused, %s' % j.get('error'))
            return
        except Exception as e:
            print('door: attempt %d failed, %s' % (attempt, type(e).__name__))
if __name__ == '__main__':
    try: main()
    except Exception as e: print('door: error,', type(e).__name__)
