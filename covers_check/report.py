"""Covers check outputs: the summary email (no names, no bills) and one PDF per problem site (the person, the mistakes, the misses)."""
import io, html, datetime
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
import rules
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether, Image
from reportlab.lib.utils import ImageReader

ORANGE = '#F26B21'      # Maki orange. Never pink or crimson.
INK = '#1A1A1A'; GREY = '#6B6B6B'; LINE = '#E3E3E3'; TINT = '#FFF3EA'


def uk(day): return day.strftime('%a %d/%m/%Y')
def gbp(v): return '' if v is None else f'£{v:,.2f}'
def label(cfg, site): return f"{site} {cfg['names'].get(site, '')}".strip()
def region_of(cfg, site): return next((r for r, c in cfg['regions'].items() if site in c), '')


def totals(sites):
    t = {k: sum(s.get(k, 0) for s in sites.values()) for k in ('tables', 'keyed', 'short_tables', 'covers_short', 'clear', 'keyed1', 'k1_2plus', 'blank', 'blank2', 'sales', 'listed', 'one_off')}
    t['sph'] = t['sales'] / t['keyed'] if t['keyed'] else None
    t['sph_adj'] = t['sales'] / (t['keyed'] + t['covers_short']) if t['keyed'] else None
    return t


def order(sites): return sorted(sites, key=lambda c: (-sites[c]['impact'], -sites[c]['short_tables'], c))


def summary_html(day, res, cfg, notes):
    S = res['sites']; t = totals(S); e = html.escape
    prob = [c for c in order(S) if S[c]['problem']]; lim = cfg['sph_impact_gbp']
    over = [c for c in order(S) if S[c]['sph_flag']]
    pct = (100 * t['short_tables'] / t['tables']) if t['tables'] else 0
    td = 'padding:6px 9px;border-bottom:1px solid #E3E3E3;font-size:13px;'
    th = td + 'text-align:left;border-bottom:2px solid ' + ORANGE + ';font-size:12px;color:#1A1A1A;'
    rows = ''
    for c in order(S):
        s = S[c]; hot = s['sph_flag']
        rows += (f'<tr style="background:{TINT if hot else "#fff"}"><td style="{td}"><b>{e(label(cfg, c))}</b></td><td style="{td}">{s["tables"]}</td>'
                 f'<td style="{td}">{s["short_tables"]}</td><td style="{td}">{s["covers_short"]}</td><td style="{td}">{s["blank"]}</td>'
                 f'<td style="{td}">{gbp(s["sph"])}</td><td style="{td}">{gbp(s["sph_adj"])}</td>'
                 f'<td style="{td}{"color:" + ORANGE + ";font-weight:bold;" if hot else ""}">{gbp(s["impact"])}</td>'
                 f'<td style="{td}">{(s["listed"] or "") if s["problem"] else ""}</td></tr>')
    bullets = [f'<b>{t["short_tables"]} of {t["tables"]:,} tables ({pct:.1f}%)</b> were keyed with fewer covers than the food ordered. At least {t["covers_short"]} guests were not counted.',
               f'SPH for the day: <b>{gbp(t["sph"])} as keyed, {gbp(t["sph_adj"])}</b> once the missing guests are added back.',
               (f'SPH lifted by {gbp(lim)} or more: <b>' + ', '.join(f'{e(label(cfg, c))} ({gbp(S[c]["impact"])})' for c in over) + '</b>.') if over else f'No site had SPH lifted by {gbp(lim)} or more.',
               (f'<b>{len(prob)} site{"s" if len(prob) != 1 else ""} with a problem</b>: ' + ', '.join(e(label(cfg, c)) for c in prob) + f'. Each Area Manager gets a document for their own sites, with the people on the pattern rule named inside ({sum(S[c]["listed"] for c in prob)} across the group).') if prob else 'No site has a problem today. No documents.',
               f'{t["one_off"]} people had a one off single cover miss. That is not treated as a problem and they are not named.',
               f'{t["blank"]} tables had no covers keyed at all ({t["blank2"]} of them with two or more guests on the bill).']
    R = {}
    for r, codes in cfg['regions'].items():
        ss = {c: S[c] for c in codes if c in S}
        if ss: R[r] = dict(totals(ss), sites=len(ss), sites_short=sum(1 for x in ss.values() if x['short_tables']))
    n_sites = sum(1 for x in S.values() if x['short_tables']); n_reg = sum(1 for x in R.values() if x['short_tables'])
    spread = (f'<div style="background:{TINT};border-left:5px solid {ORANGE};padding:10px 14px;font-size:14px;line-height:1.5;margin:10px 0">'
              f'<b>This is not one site or one region.</b> Covers were keyed short at <b>{n_sites} of {len(S)} sites across {n_reg} of {len(R)} regions</b> on this day. '
              f'It is a group wide habit that every region needs to work on: covers keyed when the table is opened, children counted, covers never left blank.</div>') if n_sites > 1 else ''
    rrows = ''.join(f'<tr><td style="{td}"><b>{e(r)}</b></td><td style="{td}">{x["sites_short"]} of {x["sites"]}</td><td style="{td}">{x["tables"]:,}</td><td style="{td}">{x["short_tables"]}</td>'
                    f'<td style="{td}">{x["covers_short"]}</td><td style="{td}">{gbp(x["sph"])}</td><td style="{td}">{gbp(x["sph_adj"])}</td></tr>' for r, x in R.items())
    rtable = (f'<table style="border-collapse:collapse;width:100%;margin-bottom:14px"><tr><th style="{th}">Region</th><th style="{th}">Sites with short tables</th><th style="{th}">Tables</th>'
              f'<th style="{th}">Tables short</th><th style="{th}">Covers short</th><th style="{th}">SPH as keyed</th><th style="{th}">SPH adjusted</th></tr>{rrows}</table>')
    out = [f'<div style="font-family:Helvetica,Arial,sans-serif;color:{INK};max-width:820px">',
           f'<div style="border-top:5px solid {ORANGE};padding-top:10px"><span style="font-size:20px;font-weight:bold">Covers check</span>'
           f'<span style="font-size:13px;color:{GREY}"> &nbsp;{uk(day)}, {len(S)} corporate sites, every sit in bill read from the Kobas receipt</span></div>',
           spread,
           '<ul style="font-size:14px;line-height:1.5;padding-left:18px">' + ''.join(f'<li>{b}</li>' for b in bullets) + '</ul>',
           rtable,
           f'<table style="border-collapse:collapse;width:100%"><tr><th style="{th}">Site, worst first</th><th style="{th}">Tables</th><th style="{th}">Tables short</th>'
           f'<th style="{th}">Covers short</th><th style="{th}">No covers keyed</th><th style="{th}">SPH as keyed</th><th style="{th}">SPH adjusted</th><th style="{th}">SPH lifted by</th><th style="{th}">People named</th></tr>{rows}</table>']
    if notes: out.append('<p style="font-size:13px;color:#1A1A1A"><b>Check:</b></p><ul style="font-size:13px;padding-left:18px">' + ''.join(f'<li>{e(n)}</li>' for n in notes) + '</ul>')
    out.append(f'<p style="font-size:12px;color:{GREY};line-height:1.45">Minimum guests on a bill = mains only (ramen, yakisoba, katsu curry, rice bowls, kids meals). Sushi sets, rolls and sides never count, because they are shared. Short = that minimum less the covers keyed, '
               f'so it is a floor. Delivery, takeaway, staff tabs, QR pay with no tab, zero value bills and split bills (table 4a and 4b at the same time) are left out. A site is flagged and gets a document only when at least {cfg["site_min_covers_short"]} guests were missed and SPH is {gbp(cfg["sph_impact_gbp"])} or more lower once adjusted. Pattern rule: one single cover miss is not a problem. A person is named when they have '
               f'{cfg["repeat_in_day"]} or more wrong tables in a day, a table short by {cfg["big_miss_covers"]} or more, or wrong tables on {cfg["repeat_days"]} or more of the last {cfg["window_days"]} days. '
               f'The name is the server on the receipt: confirm who keyed the covers in the Kobas audit log before any conversation.</p></div>')
    return '\n'.join(out)


def site_pdf(day, site, res, cfg, shots=None):
    """-> PDF bytes. Only the people on the pattern rule, their mistakes (wrong tables) and their misses (guests not counted)."""
    s = res['sites'][site]; ppl = sorted([p for p in res['people'] if p['site'] == site and p['listed']], key=lambda p: (-p['misses'], -p['events'], p['server']))
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=14 * mm, rightMargin=14 * mm, topMargin=13 * mm, bottomMargin=13 * mm,
                            title=f'Covers check {label(cfg, site)} {uk(day)}', author='Maki & Ramen')
    H1 = ParagraphStyle('h1', fontName='Helvetica-Bold', fontSize=17, leading=21, textColor=colors.HexColor(INK))
    SUB = ParagraphStyle('sub', fontName='Helvetica', fontSize=9.5, leading=13, textColor=colors.HexColor(GREY))
    NAME = ParagraphStyle('nm', fontName='Helvetica-Bold', fontSize=12.5, leading=16, textColor=colors.HexColor(INK))
    BODY = ParagraphStyle('b', fontName='Helvetica', fontSize=9.5, leading=13, textColor=colors.HexColor(INK))
    CELL = ParagraphStyle('c', fontName='Helvetica', fontSize=8.5, leading=10.5, textColor=colors.HexColor(INK))
    e = html.escape; F = []
    F.append(Table([['']], colWidths=[182 * mm], rowHeights=[2.2 * mm], style=TableStyle([('BACKGROUND', (0, 0), (-1, -1), colors.HexColor(ORANGE))])))
    F.append(Spacer(1, 3 * mm)); F.append(Paragraph(f'Covers check: {e(label(cfg, site))}', H1))
    F.append(Paragraph(f'{uk(day)}. Confidential: MD, CEO and the Area Manager for {e(region_of(cfg, site))} only.', SUB)); F.append(Spacer(1, 3 * mm))
    lift = f'SPH {gbp(s["sph"])} as keyed, {gbp(s["sph_adj"])} with the missing guests added back: lifted by <b>{gbp(s["impact"])}</b>.'
    F.append(Paragraph(f'{lift} {s["short_tables"]} of {s["tables"]} tables keyed short, at least {s["covers_short"]} guests not counted.', BODY)); F.append(Spacer(1, 4 * mm))
    if ppl:
        top = [['People named', 'Mistakes\n(wrong tables)', 'Misses\n(guests not counted)', 'Tables\nserved', 'Why named']]
        for p in ppl: top.append([Paragraph(f'<b>{e(p["server"])}</b>', BODY), str(p['events']), str(p['misses']), str(p['tables'] + p['blank']), Paragraph(e('; '.join(p['why'])), CELL)])
        tt = Table(top, colWidths=[42 * mm, 24 * mm, 30 * mm, 18 * mm, 68 * mm], repeatRows=1)
        tt.setStyle(TableStyle([('FONT', (0, 0), (-1, 0), 'Helvetica-Bold', 8), ('FONT', (0, 1), (-1, -1), 'Helvetica', 9.5), ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor(INK)),
                                ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor(TINT)), ('LINEBELOW', (0, 0), (-1, 0), 1.1, colors.HexColor(ORANGE)),
                                ('LINEBELOW', (0, 1), (-1, -1), 0.4, colors.white), ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'), ('TOPPADDING', (0, 0), (-1, -1), 3), ('BOTTOMPADDING', (0, 0), (-1, -1), 3)]))
        F.append(tt); F.append(Spacer(1, 6 * mm))
    else:
        F.append(Paragraph('Nobody is on the pattern rule today. The site is here because of the SPH effect.', BODY)); F.append(Spacer(1, 4 * mm))
    for p in ppl:
        blk = [Paragraph(e(p['server']), NAME),
               Paragraph(f'<b>Mistakes: {p["events"]}</b> wrong tables out of {p["tables"] + p["blank"]} served. <b>Misses: {p["misses"]}</b> guests not counted.'
                         + (f' {p["blank2"]} with no covers keyed.' if p['blank2'] else '') + f' Why named: {e("; ".join(p["why"]))}.', BODY), Spacer(1, 1.5 * mm)]
        rows = [['Time', 'Table', 'Receipt', 'Covers\nkeyed', 'Guests\non bill', 'Missed', 'Mains on the bill', 'Bill']]
        for b in sorted(p['bills'], key=lambda b: b['time']):
            agg = {}
            for q, n, _ in b['items']:
                if rules.classify(n) in ('main', 'kids'): agg[n] = agg.get(n, 0) + q
            rows.append([b['time'], Paragraph(e(str(b['tab'] or '')), CELL), str(b['receipt']), 'blank' if b['covers'] is None else str(b['covers']), str(b['need']),
                         str(b['short']) if b['covers'] is not None else 'not keyed', Paragraph(e(', '.join(f'{q} {n}' for n, q in agg.items())), CELL), gbp(b['subtotal'])])
        t = Table(rows, colWidths=[12 * mm, 20 * mm, 17 * mm, 16 * mm, 16 * mm, 15 * mm, 70 * mm, 16 * mm], repeatRows=1)
        t.setStyle(TableStyle([('FONT', (0, 0), (-1, 0), 'Helvetica-Bold', 7.8), ('FONT', (0, 1), (-1, -1), 'Helvetica', 8.5), ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor(INK)),
                               ('LINEBELOW', (0, 0), (-1, 0), 1.1, colors.HexColor(ORANGE)), ('LINEBELOW', (0, 1), (-1, -1), 0.4, colors.HexColor(LINE)),
                               ('VALIGN', (0, 0), (-1, -1), 'TOP'), ('TOPPADDING', (0, 0), (-1, -1), 2.5), ('BOTTOMPADDING', (0, 0), (-1, -1), 2.5),
                               ('LEFTPADDING', (0, 0), (-1, -1), 2), ('RIGHTPADDING', (0, 0), (-1, -1), 3), ('FONT', (5, 1), (5, -1), 'Helvetica-Bold', 8.5)]))
        blk.append(t); blk.append(Spacer(1, 3 * mm))
        cells = []
        for b in sorted(p['bills'], key=lambda b: b['time']):
            img = (shots or {}).get((site, str(b['receipt'])))
            if not img: continue
            try:
                w0, h0 = ImageReader(io.BytesIO(img)).getSize(); w = 56 * mm; h = w * h0 / w0
                if h > 205 * mm: w, h = w * 205 * mm / h, 205 * mm
                cells.append([Image(io.BytesIO(img), width=w, height=h), Paragraph(f'Receipt {e(str(b["receipt"]))}, table {e(str(b["tab"] or ""))}, {b["time"]}', CELL)])
            except Exception:
                continue
        if cells:
            blk.append(Paragraph('<b>The bills</b>', BODY)); blk.append(Spacer(1, 1.5 * mm))
            for i in range(0, len(cells), 3):
                row = cells[i:i + 3] + [''] * (3 - len(cells[i:i + 3]))
                g = Table([row], colWidths=[60.6 * mm] * 3)
                g.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'), ('LEFTPADDING', (0, 0), (-1, -1), 2), ('RIGHTPADDING', (0, 0), (-1, -1), 2),
                                       ('BOX', (0, 0), (-1, -1), 0.4, colors.HexColor(LINE)), ('INNERGRID', (0, 0), (-1, -1), 0.4, colors.HexColor(LINE))]))
                blk.append(g); blk.append(Spacer(1, 2 * mm))
        blk.append(Spacer(1, 4 * mm))
        F.append(KeepTogether(blk[:3])); F.extend(blk[3:])
    F.append(Paragraph('Guests on bill = mains only, a floor. Sushi sets and sides are not counted. The name is the server on the Kobas receipt. Confirm who keyed the covers in the Kobas audit log (set covers) before any conversation.', SUB))

    def foot(c, d):
        c.saveState(); c.setFont('Helvetica', 7.5); c.setFillColor(colors.HexColor(GREY))
        c.drawString(14 * mm, 8 * mm, f'Covers check, {label(cfg, site)}, {uk(day)}. Confidential.'); c.drawRightString(196 * mm, 8 * mm, f'Page {d.page}'); c.restoreState()
    doc.build(F, onFirstPage=foot, onLaterPages=foot)
    return buf.getvalue()
