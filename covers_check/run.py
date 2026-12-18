"""Covers check daily run (18/12/2026, Michael): every corporate site, every sit in bill, offline on GitHub Actions.

  MODE=dry   read Kobas, build everything, send nothing, write nothing. Prints group totals only.
  MODE=test  as dry, then emails the result to TEST_TO only. No record written.
  MODE=send  emails config.json recipients and appends the day to the private record sheet.
DAY=YYYY-MM-DD (default: yesterday, UK). Nothing personal is ever printed: the repo and its logs are public.
"""
import os, sys, json, datetime, collections, smtplib, ssl
from email.message import EmailMessage
from zoneinfo import ZoneInfo
H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, H); sys.path.insert(0, os.path.join(H, '..', 'kobas_weekly'))
import analyse, report, kobas_receipts as KR
from sitemap import V, FRANCHISE, CLOSED_FROM

UK = ZoneInfo('Europe/London')
MODE = (os.environ.get('MODE') or 'dry').strip().lower()
day = datetime.date.fromisoformat(os.environ['DAY']) if os.environ.get('DAY') else datetime.datetime.now(UK).date() - datetime.timedelta(1)
cfg = json.load(open(os.path.join(H, 'config.json')))
cfg['_known_other'] = set(json.load(open(os.path.join(H, 'known_items.json')))['other'])
SITES = [s for s in cfg['names'] if s in V and s not in FRANCHISE and not (s in CLOSED_FROM and day.isoformat() >= CLOSED_FROM[s])]
def log(*a): print(*a, flush=True)


def mail(to, cc, subject, body, files):
    user, pw = os.environ.get('GMAIL_USER'), os.environ.get('GMAIL_APP_PASSWORD')
    if not (user and pw): return 'NOT SENT: GMAIL_USER / GMAIL_APP_PASSWORD missing'
    m = EmailMessage(); m['From'] = f'Maki Ops <{user}>'; m['To'] = ', '.join(to); m['Subject'] = subject
    if cc: m['Cc'] = ', '.join(cc)
    m.set_content('Covers check. Open in an HTML mail client.'); m.add_alternative(body, subtype='html')
    for name, data in files: m.add_attachment(data, maintype='application', subtype='pdf', filename=name)
    with smtplib.SMTP_SSL('smtp.gmail.com', 465, context=ssl.create_default_context(), timeout=90) as s:
        s.login(user, pw); s.send_message(m)
    return f'sent to {len(to) + len(cc)}'


if MODE == 'send' and not cfg['recipients']: sys.exit('recipients not set in covers_check/config.json: nothing sent')
AUDIENCE = (os.environ.get('AUDIENCE') or 'all').strip().lower()      # all = Michael + each Area Manager. owner = Michael only (a preview)
sid = cfg.get('record_sheet_id') or ''; HAVE_SA = bool(os.environ.get('GOOGLE_SERVICE_ACCOUNT_JSON'))
if MODE == 'send' and AUDIENCE == 'all' and sid and HAVE_SA and not os.environ.get('FORCE'):
    try:
        import record
        if record.sent(sid, day): log('already emailed for', day, ': nothing to do'); sys.exit(0)
    except Exception as e: log('sent check failed', type(e).__name__)
k = KR.Kobas()
if not k.login():
    if MODE == 'send': mail(cfg['recipients'], [], f'Covers check {report.uk(day)}: could not run', '<p>The Kobas login failed, so the covers check did not run today. Nothing was checked.</p>', [])
    sys.exit(30)
bills, notes, C = [], [], collections.Counter()
for site in SITES:
    try:
        b, c = KR.pull_site(k, site, V[site], day)
        bills += b; C.update(c); C['sites_read'] += 1
        if c['unreadable']: notes.append(f"{report.label(cfg, site)}: {c['unreadable']} receipts could not be opened and are not in the figures.")
        if not c['receipts']: notes.append(f'{report.label(cfg, site)}: Kobas shows no receipts for the day.')
    except Exception as e:
        notes.append(f'{report.label(cfg, site)}: could not be read from Kobas ({type(e).__name__}). Not in the figures.'); C['sites_failed'] += 1
        log('site failed', site, type(e).__name__, str(e)[:120] if isinstance(e, RuntimeError) else '')

hist, logged = {}, False
if sid and HAVE_SA:
    try:
        import record
        hist, logged = record.history(sid, day, cfg['window_days'])
    except Exception as e:
        notes.append('The named record could not be read, so repeats across days are not counted today.'); log('record read failed', type(e).__name__)
else:
    notes.append('No named record is connected yet, so the pattern rule only sees this one day (repeats across days are not counted).')
res = analyse.run(bills, cfg, hist)
if res['new_dishes']: notes.append('New dishes not counted as a guest (tell Claude if any is a main): ' + ', '.join(sorted(res['new_dishes'])[:25]))
S = res['sites']; t = report.totals(S); prob = [c for c in report.order(S) if S[c]['problem']]
over = sum(1 for c in S if S[c]['sph_flag'])
log(f'day {day} mode {MODE} sites read {C["sites_read"]} failed {C["sites_failed"]} receipts {C["receipts"]} not eat in {C["not_eat_in"]} unreadable {C["unreadable"]}')
if MODE == 'dry':
    log('left out', dict(res['left_out']))
    log('totals', {x: (round(v, 2) if isinstance(v, float) else v) for x, v in t.items() if x != 'sales'}, 'problem sites', len(prob), 'sites over limit', over,
        'new dishes', len(res['new_dishes']))
body = report.summary_html(day, res, cfg, notes)
pics = {}
if MODE != 'dry' or os.environ.get('SHOTS'):
    try:
        import shots
        want = {(b['site'], str(b['receipt'])): b['html'] for p in res['people'] if p['listed'] and p['site'] in prob for b in p['bills'] if b.get('html')}
        pics = shots.render(want); log('bill pictures', len(pics), 'of', len(want))
        if len(pics) < len(want): notes.append(f'{len(want) - len(pics)} bill pictures could not be made. Those bills are still in the tables.')
    except Exception as e:
        notes.append('The bill pictures could not be made today. The bills are still listed in each document.'); log('shots failed', type(e).__name__)
files = [(f'Covers check {report.label(cfg, c)} {day.isoformat()}.pdf', report.site_pdf(day, c, res, cfg, pics)) for c in prob]
body = report.summary_html(day, res, cfg, notes)
subject = f'Covers check {report.uk(day)}: ' + (f'{len(prob)} site{"s" if len(prob) != 1 else ""} with a problem' if prob else 'no problem sites')
if MODE == 'test':
    to = [x.strip() for x in (os.environ.get('TEST_TO') or '').split(',') if x.strip()]
    if not to: sys.exit('TEST_TO not set')
    log('email', mail(to, [], '[TEST] ' + subject, body, files), 'attachments', len(files))
elif MODE == 'record':      # rewrite the named record for a day, no email
    import record
    log('record rows', record.append(sid, day, res, cfg) if not logged else 'day already logged')
elif MODE == 'send':
    log('email owner', mail(cfg['recipients'], [], subject, body, files), 'attachments', len(files))
    out = 0
    if AUDIENCE == 'all':
        for region, to in (cfg.get('region_recipients') or {}).items():
            mine = [(n, d) for (n, d), c in zip(files, prob) if c in cfg['regions'].get(region, [])]
            intro = (f'<p style="font-family:Helvetica,Arial,sans-serif;font-size:14px">{region}: ' + (f'{len(mine)} of your sites have a document attached. Names are inside, so keep them confidential. '
                     'Please go through each one with the GM, and check the Kobas audit log before speaking to anyone named.' if mine else 'none of your sites has a document today. The group picture is below.') + '</p>')
            try: log('email region', mail(to, [], subject, intro + body, mine), 'attachments', len(mine)); out += 1
            except Exception as e: log('region email failed', type(e).__name__)
    if sid and HAVE_SA:
        try:
            import record
            if not logged: log('record rows', record.append(sid, day, res, cfg))
            else: log('record: day already logged, not written again')
            if AUDIENCE == 'all': record.mark_sent(sid, day, f'owner + {out} regions, {len(files)} documents')
        except Exception as e: log('record write failed', type(e).__name__)
log('done')
