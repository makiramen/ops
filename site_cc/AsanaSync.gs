/**
 * Site Control Centre: Asana web app (07/10/2026).
 * Mark done on a Site CC page completes the Asana task straight away (evidence added as a comment).
 * Add action on the page creates the task in the site's section of "Maki & Ramen Management".
 * The Asana token lives only in Script Properties (ASANA_TOKEN), never in the page or the repo.
 * Only tasks inside the site's own section of that project can be touched.
 *
 * Setup (once): Project Settings, Script Properties, add ASANA_TOKEN. Deploy, New deployment, Web app,
 * Execute as: Me, Who has access: Anyone. Put the /exec URL in site_cc/sites.json sources.asana.webapp.
 */
var PROJECT = '1177163204793489';
var SECTIONS = {
  M1: '1219205670910230', M3: '1219205670910231', M6: '1219205670910232', M7: '1219205670910233',
  M8: '1219205670910234', M9: '1219205670910235', M10: '1219205670910236', M11: '1219205670910237',
  M12: '1219205670910238', M13: '1219205670910239', M14: '1219205670910240', M15: '1219205670910241',
  M16: '1219205670910242', M17: '1219205670910243', M18: '1219205670910244', M19: '1219205670910245',
  M20: '1219205670910246', M21: '1219205670910247', MakiNori: '1219205670910248', IKI2: '1219205670910249'
};

/* 10/11/2026 (Michael): onboarding tracker ticks. A document ticked on the Site CC page (KPI Sheet People section or the Onboarding tab)
 * is written straight into Hanna's "Maki Group Onboarding Tracker - 2026" (op 'onb'): the cell on that person's row in column
 * D (HR docs), E (Passport & RTW), G (Operational tasks) or H (Contract released) is set TRUE, only after the name on the row still
 * matches what the page sent (first name + last initial), so a row inserted in the tracker can never be ticked by mistake.
 * Ticks only go one way (page can tick, never untick). GET ?onb=<site> returns the live ticks so every device sees them before the nightly.
 * The web app runs as the deployer, who must have edit access to the tracker. */
var ONB_SHEET = '1zdNRHPqwpLnUtV0FWFADtDkVrTQaN97zPyIx6WcUSao';
var ONB_TABS = { M1: 'M1', M3: 'M3', M6: 'M6', M7: 'M7', M8: 'M8', M9: 'M9', M10: 'M10', M11: 'M11', M12: 'M12', M13: 'M13', M14: 'M14',
  M15: 'M15', M16: 'M16', M17: 'M17', M18: 'M18', M19: 'M19 (Shoreditch)', M20: 'M20 (Shampton)', M21: 'M21 (Birmingham)', MakiNori: 'Maki Nori ' };
var ONB_COLS = { D: 4, E: 5, G: 7, H: 8 };
function onbShort_(first, last) {
  var f = String(first || '').replace(/\s+/g, ' ').trim(), l = String(last || '').replace(/\s+/g, ' ').trim();
  return (f + (l ? ' ' + l.charAt(0).toUpperCase() : '')).trim();
}
function onbTab_(site) {
  var name = ONB_TABS[site]; if (!name) return null;
  var ss = SpreadsheetApp.openById(ONB_SHEET), sh = ss.getSheetByName(name) || ss.getSheetByName(name.trim());
  return sh || null;
}
function onbTick_(v) { return v === true || /^(TRUE|YES|Y|DONE|✓|✔)$/i.test(String(v == null ? '' : v).trim()); }
function onbRows_(site) {
  var sh = onbTab_(site); if (!sh) return null;
  var n = sh.getLastRow(); if (n < 1) return [];
  var v = sh.getRange(1, 1, n, 8).getValues(), out = [];
  v.forEach(function (r, i) {
    var t = String(r[0] || '').trim().toLowerCase().replace(/\.$/, '');
    if (['mr', 'mrs', 'miss', 'ms', 'mx', 'dr'].indexOf(t) < 0 || !String(r[1] || '').trim()) return;
    out.push([i + 1, onbShort_(r[1], r[2]), [onbTick_(r[3]), onbTick_(r[4]), onbTick_(r[6]), onbTick_(r[7])]]);
  });
  return out;
}

function out_(o) { return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON); }

function asana_(method, path, body) {
  var tok = PropertiesService.getScriptProperties().getProperty('ASANA_TOKEN');
  if (!tok) throw new Error('ASANA_TOKEN not set in Script Properties');
  var opt = { method: method, muteHttpExceptions: true, contentType: 'application/json',
              headers: { Authorization: 'Bearer ' + tok, Accept: 'application/json' } };
  if (body) opt.payload = JSON.stringify({ data: body });
  var r = UrlFetchApp.fetch('https://app.asana.com/api/1.0' + path, opt);
  var j = JSON.parse(r.getContentText() || '{}');
  if (r.getResponseCode() >= 300) throw new Error('Asana ' + r.getResponseCode() + ': ' + ((j.errors && j.errors[0] && j.errors[0].message) || ''));
  return j.data;
}

function clean_(s, n) { return String(s == null ? '' : s).replace(/[\u2013\u2014]/g, ', ').slice(0, n || 500); }

/* 20/10/2026: shared KPI sheet sign-off log. Sign-offs used to live only in the signing browser's localStorage, so the AM's
 * device never saw the GM's submit (Oisin / Rory, M7). Every signature is now POSTed here (op 'sign') and every page open
 * GETs ?signoffs=<site> and merges it in. Rows live in a Google Sheet created on first use (id in Script Properties SIGNOFF_SHEET). */
function signSheet_() {
  var pr = PropertiesService.getScriptProperties(), id = pr.getProperty('SIGNOFF_SHEET'), ss;
  if (id) { try { ss = SpreadsheetApp.openById(id); } catch (x) { ss = null; } }
  if (!ss) { ss = SpreadsheetApp.create('Site CC KPI Sheet Sign-off Log'); pr.setProperty('SIGNOFF_SHEET', ss.getId()); }
  var sh = ss.getSheets()[0];
  if (sh.getLastRow() === 0) sh.appendRow(['site', 'wc', 'role', 'name', 'pos', 'action', 'ts', 'late', 'fields', 'received']);
  return sh;
}
/* Sheets auto-converts '2026-10-12' and '2026-10-20 15:18' into Dates (found 20/10 19:40: the AM page could not match the week). Store as text, and normalise anything already converted on the way out. */
function p2_(n) { return ('0' + n).slice(-2); }
function ymd_(v, withTime) {
  if (v instanceof Date) { var s = v.getFullYear() + '-' + p2_(v.getMonth() + 1) + '-' + p2_(v.getDate()); return withTime ? s + ' ' + p2_(v.getHours()) + ':' + p2_(v.getMinutes()) : s; }
  return String(v == null ? '' : v).trim();
}
function signRows_(site) {
  var sh = signSheet_(), n = sh.getLastRow(); if (n < 2) return [];
  var v = sh.getRange(2, 1, n - 1, 9).getValues(), out = [];
  v.forEach(function (r) {
    if (String(r[0]) !== site) return;
    var f = null; try { f = r[8] ? JSON.parse(r[8]) : null; } catch (x) {}
    out.push({ wc: ymd_(r[1]), r: String(r[2]), n: String(r[3]), pos: String(r[4]), act: String(r[5]), ts: ymd_(r[6], true), late: r[7] === true || r[7] === 'TRUE', fields: f });
  });
  return out;
}
/* 08/12/2026 (Michael): staff annotation log. The Annotate tab on a Site CC page POSTs every Staff Annotation Form here (op 'annot') and
 * every page open GETs ?annot=<site>, so the GM, AGM and AM see the same results on any device. Rows live in a Google Sheet created on first
 * use ("Site CC Staff Annotation Log", id in Script Properties ANNOT_SHEET): one readable row per annotation plus the full record as JSON.
 * The score is worked out again here from the answers (8 critical checkpoints at 5 points, 12 service standards at 1 point, #16 N/A takes a
 * point off the total; green 92% and above, amber 85 to 91.99%, red below 85%, missed allergen question = automatic red), never taken from the page. */
var ANNOT_H = ['id', 'site', 'date', 'shift', 'team_member', 'role', 'annotated_by', 'table', 'covers', 'qr_table', 'sph', 'critical_pts',
               'service_pts', 'total_pts', 'max_pts', 'pct', 'band', 'allergen_missed', 'second_red', 'reannotate_due', 'missed_checkpoints',
               'what_went_well', 'priority_areas', 'agreed_actions', 'team_member_signed', 'gm_signed', 'position', 'received', 'record_json'];
function annotSheet_() {
  var pr = PropertiesService.getScriptProperties(), id = pr.getProperty('ANNOT_SHEET'), ss;
  if (id) { try { ss = SpreadsheetApp.openById(id); } catch (x) { ss = null; } }
  if (!ss) { ss = SpreadsheetApp.create('Site CC Staff Annotation Log'); pr.setProperty('ANNOT_SHEET', ss.getId()); }
  var sh = ss.getSheets()[0];
  if (sh.getLastRow() === 0) { sh.appendRow(ANNOT_H); sh.setFrozenRows(1); }
  return sh;
}
function txt_(s, n) { s = clean_(s, n).replace(/\s+/g, ' ').trim(); return /^[=+\-@]/.test(s) ? "'" + s : s; }   /* free text never lands as a formula */
function annotScore_(a) {
  var c = 0, s = 0, n = 0, q;
  for (q = 1; q <= 20; q++) { var v = a[q]; if (v === 'y' || v === 'n' || (q === 16 && v === 'na')) n++; if (v === 'y') { if (q <= 8) c += 5; else s++; } }
  var max = a[16] === 'na' ? 51 : 52, pct = (c + s) / max * 100, alg = a[1] === 'n';
  return { c: c, s: s, tot: c + s, max: max, pct: pct, n: n, alg: alg, band: alg ? 'red' : pct >= 92 ? 'green' : pct >= 85 ? 'amber' : 'red' };
}
function annotRows_(site) {
  var sh = annotSheet_(), n = sh.getLastRow(); if (n < 2) return [];
  var v = sh.getRange(2, 1, n - 1, ANNOT_H.length).getValues(), out = [];
  v.forEach(function (r) { if (String(r[1]) !== site) return; try { var o = JSON.parse(r[ANNOT_H.length - 1]); if (o && o.id && o.a) out.push(o); } catch (x) {} });
  return out;
}
function annotAdd_(m) {
  var r = m.rec || {}, a = {}, notes = {}, q;
  if (!/^[A-Za-z0-9]+-[a-z0-9]{6,20}$/.test(r.id || '') || String(r.id).indexOf(m.site + '-') !== 0) return { ok: false, error: 'bad record id' };
  if (!/^\d{4}-\d{2}-\d{2}$/.test(r.date || '')) return { ok: false, error: 'bad date' };
  var name = clean_(r.name, 40).replace(/\s+/g, ' ').trim(); if (!name) return { ok: false, error: 'no team member' };
  for (q = 1; q <= 20; q++) { var v = (r.a || {})[q]; if (v === 'y' || v === 'n' || (q === 16 && v === 'na')) a[q] = v; if ((r.notes || {})[q]) notes[q] = clean_(r.notes[q], 200).trim(); }
  var sc = annotScore_(a); if (sc.n !== 20) return { ok: false, error: 'all 20 checkpoints must be answered' };
  var prior = annotRows_(m.site);
  if (prior.some(function (x) { return x.id === r.id; })) return { ok: true, dup: true };
  var key = function (s) { return String(s || '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim(); };
  var mine = prior.filter(function (x) { return key(x.name) === key(name) && String(x.date + (x.ts || '')) <= String(r.date + (r.ts || '')); })
                  .sort(function (x, y) { return String(x.date + (x.ts || '')) < String(y.date + (y.ts || '')) ? 1 : -1; });
  var red2 = sc.band === 'red' && mine.length > 0 && annotScore_(mine[0].a).band === 'red';
  var due = new Date(Date.parse(r.date + 'T00:00:00Z') + (sc.band === 'green' ? 91 : sc.band === 'amber' ? 28 : 14) * 864e5).toISOString().slice(0, 10);
  var rec = { id: r.id, ts: clean_(r.ts, 16), date: r.date, shift: clean_(r.shift, 12), name: name, role: clean_(r.role, 40), by: clean_(r.by, 40),
              table: clean_(r.table, 10), covers: clean_(r.covers, 4), qr: r.qr === 'y' ? 'y' : r.qr === 'n' ? 'n' : '', sph: clean_(r.sph, 8), a: a, notes: notes,
              well: clean_(r.well, 1200), improve: clean_(r.improve, 1200), actions: clean_(r.actions, 1200), tmOk: !!r.tmOk, gmOk: !!r.gmOk };
  var missed = []; for (q = 1; q <= 20; q++) if (a[q] === 'n') missed.push('#' + q);
  var sh = annotSheet_();
  sh.appendRow([rec.id, m.site, rec.date, txt_(rec.shift, 12), txt_(name, 40), txt_(rec.role, 40), txt_(rec.by, 40), txt_(rec.table, 10), txt_(rec.covers, 4),
                rec.qr === 'y' ? 'Yes' : rec.qr === 'n' ? 'No' : '', txt_(rec.sph, 8), sc.c, sc.s, sc.tot, sc.max, Math.floor(sc.pct * 100) / 100, sc.band,
                sc.alg ? 'Yes' : 'No', red2 ? 'Yes (refer to HR)' : 'No', due, missed.join(' '), txt_(rec.well, 1200), txt_(rec.improve, 1200), txt_(rec.actions, 1200),
                rec.tmOk ? 'Yes' : 'No', rec.gmOk ? 'Yes' : 'No', txt_(m.pos, 20), new Date().toISOString(), JSON.stringify(rec)]);
  var last = sh.getLastRow(); sh.getRange(last, 3).setNumberFormat('@').setValue(rec.date); sh.getRange(last, 20).setNumberFormat('@').setValue(due);
  return { ok: true, band: sc.band, pct: Math.floor(sc.pct * 100) / 100, second_red: red2, due: due };
}
function doGet(e) {
  var q = (e && e.parameter) || {};
  if (q.onb) {
    if (!SECTIONS[q.onb]) return out_({ ok: false, error: 'unknown site' });
    try { var rows = onbRows_(q.onb); return rows ? out_({ ok: true, site: q.onb, rows: rows }) : out_({ ok: false, error: 'no tracker tab for ' + q.onb }); }
    catch (err) { return out_({ ok: false, error: String(err.message || err) }); }
  }
  if (q.annot) {
    if (!SECTIONS[q.annot]) return out_({ ok: false, error: 'unknown site' });
    try { return out_({ ok: true, site: q.annot, rows: annotRows_(q.annot) }); }
    catch (err) { return out_({ ok: false, error: String(err.message || err) }); }
  }
  if (q.signoffs) {
    if (!SECTIONS[q.signoffs]) return out_({ ok: false, error: 'unknown site' });
    try { return out_({ ok: true, site: q.signoffs, rows: signRows_(q.signoffs) }); }
    catch (err) { return out_({ ok: false, error: String(err.message || err) }); }
  }
  return out_({ ok: true, service: 'Site CC Asana sync' });
}

function doPost(e) {
  var lock = LockService.getScriptLock();
  try {
    lock.waitLock(20000);
    var m = JSON.parse((e && e.postData && e.postData.contents) || '{}');
    var sec = SECTIONS[m.site];
    if (!sec) return out_({ ok: false, error: 'unknown site' });

    if (m.op === 'annot') return out_(annotAdd_(m));

    if (m.op === 'sign') {
      if (!/^\d{4}-\d{2}-\d{2}$/.test(m.wc || '')) return out_({ ok: false, error: 'bad week' });
      var sh = signSheet_(), ts = clean_(m.ts, 16);
      var dup = signRows_(m.site).some(function (r) { return r.wc === m.wc && r.r === m.r && r.act === m.act && r.ts === ts; });
      if (!dup) { sh.appendRow([m.site, m.wc, clean_(m.r, 3), clean_(m.n, 80), clean_(m.pos, 20), clean_(m.act, 40), ts, !!m.late,
                              m.fields ? JSON.stringify(m.fields).slice(0, 40000) : '', new Date().toISOString()]);
                  var last = sh.getLastRow(); sh.getRange(last, 2).setNumberFormat('@').setValue(m.wc); sh.getRange(last, 7).setNumberFormat('@').setValue(ts); }
      return out_({ ok: true, dup: dup });
    }

    if (m.op === 'onb') {
      var row = parseInt(m.row, 10), col = ONB_COLS[String(m.col || '').toUpperCase()];
      if (!(row > 3) || !col) return out_({ ok: false, error: 'bad row or column' });
      var osh = onbTab_(m.site); if (!osh) return out_({ ok: false, error: 'no tracker tab for ' + m.site });
      var line = osh.getRange(row, 1, 1, 8).getValues()[0];
      if (onbShort_(line[1], line[2]) !== String(m.name || '').trim()) return out_({ ok: false, error: 'row ' + row + ' is not ' + clean_(m.name, 40) + ' any more, reopen the page' });
      var cell = osh.getRange(row, col), was = onbTick_(cell.getValue());
      if (!was) { cell.setValue(true); osh.getRange(row, 1).setNote(((osh.getRange(row, 1).getNote() || '') + '\n' +
        'Ticked ' + (['', 'HR docs', 'Passport & RTW', '', 'Operational tasks', 'Contract released'][col - 3] || m.col) + ' on the Site Control Centre (' + m.site + ', ' + clean_(m.by, 20) + ') ' + new Date().toISOString().slice(0, 16).replace('T', ' ')).trim()); }
      return out_({ ok: true, row: row, col: m.col, dup: was });
    }

    if (m.op === 'done') {
      if (!/^\d+$/.test(String(m.gid || ''))) return out_({ ok: false, error: 'bad task id' });
      var t = asana_('get', '/tasks/' + m.gid + '?opt_fields=completed,memberships.section.gid,memberships.project.gid');
      var inSec = (t.memberships || []).some(function (x) { return x.project && x.project.gid === PROJECT && x.section && x.section.gid === sec; });
      if (!inSec) return out_({ ok: false, error: 'task is not in the ' + m.site + ' section' });
      if (!t.completed) {
        asana_('post', '/tasks/' + m.gid + '/stories', { text: 'Marked done on the Site Control Centre (' + m.site + ', ' + clean_(m.by, 20) + '). Evidence: ' + clean_(m.ev) });
        asana_('put', '/tasks/' + m.gid, { completed: true });
      }
      return out_({ ok: true, gid: m.gid });
    }

    if (m.op === 'add') {
      var name = clean_(m.t, 250).trim();
      if (!name) return out_({ ok: false, error: 'empty action' });
      var body = { name: name, projects: [PROJECT],
                   notes: 'Owner: ' + clean_(m.o, 80) + '\nSource: ' + clean_(m.src, 40) + ', w/c ' + clean_(m.wc, 10) +
                          (m.esc ? '\nNeeds a support team (EC, maintenance, marketing).' : '') +
                          '\nAdded on the Site Control Centre (' + m.site + ').' };
      if (/^\d{4}-\d{2}-\d{2}$/.test(m.d || '')) body.due_on = m.d;
      var nt = asana_('post', '/tasks', body);
      asana_('post', '/sections/' + sec + '/addTask', { task: nt.gid });
      return out_({ ok: true, gid: nt.gid });
    }
    return out_({ ok: false, error: 'unknown op' });
  } catch (err) {
    return out_({ ok: false, error: String(err.message || err) });
  } finally {
    try { lock.releaseLock(); } catch (x) {}
  }
}

/* Run once from the editor to grant the Sheets permission; creates the sign-off log sheet. */
function authoriseSheets() { var sh = signSheet_(); Logger.log(sh.getParent().getUrl()); }
/* Run once from the editor after adding the annotation log (08/12/2026): creates the sheet and logs its link. */
function authoriseAnnot() { var sh = annotSheet_(); Logger.log(sh.getParent().getUrl()); }
