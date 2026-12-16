/**
 * Site Control Centre: MRSEC staff annotation store (15/12/2026, Michael: "It should be stored on google sheet").
 * Bound to the Google Sheet "MRSEC Annotations (Site CC)" (1LDxFuYPFxbyEOT4YeSbymoak05kd2-oBK6ACMn_eLE8), tab "Annotations".
 * The SPH tab of every Site CC POSTs one annotation here when it is saved (one row per annotation) and
 * GETs ?site=M18&key=... to show the results on any device. Deploy: Web app, Execute as Me, Who has access Anyone.
 * The /exec URL and the key live in site_cc/src.html (ANN_URL, ANN_KEY).
 * 16/12/2026 (Michael: editing after complete, every 100% cross checked by an AM): an edit arrives as a new row with sup = the
 * id it replaces (the old row gets "Replaced by" and stays on the sheet); {type:'chk', ref} writes the AM's cross check on a row.
 */
var KEY = 'c65cc385fced108d98b77c4b462bbc1e';
var TAB = 'Annotations';
var HEAD = ['Saved at (UK)', 'Site', 'Team member', 'Date', 'Annotated by', 'Score %', 'Points', 'Out of', 'Result', 'Automatic red', 'Missed checkpoints', 'Staff voice']
  .concat([1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20].map(function (i) { return 'CP' + i; })).concat(['ID', 'Raw']);
var EXTRA = ['Edit of', 'Replaced by', '100 club checked by', 'Checked on'];
var C_ID = HEAD.length - 1, C_RAW = HEAD.length, C_EDIT = HEAD.length + 1, C_REP = HEAD.length + 2, C_CKBY = HEAD.length + 3, C_CKON = HEAD.length + 4;   // 1 based columns

function out_(o) { return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON); }
function txt_(s, n) { s = String(s == null ? '' : s).slice(0, n || 200); return /^[=+\-@]/.test(s) ? "'" + s : s; }
function day_(v) { return v instanceof Date ? Utilities.formatDate(v, 'Europe/London', 'yyyy-MM-dd') : String(v || ''); }
function sheet_() {
  var ss = SpreadsheetApp.getActiveSpreadsheet(), sh = ss.getSheetByName(TAB) || ss.insertSheet(TAB);
  if (sh.getLastRow() === 0) { sh.appendRow(HEAD); sh.setFrozenRows(1); sh.getRange(1, 1, 1, HEAD.length).setFontWeight('bold'); }
  if (sh.getMaxColumns() < C_CKON) sh.insertColumnsAfter(sh.getMaxColumns(), C_CKON - sh.getMaxColumns());
  if (!sh.getRange(1, C_EDIT).getValue()) sh.getRange(1, C_EDIT, 1, EXTRA.length).setValues([EXTRA]).setFontWeight('bold');
  return sh;
}
function rowOf_(sh, id) {
  var n = sh.getLastRow(); if (n < 2) return 0;
  var ids = sh.getRange(2, C_ID, n - 1, 1).getValues();
  for (var i = 0; i < ids.length; i++) if (String(ids[i][0]) === id) return i + 2;
  return 0;
}

function doGet(e) {
  var p = (e && e.parameter) || {};
  if (p.key !== KEY) return out_({ ok: false, error: 'key' });
  var site = String(p.site || '').toUpperCase(), sh = sheet_(), n = sh.getLastRow(), rows = [];
  if (n > 1) {
    var v = sh.getRange(2, 1, n - 1, C_CKON).getValues();
    for (var i = 0; i < v.length; i++) {
      if (site && String(v[i][1]).toUpperCase() !== site) continue;
      try {
        var o = JSON.parse(v[i][C_RAW - 1]);
        if (v[i][C_REP - 1]) o.rep = String(v[i][C_REP - 1]);
        if (v[i][C_CKBY - 1]) o.ck = { by: String(v[i][C_CKBY - 1]), on: day_(v[i][C_CKON - 1]) };
        rows.push(o);
      } catch (x) {}
    }
  }
  return out_({ ok: true, rows: rows });
}

function doPost(e) {
  var r;
  try { r = JSON.parse(e.postData.contents); } catch (x) { return out_({ ok: false, error: 'json' }); }
  if (!r || r.key !== KEY) return out_({ ok: false, error: 'key' });
  delete r.key;
  var lock = LockService.getScriptLock(); lock.waitLock(20000);
  try {
    var sh = sheet_();
    if (r.type === 'chk') {      // the AM's cross check of a 100%
      if (!r.ref || !r.by || !/^\d{4}-\d\d-\d\d$/.test(String(r.on || ''))) return out_({ ok: false, error: 'check' });
      var cr = rowOf_(sh, String(r.ref).slice(0, 80));
      if (!cr) return out_({ ok: false, error: 'ref' });
      if (Number(sh.getRange(cr, 6).getValue()) !== 100) return out_({ ok: false, error: 'not 100' });
      if (!sh.getRange(cr, C_CKBY).getValue()) sh.getRange(cr, C_CKBY, 1, 2).setValues([[txt_(r.by, 80), "'" + r.on]]);
      return out_({ ok: true });
    }
    if (!/^[A-Z0-9]{2,5}$/.test(String(r.site || '')) || !r.n || !/^\d{4}-\d\d-\d\d$/.test(String(r.date || '')) || typeof r.pct !== 'number' || !r.id) return out_({ ok: false, error: 'record' });
    var id = String(r.id).slice(0, 80);
    if (rowOf_(sh, id)) return out_({ ok: true, dup: true });
    var a = r.a || {}, cps = [];
    for (var c = 1; c <= 20; c++) cps.push(a[c] === 'y' ? 'Y' : a[c] === 'n' ? 'N' : a[c] === 'na' ? 'N/A' : '');
    delete r.ck; delete r.rep;      // only this script sets them
    var raw = JSON.stringify(r);
    if (raw.length > 6000) return out_({ ok: false, error: 'size' });
    var sup = r.sup ? String(r.sup).slice(0, 80) : '';
    sh.appendRow([Utilities.formatDate(new Date(), 'Europe/London', 'dd/MM/yyyy HH:mm'), r.site, txt_(r.n, 80), r.date, txt_(r.by, 80), r.pct, Number(r.got) || 0, Number(r.tot) || 0,
      r.band === 'g' ? 'Green' : r.band === 'a' ? 'Amber' : 'Red', r.auto ? 'Yes' : '', (r.missed || []).join(', '), txt_(r.voice, 2000)].concat(cps).concat([id, raw, sup, '', '', '']));
    if (sup) { var sr = rowOf_(sh, sup); if (sr && !sh.getRange(sr, C_REP).getValue()) sh.getRange(sr, C_REP).setValue(id); }
    return out_({ ok: true });
  } finally { lock.releaseLock(); }
}
