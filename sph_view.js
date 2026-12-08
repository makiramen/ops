/* =====================================================================
   SPH TAB  (AM Control Centre, 02/12/2026, Michael)
   ---------------------------------------------------------------------
   Reads data/sph/sph.json (builders/build_sph.py, rebuilt by .github/workflows/sph-tab.yml). Nothing else on the page
   is touched: this file only fills #sphRoot inside #tab-sph.
   Rulings 02/12/2026:
     - tab sits after Reviews and is called SPH
     - target is 23.50 now (OKR), then 25, then 30
     - sites run week on week, month on month and over the last 13 weeks
     - upsells are the Site CC Live tab's own: still water, sparkling water, edamame, kimchi, units only,
       eat in, staff tabs excluded, servers by first name + surname initial (08/12/2026, Michael: attach names to who sold what); plus how many bills have ramen on them
     - a week belongs to the month its Monday falls in (same as the period view)
     - RAG against the target, same shape as the page's SPH rule: green at or above, amber within 2.00 below, red further below
   08/12/2026 (Michael: show the previous year too): every view carries last year. Last year is the same weekdays 52 weeks
     earlier (364 days back, the Site CC rule), sit in sales per cover from last year's cash up (ly / lyc in sph.json).
     Group and area year on year is like for like: only the sites with a figure in both years.
   ===================================================================== */
(function(){
  var ROOT, D = null, ERR = null, LOADING = false;
  var ST = { view: 'wow', cluster: 'all', yv: 'q', up: null, upSort: 'p100', open: null, dwk: 'lw', dday: false };
  try { var sv = JSON.parse(localStorage.getItem('amcc_sph_v1') || '{}'); if (sv.view) ST.view = sv.view; if (sv.cluster) ST.cluster = sv.cluster; if (sv.yv) ST.yv = sv.yv; } catch (e) {}
  function save(){ try { localStorage.setItem('amcc_sph_v1', JSON.stringify({ view: ST.view, cluster: ST.cluster, yv: ST.yv })); } catch (e) {} }
  var MON3 = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'], DOW = ['Sun','Mon','Tue','Wed','Thu','Fri','Sat'];
  var MONTHS = ['January','February','March','April','May','June','July','August','September','October','November','December'];
  function dt(iso){ return new Date(iso + 'T00:00:00Z'); }
  function dm(iso){ var x = dt(iso); return x.getUTCDate() + ' ' + MON3[x.getUTCMonth()]; }
  function dowdm(iso){ var x = dt(iso); return DOW[x.getUTCDay()] + ' ' + dm(iso); }
  function esc(s){ return String(s == null ? '' : s).replace(/[&<>"]/g, function(c){ return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function gbp(v){ return v == null ? 'n/a' : '£' + v.toFixed(2); }
  function chg(v){ if (v == null) return '<span class="sph-na">n/a</span>'; var a = Math.abs(v); if (a < 0.005) return '<span class="sph-flat">£0.00</span>'; return '<span class="' + (v > 0 ? 'sph-up' : 'sph-dn') + '">' + (v > 0 ? '▲ +' : '▼ -') + '£' + a.toFixed(2) + '</span>'; }
  function rag(v){ var t = D.target.now; return v == null ? 'na' : v >= t ? 'g' : v >= t - 2 ? 'a' : 'r'; }
  function light(v){ var r = rag(v); return '<span class="sph-light sph-' + r + '" title="' + (r === 'g' ? 'At or above ' : r === 'a' ? 'Within £2.00 of ' : r === 'r' ? 'More than £2.00 under ' : 'No figure against ') + gbp(D.target.now) + '"></span>'; }
  function gap(v){ if (v == null) return '<span class="sph-na">n/a</span>'; var g = v - D.target.now; return '<span class="sph-gap sph-' + rag(v) + '">' + (g >= 0 ? '+' : '-') + '£' + Math.abs(g).toFixed(2) + '</span>'; }
  function wavg(pairs){ var s = 0, n = 0; pairs.forEach(function(p){ if (p[0] != null && p[1]) { s += p[0] * p[1]; n += p[1]; } }); return n ? s / n : null; }
  function clAb(c){ return String(c || '').split(/\s+/).map(function(w){ return w.charAt(0); }).join(''); }
  function clTag(c){ return '<span class="sph-cl" title="' + esc(c) + '">' + esc(clAb(c)) + '</span>'; }
  function sites(){ return D.sites.filter(function(s){ return ST.cluster === 'all' || s.cluster === ST.cluster; }); }
  function label(s){ return '<b>' + esc(s.code) + '</b> ' + esc(s.name); }

  function css(){
    if (document.getElementById('sph-css')) return;
    var st = document.createElement('style'); st.id = 'sph-css';
    st.textContent = [
      '#sphRoot{font-variant-numeric:tabular-nums}',
      '.sph-hero{background:var(--surface);border:1px solid var(--line,#e2e8f0);border-radius:14px;padding:20px 22px;margin-bottom:16px}',
      '.sph-eyebrow{font-size:11px;font-weight:800;letter-spacing:.12em;text-transform:uppercase;color:var(--maki-orange)}',
      '.sph-hero h2{margin:4px 0 2px;font-size:24px;letter-spacing:-.01em;color:var(--ink)}',
      '.sph-sub{color:var(--ink-2);font-size:13px}',
      '.sph-ladder{position:relative;height:64px;margin:22px 8px 6px}',
      '.sph-track{position:absolute;left:0;right:0;top:26px;height:10px;border-radius:999px;background:var(--surface-2);border:1px solid var(--line,#e2e8f0);overflow:hidden}',
      '.sph-fill{position:absolute;left:0;top:0;bottom:0;background:linear-gradient(90deg,var(--maki-orange-soft),var(--maki-orange));border-radius:999px}',
      '.sph-rung{position:absolute;top:0;transform:translateX(-50%);text-align:center;font-size:11px;color:var(--ink-2);white-space:nowrap}',
      '.sph-rung b{display:block;font-size:13px;color:var(--ink)}',
      '.sph-rung i{position:absolute;left:50%;top:22px;width:2px;height:18px;background:var(--ink-3);transform:translateX(-50%)}',
      '.sph-rung.now b{color:var(--maki-orange)}.sph-rung.now i{background:var(--maki-orange)}',
      '.sph-you{position:absolute;top:42px;transform:translateX(-50%);font-size:11.5px;font-weight:700;color:var(--ink);white-space:nowrap}',
      '.sph-you:before{content:"";position:absolute;left:50%;top:-20px;width:14px;height:14px;border-radius:50%;background:#fff;border:3px solid var(--maki-orange);transform:translateX(-50%)}',
      '.sph-stats{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin-top:18px}.sph-stats.five{grid-template-columns:repeat(5,minmax(0,1fr))}',
      '.sph-t td.ly,.sph-t th.ly{background:var(--surface-2)}.sph-t td.ly{color:var(--ink-2)}.sph-lfl{font-size:10.5px;font-weight:600;color:var(--ink-3);margin-left:4px}',
      '.sph-stat{background:var(--surface-2);border:1px solid var(--line,#e2e8f0);border-radius:12px;padding:12px 14px}',
      '.sph-stat .l{font-size:11px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:var(--ink-3)}',
      '.sph-stat .v{font-size:22px;font-weight:800;color:var(--ink);margin-top:2px}.sph-stat .v small{font-size:12px;font-weight:600;color:var(--ink-2)}',
      '.sph-stat .s{font-size:12px;color:var(--ink-2);margin-top:2px}',
      '.sph-bar{display:flex;flex-wrap:wrap;gap:10px;align-items:center;justify-content:space-between;margin:18px 0 10px}',
      '.sph-bar h3{margin:0;font-size:16px;color:var(--ink)}',
      '.sph-seg{display:inline-flex;background:var(--surface);border:1px solid var(--line,#e2e8f0);border-radius:10px;padding:3px;gap:2px;flex-wrap:wrap}',
      '.sph-seg button{border:0;background:transparent;font:inherit;font-size:12.5px;font-weight:700;color:var(--ink-2);padding:6px 11px;border-radius:8px;cursor:pointer}',
      '.sph-seg button:hover{background:var(--maki-orange-bg);color:var(--ink)}',
      '.sph-seg button[aria-pressed="true"]{background:var(--maki-orange);color:#fff}',
      '.sph-card{background:var(--surface);border:1px solid var(--line,#e2e8f0);border-radius:14px;overflow:hidden}',
      '.sph-scroll{overflow-x:auto}',
      '.sph-t{width:100%;border-collapse:collapse;font-size:13px}',
      '.sph-t th{font-size:10.5px;font-weight:800;letter-spacing:.06em;text-transform:uppercase;color:var(--ink-3);text-align:center;padding:10px 10px;border-bottom:1px solid var(--line,#e2e8f0);background:var(--surface-2);white-space:nowrap}',
      '.sph-t th.l,.sph-t td.l{text-align:left}.sph-t th.c,.sph-t td.c{text-align:center}',
      '.sph-t th[data-sort]{cursor:pointer}.sph-t th[data-sort]:hover{color:var(--maki-orange)}.sph-t th.on{color:var(--maki-orange)}',
      '.sph-t td{padding:9px 10px;text-align:center;border-bottom:1px solid var(--line,#eef1f5);color:var(--ink);white-space:nowrap}',
      '.sph-t tr:last-child td{border-bottom:0}.sph-t tbody tr:hover td{background:var(--maki-orange-bg)}',
      '.sph-t td.rk{color:var(--ink-3);font-weight:700;width:28px}.sph-t td.big{font-weight:800;font-size:14px}',
      '.sph-t tr.tot td{background:var(--surface-2);font-weight:800;border-top:2px solid var(--line,#e2e8f0)}',
      '.sph-cl{display:inline-block;font-size:10.5px;font-weight:700;color:var(--ink-2);background:var(--surface-2);border:1px solid var(--line,#e2e8f0);border-radius:999px;padding:1px 6px;margin-left:6px}',
      '.sph-up{color:var(--green);font-weight:700}.sph-dn{color:var(--red);font-weight:700}.sph-flat,.sph-na{color:var(--ink-3)}',
      '.sph-light{display:inline-block;width:12px;height:12px;border-radius:50%;vertical-align:middle}',
      '.sph-light.sph-g{background:var(--green)}.sph-light.sph-a{background:var(--amber)}.sph-light.sph-r{background:var(--red)}.sph-light.sph-na{background:var(--ink-3);opacity:.4}',
      '.sph-gap{font-weight:700}.sph-gap.sph-g{color:var(--green)}.sph-gap.sph-a{color:var(--amber)}.sph-gap.sph-r{color:var(--red)}',
      '.sph-h{display:inline-block;min-width:46px;padding:4px 6px;border-radius:7px;font-weight:700;font-size:12px;text-align:center}',
      '.sph-h.sph-g{background:var(--green-bg);color:var(--green);box-shadow:inset 0 0 0 1px var(--green-ring)}',
      '.sph-h.sph-a{background:var(--amber-bg);color:var(--amber);box-shadow:inset 0 0 0 1px var(--amber-ring)}',
      '.sph-h.sph-r{background:var(--red-bg);color:var(--red);box-shadow:inset 0 0 0 1px var(--red-ring)}',
      '.sph-h.sph-na{color:var(--ink-3)}',
      '.sph-t.heat td,.sph-t.heat th{padding:6px 4px}.sph-t.heat td.l,.sph-t.heat th.l{padding-left:12px}',
      '.sph-spark{vertical-align:middle}',
      '.sph-note{font-size:12px;color:var(--ink-2);padding:10px 14px;border-top:1px solid var(--line,#e2e8f0);background:var(--surface-2)}',
      '.sph-key{display:flex;gap:14px;flex-wrap:wrap;font-size:12px;color:var(--ink-2);align-items:center}',
      '.sph-key span{display:inline-flex;align-items:center;gap:6px}',
      '.sph-grid2{display:grid;grid-template-columns:minmax(0,1fr);gap:16px;align-items:start}',
      '.sph-rung.end{transform:translateX(-100%)}.sph-rung.end i{left:100%}',
      '.sph-mini{display:inline-block;height:8px;border-radius:999px;background:var(--maki-orange);vertical-align:middle;margin-right:8px;min-width:2px}',
      '.sph-t tr.sph-click{cursor:pointer}.sph-t tr.sph-open td{background:var(--maki-orange-bg);border-bottom-color:transparent}',
      '.sph-t tr.sph-det>td{white-space:normal;text-align:left;padding:14px 16px 18px;background:var(--surface-2);border-left:3px solid var(--maki-orange)}.sph-t tbody tr.sph-det:hover>td{background:var(--surface-2)}',
      /* 08/12/2026 (Michael: the drill down does not fit cleanly): the panel is pinned to the visible width of the card, so it never runs off the right when the table itself is wider than the screen */
      '.sph-detin{position:sticky;left:19px;width:var(--sph-w,auto);max-width:var(--sph-w,none);box-sizing:border-box}',
      '.sph-t th,.sph-t td{padding-left:8px;padding-right:8px}',
      '.sph-dhead{display:flex;justify-content:space-between;align-items:flex-end;gap:12px;flex-wrap:wrap;margin-bottom:12px}',
      '.sph-dgrid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr)) minmax(0,2.2fr);gap:12px}',
      '.sph-dd{background:var(--surface)!important;cursor:pointer}.sph-dd:hover{border-color:var(--maki-orange)!important}',
      '.sph-pbar{height:8px;border-radius:999px;background:var(--surface-2);overflow:hidden;margin:8px 0}.sph-pbar i{display:block;height:100%;background:var(--maki-orange);border-radius:999px}',
      '.sph-t tr.sph-det .sph-dt td{background:var(--surface)!important}.sph-t tr.sph-det .sph-dt tr.tot td{background:var(--surface-2)!important}',
      '.sph-dt{background:var(--surface);border:1px solid var(--line,#e2e8f0);border-radius:10px}.sph-t.sph-dt tbody tr:hover td{background:var(--surface)}',
      '@media (max-width:1100px){.sph-dgrid{grid-template-columns:repeat(2,minmax(0,1fr))}.sph-pair{grid-column:1/-1}}',
      '.sph-empty{padding:28px;text-align:center;color:var(--ink-2);font-size:13px}',
      '@media (max-width:1100px){.sph-grid2{grid-template-columns:1fr}.sph-stats,.sph-stats.five{grid-template-columns:repeat(2,minmax(0,1fr))}}'
    ].join('\n');
    document.head.appendChild(st);
  }

  /* ---------- SPH figures ---------- */
  function N(){ return D.weeks.length; }
  function last13(){ return D.weeks.slice(-13); }
  function groupWeek(i, list){ return wavg((list || sites()).map(function(s){ return [s.sph[i], s.cov[i]]; })); }
  function groupWtd(list){ if (!D.wtd) return null; return wavg((list || sites()).map(function(s){ var w = D.wtd.sites[s.code]; return w ? [w.sph, w.cov] : [null, 0]; })); }
  function monthsOf(){ var m = {}; D.weeks.forEach(function(w, i){ (m[w.slice(0, 7)] = m[w.slice(0, 7)] || []).push(i); }); return m; }
  function monthVal(s, key, M){ var p = (M[key] || []).map(function(i){ return [s.sph[i], s.cov[i]]; }); if (D.wtd && D.wtd.wc.slice(0, 7) === key) { var w = D.wtd.sites[s.code]; if (w) p.push([w.sph, w.cov]); } return wavg(p); }
  /* ---------- last year (08/12/2026) ---------- */
  /* items = [this year SPH, covers, last year SPH, last year covers]. Like for like: only items with both years count. */
  function yoy(items){ var a = [], b = [], n = 0; items.forEach(function(p){ if (p[0] != null && p[1] && p[2] != null && p[3]) { a.push([p[0], p[1]]); b.push([p[2], p[3]]); n++; } }); var ct = 0, cl = 0; a.forEach(function(x){ ct += x[1]; }); b.forEach(function(x){ cl += x[1]; }); return { ty: wavg(a), ly: wavg(b), n: n, d: n ? wavg(a) - wavg(b) : null, ct: ct, cl: cl }; }
  function lyAt(s, i){ return s.ly ? s.ly[i] : null; }
  function wkItem(s, i){ return [s.sph[i], s.cov[i], lyAt(s, i), s.lyc ? s.lyc[i] : null]; }
  function wtdItem(s){ var w = D.wtd && D.wtd.sites[s.code]; return w ? [w.sph, w.cov, w.ly == null ? null : w.ly, w.lyc] : [null, 0, null, 0]; }
  function groupYoy(i, list){ return yoy((list || sites()).map(function(s){ return wkItem(s, i); })); }
  /* a site's month last year: every week of the month that has a figure this year must have one last year, or there is no fair comparison */
  function monthItems(s, key, M){ var it = (M[key] || []).map(function(i){ return wkItem(s, i); }); if (D.wtd && D.wtd.wc.slice(0, 7) === key && D.wtd.sites[s.code]) it.push(wtdItem(s)); return it.filter(function(p){ return p[0] != null && p[1]; }); }
  function monthYoy(s, key, M){ var it = monthItems(s, key, M); return it.length && it.every(function(p){ return p[2] != null && p[3]; }) ? yoy(it) : { ty: null, ly: null, n: 0, d: null }; }
  function lfl(y, tot){ return y.n && y.n < tot ? '<span class="sph-lfl" title="Like for like: the ' + y.n + ' of ' + tot + ' sites with a figure in both years">' + y.n + ' sites</span>' : ''; }
  var LYNOTE = function(){ return 'Last year is the same weekdays 52 weeks earlier, sit in sales per cover from last year\u2019s cash up; n/a where a site was not trading or has no cash up on file for those days. Group and area year on year is like for like, only the sites with a figure in both years.'; };

  function spark(vals){
    var v = vals.filter(function(x){ return x != null; }); if (v.length < 2) return '';
    var t = D.target.now, lo = Math.min.apply(null, v.concat([t])) - .3, hi = Math.max.apply(null, v.concat([t])) + .3, W = 120, H = 28, n = vals.length;
    var x = function(i){ return 2 + i * (W - 4) / (n - 1); }, y = function(q){ return H - 3 - (q - lo) / (hi - lo) * (H - 6); };
    var pts = []; vals.forEach(function(q, i){ if (q != null) pts.push(x(i).toFixed(1) + ',' + y(q).toFixed(1)); });
    var lastI = -1; vals.forEach(function(q, i){ if (q != null) lastI = i; });
    return '<svg class="sph-spark" width="' + W + '" height="' + H + '" viewBox="0 0 ' + W + ' ' + H + '" aria-hidden="true"><line x1="0" x2="' + W + '" y1="' + y(t).toFixed(1) + '" y2="' + y(t).toFixed(1) + '" stroke="#E94E1B" stroke-width="1" stroke-dasharray="3 3" opacity=".7"/><polyline fill="none" stroke="#0f172a" stroke-width="1.6" stroke-linejoin="round" stroke-linecap="round" points="' + pts.join(' ') + '"/><circle cx="' + x(lastI).toFixed(1) + '" cy="' + y(vals[lastI]).toFixed(1) + '" r="2.6" fill="#E94E1B"/></svg>';
  }

  function hero(){
    var n = N(), all = D.sites, T = D.target, lw = D.weeks[n - 1];
    var g = groupWeek(n - 1, all), gp = groupWeek(n - 2, all), gw = groupWtd(all), gy = groupYoy(n - 1, all);
    var at = all.filter(function(s){ return s.sph[n - 1] != null && s.sph[n - 1] >= T.now; }).length, have = all.filter(function(s){ return s.sph[n - 1] != null; }).length;
    var lo = 20, hi = T.ladder[T.ladder.length - 1], pos = function(v){ return Math.max(0, Math.min(100, (v - lo) / (hi - lo) * 100)); };
    var names = ['Target now', 'Next', 'Then'];
    var h = '<div class="sph-hero"><div class="sph-eyebrow">SPH · spend per head · sit in sales per cover</div>';
    h += '<h2>Group SPH ' + gbp(g) + ' last week, ' + (g >= T.now ? gbp(g - T.now) + ' over' : gbp(T.now - g) + ' short of') + ' the ' + gbp(T.now) + ' target</h2>';
    h += '<div class="sph-sub">Last closed week is w/c ' + dm(lw) + '. The OKR ladder is ' + T.ladder.map(gbp).join(', then ') + '.</div>';
    h += '<div class="sph-ladder"><div class="sph-track"><div class="sph-fill" style="width:' + pos(g).toFixed(1) + '%"></div></div>';
    T.ladder.forEach(function(v, i){ h += '<div class="sph-rung' + (i === 0 ? ' now' : '') + (i === T.ladder.length - 1 ? ' end' : '') + '" style="left:' + pos(v).toFixed(1) + '%"><span>' + (names[i] || 'Then') + '</span><b>' + gbp(v) + '</b><i></i></div>'; });
    h += '<div class="sph-you" style="left:' + pos(g).toFixed(1) + '%">Group ' + gbp(g) + '</div></div>';
    h += '<div class="sph-stats five">';
    h += '<div class="sph-stat"><div class="l">Last week</div><div class="v">' + gbp(g) + '</div><div class="s">' + chg(g != null && gp != null ? g - gp : null) + ' on the week before</div></div>';
    h += '<div class="sph-stat"><div class="l">Same week last year</div><div class="v">' + gbp(gy.ly) + '</div><div class="s">' + (gy.n ? chg(gy.d) + ' year on year, ' + gy.n + ' sites like for like (' + gbp(gy.ty) + ' this year)' : 'No sites with a figure in both years') + '</div></div>';
    h += '<div class="sph-stat"><div class="l">This week so far</div><div class="v">' + gbp(gw) + '</div><div class="s">' + (D.wtd ? 'w/c ' + dm(D.wtd.wc) + ', to ' + dowdm(D.wtd.through) : 'No days in yet') + '</div></div>';
    h += '<div class="sph-stat"><div class="l">Sites at ' + gbp(T.now) + ' or above</div><div class="v">' + at + ' <small>of ' + have + '</small></div><div class="s">Last closed week</div></div>';
    var need = g != null && g < T.now ? T.now - g : 0;
    h += '<div class="sph-stat"><div class="l">To hit the target</div><div class="v">' + (need ? '+' + gbp(need) : 'There') + ' <small>per cover</small></div><div class="s">' + (need ? 'Then +' + gbp(T.ladder[1] - T.now) + ' more to ' + gbp(T.ladder[1]) : 'Next rung is ' + gbp(T.ladder[1])) + '</div></div>';
    return h + '</div></div>';
  }

  function controls(){
    var cl = []; D.sites.forEach(function(s){ if (cl.indexOf(s.cluster) < 0) cl.push(s.cluster); });
    var h = '<div class="sph-bar"><h3>Sites against ' + gbp(D.target.now) + '</h3><div style="display:flex;gap:10px;flex-wrap:wrap">';
    h += '<div class="sph-seg" role="group" aria-label="Area">' + [['all', 'All sites']].concat(cl.map(function(c){ return [c, c]; })).map(function(c){ return '<button data-cl="' + esc(c[0]) + '" aria-pressed="' + (ST.cluster === c[0]) + '">' + esc(c[1]) + '</button>'; }).join('') + '</div>';
    h += '<div class="sph-seg" role="group" aria-label="View">' + [['wow', 'Week on week'], ['mom', 'Month on month'], ['yoy', 'Year on year'], ['q', 'Last 13 weeks'], ['pq', 'Previous 13 weeks']].map(function(v){ return '<button data-view="' + v[0] + '" aria-pressed="' + (ST.view === v[0]) + '">' + v[1] + '</button>'; }).join('') + '</div>';
    return h + '</div></div>';
  }
  var KEY = function(){ var t = D.target.now; return '<div class="sph-key"><span><i class="sph-light sph-g"></i>' + gbp(t) + ' or above</span><span><i class="sph-light sph-a"></i>' + gbp(t - 2) + ' to ' + gbp(t - 0.01) + '</span><span><i class="sph-light sph-r"></i>Under ' + gbp(t - 2) + '</span></div>'; };

  function viewWow(){
    var n = N(), L = sites().slice().sort(function(a, b){ return (b.sph[n - 1] == null ? -1 : b.sph[n - 1]) - (a.sph[n - 1] == null ? -1 : a.sph[n - 1]); });
    var h = '<div class="sph-card"><div class="sph-scroll"><table class="sph-t"><thead><tr><th class="l" colspan="2">Site</th><th class="l">Last 13 weeks</th><th>Week before<br>w/c ' + dm(D.weeks[n - 2]) + '</th><th>Last week<br>w/c ' + dm(D.weeks[n - 1]) + '</th><th>Week on week</th><th class="ly">Same week<br>last year</th><th class="ly">Year on year</th><th>vs ' + gbp(D.target.now) + '</th><th class="c">Light</th><th>This week so far' + (D.wtd ? '<br>to ' + dowdm(D.wtd.through) : '') + '</th><th>vs last week</th></tr></thead><tbody>';
    var row = function(rk, lab, sp, a, b, w, cls, y, nt){ return '<tr' + (cls ? ' class="' + cls + '"' : '') + '><td class="rk">' + rk + '</td><td class="l">' + lab + '</td><td class="l">' + spark(sp) + '</td><td>' + gbp(a) + '</td><td class="big">' + gbp(b) + '</td><td>' + chg(a != null && b != null ? b - a : null) + '</td><td class="ly">' + gbp(y.ly) + '</td><td class="ly">' + chg(y.d) + (nt ? lfl(y, nt) : '') + '</td><td>' + gap(b) + '</td><td class="c">' + light(b) + '</td><td>' + gbp(w) + '</td><td>' + chg(w != null && b != null ? w - b : null) + '</td></tr>'; };
    L.forEach(function(s, i){ var w = D.wtd && D.wtd.sites[s.code]; h += siteRow(s, row(i + 1, label(s) + (ST.cluster === 'all' ? clTag(s.cluster) : ''), s.sph.slice(-13), s.sph[n - 2], s.sph[n - 1], w ? w.sph : null, '', yoy([wkItem(s, n - 1)]))); });
    var gs = last13().map(function(_, j){ return groupWeek(n - 13 + j); });
    h += row('', ST.cluster === 'all' ? 'Group' : esc(ST.cluster), gs, groupWeek(n - 2), groupWeek(n - 1), groupWtd(), 'tot', groupYoy(n - 1), sites().length);
    return h + '</tbody></table></div><div class="sph-note">' + KEY() + '<div style="margin-top:6px">Click a site for its upsells and ramen with a sushi for the week, then click a card for that week day by day. Ranked on last week, the last full week. This week so far moves day by day until Sunday closes. The dotted line on each trend is ' + gbp(D.target.now) + '. ' + LYNOTE() + '</div></div></div>';
  }

  function viewMom(){
    /* head month = the latest month with 2 or more closed weeks; it reads "so far" while its last week is still open */
    var M = monthsOf(), keys = Object.keys(M).sort(), cur = D.wtd ? D.wtd.wc.slice(0, 7) : null; if (cur && keys.indexOf(cur) < 0) keys.push(cur);
    var hi = keys.length - 1; while (hi > 0 && (M[keys[hi]] || []).length < 2) hi--;
    var head = keys[hi], prev = hi > 0 ? keys[hi - 1] : null, show = keys.slice(Math.max(0, hi - 2), hi + 1).concat(keys.slice(hi + 1));
    var mlab = function(k){ return MONTHS[+k.slice(5, 7) - 1]; }, sofar = function(k){ return k === cur; };
    var L = sites().slice().sort(function(a, b){ return (monthVal(b, head, M) || 0) - (monthVal(a, head, M) || 0); });
    var h = '<div class="sph-card"><div class="sph-scroll"><table class="sph-t"><thead><tr><th class="l" colspan="2">Site</th>' + show.map(function(k){ return '<th>' + mlab(k) + (sofar(k) ? '<br>so far' : '') + '</th>'; }).join('') + '<th>Month on month<br>' + mlab(head).slice(0, 3) + ' vs ' + (prev ? mlab(prev).slice(0, 3) : 'n/a') + '</th><th class="ly">' + mlab(head) + '<br>last year</th><th class="ly">Year on year</th><th>vs ' + gbp(D.target.now) + '<br>' + mlab(head) + '</th><th class="c">Light</th></tr></thead><tbody>';
    var row = function(rk, lab, f, cls, y, nt){ var a = prev ? f(prev) : null, b = f(head); return '<tr' + (cls ? ' class="' + cls + '"' : '') + '><td class="rk">' + rk + '</td><td class="l">' + lab + '</td>' + show.map(function(k){ var v = f(k); return '<td><span class="sph-h sph-' + rag(v) + '">' + (v == null ? 'n/a' : v.toFixed(2)) + '</span></td>'; }).join('') + '<td>' + chg(a != null && b != null ? b - a : null) + '</td><td class="ly">' + gbp(y.ly) + '</td><td class="ly">' + chg(y.d) + (nt ? lfl(y, nt) : '') + '</td><td>' + gap(b) + '</td><td class="c">' + light(b) + '</td></tr>'; };
    L.forEach(function(s, i){ h += siteRow(s, row(i + 1, label(s) + (ST.cluster === 'all' ? clTag(s.cluster) : ''), function(k){ return monthVal(s, k, M); }, '', monthYoy(s, head, M))); });
    var gyi = []; sites().forEach(function(s){ var it = monthItems(s, head, M); if (it.length && it.every(function(p){ return p[2] != null && p[3]; })) gyi = gyi.concat(it); });
    var grp = function(k){ var p = []; sites().forEach(function(s){ (M[k] || []).forEach(function(i){ p.push([s.sph[i], s.cov[i]]); }); if (D.wtd && D.wtd.wc.slice(0, 7) === k) { var w = D.wtd.sites[s.code]; if (w) p.push([w.sph, w.cov]); } }); return wavg(p); };
    h += row('', ST.cluster === 'all' ? 'Group' : esc(ST.cluster), grp, 'tot', (function(){ var y = yoy(gyi), k = {}; sites().forEach(function(s){ if (monthYoy(s, head, M).n) k[s.code] = 1; }); y.n = Object.keys(k).length; return y; })(), sites().length);
    return h + '</tbody></table></div><div class="sph-note">' + KEY() + '<div style="margin-top:6px">A month is every week whose Monday falls in it, weighted by covers' + (sofar(head) ? '; ' + mlab(head) + ' includes this week so far' : '') + '. Ranked on ' + mlab(head) + '. ' + mlab(head) + ' last year is the same weeks 52 weeks earlier, shown once every week of the month has a figure in both years. ' + LYNOTE() + '</div></div></div>';
  }

  function viewQ(prevQ){
    /* prevQ (02/12/2026, Michael: run it back for the previous quarter too): the 13 weeks before the last 13 */
    var n = prevQ ? Math.max(0, N() - 13) : N(), W = D.weeks.slice(Math.max(0, n - 13), n), o = n - W.length, wtdOn = D.wtd && !prevQ, L = sites().slice().sort(function(a, b){ return (b.sph[n - 1] || 0) - (a.sph[n - 1] || 0); });
    var h = '<div class="sph-card"><div class="sph-scroll"><table class="sph-t heat"><thead><tr><th class="l">Site</th>' + W.map(function(w){ return '<th class="c">' + dm(w).replace(' ', '<br>') + '</th>'; }).join('') + (wtdOn ? '<th class="c">This wk<br>so far</th>' : '') + '<th>13 wk<br>change</th><th>Weeks at<br>target</th></tr></thead><tbody>';
    var row = function(lab, vals, w, cls){ var v = vals.filter(function(x){ return x != null; }), first = v.length ? v[0] : null, lastv = v.length ? v[v.length - 1] : null, hit = v.filter(function(x){ return x >= D.target.now; }).length;
      return '<tr' + (cls ? ' class="' + cls + '"' : '') + '><td class="l">' + lab + '</td>' + vals.map(function(x){ return '<td class="c"><span class="sph-h sph-' + rag(x) + '">' + (x == null ? 'n/a' : x.toFixed(2)) + '</span></td>'; }).join('') + (wtdOn ? '<td class="c"><span class="sph-h sph-' + rag(w) + '" style="opacity:.8">' + (w == null ? 'n/a' : w.toFixed(2)) + '</span></td>' : '') + '<td>' + chg(v.length > 1 ? lastv - first : null) + '</td><td>' + hit + ' of ' + v.length + '</td></tr>'; };
    L.forEach(function(s){ var w = D.wtd && D.wtd.sites[s.code]; h += siteRow(s, row(label(s), s.sph.slice(o), w ? w.sph : null)); });
    h += row(ST.cluster === 'all' ? 'Group' : esc(ST.cluster), W.map(function(_, j){ return groupWeek(o + j); }), groupWtd(), 'tot');
    return h + '</tbody></table></div><div class="sph-note">' + KEY() + '<div style="margin-top:6px">Each column is a week commencing Monday. 13 week change is the last week shown against the first.' + (prevQ ? ' These are the 13 weeks before the last 13, ranked on the last of them.' : '') + '</div></div></div>';
  }

  /* 08/12/2026 (Michael: comparison with the previous year, with sub comparisons under it: this week, last week, the month,
     13 weeks, the 13 before, 26 weeks). Every one is the same days or weeks 52 weeks earlier. */
  function pch(a, b){ if (a == null || !b) return '<span class="sph-na">n/a</span>'; var v = (a - b) / b * 100; if (Math.abs(v) < 0.05) return '<span class="sph-flat">0.0%</span>'; return '<span class="' + (v > 0 ? 'sph-up' : 'sph-dn') + '">' + (v > 0 ? '▲ +' : '▼ -') + Math.abs(v).toFixed(1) + '%</span>'; }
  function headMonth(){ var M = monthsOf(), keys = Object.keys(M).sort(), cur = D.wtd ? D.wtd.wc.slice(0, 7) : null; if (cur && keys.indexOf(cur) < 0) keys.push(cur); var hi = keys.length - 1; while (hi > 0 && (M[keys[hi]] || []).length < 2) hi--; return { M: M, key: keys[hi], cur: cur }; }
  function yoySubs(){
    var n = N(), H = headMonth(), P = [];
    if (D.wtd) P.push({ k: 'wk', lab: 'This week so far', sub: 'w/c ' + dm(D.wtd.wc) + ' to ' + dowdm(D.wtd.through) + ', against the same days last year', items: function(s){ return [wtdItem(s)]; } });
    P.push({ k: 'lw', lab: 'Last week', sub: 'w/c ' + dm(D.weeks[n - 1]) + ', against the same week last year', items: function(s){ return [wkItem(s, n - 1)]; } });
    if (n > 1) P.push({ k: 'pw', lab: 'Week before', sub: 'w/c ' + dm(D.weeks[n - 2]) + ', against the same week last year', items: function(s){ return [wkItem(s, n - 2)]; } });
    P.push({ k: 'mo', lab: MONTHS[+H.key.slice(5, 7) - 1], sub: MONTHS[+H.key.slice(5, 7) - 1] + (H.key === H.cur ? ' so far' : '') + ', every week whose Monday falls in it, against the same weeks last year', items: function(s){ var it = monthItems(s, H.key, H.M); return it.every(function(p){ return p[2] != null && p[3]; }) ? it : []; } });
    P.push({ k: 'q', lab: 'Last 13 weeks', grid: 1 });
    if (n > 13) P.push({ k: 'pq', lab: 'Previous 13 weeks', grid: 2 });
    if (n > 13) P.push({ k: 'h', lab: 'Last ' + n + ' weeks', sub: 'w/c ' + dm(D.weeks[0]) + ' to w/c ' + dm(D.weeks[n - 1]) + ', only the weeks with a figure in both years', items: function(s){ return D.weeks.map(function(_, i){ return wkItem(s, i); }); } });
    return P;
  }
  function viewYoy(){
    var P = yoySubs(); if (!P.some(function(p){ return p.k === ST.yv; })) ST.yv = 'q';
    var p = P.filter(function(x){ return x.k === ST.yv; })[0];
    var h = '<div class="sph-bar" style="margin:0 0 10px"><div class="sph-sub"><b>Year on year</b>' + (p.sub ? ' · ' + p.sub : p.grid === 2 ? ' · the 13 weeks before the last 13, week by week' : ' · week by week') + '</div><div class="sph-seg" role="group" aria-label="Year on year comparison">' + P.map(function(x){ return '<button data-yv="' + x.k + '" aria-pressed="' + (x.k === ST.yv) + '">' + esc(x.lab) + '</button>'; }).join('') + '</div></div>';
    return h + (p.grid ? yoyGrid(p.grid === 2) : yoyPeriod(p));
  }
  /* one period: SPH and covers, this year against last year, like for like */
  function yoyPeriod(p){
    var tot = sites().length, L = sites().map(function(s){ return { s: s, y: yoy(p.items(s)) }; }).sort(function(a, b){ return (b.y.d == null ? -99 : b.y.d) - (a.y.d == null ? -99 : a.y.d); });
    var h = '<div class="sph-card"><div class="sph-scroll"><table class="sph-t"><thead><tr><th class="l" colspan="2">Site</th><th>SPH<br>this year</th><th class="ly">SPH<br>last year</th><th class="ly">Year on year</th><th class="ly">Year on year<br>%</th><th>vs ' + gbp(D.target.now) + '</th><th class="c">Light</th><th>Covers<br>this year</th><th class="ly">Covers<br>last year</th><th class="ly">Covers<br>year on year</th></tr></thead><tbody>';
    var row = function(rk, lab, y, cls){ return '<tr' + (cls ? ' class="' + cls + '"' : '') + '><td class="rk">' + rk + '</td><td class="l">' + lab + '</td><td class="big">' + gbp(y.ty) + '</td><td class="ly">' + gbp(y.ly) + '</td><td class="ly">' + chg(y.d) + '</td><td class="ly">' + pch(y.ty, y.ly) + '</td><td>' + gap(y.ty) + '</td><td class="c">' + light(y.ty) + '</td><td>' + (y.n ? y.ct.toLocaleString('en-GB') : '<span class="sph-na">n/a</span>') + '</td><td class="ly">' + (y.n ? y.cl.toLocaleString('en-GB') : '<span class="sph-na">n/a</span>') + '</td><td class="ly">' + (y.n ? pch(y.ct, y.cl) : '<span class="sph-na">n/a</span>') + '</td></tr>'; };
    var gi = [], gl = 0, k = 0;
    L.forEach(function(x){ if (x.y.n) { gl++; gi = gi.concat(p.items(x.s)); } h += siteRow(x.s, row(x.y.n ? ++k : '', label(x.s) + (ST.cluster === 'all' ? clTag(x.s.cluster) : ''), x.y)); });
    h += row('', (ST.cluster === 'all' ? 'Group' : esc(ST.cluster)) + (gl < tot ? '<span class="sph-lfl">like for like, ' + gl + ' of ' + tot + ' sites</span>' : ''), yoy(gi), 'tot');
    return h + '</tbody></table></div><div class="sph-note">' + KEY() + '<div style="margin-top:6px">Ranked on the year on year change in SPH. Covers are for the same days in both years, so SPH and covers read together: SPH down with covers up is more guests spending less each. The light is this year against ' + gbp(D.target.now) + '. ' + LYNOTE() + '</div></div></div>';
  }
  /* 13 weeks, week by week, each against the same week last year (prevQ: the 13 weeks before the last 13) */
  function yoyGrid(prevQ){
    var n = prevQ ? Math.max(0, N() - 13) : N(), W = D.weeks.slice(Math.max(0, n - 13), n), o = n - W.length, tot = sites().length;
    var acc = function(s){ return yoy(W.map(function(_, j){ return wkItem(s, o + j); })); };
    var L = sites().map(function(s){ return { s: s, y: acc(s) }; }).sort(function(a, b){ return (b.y.d == null ? -99 : b.y.d) - (a.y.d == null ? -99 : a.y.d); });
    var cell = function(y){ if (y.d == null) return '<td class="c"><span class="sph-h sph-na">n/a</span></td>'; return '<td class="c"><span class="sph-h sph-' + (y.d >= 0 ? 'g' : 'r') + '" title="' + gbp(y.ty) + ' this year, ' + gbp(y.ly) + ' last year' + (y.n > 1 ? ', ' + y.n + ' sites like for like' : '') + '">' + (y.d >= 0 ? '+' : '-') + Math.abs(y.d).toFixed(2) + '</span></td>'; };
    var h = '<div class="sph-card"><div class="sph-scroll"><table class="sph-t heat"><thead><tr><th class="l">Site</th>' + W.map(function(w){ return '<th class="c">' + dm(w).replace(' ', '<br>') + '</th>'; }).join('') + '<th>13 wk<br>this year</th><th class="ly">13 wk<br>last year</th><th class="ly">Year on<br>year</th><th>Weeks up on<br>last year</th></tr></thead><tbody>';
    var row = function(lab, ys, y, cls){ var have = ys.filter(function(x){ return x.d != null; }), up = have.filter(function(x){ return x.d >= 0; }).length;
      return '<tr' + (cls ? ' class="' + cls + '"' : '') + '><td class="l">' + lab + '</td>' + ys.map(cell).join('') + '<td class="big">' + gbp(y.ty) + '</td><td class="ly">' + gbp(y.ly) + '</td><td class="ly">' + chg(y.d) + '</td><td>' + (have.length ? up + ' of ' + have.length : '<span class="sph-na">n/a</span>') + '</td></tr>'; };
    L.forEach(function(x){ h += siteRow(x.s, row(label(x.s), W.map(function(_, j){ return yoy([wkItem(x.s, o + j)]); }), x.y)); });
    var gi = []; sites().forEach(function(s){ W.forEach(function(_, j){ gi.push(wkItem(s, o + j)); }); });
    var gl = sites().filter(function(s){ return acc(s).n; }).length;
    h += row((ST.cluster === 'all' ? 'Group' : esc(ST.cluster)) + (gl < tot ? '<span class="sph-lfl">like for like, ' + gl + ' of ' + tot + ' sites</span>' : ''), W.map(function(_, j){ return groupYoy(o + j); }), yoy(gi), 'tot');
    return h + '</tbody></table></div><div class="sph-note"><div class="sph-key"><span><i class="sph-light sph-g"></i>Up on last year</span><span><i class="sph-light sph-r"></i>Down on last year</span></div><div style="margin-top:6px">Each cell is that week’s SPH less the same week last year, in pounds per cover; hover for both figures. The 13 week columns only count the weeks with a figure in both years. Ranked on year on year change. ' + LYNOTE() + '</div></div></div>';
  }

  /* ---------- site drill down (02/12/2026, Michael: click a site row for the weekly roll up of the Site CC Live tab's upsell
     cards and Ramen with a sushi card; click a card for the last 7 days, day by day) ---------- */
  /* 08/12/2026 (Michael): names on who sold what. data/upsell/names.json via sph.json; initials until a name is on file */
  function nm(c, i){ var N = (D.ups.names || {})[c] || {}; return N[i] || i; }
  function whoTable(c, list, cap){
    var M = {}; (list || []).forEach(function(r){ var k = nm(c, r[0]), p = M[k] = M[k] || [r[0], 0, 0, 0, 0, 0, 0, 0, 0, 0]; for (var i = 1; i < 10; i++) p[i] += r[i]; });      /* same name (e.g. QR code) is one row */
    var sv = Object.keys(M).map(function(k){ return M[k]; }).filter(function(r){ return r[5] >= 1; }).map(function(r){ return { r: r, t: r[1] + r[2] + r[3] + r[4] }; }).sort(function(a, b){ return b.t - a.t || b.r[5] - a.r[5]; });
    if (!sv.length) return '';
    var h = '<div class="sph-scroll" style="margin-top:12px"><table class="sph-t sph-dt"><thead><tr><th class="l">' + cap + '</th><th>Still</th><th>Sparkling</th><th>Edamame</th><th>Kimchi</th><th>Total upsells</th><th>Bills</th><th>Upsells vs bills</th><th>Ramen + sushi on 1 bill</th></tr></thead><tbody>';
    sv.forEach(function(x){ var r = x.r; h += '<tr><td class="l"><b>' + esc(nm(c, r[0])) + '</b></td><td>' + r[1] + '</td><td>' + r[2] + '</td><td>' + r[3] + '</td><td>' + r[4] + '</td><td class="big">' + x.t + '</td><td>' + r[5] + '</td><td><b>' + pc(per(x.t, r[5])) + '</b></td><td>' + r[7] + ' (' + pc(per(r[7], r[5])) + ' of bills)</td></tr>'; });
    return h + '</tbody></table></div>';
  }
  function siteRow(s, r){
    var open = ST.open === s.code;
    return r.replace('<tr', '<tr data-site="' + esc(s.code) + '" class="sph-click' + (open ? ' sph-open' : '') + '" title="Click for upsells and ramen with a sushi"') + (open ? '<tr class="sph-det"><td colspan="40"><div class="sph-detin">' + detail(s) + '</div></td></tr>' : '');
  }
  function detail(s){
    var U = D.ups, cw = D.wtd ? D.wtd.wc : null, wk = Object.keys(U.weeks).sort().filter(function(w){ return U.weeks[w][s.code]; }), closedW = wk.filter(function(w){ return w !== cw; });
    var opts = []; if (closedW.length) opts.push(['lw', 'Last week', closedW[closedW.length - 1]]); if (cw && U.weeks[cw] && U.weeks[cw][s.code]) opts.push(['wk', 'This week so far', cw]);
    if (closedW.length > 1) opts.push(['pw', 'Week before', closedW[closedW.length - 2]]);
    if (!opts.length) return '<div class="sph-empty">No upsell days on file for ' + esc(s.name) + ' yet.</div>';
    var o = opts.filter(function(x){ return x[0] === ST.dwk; })[0] || opts[0], a = U.weeks[o[2]][s.code], full = a.d >= 7 || o[0] === 'wk';
    var h = '<div class="sph-dhead"><div><div class="sph-eyebrow">' + esc(s.code) + ' ' + esc(s.name) + ' · weekly roll up · eat in</div><b>w/c ' + dm(o[2]) + '</b> <span class="sph-sub">' + a.d + ' day' + (a.d === 1 ? '' : 's') + ' on file' + (full ? '' : ' (the rest of this week lands with the backfill)') + ' · ' + (a.c || 0) + ' covers</span></div>';
    h += '<div class="sph-seg">' + opts.map(function(x){ return '<button data-dwk="' + x[0] + '" aria-pressed="' + (x[0] === o[0]) + '">' + x[1] + '</button>'; }).join('') + '</div></div>';
    h += '<div class="sph-dgrid">' + UL.map(function(nm, i){ return '<div class="sph-stat sph-dd" data-dd="1"><div class="l">' + nm + '</div><div class="v">' + a.u[i] + '</div><div class="s">' + n1(per(a.u[i], a.c)) + ' per 100 covers</div></div>'; }).join('');
    var r10 = a.b ? a.su / a.b * 10 : null;
    h += '<div class="sph-stat sph-dd sph-pair" data-dd="1"><div class="l">Ramen with a sushi</div><div class="v">' + n1(r10) + ' <small>sushi for every 10 ramen</small></div><div class="sph-pbar"><i style="width:' + Math.max(0, Math.min(100, (r10 || 0) * 10)) + '%"></i></div><div class="s"><b>' + a.b + '</b> ramen bowls, <b>' + a.su + '</b> sushi. Per 100 covers: <b>' + (a.c ? Math.round(a.b / a.c * 100) : 'n/a') + '</b> ramen, <b>' + (a.c ? Math.round(a.su / a.c * 100) : 'n/a') + '</b> sushi.</div><div class="s"><b>' + a.bb + ' of ' + a.rb + '</b> ramen tables also had sushi. ' + (a.rb - a.bb) + ' went out with no sushi.</div></div></div>';
    var wt = '';      /* 08/12/2026 (Michael): who sold what lives on the Individuals tab */
    if (!ST.dday) return h + wt + '<div class="sph-sub" style="margin-top:8px">Click any card for this week day by day, from Monday.</div>';
    /* 02/12/2026 (Michael): the day table is the selected week only, Monday to Sunday, never days from another week */
    var wkEnd = new Date(dt(o[2]).getTime() + 6 * 864e5).toISOString().slice(0, 10), dk = Object.keys(U.days).sort().filter(function(d){ return d >= o[2] && d <= wkEnd && U.days[d][s.code]; });
    h += '<div class="sph-scroll" style="margin-top:12px"><table class="sph-t sph-dt"><thead><tr><th class="l">w/c ' + dm(o[2]) + ', day by day</th><th>Still</th><th>Sparkling</th><th>Edamame</th><th>Kimchi</th><th>Upsells</th><th>Per 100 covers</th><th>Ramen bowls</th><th>Sushi</th><th>Sushi per 10 ramen</th><th>Ramen tables with sushi</th><th>Covers</th></tr></thead><tbody>';
    var T = { c: 0, u: [0, 0, 0, 0], b: 0, su: 0, rb: 0, bb: 0 };
    var line = function(lab, x, cls){ return '<tr' + (cls ? ' class="' + cls + '"' : '') + '><td class="l">' + lab + '</td><td>' + x.u[0] + '</td><td>' + x.u[1] + '</td><td>' + x.u[2] + '</td><td>' + x.u[3] + '</td><td class="big">' + tot(x) + '</td><td>' + n1(per(tot(x), x.c)) + '</td><td>' + x.b + '</td><td>' + x.su + '</td><td>' + n1(x.b ? x.su / x.b * 10 : null) + '</td><td>' + x.bb + ' of ' + x.rb + ' (' + pc(per(x.bb, x.rb)) + ')</td><td>' + (x.c || 0) + '</td></tr>'; };
    dk.forEach(function(d){ var x = U.days[d][s.code]; h += line(dowdm(d), x); T.c += x.c || 0; T.b += x.b; T.su += x.su; T.rb += x.rb; T.bb += x.bb; for (var i = 0; i < 4; i++) T.u[i] += x.u[i]; });
    if (dk.length > 1) h += line((o[0] === 'wk' ? 'Week so far' : 'Week') + ' (' + dk.length + ' days)', T, 'tot');
    return h + '</tbody></table></div>' + wt + (dk.length < 7 && o[0] !== 'wk' ? '<div class="sph-sub" style="margin-top:6px">' + dk.length + ' of 7 days on file for this week so far; the rest land with the backfill.</div>' : o[0] === 'wk' ? '<div class="sph-sub" style="margin-top:6px">Monday to ' + (dk.length ? dowdm(dk[dk.length - 1]) : 'date') + '. Each new day lands the next morning.</div>' : '');
  }

  /* ---------- upsells ---------- */
  var UL = ['Still water', 'Sparkling water', 'Edamame', 'Kimchi'];
  function upPeriods(){
    var U = D.ups, P = [], wk = Object.keys(U.weeks).sort(), dk = Object.keys(U.days).sort();
    if (dk.length) P.push({ k: 'day', lab: dowdm(dk[dk.length - 1]), sub: 'the last finished day', sites: U.days[dk[dk.length - 1]], srv: U.srv_day });
    var cw = D.wtd ? D.wtd.wc : null, closedW = wk.filter(function(w){ return w !== cw; });
    if (cw && U.weeks[cw]) P.push({ k: 'wk', lab: 'This week', sub: 'w/c ' + dm(cw) + ' so far', sites: U.weeks[cw], srv: U.srv[cw] || {} });
    if (closedW.length) { var lw = closedW[closedW.length - 1]; P.push({ k: 'lw', lab: 'Last week', sub: 'w/c ' + dm(lw), sites: U.weeks[lw], srv: U.srv[lw] || {}, wc: lw }); }
    var span = function(W, k, lab){
      var S = {}, V = {};
      W.forEach(function(w){ Object.keys(U.weeks[w]).forEach(function(c){ var a = U.weeks[w][c], t = S[c] = S[c] || { c: 0, u: [0, 0, 0, 0], b: 0, su: 0, t: 0, rb: 0, bb: 0 }; t.c += a.c; t.b += a.b; t.su += a.su; t.t += a.t; t.rb += a.rb; t.bb += a.bb; for (var i = 0; i < 4; i++) t.u[i] += a.u[i]; });
        Object.keys(U.srv[w] || {}).forEach(function(c){ var m = V[c] = V[c] || {}; U.srv[w][c].forEach(function(r){ var p = m[r[0]] = m[r[0]] || [r[0], 0, 0, 0, 0, 0, 0, 0, 0, 0]; for (var i = 1; i < 10; i++) p[i] += r[i]; }); }); });
      var VV = {}; Object.keys(V).forEach(function(c){ VV[c] = Object.keys(V[c]).map(function(i){ return V[c][i]; }); });
      P.push({ k: k, lab: lab + ' ' + W.length + ' weeks', sub: 'w/c ' + dm(W[0]) + ' to w/c ' + dm(W[W.length - 1]), sites: S, srv: VV, weeks: W });
    };
    if (closedW.length > 1) span(closedW.slice(-13), 'q', 'Last');
    if (closedW.length > 13) span(closedW.slice(-26, -13), 'pq', 'Previous');
    return P;
  }
  function tot(a){ return a.u[0] + a.u[1] + a.u[2] + a.u[3]; }
  function per(n, d, m){ return d ? n / d * (m || 100) : null; }
  function n1(v){ return v == null ? 'n/a' : v.toFixed(1); }
  function pc(v){ return v == null ? 'n/a' : Math.round(v) + '%'; }

  function upsells(){
    var U = D.ups, P = upPeriods(), vis = P.filter(function(p){ return !p.hidden; });
    var h = '<div class="sph-bar" style="margin-top:28px"><h3>Upsells and ramen bills</h3>';
    if (!vis.length) return h + '</div><div class="sph-card"><div class="sph-empty">No upsell days on file yet. The first finished day lands after the next morning pull.</div></div>';
    if (!ST.up || !vis.some(function(p){ return p.k === ST.up; })) ST.up = vis[0].k;
    var p = vis.filter(function(x){ return x.k === ST.up; })[0];
    h += '<div class="sph-seg" role="group" aria-label="Period">' + vis.map(function(x){ return '<button data-up="' + x.k + '" aria-pressed="' + (x.k === ST.up) + '">' + esc(x.lab) + '</button>'; }).join('') + '</div></div>';
    var inCl = {}; sites().forEach(function(s){ inCl[s.code] = s; });
    var rows = Object.keys(p.sites).filter(function(c){ return inCl[c]; }).map(function(c){ var a = p.sites[c]; return { s: inCl[c], a: a, tot: tot(a), p100: per(tot(a), a.c), rshare: per(a.rb, a.t), prb: per(tot(a), a.rb), both: per(a.bb, a.rb) }; });
    var G = { c: 0, u: [0, 0, 0, 0], b: 0, su: 0, t: 0, rb: 0, bb: 0 }; rows.forEach(function(r){ var a = r.a; G.c += a.c || 0; G.b += a.b; G.su += a.su; G.t += a.t; G.rb += a.rb; G.bb += a.bb; for (var i = 0; i < 4; i++) G.u[i] += a.u[i]; });
    var sk = ST.upSort, val = function(r){ return sk === 'tot' ? r.tot : sk === 'rb' ? r.a.rb : sk === 'prb' ? (r.prb || 0) : sk === 'both' ? (r.both || 0) : sk === 'rshare' ? (r.rshare || 0) : (r.p100 || 0); };
    rows.sort(function(a, b){ return val(b) - val(a); });
    var mx = Math.max.apply(null, rows.map(function(r){ return r.p100 || 0; }).concat([0.1]));
    h += '<div class="sph-stats" style="margin:0 0 14px">';
    h += '<div class="sph-stat"><div class="l">Upsells sold</div><div class="v">' + tot(G) + ' <small>units</small></div><div class="s">' + esc(p.sub) + '</div></div>';
    h += '<div class="sph-stat"><div class="l">Per 100 covers</div><div class="v">' + n1(per(tot(G), G.c)) + '</div><div class="s">' + G.c + ' covers</div></div>';
    h += '<div class="sph-stat"><div class="l">Bills with ramen</div><div class="v">' + G.rb + ' <small>of ' + G.t + ' bills (' + pc(per(G.rb, G.t)) + ')</small></div><div class="s">' + G.b + ' bowls</div></div>';
    h += '<div class="sph-stat"><div class="l">Upsells per 100 ramen bills</div><div class="v">' + n1(per(tot(G), G.rb)) + '</div><div class="s">' + pc(per(G.bb, G.rb)) + ' of ramen bills also had sushi</div></div></div>';
    var th = function(k, t){ return '<th data-sort="' + k + '"' + (sk === k ? ' class="on"' : '') + '>' + t + (sk === k ? ' ▼' : '') + '</th>'; };
    h += '<div class="sph-grid2"><div class="sph-card"><div class="sph-scroll"><table class="sph-t"><thead><tr><th class="l" colspan="2">Site</th><th>Still</th><th>Sparkling</th><th>Edamame</th><th>Kimchi</th>' + th('tot', 'Upsells') + th('p100', 'Per 100 covers') + th('rb', 'Bills with ramen') + th('rshare', 'Of all bills') + th('prb', 'Upsells per 100<br>ramen bills') + th('both', 'Ramen + sushi') + '</tr></thead><tbody>';
    rows.forEach(function(r, i){ var a = r.a; h += '<tr><td class="rk">' + (i + 1) + '</td><td class="l">' + label(r.s) + '</td><td>' + a.u[0] + '</td><td>' + a.u[1] + '</td><td>' + a.u[2] + '</td><td>' + a.u[3] + '</td><td class="big">' + r.tot + '</td><td><i class="sph-mini" style="width:' + Math.round((r.p100 || 0) / mx * 60) + 'px"></i><b>' + n1(r.p100) + '</b></td><td>' + a.rb + '</td><td>' + pc(r.rshare) + '</td><td>' + n1(r.prb) + '</td><td>' + pc(r.both) + '</td></tr>'; });
    h += '<tr class="tot"><td></td><td class="l">' + (ST.cluster === 'all' ? 'Group' : esc(ST.cluster)) + '</td><td>' + G.u[0] + '</td><td>' + G.u[1] + '</td><td>' + G.u[2] + '</td><td>' + G.u[3] + '</td><td>' + tot(G) + '</td><td>' + n1(per(tot(G), G.c)) + '</td><td>' + G.rb + '</td><td>' + pc(per(G.rb, G.t)) + '</td><td>' + n1(per(tot(G), G.rb)) + '</td><td>' + pc(per(G.bb, G.rb)) + '</td></tr>';
    h += '</tbody></table></div><div class="sph-note">Same figures as the Site CC Live tab: eat in, staff tabs out, units only. Click a column to rank on it. ' + (U.ndays < 14 ? 'Upsell history starts ' + dowdm(U.first) + ' (' + U.ndays + ' day' + (U.ndays === 1 ? '' : 's') + ' on file); week on week and 13 week views fill as the backfill and each new day land.' : 'History on file from ' + dm(U.first) + ' to ' + dm(U.last) + '.') + '</div></div>';
    /* 08/12/2026 (Michael): the name lists moved to the Individuals tab; this tab keeps sites only */
    h += '</div>';
    return h;
  }

  function render(){
    if (!ROOT) return; css();
    if (!D) { ROOT.innerHTML = '<div class="sph-card"><div class="sph-empty">' + (ERR ? 'The SPH feed could not be read (' + esc(ERR) + '). Nothing is wrong with the tills: try again in a minute.' : 'Loading SPH') + '</div></div>'; return; }
    if (D.sites.every(function(s){ return s.cluster !== ST.cluster; })) ST.cluster = 'all';
    setTimeout(fit, 0);
    ROOT.innerHTML = hero() + controls() + (ST.view === 'mom' ? viewMom() : ST.view === 'yoy' ? viewYoy() : ST.view === 'q' ? viewQ(false) : ST.view === 'pq' ? viewQ(true) : viewWow()) + upsells();
  }
  function fit(){ try { var c = ROOT.querySelector('.sph-det'); if (!c) return; var sc = c.closest('.sph-scroll'); if (sc && sc.clientWidth) ROOT.style.setProperty('--sph-w', (sc.clientWidth - 35) + 'px'); } catch (e) {} }
  function load(force){
    if (LOADING || (D && !force)) { render(); return; }
    LOADING = true; render();
    fetch('data/sph/sph.json?t=' + Math.floor(Date.now() / 600000), { cache: 'no-store' }).then(function(r){ if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then(function(d){ D = d; ERR = null; }).catch(function(e){ ERR = String(e && e.message || e); }).then(function(){ LOADING = false; render(); });
  }
  function init(){
    ROOT = document.getElementById('sphRoot'); if (!ROOT) return;
    ROOT.addEventListener('click', function(e){
      var b = e.target.closest ? e.target.closest('button,th[data-sort],[data-dd],tr[data-site]') : null; if (!b) return;
      if (b.dataset.dwk) ST.dwk = b.dataset.dwk; else if (b.dataset.dd) ST.dday = !ST.dday; else if (b.dataset.site) { ST.open = ST.open === b.dataset.site ? null : b.dataset.site; ST.dday = false; }
      else if (b.dataset.yv) ST.yv = b.dataset.yv; else if (b.dataset.view) ST.view = b.dataset.view; else if (b.dataset.cl) ST.cluster = b.dataset.cl; else if (b.dataset.up) ST.up = b.dataset.up; else if (b.dataset.sort) ST.upSort = b.dataset.sort; else return;
      save(); var y = window.scrollY; render(); window.scrollTo(0, y);
    });
    window.addEventListener && window.addEventListener('resize', fit);
    Array.prototype.forEach.call(document.querySelectorAll('.tabbtn[data-tab="sph"]'), function(b){ b.addEventListener('click', function(){ load(false); }); });
    var pn = document.getElementById('tab-sph'); if (pn && pn.classList.contains('active')) load(false);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
  window.SPH_VIEW = { reload: function(){ load(true); } };
})();
