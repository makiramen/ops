/**
 * Ops Live Door (29/12/2026, Michael: Live and League must keep working once makiramen/ops is private).
 * The Site CC live tracker (GitHub job live-tracker.yml) posts each site's live file and league.json here after every pull.
 * The site pages read them from here instead of the branch live-data, which has no open door once ops is private.
 * Stores text only, in this script's own properties (gzip, in pieces) with a cache in front. No Drive, no Sheets, no mail: it needs no permissions.
 * Deploy: Web app, execute as me, access: anyone. Read: GET ?k=READ_KEY&f=M10 (or league, or _status). Write: POST {key, files:{name:text}}.
 */
var KP_ = PropertiesService.getScriptProperties();
var READ_KEY = KP_.getProperty('K_READ') || '-';
var WRITE_KEY = KP_.getProperty('K_WRITE') || '-';
/** Run once from the editor: makes the two keys and shows them in the log. Running it again shows the same keys. */
function setup() {
  if (!KP_.getProperty('K_READ')) KP_.setProperty('K_READ', Utilities.getUuid().replace(/-/g, ''));
  if (!KP_.getProperty('K_WRITE')) KP_.setProperty('K_WRITE', (Utilities.getUuid() + Utilities.getUuid()).replace(/-/g, ''));
  Logger.log('READ ' + KP_.getProperty('K_READ')); Logger.log('WRITE ' + KP_.getProperty('K_WRITE'));
}
var NAMES = ['M1','M3','M6','M7','M8','IKI2','M12','M13','M15','M9','M10','M11','M14','M16','M17','M18','M19','M20','M21','league'];
var PIECE = 8000;
function out_(text) { return ContentService.createTextOutput(text).setMimeType(ContentService.MimeType.JSON); }
function err_(m) { return out_(JSON.stringify({ ok: false, error: m })); }
function put_(name, text) {
  var z = Utilities.base64Encode(Utilities.gzip(Utilities.newBlob(text, 'application/json')).getBytes());
  var P = PropertiesService.getScriptProperties(), n = Math.ceil(z.length / PIECE), old = +(P.getProperty('n_' + name) || 0), o = {};
  for (var i = 0; i < n; i++) o['d_' + name + '_' + i] = z.substr(i * PIECE, PIECE);
  o['n_' + name] = String(n); o['t_' + name] = new Date().toISOString();
  P.setProperties(o, false);
  for (var j = n; j < old; j++) P.deleteProperty('d_' + name + '_' + j);
  try { if (text.length < 95000) CacheService.getScriptCache().put('f_' + name, text, 21600); else CacheService.getScriptCache().remove('f_' + name); } catch (e) {}
}
function get_(name) {
  var C = CacheService.getScriptCache(), hit = null;
  try { hit = C.get('f_' + name); } catch (e) {}
  if (hit) return hit;
  var P = PropertiesService.getScriptProperties().getProperties(), n = +(P['n_' + name] || 0);
  if (!n) return null;
  var z = '';
  for (var i = 0; i < n; i++) z += (P['d_' + name + '_' + i] || '');
  var text = Utilities.ungzip(Utilities.newBlob(Utilities.base64Decode(z), 'application/x-gzip')).getDataAsString();
  try { if (text.length < 95000) C.put('f_' + name, text, 21600); } catch (e) {}
  return text;
}
function doGet(e) {
  var p = (e && e.parameter) || {};
  if (READ_KEY === '-' || p.k !== READ_KEY) return err_('key');
  if (p.f === '_status') {
    var P = PropertiesService.getScriptProperties().getProperties(), s = {};
    NAMES.forEach(function (n) { if (P['t_' + n]) s[n] = P['t_' + n]; });
    return out_(JSON.stringify({ ok: true, files: s }));
  }
  if (NAMES.indexOf(p.f) < 0) return err_('name');
  try { var t = get_(p.f); return t ? out_(t) : err_('empty'); } catch (x) { return err_('read'); }
}
function doPost(e) {
  var m = null;
  try { m = JSON.parse(e.postData.contents); } catch (x) {}
  if (!m || WRITE_KEY === '-' || m.key !== WRITE_KEY) return err_('key');
  var done = [], bad = [], lock = LockService.getScriptLock();
  try { lock.waitLock(20000); } catch (x) { return err_('busy'); }
  try {
    Object.keys(m.files || {}).forEach(function (n) {
      var t = m.files[n];
      if (NAMES.indexOf(n) < 0 || typeof t !== 'string' || t.length > 400000) { bad.push(n); return; }
      try { JSON.parse(t); put_(n, t); done.push(n); } catch (x) { bad.push(n); }
    });
  } finally { lock.releaseLock(); }
  return out_(JSON.stringify({ ok: true, saved: done.length, refused: bad }));
}
