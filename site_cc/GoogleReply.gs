/**
 * Site Control Centre: Google review reply web app (13/10/2026).
 * A GM writes a reply on the "Needs a reply" card; the page POSTs here; this script posts the reply
 * to Google through the Business Profile API as Michael (the script owner), so no GM needs Google access.
 *
 * Setup (once), in Michael's Google account:
 *  1. script.new, paste this file. Project Settings: tick "Show appsscript.json", set the manifest to:
 *       {"timeZone":"Europe/London","exceptionLogging":"STACKDRIVER","runtimeVersion":"V8",
 *        "oauthScopes":["https://www.googleapis.com/auth/business.manage","https://www.googleapis.com/auth/script.external_request"]}
 *  2. Project Settings, Google Cloud Platform project: change project, number 735643875179 (maki-reviews,
 *     the project that already holds the Business Profile API approval).
 *  3. Run doGet once from the editor to grant the scopes.
 *  4. Deploy, New deployment, Web app: Execute as Me, Who has access Anyone. Put the /exec URL in
 *     site_cc/sites.json sources.google_reply.webapp.
 *
 * Guard rails: only reviews the page sends with both reviewId and locationId; reply 1 to 4000 characters;
 * dashes replaced with commas (house style); one reply at a time (script lock). The account that owns a
 * location is looked up once and cached in Script Properties.
 */
var V4 = 'https://mybusiness.googleapis.com/v4';
var ACC = 'https://mybusinessaccountmanagement.googleapis.com/v1/accounts';

function out_(o) { return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON); }

function call_(method, url, body) {
  var opt = { method: method, muteHttpExceptions: true, contentType: 'application/json',
              headers: { Authorization: 'Bearer ' + ScriptApp.getOAuthToken(), Accept: 'application/json' } };
  if (body) opt.payload = JSON.stringify(body);
  var r = UrlFetchApp.fetch(url, opt);
  var txt = r.getContentText() || '{}', j;
  try { j = JSON.parse(txt); } catch (e) { j = { raw: txt }; }
  return { code: r.getResponseCode(), body: j };
}

function clean_(s, n) { return String(s == null ? '' : s).replace(/[–—]/g, ', ').replace(/\s+\n/g, '\n').trim().slice(0, n || 4000); }

/* Which account owns this location? Cached per locationId. */
function accountFor_(loc) {
  var props = PropertiesService.getScriptProperties(), key = 'acc:' + loc, hit = props.getProperty(key);
  if (hit) return hit;
  var r = call_('get', ACC + '?pageSize=20');
  if (r.code >= 300) throw new Error('accounts list ' + r.code + ': ' + JSON.stringify(r.body).slice(0, 200));
  var accounts = r.body.accounts || [];
  for (var i = 0; i < accounts.length; i++) {
    var a = accounts[i].name;
    var probe = call_('get', V4 + '/' + a + '/' + loc + '/reviews?pageSize=1');
    if (probe.code < 300) { props.setProperty(key, a); return a; }
  }
  throw new Error('no account owns ' + loc);
}

/* 10/12/2026 (Michael): shared key. Site CC pages send k with every call. Until ENFORCE_FROM a call without the right key
 * is still served but counted (Script Properties KEYLESS_N and KEYLESS_LAST); after it, it is refused.
 * Script Property SITE_CC_ENFORCE = '0' switches the check off again, '1' switches it on at once.
 * A key inside a public page is a speed bump, not a lock: the real lock is the intranet login. */
var SITE_CC_KEY = '9a52ca85bd8df361d0510de398c875af262d2047';
var ENFORCE_FROM = '2026-12-11T00:00:00Z';
var NOKEY = 'This page is out of date. Refresh the page and try again.';
function keyOk_(k, what) {
  if (String(k || '') === SITE_CC_KEY) return true;
  var p = PropertiesService.getScriptProperties(), f = p.getProperty('SITE_CC_ENFORCE');
  try { p.setProperty('KEYLESS_N', String((parseInt(p.getProperty('KEYLESS_N'), 10) || 0) + 1));
        p.setProperty('KEYLESS_LAST', new Date().toISOString() + ' ' + String(what || '').slice(0, 60)); } catch (x) {}
  if (f === '0') return true;
  if (f === '1') return false;
  return new Date() < new Date(ENFORCE_FROM);
}

/* Guard rails (10/12/2026): at most DAILY_CAP replies a day through this door, and never over an existing reply. */
var DAILY_CAP = 40;
function capOk_() {
  var p = PropertiesService.getScriptProperties(), k = 'N:' + new Date().toISOString().slice(0, 10), n = parseInt(p.getProperty(k), 10) || 0;
  if (n >= DAILY_CAP) return false;
  p.setProperty(k, String(n + 1)); return true;
}

function doGet() { return out_({ ok: true, service: 'Site CC Google reply' }); }

function doPost(e) {
  var lock = LockService.getScriptLock();
  try {
    lock.waitLock(20000);
    var m = JSON.parse((e && e.postData && e.postData.contents) || '{}');
    if (m.op !== 'reply') return out_({ ok: false, error: 'unknown op' });
    if (!keyOk_(m.k, 'POST reply ' + m.site)) return out_({ ok: false, error: NOKEY });
    var rid = String(m.rid || ''), loc = String(m.loc || '');
    if (!/^[A-Za-z0-9_\-]{10,}$/.test(rid) || !/^locations\/\d+$/.test(loc)) return out_({ ok: false, error: 'bad review reference' });
    var text = clean_(m.text);
    if (text.length < 1) return out_({ ok: false, error: 'empty reply' });
    var acc = accountFor_(loc), name = acc + '/' + loc + '/reviews/' + rid;
    var chk = call_('get', V4 + '/' + name);
    if (chk.code >= 300) return out_({ ok: false, error: 'review not found (' + chk.code + ')' });
    if (chk.body && chk.body.reviewReply && chk.body.reviewReply.comment) return out_({ ok: false, error: 'this review already has a reply on Google' });
    if (!capOk_()) return out_({ ok: false, error: 'daily reply limit reached, tell Michael' });
    var r = call_('put', V4 + '/' + name + '/reply', { comment: text });
    if (r.code >= 300) return out_({ ok: false, error: 'Google ' + r.code + ': ' + ((r.body.error && r.body.error.message) || '').slice(0, 200) });
    return out_({ ok: true, rid: rid, at: new Date().toISOString().slice(0, 10), by: clean_(m.by, 40), site: clean_(m.site, 10) });
  } catch (err) {
    return out_({ ok: false, error: String(err && err.message || err).slice(0, 200) });
  } finally {
    try { lock.releaseLock(); } catch (e2) {}
  }
}
