/**
 * Site Control Centre: random dish food quality check store (29/12/2026, Michael: "make sure there is a home for the results").
 * Standalone Apps Script web app. On its first call it creates its own home in the deployer's Drive:
 *   Google Sheet "Random Dish Food Quality Checks (Site CC)", tab "Checks", one row per drawn dish, and
 *   Drive folder "Random Dish Food Quality Checks, photos" for the photos taken during a check.
 * Their ids are kept in Script Properties (FQ_SHEET, FQ_FOLDER). Deploy: Web app, Execute as Me, Who has access Anyone.
 * The /exec URL and the key live in site_cc/src.html (FQ_API, FQ_KEY).
 * Calls (every one carries key):
 *   GET  ?op=list[&site=M7]            every row's record (drawn, submitted, voided), all sites when no site is given
 *   GET  ?op=ref&id=<Drive file id>    one reference dish photo from Sophie's "All menu items" folder, base64 (used by the photo sync workflow)
 *   POST {op:'draw', rec}              records the draw (locked: one unfinished check per site and auditor, the existing one is returned)
 *   POST {op:'photo', id, sec, b64}    saves one photo taken during the check, returns its Drive file id
 *   POST {op:'submit', rec}            completes the check (score, result, answers, actions, comments, photo ids)
 *   POST {op:'act', id, k, by}         marks corrective action k of a check done
 *   POST {op:'void', id, reason, by}   voids a check (the row stays, marked Voided)
 */
var KEY = '70d94832a5990fc4c52874bf0c05e4e4';
var TAB = 'Checks';
var REF_FOLDER = '1ODAUpTCU8x6HdaVhLp_ihWntrmFvBMfw';   // Sophie's "All menu items" (reference dish photos)
var QS = ['c1','c2','c3','i1','i2','i3','p1','p2','p3','a1','a2','a3','l1','l2','l3','t1','t2','t3','o1'];
var HEAD = ['Drawn at (UK)', 'Submitted at (UK)', 'Site', 'Dish', 'Category', 'Auditor', 'Chef', 'Position', 'Status', 'Score %', 'Result', 'Fails', 'Needs improvement',
  'Corrective actions', 'Open actions', 'Comments', 'Photos'].concat(QS.map(function (q) { return q.toUpperCase(); })).concat(['ID', 'Raw']);
var C_SUB = 2, C_STATUS = 9, C_ID = HEAD.length - 1, C_RAW = HEAD.length;   // 1 based columns

function out_(o) { return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON); }
function txt_(s, n) { s = String(s == null ? '' : s).slice(0, n || 200); return /^[=+\-@]/.test(s) ? "'" + s : s; }
function now_() { return Utilities.formatDate(new Date(), 'Europe/London', 'dd/MM/yyyy HH:mm'); }
function props_() { return PropertiesService.getScriptProperties(); }
function book_() {
  var p = props_(), id = p.getProperty('FQ_SHEET'), ss = null;
  if (id) { try { ss = SpreadsheetApp.openById(id); } catch (x) { ss = null; } }
  if (!ss) { ss = SpreadsheetApp.create('Random Dish Food Quality Checks (Site CC)'); p.setProperty('FQ_SHEET', ss.getId()); }
  return ss;
}
function sheet_() {
  var ss = book_(), sh = ss.getSheetByName(TAB);
  if (!sh) { sh = ss.getSheets()[0]; if (sh.getLastRow() === 0) sh.setName(TAB); else sh = ss.insertSheet(TAB); }
  if (sh.getLastRow() === 0) { sh.appendRow(HEAD); sh.setFrozenRows(1); sh.getRange(1, 1, 1, HEAD.length).setFontWeight('bold'); }
  return sh;
}
function folder_() {
  var p = props_(), id = p.getProperty('FQ_FOLDER'), f = null;
  if (id) { try { f = DriveApp.getFolderById(id); } catch (x) { f = null; } }
  if (!f) { f = DriveApp.createFolder('Random Dish Food Quality Checks, photos'); p.setProperty('FQ_FOLDER', f.getId()); }
  return f;
}
function rowOf_(sh, id) {
  var n = sh.getLastRow(); if (n < 2) return 0;
  var ids = sh.getRange(2, C_ID, n - 1, 1).getValues();
  for (var i = 0; i < ids.length; i++) if (String(ids[i][0]) === id) return i + 2;
  return 0;
}
function all_(sh) {
  var n = sh.getLastRow(), rows = [];
  if (n < 2) return rows;
  var v = sh.getRange(2, C_RAW, n - 1, 1).getValues();
  for (var i = 0; i < v.length; i++) { try { var o = JSON.parse(v[i][0]); o._row = i + 2; rows.push(o); } catch (x) {} }
  return rows;
}
var RL = { P: 'Pass', N: 'Needs improvement', F: 'Fail', X: 'N/A' };
function line_(r) {
  var a = r.a || {}, acts = r.acts || [];
  return [r.at ? Utilities.formatDate(new Date(r.at), 'Europe/London', 'dd/MM/yyyy HH:mm') : now_(), r.sub ? Utilities.formatDate(new Date(r.sub), 'Europe/London', 'dd/MM/yyyy HH:mm') : '',
    r.site, txt_(r.dish, 120), txt_(r.cat, 40), txt_(r.aud, 80), txt_(r.chef, 80), txt_(r.pos, 20),
    r.status === 'submitted' ? 'Submitted' : r.status === 'void' ? 'Voided' : 'In progress', r.status === 'submitted' ? Number(r.score) || 0 : '', r.status === 'submitted' ? txt_(r.result, 40) : (r.status === 'void' ? txt_('Voided: ' + (r.voidReason || ''), 300) : ''),
    txt_((r.fails || []).join('; '), 1500), txt_((r.ni || []).join('; '), 1500),
    txt_(acts.map(function (x) { return x.t + ' (' + (x.o || 'no owner') + (x.due ? ', due ' + x.due : '') + ', ' + (x.s === 'done' ? 'done' : 'open') + ')'; }).join('; '), 3000),
    acts.filter(function (x) { return x.s !== 'done'; }).length, txt_(r.sum, 3000),
    txt_(Object.keys(r.ph || {}).reduce(function (L, k) { return L.concat((r.ph[k] || []).map(function (id) { return 'https://drive.google.com/file/d/' + id + '/view'; })); }, []).join(' '), 4000)]
    .concat(QS.map(function (q) { return a[q] && a[q].r ? RL[a[q].r] || '' : ''; })).concat([r.id, JSON.stringify(r)]);
}
function put_(sh, row, r) { delete r._row; var L = line_(r); if (L[C_RAW - 1].length > 45000) throw new Error('size'); if (row) sh.getRange(row, 1, 1, L.length).setValues([L]); else sh.appendRow(L); }
function okSite_(s) { return /^[A-Z0-9]{2,6}$/.test(String(s || '')); }
function clean_(r) {      // only the fields the page is allowed to set
  var o = { id: String(r.id).slice(0, 80), site: String(r.site), dishId: String(r.dishId || '').slice(0, 80), dish: String(r.dish || '').slice(0, 120), cat: String(r.cat || '').slice(0, 40),
    aud: String(r.aud || '').slice(0, 80), chef: String(r.chef || '').slice(0, 80), pos: String(r.pos || '').slice(0, 20), pool: Number(r.pool) || 0 };
  return o;
}

function doGet(e) {
  var p = (e && e.parameter) || {};
  if (p.key !== KEY) return out_({ ok: false, error: 'key' });
  if (p.op === 'ref') {
    try {
      var f = DriveApp.getFileById(String(p.id || '')), ps = f.getParents(), ok = false;
      while (ps.hasNext()) if (ps.next().getId() === REF_FOLDER) ok = true;
      if (!ok) return out_({ ok: false, error: 'not a menu photo' });
      var b = f.getBlob();
      return out_({ ok: true, name: f.getName(), mime: b.getContentType(), b64: Utilities.base64Encode(b.getBytes()) });
    } catch (x) { return out_({ ok: false, error: String(x && x.message || x) }); }
  }
  var site = String(p.site || '').toUpperCase(), ss = book_(), rows = all_(sheet_()).filter(function (o) { return !site || String(o.site).toUpperCase() === site; });
  rows.forEach(function (o) { delete o._row; });
  return out_({ ok: true, rows: rows, sheet: ss.getUrl(), asof: new Date().toISOString() });
}

function doPost(e) {
  var m;
  try { m = JSON.parse(e.postData.contents); } catch (x) { return out_({ ok: false, error: 'json' }); }
  if (!m || m.key !== KEY) return out_({ ok: false, error: 'key' });
  if (m.op === 'photo') {      // outside the sheet lock: a photo upload must not hold up other sites
    try {
      if (!m.id || !/^[a-z]{3}$/.test(String(m.sec || '')) || !m.b64 || String(m.b64).length > 2200000) return out_({ ok: false, error: 'photo' });
      var file = folder_().createFile(Utilities.newBlob(Utilities.base64Decode(String(m.b64)), 'image/jpeg', String(m.id).slice(0, 80) + '_' + m.sec + '_' + Date.now() + '.jpg'));
      try { file.setSharing(DriveApp.Access.ANYONE_WITH_LINK, DriveApp.Permission.VIEW); } catch (x1) { try { file.setSharing(DriveApp.Access.DOMAIN_WITH_LINK, DriveApp.Permission.VIEW); } catch (x2) {} }
      return out_({ ok: true, file: file.getId() });
    } catch (x) { return out_({ ok: false, error: String(x && x.message || x) }); }
  }
  var lock = LockService.getScriptLock(); lock.waitLock(25000);
  try {
    var sh = sheet_(), r, row;
    if (m.op === 'draw') {
      r = m.rec || {};
      if (!okSite_(r.site) || !r.id || !r.dishId || !r.dish || !r.aud || !r.chef) return out_({ ok: false, error: 'record' });
      var same = all_(sh).filter(function (o) { return o.status === 'in_progress' && o.site === r.site && String(o.aud || '').trim().toLowerCase() === String(r.aud).trim().toLowerCase(); })[0];
      if (same) { delete same._row; return out_({ ok: true, dup: true, rec: same }); }      // the draw is locked: no second draw until the first is finished or voided
      if (rowOf_(sh, String(r.id).slice(0, 80))) return out_({ ok: true, dup: true });
      var o = clean_(r); o.status = 'in_progress'; o.at = new Date().toISOString(); o.a = {}; o.ph = {}; o.acts = []; o.sum = '';
      put_(sh, 0, o);
      return out_({ ok: true, rec: o });
    }
    var id = String(m.id || (m.rec && m.rec.id) || '').slice(0, 80); row = rowOf_(sh, id);
    if (!row) return out_({ ok: false, error: 'not found' });
    var cur = JSON.parse(sh.getRange(row, C_RAW).getValue());
    if (m.op === 'submit') {
      r = m.rec || {};
      if (cur.status === 'submitted') return out_({ ok: true, dup: true, rec: cur });
      if (cur.status === 'void') return out_({ ok: false, error: 'voided' });
      if (typeof r.score !== 'number' || !r.result || !r.a) return out_({ ok: false, error: 'record' });
      var a = {}; QS.forEach(function (q) { var v = r.a[q] || {}; if (/^[PNFX]$/.test(String(v.r || ''))) a[q] = { r: v.r, c: String(v.c || '').slice(0, 600) }; });
      if (Object.keys(a).length !== QS.length) return out_({ ok: false, error: 'unanswered' });
      var ph = {}, np = 0; Object.keys(r.ph || {}).forEach(function (k) { if (/^[a-z]{3}$/.test(k)) { ph[k] = (r.ph[k] || []).slice(0, 8).map(function (x) { return String(x).slice(0, 80); }); np += ph[k].length; } });
      if (!np) return out_({ ok: false, error: 'photo' });
      cur.status = 'submitted'; cur.sub = new Date().toISOString(); cur.score = Math.round(r.score); cur.result = String(r.result).slice(0, 40); cur.a = a; cur.ph = ph;
      cur.fails = (r.fails || []).slice(0, 19).map(function (x) { return String(x).slice(0, 120); }); cur.ni = (r.ni || []).slice(0, 19).map(function (x) { return String(x).slice(0, 120); });
      cur.acts = (r.acts || []).slice(0, 20).map(function (x) { return { t: String(x.t || '').slice(0, 300), o: String(x.o || '').slice(0, 80), due: /^\d{4}-\d\d-\d\d$/.test(String(x.due || '')) ? x.due : '', s: 'open' }; }).filter(function (x) { return x.t; });
      cur.sum = String(r.sum || '').slice(0, 3000);
      put_(sh, row, cur);
      return out_({ ok: true, rec: cur });
    }
    if (m.op === 'act') {
      var k = Number(m.k); if (!cur.acts || !cur.acts[k]) return out_({ ok: false, error: 'action' });
      if (cur.acts[k].s !== 'done') { cur.acts[k].s = 'done'; cur.acts[k].doneAt = new Date().toISOString(); cur.acts[k].doneBy = String(m.by || '').slice(0, 40); put_(sh, row, cur); }
      return out_({ ok: true, rec: cur });
    }
    if (m.op === 'void') {
      if (!String(m.reason || '').trim()) return out_({ ok: false, error: 'reason' });
      if (cur.status !== 'void') { cur.status = 'void'; cur.voidReason = String(m.reason).slice(0, 300); cur.voidedAt = new Date().toISOString(); cur.voidedBy = String(m.by || '').slice(0, 40); put_(sh, row, cur); }
      return out_({ ok: true, rec: cur });
    }
    return out_({ ok: false, error: 'op' });
  } catch (x) { return out_({ ok: false, error: String(x && x.message || x) }); }
  finally { lock.releaseLock(); }
}
