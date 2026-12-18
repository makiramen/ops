#!/usr/bin/env python3
"""pull_asana_frozen.py: the two frozen ramen Asana projects for the Tasks sub tab (18 Dec 2026). Read only.
Projects: Ramen To Gyo (Matt, 1209782429945839) and Frozen Ramen Marketing (Becca, 1219366221554538). Token: ASANA_TOKEN.
asana feed: projects {key: {name, who, url, tasks: [{g, n, c, ca, d, o, s}]}}  (gid, name, completed, completed date, due, owner, section)"""
import datetime, json, os, sys, urllib.parse, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fz_crypt  # noqa: E402
TOK = os.environ.get('ASANA_TOKEN', '').strip()
if not TOK: sys.exit('ASANA_TOKEN not set')
API = 'https://app.asana.com/api/1.0'
PROJ = [('rtg', '1209782429945839', 'Ramen To Gyo', "Matt's project"), ('mk', '1219366221554538', 'Frozen Ramen Marketing', "Becca's project")]


def get(path, q):
    req = urllib.request.Request(API + path + '?' + urllib.parse.urlencode(q), headers={'Authorization': 'Bearer ' + TOK, 'Accept': 'application/json'})
    with urllib.request.urlopen(req, timeout=60) as r: return json.load(r)


out = {'schema': 1, 'pulled': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M') + ' UTC', 'projects': {}}
for key, gid, name, who in PROJ:
    tasks, off = [], None
    while True:
        q = {'opt_fields': 'name,completed,completed_at,due_on,assignee.name,memberships.project.gid,memberships.section.name,permalink_url,resource_subtype', 'limit': 100}
        if off: q['offset'] = off
        j = get(f'/projects/{gid}/tasks', q)
        for t in j.get('data') or []:
            if t.get('resource_subtype') == 'section' or not (t.get('name') or '').strip(): continue
            sec = next((((m.get('section') or {}).get('name') or '') for m in t.get('memberships') or [] if (m.get('project') or {}).get('gid') == gid), '')
            tasks.append({'g': t['gid'], 'n': t['name'].strip(), 'c': 1 if t.get('completed') else 0, 'ca': (t.get('completed_at') or '')[:10] or None, 'd': t.get('due_on'),
                          'o': ((t.get('assignee') or {}).get('name') or ''), 's': sec, 'u': t.get('permalink_url') or f'https://app.asana.com/0/{gid}/{t["gid"]}'})
        off = (j.get('next_page') or {}).get('offset')
        if not off: break
    out['projects'][key] = {'name': name, 'who': who, 'url': f'https://app.asana.com/0/{gid}/list', 'tasks': tasks}
    print(f'- Asana {name}: {len(tasks)} tasks, {sum(1 for t in tasks if not t["c"])} open')
fz_crypt.save(os.path.join(HERE, 'asana.json'), out)
