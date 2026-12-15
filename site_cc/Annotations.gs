/**
 * Site Control Centre: MRSEC staff annotation store (15/12/2026, Michael: "It should be stored on google sheet").
 * Bound to the Google Sheet "MRSEC Annotations (Site CC)" (1LDxFuYPFxbyEOT4YeSbymoak05kd2-oBK6ACMn_eLE8), tab "Annotations".
 * The SPH tab of every Site CC POSTs one annotation here when the GM saves it (one row per annotation) and
 * GETs ?site=M18&key=... to show the results on any device. Deploy: Web app, Execute as Me, Who has access Anyone.
 * The /exec URL and the key live in site_cc/src.html (ANN_URL, ANN_KEY).
 */
var KEY = 'c65cc385fced108d98b77c4b462bbc1e';
var TAB = 'Annotations';
var HEAD = ['Saved at (UK)', 'Site', 'Team member', 'Date', 'Annotated by', 'Score %', 'Points', 'Out of', 'Result', 'Automatic red', 'Missed checkpoints', 'Staff voice']
  .concat([1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20].map(function (i) { return 'CP' + i; })).concat(['ID', 'Raw']);

function out_(o) { return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON); }
function txt_(s, n) { s = String(s == null ? '' : s).slice(0, n || 200); return /^[=+\-@]/.test(s) ? "'" + s : s; }
function sheet_() {
  var ss = SpreadsheetApp.getActiveSpreadsheet(), sh = ss.getSheetByName(TAB) || ss.insertSheet(TAB);
  if (sh.getLastRow() === 0) { sh.appendRow(HEAD); sh.setFrozenRows(1); sh.getRange(1, 1, 1, HEAD.length).setFontWeight('bold'); }
  return sh;
}

function doGet(e) {
  var p = (e && e.parameter) || {};
  if (p.key !== KEY) return out_({ ok: false, error: 'key' });
  var site = String(p.site || '').toUpperCase(), sh = sheet_(), n = sh.getLastRow(), rows = [];
  if (n > 1) {
    var v = sh.getRange(2, 1, n - 1, HEAD.length).getValues(), iS = 1, iR = HEAD.length - 1;
    for (var i = 0; i < v.length; i++) {
      if (site && String(v[i][iS]).toUpperCase() !== site) continue;
      try { rows.push(JSON.parse(v[i][iR])); } catch (x) {}
    }
  }
  return out_({ ok: true, rows: rows });
}

function doPost(e) {
  var r;
  try { r = JSON.parse(e.postData.contents); } catch (x) { return out_({ ok: false, error: 'json' }); }
  if (!r || r.key !== KEY) return out_({ ok: false, error: 'key' });
  delete r.key;
  if (!/^[A-Z0-9]{2,5}$/.test(String(r.site || '')) || !r.n || !/^\d{4}-\d\d-\d\d$/.test(String(r.date || '')) || typeof r.pct !== 'number' || !r.id) return out_({ ok: false, error: 'record' });
  var lock = LockService.getScriptLock(); lock.waitLock(20000);
  try {
    var sh = sheet_(), n = sh.getLastRow(), id = String(r.id).slice(0, 80);
    if (n > 1) {
      var ids = sh.getRange(2, HEAD.length - 1, n - 1, 1).getValues();
      for (var i = 0; i < ids.length; i++) if (String(ids[i][0]) === id) return out_({ ok: true, dup: true });
    }
    var a = r.a || {}, cps = [];
    for (var c = 1; c <= 20; c++) cps.push(a[c] === 'y' ? 'Y' : a[c] === 'n' ? 'N' : a[c] === 'na' ? 'N/A' : '');
    var raw = JSON.stringify(r);
    if (raw.length > 6000) return out_({ ok: false, error: 'size' });
    sh.appendRow([Utilities.formatDate(new Date(), 'Europe/London', 'dd/MM/yyyy HH:mm'), r.site, txt_(r.n, 80), r.date, txt_(r.by, 80), r.pct, Number(r.got) || 0, Number(r.tot) || 0,
      r.band === 'g' ? 'Green' : r.band === 'a' ? 'Amber' : 'Red', r.auto ? 'Yes' : '', (r.missed || []).join(', '), txt_(r.voice, 2000)].concat(cps).concat([id, raw]));
    return out_({ ok: true });
  } finally { lock.releaseLock(); }
}
