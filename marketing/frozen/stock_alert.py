#!/usr/bin/env python3
"""stock_alert.py: emails Matt when a frozen ramen flavour drops under 2 weeks of cover (21 Dec 2026, Michael, from the
Matt x Mike weekly of 18 Dec: "set up a stock level alert to notify Matt when items approach low thresholds").

Rule (Michael, 21 Dec): under 2 weeks of cover, warehouse plus factory, at the online rate of the last 4 full weeks. The
same rule as the LOW badge on the Stock page, read from data.json (stock.flags), so the email and the tab cannot disagree.
One email per flavour when it first drops under, not every run. A flavour that recovers is cleared, so it can alert again.
No email when the factory count is missing or more than two weeks old: a missing count must not read as out of stock.
State: stock_alert_state.json beside it (public on purpose: flavour names and dates only, no figures).
Runs in frozen-kobas.yml after the build. GMAIL_USER / GMAIL_APP_PASSWORD as for the covers check. ALERT_MODE=dry prints only.
"""
import datetime, json, os, smtplib, ssl, sys
from email.message import EmailMessage
HERE = os.path.dirname(os.path.abspath(__file__))
TO = ['matthew@makiramen.com']
CC = ['michael@makiramen.com']
HUB = 'https://makiramen.github.io/ops/marketing/'


def send(subject, body):
    user, pw = os.environ.get('GMAIL_USER'), os.environ.get('GMAIL_APP_PASSWORD')
    if not (user and pw): return 'NOT SENT: GMAIL_USER / GMAIL_APP_PASSWORD missing'
    m = EmailMessage(); m['From'] = f'Maki Ops <{user}>'; m['To'] = ', '.join(TO); m['Cc'] = ', '.join(CC); m['Subject'] = subject
    m.set_content(body)
    with smtplib.SMTP_SSL('smtp.gmail.com', 465, context=ssl.create_default_context(), timeout=90) as s:
        s.login(user, pw); s.send_message(m)
    return 'sent to ' + ', '.join(TO + CC)


def main():
    data = json.load(open(os.path.join(HERE, 'data.json'), encoding='utf-8'))
    st = data.get('stock') or {}
    sp = os.path.join(HERE, 'stock_alert_state.json')
    state = json.load(open(sp)) if os.path.exists(sp) else {'alerted': {}}
    today = datetime.date.today().isoformat()
    if not st.get('fdate') or st.get('fold'):
        why = 'no factory count yet' if not st.get('fdate') else f'factory count of {st["fdate"]} is more than two weeks old'
        print(f'- Stock alert: not checked ({why})')
        state.update({'checked': today, 'skipped': why}); json.dump(state, open(sp, 'w'), indent=1); return
    flags = {f['flavour']: f for f in st.get('flags') or []}
    alerted = state.get('alerted') or {}
    new = [f for f in flags if f not in alerted]
    for f in list(alerted):
        if f not in flags: print(f'- Stock alert: {f} back above 2 weeks of cover'); alerted.pop(f)
    if not new:
        print(f'- Stock alert: nothing new ({len(flags)} flavour(s) already flagged)' if flags else '- Stock alert: all flavours above 2 weeks of cover')
    else:
        names = ' and '.join(new)
        lines = [flags[f]['detail'] for f in new]
        others = [flags[f]['detail'] for f in flags if f not in new]
        body = ('Hi Matt,\n\n' + f'Frozen ramen stock is under 2 weeks of cover for {names}.\n\n' + '\n'.join(lines) +
                ('\n\nStill under 2 weeks from earlier:\n' + '\n'.join(others) if others else '') +
                f'\n\nCover is warehouse plus factory, at the online rate of the last 4 full weeks. Restaurant and B2B demand is on top.' +
                f'\n\nStock page: {HUB} (Frozen ramen tab, Stock).' + (f'\nFactory count form: {st["form"]}' if st.get('form') else '') +
                '\n\nThis is an automatic email. You get one per flavour when it first drops under 2 weeks.\n')
        subj = f'Frozen ramen low stock: {names}'
        if os.environ.get('ALERT_MODE') == 'dry': print('DRY RUN\n' + subj + '\n' + body); res = 'dry run'
        else: res = send(subj, body)
        print(f'- Stock alert: {subj} ({res})')
        if res.startswith('sent'):
            for f in new: alerted[f] = today
    state.update({'alerted': alerted, 'checked': today, 'skipped': None})
    json.dump(state, open(sp, 'w'), indent=1)


if __name__ == '__main__':
    try: main()
    except Exception as e:
        print(f'stock alert failed: {e}', file=sys.stderr); sys.exit(1)
