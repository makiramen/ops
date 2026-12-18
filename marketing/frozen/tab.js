/* Frozen ramen tab of the Marketing Hub (18 Dec 2026, Michael). Private: the data is encrypted in data.enc.json and
   static.enc.json and only opens with the tab password (key.enc.json holds the key, locked by that password).
   The layout is tab.html, the design approved on the canvas, filled by a small template engine below. Everything on the
   page comes from build_frozen.py, which the "Frozen ramen feeds" workflow runs at 05:40 and 12:10 UK each day.
   Rendered inside a shadow root, so none of the Hub's CSS reaches it and none of its CSS leaks out. */
(function () {
  'use strict';
  var BASE = 'frozen/';
  var D = null, ST = null, TPL = null, root = null, handlers = [];
  var st = { tab: 'overview', period: 'lw', dd: false, openB: null, wk: null, dmF: 'all', tf: 'open', pj: 'rtg', adx: null };
  var MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

  // ---------- unlock ----------
  function b64(s) { var b = atob(s), u = new Uint8Array(b.length); for (var i = 0; i < b.length; i++) u[i] = b.charCodeAt(i); return u; }
  async function getJson(f) { var r = await fetch(BASE + f + '?t=' + Date.now(), { cache: 'no-store' }); if (!r.ok) throw new Error(f + ' ' + r.status); return r.json(); }
  async function openSealed(priv, e) {
    var dk = await crypto.subtle.decrypt({ name: 'RSA-OAEP' }, priv, b64(e.k));
    var key = await crypto.subtle.importKey('raw', dk, { name: 'AES-GCM' }, false, ['decrypt']);
    return JSON.parse(new TextDecoder().decode(await crypto.subtle.decrypt({ name: 'AES-GCM', iv: b64(e.iv) }, key, b64(e.ct))));
  }
  async function unlock(pw) {
    var k = await getJson('key.enc.json');
    var base = await crypto.subtle.importKey('raw', new TextEncoder().encode(pw), 'PBKDF2', false, ['deriveKey']);
    var wrap = await crypto.subtle.deriveKey({ name: 'PBKDF2', salt: b64(k.salt), iterations: k.iter, hash: 'SHA-256' }, base, { name: 'AES-GCM', length: 256 }, false, ['decrypt']);
    var pk8;
    try { pk8 = await crypto.subtle.decrypt({ name: 'AES-GCM', iv: b64(k.iv) }, wrap, b64(k.ct)); } catch (e) { throw new Error('wrong'); }
    var priv = await crypto.subtle.importKey('pkcs8', pk8, { name: 'RSA-OAEP', hash: 'SHA-256' }, false, ['decrypt']);
    var res = await Promise.all([getJson('data.enc.json').then(function (e) { return openSealed(priv, e); }),
      getJson('static.enc.json').then(function (e) { return openSealed(priv, e); }).catch(function () { return {}; }),
      TPL ? TPL : fetch(BASE + 'tab.html?t=' + Date.now(), { cache: 'no-store' }).then(function (r) { return r.text(); })]);
    D = res[0]; ST = res[1] || {};
    if (typeof res[2] === 'string') TPL = compile(res[2]);
  }
  function savedPw() { try { return sessionStorage.getItem('fz-pw') || localStorage.getItem('fz-pw'); } catch (e) { return null; } }
  function forgetPw() { try { sessionStorage.removeItem('fz-pw'); localStorage.removeItem('fz-pw'); } catch (e) {} }
  function lockScreen(msg) {
    D = null;
    root.innerHTML = '<style>.fz-l{max-width:440px;margin:40px auto;background:#fff;border:1px solid #EBE4DC;border-radius:14px;padding:22px 22px 18px;box-shadow:0 1px 3px rgba(16,24,40,.06);font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Inter,Roboto,sans-serif;color:#0F172A}' +
      '.fz-l h2{margin:0 0 4px;font-family:"Zilla Slab",Georgia,serif;font-size:24px;color:#1A1410}.fz-l p{margin:0 0 14px;font-size:13px;color:#475569;line-height:1.45}' +
      '.fz-l input[type=password]{width:100%;box-sizing:border-box;padding:11px 12px;border:1.5px solid #D6CEC4;border-radius:10px;font-size:15px;font-family:inherit}.fz-l input[type=password]:focus{outline:none;border-color:#E94E1B}' +
      '.fz-l button{margin-top:12px;width:100%;padding:11px;border:0;border-radius:10px;background:#E94E1B;color:#fff;font-size:15px;font-weight:700;cursor:pointer;font-family:inherit}.fz-l button:disabled{opacity:.6}' +
      '.fz-l label{display:flex;gap:8px;align-items:center;font-size:12px;color:#334155;margin-top:10px}.fz-m{font-size:12px;color:#B91C1C;margin-top:10px;min-height:16px}</style>' +
      '<form class="fz-l" autocomplete="off"><h2>Frozen ramen</h2><p>This tab is private. Sales, costs, profit and stock for Maki at Home open with the tab password.</p>' +
      '<input type="password" placeholder="Password" aria-label="Frozen ramen tab password"><label><input type="checkbox"> Keep this device unlocked</label>' +
      '<button type="submit">Unlock</button><div class="fz-m">' + (msg || '') + '</div></form>';
    var f = root.querySelector('form');
    f.addEventListener('submit', async function (e) {
      e.preventDefault();
      var pw = f.querySelector('input[type=password]').value, keep = f.querySelector('input[type=checkbox]').checked, m = f.querySelector('.fz-m'), bt = f.querySelector('button');
      if (!pw) return;
      bt.disabled = true; m.style.color = '#475569'; m.textContent = 'Opening…';
      try {
        await unlock(pw);
        try { sessionStorage.setItem('fz-pw', pw); if (keep) localStorage.setItem('fz-pw', pw); } catch (x) {}
        render();
      } catch (err) {
        bt.disabled = false; m.style.color = '#B91C1C';
        m.textContent = err.message === 'wrong' ? 'Wrong password.' : 'Could not load the tab (' + err.message + '). Try again.';
      }
    });
  }

  // ---------- template engine: {{path}}, {{{raw}}}, <sc-for list as>, <sc-if value> ----------
  function compile(t) {
    var re = /<sc-for list="\{\{([^}]+)\}\}" as="(\w+)">|<\/sc-for>|<sc-if value="\{\{([^}]+)\}\}">|<\/sc-if>|\{\{\{([^}]+)\}\}\}|\{\{([^}]+)\}\}/g;
    var top = [], stack = [top], last = 0, m;
    while ((m = re.exec(t))) {
      var cur = stack[stack.length - 1];
      if (m.index > last) cur.push(t.slice(last, m.index));
      last = re.lastIndex;
      if (m[1]) { var n = { f: m[1].trim(), as: m[2], c: [] }; cur.push(n); stack.push(n.c); }
      else if (m[3]) { var n2 = { i: m[3].trim(), c: [] }; cur.push(n2); stack.push(n2.c); }
      else if (m[4]) cur.push({ r: m[4].trim() });
      else if (m[5]) cur.push({ v: m[5].trim() });
      else stack.pop();
    }
    if (last < t.length) top.push(t.slice(last));
    return top;
  }
  function look(path, scopes) {
    var p = path.split('.'), o;
    for (var i = scopes.length - 1; i >= 0; i--) if (scopes[i] != null && Object.prototype.hasOwnProperty.call(scopes[i], p[0])) { o = scopes[i][p[0]]; break; }
    for (var j = 1; j < p.length && o != null; j++) o = o[p[j]];
    return o;
  }
  function esc(s) { return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;'); }
  function draw(nodes, scopes, out) {
    for (var i = 0; i < nodes.length; i++) {
      var n = nodes[i];
      if (typeof n === 'string') { out.push(n); continue; }
      if (n.v) { var v = look(n.v, scopes); if (typeof v === 'function') { handlers.push(v); out.push(handlers.length - 1); } else if (v != null) out.push(esc(v)); }
      else if (n.r) { var r = look(n.r, scopes); if (r != null) out.push(r); }
      else if (n.i) { if (look(n.i, scopes)) draw(n.c, scopes, out); }
      else if (n.f) {
        var l = look(n.f, scopes) || [];
        for (var k = 0; k < l.length; k++) { var s = {}; s[n.as] = l[k]; scopes.push(s); draw(n.c, scopes, out); scopes.pop(); }
      }
    }
  }

  // ---------- charts ----------
  function gbp(x) { return (x < 0 ? '-£' : '£') + Math.abs(Math.round(x)).toLocaleString('en-GB'); }
  function nice(max) {
    if (max <= 0) return { top: 100, step: 25 };
    var steps = [10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000, 2500, 5000, 10000, 20000, 25000, 50000];
    for (var i = 0; i < steps.length; i++) if (max / steps[i] <= 4.2) return { top: Math.ceil(max / steps[i]) * steps[i], step: steps[i] };
    return { top: max, step: max / 4 };
  }
  function grid(sc, pre) {
    var s = '';
    for (var v = 0; v <= sc.top + 0.01; v += sc.step) {
      var y = (240 - v / sc.top * 200).toFixed(1);
      s += '<line x1="46" x2="886" y1="' + y + '" y2="' + y + '" stroke="#F1ECE6" stroke-width="1"></line><text x="38" y="' + (+y + 4) + '" text-anchor="end" font-size="11" fill="#64748B">' + (pre ? (sc.top >= 10000 ? '£' + (v / 1000) + 'k' : gbp(v)) : Math.round(v).toLocaleString('en-GB')) + '</text>';
    }
    return s;
  }
  function pctTxt(c, p) { if (!p || p <= 0 || c == null) return null; var x = (c - p) / p * 100; return { t: (x > 0.5 ? '+' : '') + x.toFixed(0) + '%', c: Math.abs(x) < 0.5 ? '#4B5563' : (x > 0 ? '#15803D' : '#B91C1C') }; }
  function line(xs, ys, vals, sc, attr) {
    var d = '', pen = false;
    for (var i = 0; i < vals.length; i++) { if (vals[i] == null) { pen = false; continue; } d += (pen ? ' L' : 'M') + xs[i].toFixed(1) + ' ' + (240 - vals[i] / sc.top * 200).toFixed(1); pen = true; }
    return d ? '<path d="' + d + '" fill="none" ' + attr + '></path>' : '';
  }
  function dailyChart(c) {
    var n = c.keys.length, slot = 840 / n, xs = c.keys.map(function (k, i) { return 46 + (i + 0.5) * slot; });
    var all = c.on.concat(c.prev || [], c.ads).filter(function (v) { return v != null; });
    var sc = nice(Math.max.apply(null, all.concat([1])) * 1.12), small = n <= 7;
    var s = '<svg viewBox="0 0 900 284" role="img" aria-label="Online frozen sales by day with ad spend" style="width: 100%; height: auto; display: block">' + grid(sc, true);
    if (c.prev) s += line(xs, null, c.prev, sc, 'stroke="#F2A77F" stroke-width="2" stroke-linejoin="round" stroke-dasharray="2 4"');
    s += line(xs, null, c.ads, sc, 'stroke="#1E293B" stroke-width="2" stroke-linejoin="round"');
    s += line(xs, null, c.on, sc, 'stroke="#E94E1B" stroke-width="2.5" stroke-linejoin="round"');
    for (var i = 0; i < n; i++) {
      var show = small || new Date(c.keys[i] + 'T00:00:00Z').getUTCDay() === 1;
      if (show) s += '<text x="' + xs[i].toFixed(1) + '" y="258" text-anchor="middle" font-weight="600" font-size="12" fill="#334155">' + c.labels[i] + '</text>';
      if (!small && show && i) s += '<line x1="' + (xs[i] - slot / 2).toFixed(1) + '" x2="' + (xs[i] - slot / 2).toFixed(1) + '" y1="40" y2="240" stroke="#F1ECE6" stroke-width="1"></line>';
      if (c.on[i] == null) continue;
      var y = 240 - c.on[i] / sc.top * 200;
      s += '<circle cx="' + xs[i].toFixed(1) + '" cy="' + y.toFixed(1) + '" r="' + (small ? 4 : 2.5) + '" fill="#E94E1B"></circle>';
      if (small) {
        s += '<text stroke="#FFFFFF" stroke-width="4" paint-order="stroke" stroke-linejoin="round" x="' + xs[i].toFixed(1) + '" y="' + (y - 11).toFixed(1) + '" text-anchor="middle" font-weight="700" font-size="12" fill="#0F172A">' + gbp(c.on[i]) + '</text>';
        var p = c.prev ? pctTxt(c.on[i], c.prev[i]) : null;
        if (p) s += '<text x="' + xs[i].toFixed(1) + '" y="276" text-anchor="middle" font-weight="700" font-size="12" fill="' + p.c + '">' + p.t + '</text>';
      }
    }
    return { svg: s + '</svg>', xs: xs, slot: slot };
  }
  function barsChart(c) {
    var n = c.keys.length, slot = 840 / Math.max(n, 1), xs = c.keys.map(function (k, i) { return 46 + (i + 0.5) * slot; });
    var tot = c.on.map(function (v, i) { return Math.max(0, v) + Math.max(0, c.re[i]) + Math.max(0, c.b2[i]); });
    var sc = nice(Math.max.apply(null, tot.concat(c.ads, [1])) * 1.12), bw = Math.min(64, slot * 0.56);
    var s = '<svg viewBox="0 0 900 284" role="img" aria-label="Frozen ramen sales by ' + c.unit + ' and channel with ad spend" style="width: 100%; height: auto; display: block">' + grid(sc, true);
    var cols = [['on', '#E94E1B'], ['re', '#1E293B'], ['b2', '#F7B58F']];
    for (var i = 0; i < n; i++) {
      var y = 240;
      for (var j = 0; j < 3; j++) {
        var v = Math.max(0, c[cols[j][0]][i]), h = v / sc.top * 200;
        if (h > 0.2) { y -= h; s += '<rect x="' + (xs[i] - bw / 2).toFixed(1) + '" y="' + y.toFixed(1) + '" width="' + bw.toFixed(1) + '" height="' + h.toFixed(1) + '" fill="' + cols[j][1] + '"' + (j === 2 || !Math.max(0, c[cols[Math.min(j + 1, 2)][0]][i]) ? ' rx="2"' : '') + '></rect>'; }
      }
      s += '<text x="' + xs[i].toFixed(1) + '" y="258" text-anchor="middle" font-weight="600" font-size="' + (n > 10 ? 11 : 12) + '" fill="#334155">' + c.labels[i] + '</text>';
      if (n <= 14) {
        s += '<text x="' + xs[i].toFixed(1) + '" y="' + (y - 6).toFixed(1) + '" text-anchor="middle" font-weight="700" font-size="11" fill="#0F172A">' + gbp(tot[i]) + '</text>';
        var p = i ? pctTxt(tot[i], tot[i - 1]) : null;
        if (p) s += '<text x="' + xs[i].toFixed(1) + '" y="276" text-anchor="middle" font-weight="700" font-size="' + (n > 10 ? 11 : 12) + '" fill="' + p.c + '">' + p.t + '</text>';
      }
    }
    s += line(xs, null, c.ads, sc, 'stroke="#0E7490" stroke-width="2" stroke-linejoin="round" stroke-dasharray="5 3"');
    return { svg: s + '</svg>', xs: xs, slot: slot };
  }
  function stockChart(s) {
    var f = s.factory || [], n = f.length; if (!n) return '';
    var top = nice(Math.max.apply(null, f.map(function (x) { return x.v; }).concat([s.target || 0, 1])) * 1.1), slot = 840 / n, bw = Math.min(46, slot * 0.6);
    var o = '<svg viewBox="0 0 900 220" role="img" aria-label="Factory stock by week" style="width: 100%; height: auto; display: block">';
    for (var v = 0; v <= top.top + 0.01; v += top.step) { var y = (180 - v / top.top * 150).toFixed(1); o += '<line x1="46" x2="886" y1="' + y + '" y2="' + y + '" stroke="#F1ECE6" stroke-width="1"></line><text x="38" y="' + (+y + 4) + '" text-anchor="end" font-size="11" fill="#64748B">' + Math.round(v).toLocaleString('en-GB') + '</text>'; }
    f.forEach(function (x, i) {
      var cx = 46 + (i + 0.5) * slot, h = x.v / top.top * 150;
      o += '<rect x="' + (cx - bw / 2).toFixed(1) + '" y="' + (180 - h).toFixed(1) + '" width="' + bw.toFixed(1) + '" height="' + h.toFixed(1) + '" rx="2" fill="' + (s.target && x.v < s.target ? '#F2A77F' : '#E94E1B') + '"></rect>' +
        '<text x="' + cx.toFixed(1) + '" y="' + (174 - h).toFixed(1) + '" text-anchor="middle" font-weight="700" font-size="11" fill="#0F172A">' + x.v.toLocaleString('en-GB') + '</text>' +
        '<text x="' + cx.toFixed(1) + '" y="198" text-anchor="middle" font-weight="600" font-size="11" fill="#334155">' + x.k + '</text>';
    });
    if (s.target) { var ty = (180 - s.target / top.top * 150).toFixed(1); o += '<line x1="46" x2="886" y1="' + ty + '" y2="' + ty + '" stroke="#1E293B" stroke-width="1.5" stroke-dasharray="6 4"></line>'; }
    return o + '</svg>';
  }

  function adChart(c) {
    var n = c.labels.length, slot = 840 / Math.max(n, 1), xs = c.labels.map(function (k, i) { return 46 + (i + 0.5) * slot; });
    var sc = nice(Math.max.apply(null, c.spend.concat(c.on, c.meta, [1])) * 1.12), bw = Math.min(46, slot * 0.5), every = Math.ceil(n / 14);
    var s = '<svg viewBox="0 0 900 284" role="img" aria-label="Ad spend against online sales" style="width: 100%; height: auto; display: block">' + grid(sc, true);
    for (var i = 0; i < n; i++) {
      var h = c.spend[i] / sc.top * 200;
      if (h > 0.2) s += '<rect x="' + (xs[i] - bw / 2).toFixed(1) + '" y="' + (240 - h).toFixed(1) + '" width="' + bw.toFixed(1) + '" height="' + h.toFixed(1) + '" rx="2" fill="#1E293B"></rect>';
      if (i % every === 0) s += '<text x="' + xs[i].toFixed(1) + '" y="258" text-anchor="middle" font-weight="600" font-size="' + (n > 10 ? 11 : 12) + '" fill="#334155">' + c.labels[i] + '</text>';
      if (n <= 14 && c.spend[i] > 0) s += '<text x="' + xs[i].toFixed(1) + '" y="276" text-anchor="middle" font-weight="700" font-size="11" fill="#1E293B">' + gbp(c.spend[i]) + '</text>';
    }
    s += line(xs, null, c.meta, sc, 'stroke="#0E7490" stroke-width="2" stroke-linejoin="round" stroke-dasharray="5 3"');
    s += line(xs, null, c.on, sc, 'stroke="#E94E1B" stroke-width="2.5" stroke-linejoin="round"');
    if (n <= 31) for (var j = 0; j < n; j++) s += '<circle cx="' + xs[j].toFixed(1) + '" cy="' + (240 - c.on[j] / sc.top * 200).toFixed(1) + '" r="' + (n <= 7 ? 4 : 2.5) + '" fill="#E94E1B"></circle>';
    return { svg: s + '</svg>', xs: xs, slot: slot };
  }

  // ---------- events on the chart ----------
  function dlabel(iso) { var p = iso.split('-'); return (+p[2]) + ' ' + MON[+p[1] - 1]; }
  function allEvents() { return (D.events || []).concat(ST.events || []).slice().sort(function (a, b) { return a.d < b.d ? -1 : a.d > b.d ? 1 : 0; }); }
  function binOf(c, d) {
    if (c.kind === 'daily') return c.keys.indexOf(d);
    if (c.unit === 'month') return c.keys.indexOf(d.slice(0, 7));
    for (var i = c.keys.length - 1; i >= 0; i--) if (d >= c.keys[i]) {
      if (i < c.keys.length - 1) return i;
      var e = new Date(c.keys[i] + 'T00:00:00Z'); e.setUTCDate(e.getUTCDate() + 7);
      return d < e.toISOString().slice(0, 10) ? i : -1;
    }
    return -1;
  }

  // ---------- the page ----------
  function set(o) { for (var k in o) st[k] = o[k]; render(); }
  function vals() {
    var d = D.v[st.period] || D.v[D.views[0]], period = d.k, tab = st.tab;
    var S = D.tasks, stock = D.stock || {};
    var overdue = S.has && S.proj.rtg ? S.proj.rtg.stats.overdue : '';
    var tabDefs = [['overview', 'Overview', ''], ['analysis', 'Analysis', ''], ['products', 'Products', ''], ['splits', 'Sales splits', ''], ['map', 'Demographics', ''], ['stock', 'Stock', stock.badge || ''], ['profit', 'Profitability', ''], ['tasks', 'Tasks', overdue]];
    var tabs = tabDefs.map(function (t) { return { label: t[1], badge: t[2], hasBadge: t[2] !== '' && t[2] !== '0', sel: tab === t[0] ? 'true' : 'false', bg: tab === t[0] ? '#FFEDE3' : 'transparent', weight: 600, fg: tab === t[0] ? '#B8390F' : '#334155', pick: function () { set({ tab: t[0], dd: false, adx: null }); } }; });
    var pill = D.pills.filter(function (p) { return p.k === period; })[0];
    var periods = D.pills.map(function (p) { return { label: p.label, sub: p.sub, sel: period === p.k ? 'true' : 'false', weight: period === p.k ? 700 : 500, bg: period === p.k ? '#FFEDE3' : '#FFFFFF', fg: period === p.k ? '#B8390F' : '#1F2937', pick: function () { set({ period: p.k, openB: null, wk: null, dd: false }); } }; });

    // chart
    var c = d.chart, ch = c.kind === 'daily' ? dailyChart(c) : barsChart(c), unit = c.kind === 'daily' ? 'day' : c.unit;
    var dayCols = c.keys.map(function (k, i) {
      var tip = c.kind === 'daily'
        ? c.long[i] + (c.on[i] == null ? ': no full day yet' : ': ' + gbp(c.on[i]) + ' online' + (c.prev && c.prev[i] != null ? ', ' + gbp(c.prev[i]) + ' ' + (c.keys.length <= 7 ? 'the week before' : '4 weeks before') : '') + ', ads ' + gbp(c.ads[i] || 0))
        : c.long[i] + ': ' + gbp(c.on[i]) + ' online, ' + gbp(c.re[i]) + ' restaurants, ' + gbp(c.b2[i]) + ' B2B, ads ' + gbp(c.ads[i]);
      return { tip: tip, l: ((ch.xs[i] - ch.slot / 2) / 9).toFixed(2) + '%', w: (ch.slot / 9).toFixed(2) + '%', bg: 'transparent' };
    });
    var bins = {}, order = [];
    allEvents().forEach(function (e) { var i = binOf(c, e.d); if (i < 0) return; if (!bins[i]) { bins[i] = []; order.push(i); } bins[i].push(e); });
    var pinList = [], pinMarks = [];
    order.forEach(function (i) {
      var ev = bins[i];
      if (c.kind === 'daily') ev.forEach(function (e, j) { var n = String(pinList.length + 1); pinList.push({ n: n, when: dlabel(e.d), text: e.t, bg: '#1A1410', fg: '#FFFFFF', bd: '#1A1410' }); pinMarks.push({ n: n, c: (ch.xs[i] / 9).toFixed(2) + '%', top: (j * 22) + 'px', bg: '#1A1410', fg: '#FFFFFF', bd: '#1A1410' }); });
      else { var n = String(pinList.length + 1); pinList.push({ n: n, when: c.long[i], text: ev.slice(0, 4).map(function (e) { return e.t + ' ' + dlabel(e.d); }).join(', ') + (ev.length > 4 ? ', and ' + (ev.length - 4) + ' more' : ''), bg: '#1A1410', fg: '#FFFFFF', bd: '#1A1410' }); pinMarks.push({ n: n, c: (ch.xs[i] / 9).toFixed(2) + '%', top: '0px', bg: '#1A1410', fg: '#FFFFFF', bd: '#1A1410' }); }
    });

    // profitability
    var pm = D.profit.map[period] || ['wk', null], pv = D.profit.views[pm[0]];
    var wk = st.wk && pv.panels[st.wk] ? st.wk : (pm[1] && pv.panels[pm[1]] ? pm[1] : pv.heads[pv.heads.length - 1].k);
    var P0 = pv.panels[wk];
    var evs = allEvents().filter(function (e) { return e.d >= P0.from && e.d <= P0.to; }).map(function (e) { return dlabel(e.d) + ': ' + e.t; });
    var tint = function (r) { return r.cells.map(function (cc, i) { var o = {}; for (var k in cc) o[k] = cc[k]; o.bg = pv.heads[i].k === wk ? '#FFF3EB' : r.bg; return o; }); };
    var rowsOf = function (rows) { return rows.map(function (r) { var o = {}; for (var k in r) o[k] = r[k]; o.cells = tint(r); o.total = Object.assign({ fs: '13px', c: '#0F172A' }, r.total); return o; }); };
    var pn = Object.assign({}, P0, { hero: { label: 'Profit after ads' }, evText: evs.join(' · '), hasEvents: evs.length > 0 });
    // per ramen: Matt's costing per ramen is private (sealed static file), so these rows are worked out here
    var cost = ST.costing || null, perRows = rowsOf(pv.per), pern = pv.pern || [];
    var g2 = function (x) { return (x < -0.004 ? '-£' : '£') + Math.abs(x).toFixed(2); };
    if (cost) {
      var prof = pern.map(function (x) { return x ? x[0] - cost.food - cost.labour - x[1] - x[2] : null; });
      var mk = function (name, hint, f, bold, delta) {
        return { name: name, hint: hint, fw: bold ? 700 : 500, bg: bold ? '#FAF7F3' : '#FFFFFF', total: { v: '', d: '', dc: '#4B5563', fs: '13px', c: '#0F172A' },
          cells: pern.map(function (x, i) {
            var v = x ? f(i) : null, pvv = i && pern[i - 1] ? f(i - 1) : null, p = delta && v != null && pvv != null && pvv > 0 && Math.abs(v - pvv) > 1e-9 ? pctTxt(v, pvv) : null;
            return { v: v == null ? '' : g2(v), d: p ? p.t : '', dc: p ? p.c : '#4B5563', fs: '13px', c: v != null && v < 0 ? '#B91C1C' : '#0F172A', bg: pv.heads[i].k === wk ? '#FFF3EB' : (bold ? '#FAF7F3' : '#FFFFFF') };
          }) };
      };
      perRows.splice(1, 0, mk('Food cost', "Matt's costing", function () { return cost.food; }, false, false), mk('Labour', "Matt's costing", function () { return cost.labour; }, false, false));
      perRows.push(mk('Profit per ramen', '', function (i) { return prof[i]; }, true, true));
      pn.cards = P0.cards.map(function (cd) {
        if (cd.i == null) return cd;
        var v = prof[cd.i], q = cd.i ? prof[cd.i - 1] : null;
        return Object.assign({}, cd, { value: v == null ? 'No ramens' : g2(v) + (cd.st || ''), sub: (q != null ? 'was ' + g2(q) + '. ' : '') + cd.sub });
      });
    } else pn.cards = P0.cards.filter(function (cd) { return cd.i == null; });
    // targets: set in meetings (private), measured against the tab's own figures
    var T = ST.targets || {}, now = D.now || {}, targets = [];
    var tgt = function (key, name, tv, nowTxt, val) {
      if (!T[key]) return;
      var b = val == null ? { t: 'NO DATA', bg: '#E5E7EB', fg: '#374151' } : val >= T[key].v ? { t: 'HIT', bg: '#DCFCE7', fg: '#166534' } : { t: 'NOT YET', bg: '#FEF3C7', fg: '#92400E' };
      targets.push({ name: name, b: b, target: tv, now: nowTxt, note: T[key].note || '' });
    };
    var n0 = function (x) { return Math.round(x).toLocaleString('en-GB'); };
    if (T.orders_week) tgt('orders_week', 'Online orders a week', n0(T.orders_week.v), n0(now.orders_week || 0) + ' last week', now.orders_week);
    if (T.units_month) tgt('units_month', 'Ramens a month, online and restaurants', n0(T.units_month.v), now.units_month == null ? 'No full month yet' : n0(now.units_month) + ' in ' + now.units_label + '. B2B units are not counted on the sheet', now.units_month);
    if (T.ad_return) tgt('ad_return', 'Return on ads', T.ad_return.v + '×', now.ad_return == null ? 'No Meta data last week' : now.ad_return.toFixed(1) + "× last week, by Meta's count", now.ad_return);
    if (T.conversion) tgt('conversion', 'Shop visits that buy', T.conversion.v + '%', now.conversion == null ? 'No visit data last week' : now.conversion.toFixed(1) + '% last week, whole shop', now.conversion);
    targets.push({ name: 'Profit after ads', b: { t: 'NO TARGET', bg: '#E5E7EB', fg: '#374151' }, target: 'No target', now: now.margin4 ? now.margin4 + ' over the last 4 weeks' : 'No sales', note: 'Not set in any meeting' });

    // the Ad spend page: opened from the Ad spend card (and the Sales per £1 card, on its Return part)
    var ax = d.adx || null, axOn = !!(ax && st.adx), axTab = st.adx || 'ad';
    var cardsX = d.cards.map(function (cd) {
      var k = ax && cd.open ? cd.open : null;
      return Object.assign({}, cd, { click: !!k, plain: !k, cta: k === 'ret' ? 'See the return' : 'See everything on ad spend', go: function () { set({ adx: k, dd: false }); } });
    });
    var adxTabs = [['ad', 'By ad'], ['day', 'By day'], ['aud', 'By audience'], ['ret', 'Return']].map(function (t) { return { label: t[1], sel: axTab === t[0] ? 'true' : 'false', bg: axTab === t[0] ? '#1A1410' : 'transparent', fg: axTab === t[0] ? '#FFFFFF' : '#334155', pick: function () { set({ adx: t[0] }); } }; });
    var axc = axOn && ax.dayChart && ax.dayChart.labels.length ? adChart(ax.dayChart) : null;
    var adxCols = axc ? ax.dayChart.labels.map(function (k, i) { var c2 = ax.dayChart; return { tip: c2.long[i] + ': ' + gbp(c2.spend[i]) + ' of ads, ' + gbp(c2.on[i]) + ' online sales, ' + gbp(c2.meta[i]) + ' credited by Meta', l: ((axc.xs[i] - axc.slot / 2) / 9).toFixed(2) + '%', w: (axc.slot / 9).toFixed(2) + '%' }; }) : [];
    var adxTarget = null;
    if (axOn && ST.targets && ST.targets.ad_return) {
      var tv = Number(ST.targets.ad_return.v), mv = parseFloat(String(ax.ret && ax.ret[0] ? ax.ret[0].value : ''));
      adxTarget = isNaN(mv) ? { t: 'NO DATA', bg: '#E5E7EB', fg: '#374151', line: 'Target ' + tv + '× by Meta\'s count. No Meta data in this view.' }
        : mv >= tv ? { t: 'HIT', bg: '#DCFCE7', fg: '#166534', line: 'Target ' + tv + '× by Meta\'s count. This view is at ' + mv.toFixed(2) + '×.' }
        : { t: 'NOT YET', bg: '#FEF3C7', fg: '#92400E', line: 'Target ' + tv + '× by Meta\'s count. This view is at ' + mv.toFixed(2) + '×.' };
    }
    var tabName = tabDefs.filter(function (t) { return t[0] === st.tab; })[0][1];
    if (axOn) tab = 'adx';

    // demographics, tasks, products
    var dmTog = [['all', 'Everyone'], ['f', 'Women'], ['m', 'Men']].map(function (v) { return { label: v[1], sel: st.dmF === v[0] ? 'true' : 'false', bg: st.dmF === v[0] ? '#1A1410' : 'transparent', fg: st.dmF === v[0] ? '#FFFFFF' : '#334155', pick: function () { set({ dmF: v[0] }); } }; });
    var keys = S.has ? Object.keys(S.proj) : [], pj = keys.indexOf(st.pj) >= 0 ? st.pj : keys[0];
    var P = S.has ? S.proj[pj] : { name: 'Tasks', who: 'The Asana projects have not been pulled yet. They arrive with the next run', url: 'https://app.asana.com', tasks: [], stats: { open: '0', total: '0', done: '0', donePct: '0%', overdue: '0', nodate: '0' }, doneNote: '' };
    var tf = st.tf;
    var taskRows = P.tasks.filter(function (t) { return tf === 'all' || (tf === 'open' ? !t.done : t.done); }).map(function (t) { return Object.assign({}, t, { mark: t.done ? '✓' : '', nameC: t.done ? '#4B5563' : '#0F172A', deco: 'underline', decoC: '#E94E1B', ownerC: '#334155' }); });
    var nOpen = P.tasks.filter(function (t) { return !t.done; }).length, nDone = P.tasks.length - nOpen;
    var taskFilters = [['open', 'Open (' + nOpen + ')'], ['done', 'Done lately (' + nDone + ')'], ['all', 'All (' + P.tasks.length + ')']].map(function (f) { return { label: f[1], sel: tf === f[0] ? 'true' : 'false', bg: tf === f[0] ? '#1A1410' : 'transparent', fg: tf === f[0] ? '#FFFFFF' : '#334155', pick: function () { set({ tf: f[0] }); } }; });
    var projBtns = keys.map(function (k) { return { label: S.proj[k].name, sub: S.proj[k].who, sel: pj === k ? 'true' : 'false', bg: pj === k ? '#D2400F' : '#FFFFFF', bd: pj === k ? '#D2400F' : '#D6CEC4', fg: pj === k ? '#FFFFFF' : '#1F2937', subFg: pj === k ? '#FFFFFF' : '#64748B', pick: function () { set({ pj: k }); } }; });
    var prodRows = d.prods.map(function (r, i) { return Object.assign({}, r, { open: st.openB === i, exp: st.openB === i ? 'true' : 'false', chev: st.openB === i ? '▼' : '▶', toggle: function () { set({ openB: st.openB === i ? null : i }); } }); });
    var sw = ['#E94E1B', '#1E293B', '#F7B58F'];
    var chan = d.chan.map(function (x, i) { return Object.assign({}, x, { sw: sw[i] }); });

    // stock: the hand kept "on the way" card joins the counted ones
    var cards = (stock.cards || []).slice(), today = new Date().toISOString().slice(0, 10);
    (ST.incoming || []).forEach(function (x) { if (!x.until || x.until >= today) cards.splice(Math.max(cards.length - 1, 0), 0, { label: 'On the way', b: { t: 'ORDERED', bg: '#E0F2FE', fg: '#075985' }, value: Number(x.n).toLocaleString('en-GB'), unit: x.unit, l1: x.l1, l2: x.l2 }); });
    if (ST.boxes_note && cards.length) { var lastc = Object.assign({}, cards[cards.length - 1]); lastc.l2 = [lastc.l2, ST.boxes_note].filter(Boolean).join('. '); cards[cards.length - 1] = lastc; }
    var stv = Object.assign({}, stock, { cards: cards, noData: !stock.has, hasAlert: !!stock.alert });
    var meet = ST.meetings || [];

    var o = Object.assign({}, d, {
      cardsX: cardsX, adx: ax || {}, adxOpen: axOn, adxTabs: adxTabs, adxAd: axOn && axTab === 'ad', adxDay: axOn && axTab === 'day', adxAud: axOn && axTab === 'aud', adxRet: axOn && axTab === 'ret',
      adxNoMeta: axOn && !ax.meta, adxNoAud: axOn && !ax.hasAud, adxSvg: axc ? axc.svg : '', adxCols: adxCols, adxUnitCap: ax ? (ax.unit === 'week' ? 'Week' : 'Day') : '', adxBack: tabName, adWeeks: D.adWeeks || [],
      adxTarget: adxTarget || {}, adxHasTarget: !!adxTarget, adxClose: function () { set({ adx: null }); },
      tabs: tabs, periods: periods, chan: chan, prodRows: prodRows, fresh: D.fresh, stamp: D.stamp, lock: function () { forgetPw(); lockScreen(''); },
      viewLabel: pill.label, viewSub: pill.sub, ddOpen: !!st.dd, ddExp: st.dd ? 'true' : 'false', ddTurn: st.dd ? 'rotate(180deg)' : 'none', ddToggle: function () { set({ dd: !st.dd }); },
      chartSvg: ch.svg, dayCols: dayCols, pinMarks: pinMarks, pinList: pinList, chartHint: 'Hover a ' + unit + ' for its figures.', isWeekly: !d.isDaily,
      barTitle: 'Sales by ' + (c.unit || 'week') + ' and channel', prevLabel: c.prevLabel || 'The period before',
      claimLine: d.hasVisits ? 'Shopify figure is paid social, whole shop, ' + d.visitNote + '.' : 'Shopify last click is not in for this view: the shop visits feed starts with its first pull.',
      visitLine: d.hasVisits ? 'Shopify visits, ' + d.visitNote + '. Whole shop, gift card buyers included.' : 'No shop visit data for this view yet.',
      srcLine: d.hasVisits ? 'Shopify last click, whole shop, ' + d.visitNote + '.' : 'No shop visit data for this view yet.',
      costLine: cost ? "Per ramen sold uses Matt's costing (RTG sheet, COGS Final tab): £" + Number(cost.food).toFixed(2) + ' food and £' + Number(cost.labour).toFixed(2) + ' labour on each ramen' : 'Per ramen sold: sales, variables and ads on each ramen',
      dmTog: dmTog, dmAges: d.dm.ages[st.dmF], goDemo: function () { set({ tab: 'map' }); },
      pn: pn, pv: pv, pvRaw: rowsOf(pv.raw), pvPer: perRows, pvSpan: pv.heads.length + 2, pvMin: (190 + pv.heads.length * 92 + 100) + 'px',
      pvHelp: 'Click a ' + pv.unit + ' to open it above. The small figure is the change on the ' + pv.unit + ' before.',
      pvHeads: pv.heads.map(function (h) { return { label: h.label, sub: h.sub, sel: h.k === wk ? 'true' : 'false', bg: h.k === wk ? '#FFF3EB' : 'transparent', bd: h.k === wk ? '#E94E1B' : '#E5E7EB', fg: h.k === wk ? '#B8390F' : '#0F172A', pick: function () { set({ wk: h.k }); } }; }),
      split: { on: d.chan[0].w, re: d.chan[1].w, b2: d.chan[2].w },
      tabOverview: tab === 'overview', tabAnalysis: tab === 'analysis', tabProducts: tab === 'products', tabSplits: tab === 'splits', tabMap: tab === 'map', tabStock: tab === 'stock', tabProfit: tab === 'profit', tabTasks: tab === 'tasks',
      taskRows: taskRows, taskFilters: taskFilters, projBtns: projBtns, ts: P.stats, projName: P.name, projWho: P.who, projUrl: P.url, projNote: P.doneNote, tasksPulled: S.pulled ? 'Read from Asana ' + S.pulled + '.' : '',
      st: stv, stockSvg: stockChart(stock), targets: targets, meetings: meet, meetNote: meet.length ? 'From the meeting notes. Click a date to open the notes.' : 'No meeting decisions on file.'
    });
    o.rk = Object.assign({ hasSheet: false, hasExtra: false }, d.rk);
    if (!d.hasVisits) { o.funnel = []; o.src = []; o.claim = Object.assign({}, d.claim, { shopV: 'Not in yet', shopO: '0', shopR: 'no' }); }
    return o;
  }
  function render() {
    if (!D) return;
    handlers = [];
    var out = [];
    try { draw(TPL, [vals()], out); root.innerHTML = out.join(''); }
    catch (e) { root.innerHTML = '<div style="padding:20px;font:13px sans-serif;color:#B91C1C">The Frozen ramen tab hit an error: ' + esc(e.message) + '</div>'; if (window.console) console.error(e); }
  }

  window.frozenRender = async function () {
    var host = document.getElementById('fz-host');
    if (!host) return;
    if (!root) {
      root = host.attachShadow ? host.attachShadow({ mode: 'open' }) : host;
      root.addEventListener('click', function (e) {
        var el = e.target.closest ? e.target.closest('[data-fzc]') : null;
        if (el && handlers[+el.getAttribute('data-fzc')]) { e.preventDefault(); handlers[+el.getAttribute('data-fzc')](e); }
      });
      document.addEventListener('keydown', function (e) { if (e.key !== 'Escape' || !D) return; if (st.dd) set({ dd: false }); else if (st.adx) set({ adx: null }); });
    }
    if (D) return render();
    var pw = savedPw();
    if (!pw) return lockScreen('');
    root.innerHTML = '<div style="padding:30px;font:13px -apple-system,sans-serif;color:#475569">Opening the Frozen ramen tab…</div>';
    try { await unlock(pw); render(); }
    catch (e) { if (e.message === 'wrong') forgetPw(); lockScreen(e.message === 'wrong' ? 'The saved password no longer opens this tab.' : 'Could not load the tab (' + e.message + ').'); }
  };
})();
