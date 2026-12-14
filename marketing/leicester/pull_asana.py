"""Leicester plan tab: read the plan's Asana tasks back (04/12/2026).
Asana home: subtasks of "Leicester Plan Live" (plan.json asana.parent) plus any other task a plan action links by gid.
Writes asana.json: tasks[gid] = {n name, c completed 0/1, ca completed date, d due, o assignee}. The page shows a task
completed in Asana as done, and a subtask added straight in Asana that the plan does not know as an extra action.
Token: env ASANA_TOKEN (GitHub secret). Read only: this script never changes Asana.
Usage: python3 marketing/leicester/pull_asana.py"""
import json, os, sys, urllib.request, urllib.parse, datetime
HERE = os.path.dirname(os.path.abspath(__file__))
PLAN = json.load(open(os.path.join(HERE, 'plan.json'), encoding='utf-8'))
TOK = os.environ.get('ASANA_TOKEN', '').strip()
if not TOK: sys.exit('ASANA_TOKEN not set')
API = 'https://app.asana.com/api/1.0'
F = 'name,completed,completed_at,due_on,assignee.name'
def get(path, q=None):
    req = urllib.request.Request(API + path + ('?' + urllib.parse.urlencode(q) if q else ''), headers={'Authorization': 'Bearer ' + TOK, 'Accept': 'application/json'})
    with urllib.request.urlopen(req, timeout=30) as r: return json.load(r)
def row(t, sub):
    return {'n': t.get('name') or '', 'c': 1 if t.get('completed') else 0, 'ca': (t.get('completed_at') or '')[:10] or None,
            'd': t.get('due_on'), 'o': ((t.get('assignee') or {}).get('name') or None), 'sub': 1 if sub else 0}
tasks, off = {}, None
while True:
    q = {'opt_fields': F, 'limit': 100}
    if off: q['offset'] = off
    j = get('/tasks/' + PLAN['asana']['parent'] + '/subtasks', q)
    for t in j.get('data') or []: tasks[t['gid']] = row(t, True)
    off = (j.get('next_page') or {}).get('offset')
    if not off: break
for a in PLAN['actions']:
    g = a.get('gid')
    if g and g not in tasks:
        try: tasks[g] = row(get('/tasks/' + g, {'opt_fields': F})['data'], False)
        except Exception as e: print('skip', g, e)
out = {'pulled': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M') + ' UTC', 'tasks': tasks}
p = os.path.join(HERE, 'asana.json')
try: old = json.load(open(p, encoding='utf-8')).get('tasks')
except Exception: old = None
if old == tasks: print('no change,', len(tasks), 'tasks'); sys.exit(0)
json.dump(out, open(p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('wrote', len(tasks), 'tasks,', sum(t['c'] for t in tasks.values()), 'completed')
