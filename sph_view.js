/* =====================================================================
   SPH TAB  (AM Control Centre)
   ---------------------------------------------------------------------
   Reads data/sph/sph.json (builders/build_sph.py, rebuilt by .github/workflows/sph-tab.yml). Nothing else on the page
   is touched: this file only fills #sphRoot inside #tab-sph.
   08/12/2026 (Michael): rebuilt to the Site CC SPH tab layout, for all sites.
     - period tabs under the SPH title: Yesterday, This week, Week view, Month, YOY. Opens on This week. No commentary headline.
     - sub tabs: Week view has Last week, Last 4 weeks, Last 13 weeks. Month has the last six months, then Quarter to date
       and Last quarter (calendar quarters).
     - four cards: SPH for the period with the gap to the target, This time last year (blue), Against last year, Target.
       The cards show the group, covers weighted, or the region picked in the filter.
     - under the cards, one site table for the chosen period: site, SPH, against target, against last year, traffic light.
       Every table header sorts its table. Click a site for its own figures.
     - each tab shows only its own period: month on month only under Month, year on year (month by month, then the week by
       week chart) only under YOY, week on week and the 13 week chart only under Week view.
     - tables centred, no covers columns, last year always in blue (#2563EB), everything else Maki orange.
     - names stay off this tab (who sold what lives on the Individuals tab), no annotation here (that stays on the Site CC).
   08/12/2026 19:15 (Michael: look at this from the site perspective, then the league table perspective; individuals keep
     their own tab). Two headers inside the tab: Site (the group, a region or one site picked from the chips: cards, then the
     period's own tables and chart) and League table (every site ranked for the period, places moved against the period
     before, then the regions). Click a site in the league table to open it under Site.
   09/12/2026 (Michael: where did the table go, and the League table is not needed, everything can sit on Site):
     the League table header is gone. The all sites table under Site carries it all again: place and places moved,
     the last 13 weeks as a line (dotted line is the target), SPH with arrows against target, the period before and
     last year, the light, then items sold (upsells), upsells against bills and ramen + sushi on 1 bill, all for the
     period picked. Upsells by item sits under it. The date the figures are live to sits next to the SPH title.
   Standing rulings kept: target 23.50 now (OKR), then 25, then 30. A week belongs to the month its Monday falls in.
     RAG: green at or above target, amber within 2.00 below, red further below. Last year is the same weekdays 52 weeks
     earlier (364 days back), sit in sales per cover from last year's cash up (ly / lyc, and dsph day by day).
     Year on year is like for like: only the sites, weeks and days with a figure in both years.
   ===================================================================== */
(function(){
  var ROOT, D = null, ERR = null, LOADING = false;
  var ST = { view: 'site', site: null, per: 'wk', sub: {}, cluster: 'all', sort: {}, wow: true, upo: false, upx: {} };
  try { var sv = JSON.parse(localStorage.getItem('amcc_sph_v2') || '{}'); if (sv.cluster) ST.cluster = sv.cluster; } catch (e) {}
  function save(){ try { localStorage.setItem('amcc_sph_v2', JSON.stringify({ cluster: ST.cluster })); } catch (e) {} }
  var MON3 = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'], DOW = ['Sunday','Monday','Tuesday','Wednesday','Thursday','Friday','Saturday'];
  var MONTHS = ['January','February','March','April','May','June','July','August','September','October','November','December'];
  var NA = '<span class="sph-na">n/a</span>';
  function dt(iso){ return new Date(iso + 'T00:00:00Z'); }
  function dm(iso){ var x = dt(iso); return x.getUTCDate() + ' ' + MON3[x.getUTCMonth()]; }
  function dayName(iso){ return DOW[dt(iso).getUTCDay()]; }
  function esc(s){ return String(s == null ? '' : s).replace(/[&<>"]/g, function(c){ return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function money(v){ return v == null ? NA : '£' + v.toFixed(2); }
  function num(v){ return v == null ? '' : v.toFixed(4); }
  function T(){ return D.target.now; }
  function rag(v){ return v == null ? 'n' : v >= T() ? 'g' : (!(window.OKR27 && window.OKR27.on()) && v >= T() - 2) ? 'a' : 'r'; }   /* 2027: red below the target, no amber */
  function pill(c, t){ return '<span class="sph-pill ' + c + '">' + t + '</span>'; }
  function gapPill(v){ return v == null ? '' : ' ' + pill(rag(v), (v >= T() ? '+' : '-') + '£' + Math.abs(v - T()).toFixed(2)); }
  function chg(a, b){ if (a == null || b == null) return NA; var d = a - b; if (Math.abs(d) < 0.005) return '<span class="sph-na">= £0.00</span>'; return '<span class="' + (d > 0 ? 'sph-up' : 'sph-dn') + '">' + (d > 0 ? '▲ +' : '▼ -') + '£' + Math.abs(d).toFixed(2) + '</span>'; }
  function light(v){ var r = rag(v); return '<span class="sph-light ' + r + '" title="' + (r === 'g' ? 'At or above ' : r === 'a' ? 'Within £2.00 of ' : r === 'r' ? 'More than £2.00 under ' : 'No figure against ') + '£' + T().toFixed(2) + '"></span>'; }
  function sites(){ return D.sites.filter(function(s){ return ST.cluster === 'all' || s.cluster === ST.cluster; }); }
  function scope(){ return ST.cluster === 'all' ? 'Group' : ST.cluster; }
  function clAb(c){ return String(c || '').split(/\s+/).map(function(w){ return w.charAt(0); }).join(''); }

  function css(){
    if (document.getElementById('sph-css')) return;
    var st = document.createElement('style'); st.id = 'sph-css';
    st.textContent = [
      '#sphRoot{--ly:#2563EB;--ly-bg:#EFF4FF;--mo-deep:#C43E12;--mo-ring:#F6C3B0;font-variant-numeric:tabular-nums}',
      /* 08/12/2026 18:58 (Michael: this can be cleaned up): one control bar. Title, periods and the region filter on one line,
         the sub periods as quiet underlined text beneath. Only the period carries solid orange. */
      '#sphRoot .sph-bar{background:var(--surface);border:1px solid var(--line,#e2e8f0);border-radius:14px;box-shadow:var(--shadow);padding:8px 10px 8px 18px;margin-bottom:14px}',
      '#sphRoot .sph-top{display:flex;align-items:center;gap:8px 18px;flex-wrap:wrap}',
      '#sphRoot .sph-top h2{margin:0;font-size:20px;font-weight:800;letter-spacing:-.01em;color:var(--ink)}',
      '#sphRoot .sph-seg{display:inline-flex;gap:2px;flex-wrap:wrap;background:var(--surface-2);border:1px solid var(--line,#e2e8f0);border-radius:10px;padding:3px}',
      '#sphRoot .sph-seg button{border:0;background:transparent;border-radius:8px;padding:6px 13px;font:inherit;font-size:13px;font-weight:700;color:var(--ink-2);cursor:pointer;transition:background .15s,color .15s}',
      '#sphRoot .sph-seg button:hover{color:var(--ink)}',
      '#sphRoot .sph-seg button[aria-pressed="true"]{background:var(--maki-orange);color:#fff}',
      '#sphRoot .sph-seg.rg{margin-left:auto;background:transparent;border:0;padding:0}',
      '#sphRoot .sph-seg.rg button{font-size:12.5px;font-weight:600;padding:6px 10px}',
      '#sphRoot .sph-seg.rg button[aria-pressed="true"]{background:var(--maki-orange-bg);color:var(--mo-deep);font-weight:700}',
      '#sphRoot .sph-seg.sub{background:transparent;border:0;border-top:1px solid var(--line,#e2e8f0);border-radius:0;padding:6px 0 0;margin-top:8px;gap:4px;display:flex}',
      '#sphRoot .sph-seg.sub button{font-size:12.5px;font-weight:600;padding:3px 10px 5px;border-radius:0;border-bottom:2px solid transparent;color:var(--ink-2)}',
      '#sphRoot .sph-seg.sub button[aria-pressed="true"]{background:transparent;color:var(--ink);font-weight:800;border-bottom-color:var(--maki-orange)}',
      '#sphRoot .sph-card .sph-seg{align-self:flex-start}',
      '#sphRoot .sph-head{display:flex;align-items:flex-end;gap:4px 22px;flex-wrap:wrap;border-bottom:2px solid var(--line,#e2e8f0);margin-bottom:14px}',
      '#sphRoot .sph-head h2{margin:0 0 8px;font-size:24px;font-weight:800;letter-spacing:-.01em;color:var(--ink)}',
      '#sphRoot .sph-head button{border:0;background:transparent;font:inherit;font-size:15px;font-weight:800;color:var(--ink-2);padding:8px 14px 10px;cursor:pointer;border-bottom:3px solid transparent;margin-bottom:-2px}',
      '#sphRoot .sph-head button:hover{color:var(--ink)}#sphRoot .sph-head button[aria-pressed="true"]{color:var(--mo-deep);border-bottom-color:var(--maki-orange)}',
      '#sphRoot .sph-bar{padding-left:10px}',
      '#sphRoot .sph-seg.pick{display:flex;background:transparent;border:0;border-top:1px solid var(--line,#e2e8f0);border-radius:0;padding:8px 0 0;margin-top:8px;gap:4px}',
      '#sphRoot .sph-seg.pick button{font-size:12px;font-weight:700;padding:4px 9px;border:1px solid var(--line,#e2e8f0);border-radius:999px;background:#fff}',
      '#sphRoot .sph-seg.pick button[aria-pressed="true"]{background:var(--ink);border-color:var(--ink);color:#fff}',
      '#sphRoot .sph-mv{font-weight:700;font-size:12px}#sphRoot .sph-rk{color:var(--ink-3);font-weight:700}',
      '#sphRoot .sph-live{margin:0 0 11px -10px;font-size:12px;font-weight:700;color:var(--mo-deep);background:#FFF1EB;border:1px solid var(--mo-ring);border-radius:999px;padding:3px 10px;white-space:nowrap}',
      '#sphRoot .sph-spark{display:block;margin:0 auto}#sphRoot .sph-t[data-k="sites"] td,#sphRoot .sph-t[data-k="sites"] th{white-space:nowrap;padding-left:6px;padding-right:6px}',
      '#sphRoot .sph-grid{display:grid;gap:14px;grid-template-columns:repeat(4,minmax(0,1fr));margin-bottom:14px}',
      '#sphRoot .sph-card{background:var(--surface);border:1px solid var(--line,#e2e8f0);border-radius:14px;padding:16px 18px;box-shadow:var(--shadow);display:flex;flex-direction:column;gap:8px;min-width:0;margin-bottom:14px}',
      '#sphRoot .sph-grid .sph-card{margin-bottom:0}',
      '#sphRoot .sph-llab{color:var(--ink-2);font-weight:700;font-size:12.5px}',
      '#sphRoot .sph-big{font-size:30px;font-weight:800;letter-spacing:-.02em;line-height:1.05;color:var(--ink)}',
      '#sphRoot .sph-big .sph-pill{vertical-align:6px;margin-left:6px}',
      '#sphRoot .sph-small{color:var(--ink-2);font-size:12.5px}',
      '#sphRoot .sph-card.ly{background:var(--ly-bg);border-color:#C7D7FE}#sphRoot .sph-card.ly .sph-big,#sphRoot .sph-card.ly .sph-llab{color:var(--ly)}',
      '#sphRoot .sph-pill{display:inline-flex;align-items:center;gap:6px;height:24px;padding:0 10px;border-radius:999px;font-size:11.5px;font-weight:700;white-space:nowrap;border:1px solid transparent;letter-spacing:0}',
      '#sphRoot .sph-pill.g{background:var(--green-bg);color:#047857;border-color:var(--green-ring)}#sphRoot .sph-pill.a{background:var(--amber-bg);color:#92400e;border-color:var(--amber-ring)}',
      '#sphRoot .sph-pill.r{background:var(--red-bg);color:#b91c1c;border-color:var(--red-ring)}#sphRoot .sph-pill.n{background:var(--surface-2);color:var(--ink-2);border-color:var(--line,#e2e8f0)}',
      '#sphRoot .sph-ch{display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap}',
      '#sphRoot .sph-ch h3{margin:0;font-size:12px;font-weight:800;letter-spacing:.08em;text-transform:uppercase;color:var(--ink)}',
      '#sphRoot .sph-chips{display:flex;flex-wrap:wrap;gap:8px;align-items:center}',
      '#sphRoot .sph-btn{display:inline-flex;align-items:center;justify-content:center;height:30px;padding:0 14px;border-radius:10px;border:1px solid var(--line,#e2e8f0);background:#fff;color:var(--ink);font:inherit;font-weight:700;font-size:13px;cursor:pointer}',
      '#sphRoot .sph-tog{cursor:pointer}',
      '#sphRoot .sph-scroll{overflow-x:auto}',
      '#sphRoot .sph-t{width:100%;border-collapse:collapse;font-size:13px}',
      '#sphRoot .sph-t th,#sphRoot .sph-t td{padding:6px 10px;text-align:center;border-bottom:1px solid var(--line,#eee);white-space:nowrap;color:var(--ink)}',
      '#sphRoot .sph-t th:first-child,#sphRoot .sph-t td:first-child{text-align:left}',
      '#sphRoot .sph-t th{font-size:11px;text-transform:uppercase;letter-spacing:.04em;color:var(--ink-2);font-weight:600;cursor:pointer;user-select:none;background:transparent}',
      '#sphRoot .sph-t th:hover,#sphRoot .sph-t th[aria-sort]{color:var(--mo-deep)}',
      '#sphRoot .sph-t th[aria-sort="ascending"]:after{content:" \\25B2";font-size:9px}#sphRoot .sph-t th[aria-sort="descending"]:after{content:" \\25BC";font-size:9px}',
      '#sphRoot .sph-t .lyc{color:var(--ly)}',
      '#sphRoot .sph-t tr.sph-p{cursor:pointer}#sphRoot .sph-t tr.sph-p:hover>td,#sphRoot .sph-t tr.sph-p.on>td,#sphRoot .sph-t tr.sph-sel>td{background:var(--maki-orange-bg)}',
      '#sphRoot .sph-t tr.sph-tot>td{font-weight:700;border-top:2px solid var(--line,#e2e8f0);border-bottom:0}',
      '#sphRoot .sph-car{display:inline-block;width:12px;color:var(--maki-orange);font-size:11px}#sphRoot .sph-t tr.sph-d .sph-t td:first-child,#sphRoot .sph-t tr.sph-d .sph-t th:first-child{text-align:left}',
      '#sphRoot .sph-t tr.sph-d>td{padding:14px 14px 4px;border-left:3px solid var(--maki-orange);background:var(--surface-2);white-space:normal;text-align:left}',
      '#sphRoot .sph-cl{display:inline-block;font-size:10.5px;font-weight:700;color:var(--ink-2);background:var(--surface-2);border:1px solid var(--line,#e2e8f0);border-radius:999px;padding:1px 6px;margin-left:6px}',
      '#sphRoot .sph-up{color:#047857;font-weight:700}#sphRoot .sph-dn{color:#b91c1c;font-weight:700}#sphRoot .sph-na{color:var(--ink-3)}',
      '#sphRoot .sph-light{display:inline-block;width:12px;height:12px;border-radius:50%;vertical-align:middle}',
      '#sphRoot .sph-light.g{background:var(--green)}#sphRoot .sph-light.a{background:var(--amber)}#sphRoot .sph-light.r{background:var(--red)}#sphRoot .sph-light.n{background:var(--ink-3);opacity:.4}',
      '#sphRoot .sph-leg{display:flex;gap:14px;align-items:center;flex-wrap:wrap;font-size:11.5px;font-weight:700;color:var(--ink-2)}#sphRoot .sph-leg span{display:inline-flex;align-items:center;gap:5px}',
      '#sphRoot .sph-leg i{display:inline-block;width:10px;height:10px;border-radius:3px;background:var(--ink-3)}#sphRoot .sph-leg b{display:inline-block;width:14px;border-top:3px solid var(--ly)}#sphRoot .sph-leg b.t{border-top:2px dashed var(--maki-orange)}',
      '#sphRoot .sph-bars{display:flex;align-items:flex-end;gap:8px;height:170px;position:relative;padding-top:6px}',
      '#sphRoot .sph-bars:after{content:"";position:absolute;left:0;right:0;bottom:calc(22px + (100% - 46px) * var(--t));border-top:2px dashed var(--maki-orange);opacity:.7;pointer-events:none}',
      '#sphRoot .sph-bars .sb{flex:1;min-width:0;display:flex;flex-direction:column;align-items:center;height:100%}#sphRoot .sph-bars .v{font-size:11px;font-weight:700;height:18px;color:var(--ink-2)}',
      '#sphRoot .sph-bars .bw{flex:1;width:100%;display:flex;align-items:flex-end;min-height:0;position:relative}#sphRoot .sph-bars .b{width:100%;border-radius:6px 6px 0 0;background:var(--ink-3)}',
      '#sphRoot .sph-bars .b.g{background:var(--green)}#sphRoot .sph-bars .b.a{background:var(--amber)}#sphRoot .sph-bars .b.r{background:var(--red)}',
      '#sphRoot .sph-bars .ly{position:absolute;left:8%;right:8%;border-top:3px solid var(--ly);border-radius:2px;pointer-events:none}',
      '#sphRoot .sph-bars .t{font-size:10.5px;color:var(--ink-3);height:22px;line-height:22px;white-space:nowrap}',
      '#sphRoot .sph-note{font-size:12px;color:var(--ink-2)}',
      '#sphRoot .sph-empty{padding:20px;text-align:center;color:var(--ink-2);font-size:13px}',
      '@media (max-width:1000px){#sphRoot .sph-grid{grid-template-columns:repeat(2,minmax(0,1fr))}}'
    ].join('\n');
    document.head.appendChild(st);
  }

  /* ---------- figures ----------
     A unit is one closed week ('w' + index in D.weeks), the week in progress ('wtd') or one day ('d' + ISO date, from dsph).
     An item is [SPH, covers, last year SPH, last year covers] for one site and one unit. Everything is covers weighted.
     Like for like: last year, and this year against it, only count the items with a figure in both years. */
  function item(s, u){
    if (u === 'wtd') { var w = D.wtd && D.wtd.sites[s.code]; return w ? [w.sph, w.cov, w.ly == null ? null : w.ly, w.lyc] : null; }
    if (u.charAt(0) === 'd') { var r = (D.dsph || {})[u.slice(1)]; return r && r[s.code] || null; }
    var i = +u.slice(1); return [s.sph[i], s.cov[i], s.ly ? s.ly[i] : null, s.lyc ? s.lyc[i] : null];
  }
  function agg(list, units){
    var g = 0, c = 0, lg = 0, lc = 0, yg = 0, yc = 0;
    units.forEach(function(u){ list.forEach(function(s){ var p = item(s, u); if (!p || p[0] == null || !p[1]) return; g += p[0] * p[1]; c += p[1]; if (p[2] != null && p[3]) { lg += p[0] * p[1]; lc += p[1]; yg += p[2] * p[3]; yc += p[3]; } }); });
    return { sph: c ? g / c : null, cov: c || null, ly: yc ? yg / yc : null, lyc: yc || null, lty: lc ? lg / lc : null, d: yc && lc ? lg / lc - yg / yc : null, cp: yc ? Math.round((lc - yc) / yc * 100) : null };
  }
  function months(){
    var M = {}; D.weeks.forEach(function(w, i){ var k = w.slice(0, 7); (M[k] = M[k] || { k: k, u: [], part: false }).u.push('w' + i); });
    if (D.wtd) { var k = D.wtd.wc.slice(0, 7); M[k] = M[k] || { k: k, u: [], part: false }; M[k].u.push('wtd'); M[k].part = true; }
    return Object.keys(M).sort().map(function(k){ M[k].lab = MONTHS[+k.slice(5) - 1] + ' ' + k.slice(0, 4); return M[k]; });
  }
  function qOf(k){ return k.slice(0, 4) + 'Q' + (Math.floor((+k.slice(5) - 1) / 3) + 1); }
  function period(){
    var n = D.weeks.length, per = ST.per, P = { per: per, subs: [], units: [], selW: [], selM: [] }, MO = months(), cur = MO.length ? MO[MO.length - 1] : null, i;
    var wk = function(a, b){ var o = []; for (var j = Math.max(0, a); j < b; j++) o.push('w' + j); return o; }, mu = function(L){ var o = []; L.forEach(function(m){ o = o.concat(m.u); }); return o; };
    P.prev = []; P.prevLab = 'the period before';
    if (per === 'yd') { var dk = Object.keys(D.dsph || {}).sort(), yd = dk.length ? dk[dk.length - 1] : null; P.units = yd ? ['d' + yd] : []; if (dk.length > 1) P.prev = ['d' + dk[dk.length - 2]]; P.prevLab = 'the day before'; P.lab = 'Yesterday' + (yd ? ' · ' + dayName(yd) + ' ' + dm(yd) : ''); P.lyl = yd ? 'same ' + dayName(yd) + ' last year' : 'last year'; }
    else if (per === 'wv') { P.subs = [['w1', 'Last week'], ['w4', 'Last 4 weeks'], ['w13', 'Last 13 weeks']]; var sw = ST.sub.wv || 'w1'; ST.sub.wv = sw; var k = sw === 'w4' ? 4 : sw === 'w13' ? 13 : 1;
      for (i = Math.max(0, n - k); i < n; i++) { P.units.push('w' + i); P.selW.push(D.weeks[i]); }
      P.lab = (k === 1 ? 'Last week' : 'Last ' + P.units.length + ' weeks') + (P.selW.length ? ' · w/c ' + dm(P.selW[0]) + (P.selW.length > 1 ? ' to ' + dm(P.selW[P.selW.length - 1]) : '') : ''); P.lyl = k === 1 ? 'same week last year' : 'same weeks last year'; P.prev = wk(n - 2 * k, n - k); P.prevLab = k === 1 ? 'the week before' : 'the ' + k + ' weeks before'; }
    else if (per === 'mo') { var cq = cur ? qOf(cur.k) : '', qs = MO.map(function(m){ return qOf(m.k); }).filter(function(q, j, a){ return a.indexOf(q) === j; }), pq = qs.indexOf(cq) > 0 ? qs[qs.indexOf(cq) - 1] : null;
      P.subs = MO.slice(-6).reverse().map(function(m){ return [m.k, MON3[+m.k.slice(5) - 1] + (m.part ? ' so far' : '')]; }); if (cq) P.subs.push(['qtd', 'Quarter to date']); if (pq) P.subs.push(['lq', 'Last quarter']);
      var sm = ST.sub.mo && P.subs.some(function(x){ return x[0] === ST.sub.mo; }) ? ST.sub.mo : (cur ? cur.k : null); ST.sub.mo = sm;
      var sel = sm === 'qtd' ? MO.filter(function(m){ return qOf(m.k) === cq; }) : sm === 'lq' ? MO.filter(function(m){ return qOf(m.k) === pq; }) : MO.filter(function(m){ return m.k === sm; });
      var part = false; sel.forEach(function(m){ P.units = P.units.concat(m.u); P.selM.push(m.k); if (m.part) part = true; });
      var ql = function(q){ return 'Q' + q.slice(5) + ' ' + q.slice(0, 4); };
      P.lab = sm === 'qtd' ? ql(cq) + ' to date' : sm === 'lq' ? ql(pq) : (sel[0] ? sel[0].lab + (part ? ' so far' : '') : 'Month'); P.lyl = 'same weeks last year';
      if (sm === 'qtd') { P.prev = mu(MO.filter(function(m){ return qOf(m.k) === pq; })); P.prevLab = 'last quarter'; }
      else if (sm === 'lq') { var ppq = qs.indexOf(pq) > 0 ? qs[qs.indexOf(pq) - 1] : null; P.prev = mu(MO.filter(function(m){ return qOf(m.k) === ppq; })); P.prevLab = 'the quarter before'; }
      else { var mi = MO.indexOf(sel[0]); P.prev = mi > 0 ? MO[mi - 1].u : []; P.prevLab = 'the month before'; } }
    else if (per === 'yoy') { for (i = Math.max(0, n - 13); i < n; i++) P.units.push('w' + i); P.lab = 'Last ' + P.units.length + ' weeks'; P.lyl = 'same ' + P.units.length + ' weeks last year'; P.prev = wk(n - 26, n - 13); P.prevLab = 'the 13 weeks before'; }
    else { P.units = D.wtd ? ['wtd'] : []; P.lab = 'This week' + (D.wtd ? ' · w/c ' + dm(D.wtd.wc) : ''); P.lyl = 'same days last year'; P.prev = wk(n - 1, n); P.prevLab = 'last week'; }
    return P;
  }

  /* ---------- the four cards ---------- */
  function cards(list, P, who, pos){
    var a = agg(list, P.units), one = list.length === 1 && who !== scope(), per = list.map(function(s){ return agg([s], P.units); });
    var have = per.filter(function(x){ return x.sph != null; }).length, lfl = per.filter(function(x){ return x.ly != null; }).length, at = per.filter(function(x){ return x.sph != null && x.sph >= T(); }).length;
    var cv = function(v){ return v.toLocaleString('en-GB') + ' covers'; };
    var h = '<div class="sph-grid"><div class="sph-card"><div class="sph-llab">SPH · ' + esc(who) + ' · ' + P.lab + '</div><div class="sph-big">' + money(a.sph) + gapPill(a.sph) + '</div><div class="sph-small">' + (a.cov != null ? cv(a.cov) + (one ? '' : ' · ' + have + ' site' + (have === 1 ? '' : 's') + ', covers weighted') : 'No finished day yet') + '</div></div>';
    h += '<div class="sph-card ly"><div class="sph-llab">This time last year</div><div class="sph-big">' + money(a.ly) + '</div><div class="sph-small">' + (a.lyc != null ? cv(a.lyc) + ' · ' + P.lyl : 'No figure on file for last year') + '</div></div>';
    h += '<div class="sph-card"><div class="sph-llab">Against last year</div><div class="sph-big">' + (a.d == null ? NA : (a.d >= 0 ? '+' : '-') + '£' + Math.abs(a.d).toFixed(2) + ' ' + pill(a.d >= 0 ? 'g' : 'r', a.d >= 0 ? 'up' : 'down')) + '</div><div class="sph-small">' + (a.d == null ? '' : 'covers ' + (a.cp >= 0 ? '+' : '') + a.cp + '%' + (!one && lfl < have ? ' · like for like, ' + lfl + ' of ' + have + ' sites (£' + a.lty.toFixed(2) + ' this year)' : '')) + '</div></div>';
    h += '<div class="sph-card"><div class="sph-llab">Target</div><div class="sph-big">' + money(T()) + '</div><div class="sph-small">' + (one ? (pos ? pos + ' · ' : '') : at + ' of ' + have + ' sites at or above · ') + 'then ' + D.target.ladder.slice(1).map(function(x){ return '£' + x.toFixed(2); }).join(', then ') + '</div></div></div>';
    return h;
  }

  /* ---------- the period's own tables and chart, for the group, a region or one site ---------- */
  function tbl(key, heads, rows){ return '<div class="sph-scroll"><table class="sph-t" data-k="' + esc(key) + '"><thead><tr>' + heads.map(function(x){ return '<th' + (x === 'Last year' ? ' class="lyc"' : '') + '>' + x + '</th>'; }).join('') + '</tr></thead><tbody>' + rows.join('') + '</tbody></table></div>'; }
  function cell(v, html, cls){ return '<td' + (cls ? ' class="' + cls + '"' : '') + ' data-v="' + num(v) + '">' + html + '</td>'; }
  function diff(a, b){ return a == null || b == null ? null : a - b; }
  function momTable(list, P, id){
    var MO = months(), m6 = MO.slice(-6), rows = m6.slice().reverse().map(function(m){ var i = MO.indexOf(m), a = agg(list, m.u), p = i > 0 ? agg(list, MO[i - 1].u) : { sph: null };
      return '<tr' + (P.selM.indexOf(m.k) >= 0 ? ' class="sph-sel"' : '') + '><td data-v="' + m.k + '"><b>' + m.lab + '</b>' + (m.part ? ' ' + pill('n', 'so far') : '') + '</td>' + cell(a.sph, '<b>' + money(a.sph) + '</b>') + cell(diff(a.sph, T()), chg(a.sph, T())) + cell(diff(a.sph, p.sph), chg(a.sph, p.sph)) + '</tr>'; });
    return '<div class="sph-card"><div class="sph-ch"><h3>Month on month</h3>' + pill('n', 'A week counts in the month its Monday falls in') + '</div>' + tbl('mom' + id, ['Month', 'SPH', 'Against target', 'Against the month before'], rows) + '</div>';
  }
  function yoyTable(list, id){
    var rows = months().slice(-6).reverse().map(function(m){ var a = agg(list, m.u), ty = a.ly != null ? a.lty : a.sph;
      return '<tr><td data-v="' + m.k + '"><b>' + m.lab + '</b>' + (m.part ? ' ' + pill('n', 'so far') : '') + '</td>' + cell(ty, '<b>' + money(ty) + '</b>') + cell(a.ly, '<b>' + money(a.ly) + '</b>', 'lyc') + cell(a.d, chg(a.ly == null ? null : a.lty, a.ly)) + '</tr>'; });
    return '<div class="sph-card"><div class="sph-ch"><h3>Year on year · month by month</h3>' + pill('n', 'Same weeks 52 weeks back, like for like') + '</div>' + tbl('yoy' + id, ['Month', 'This year', 'Last year', 'Change'], rows) + '</div>';
  }
  function last13(){ var n = D.weeks.length, ix = []; for (var i = Math.max(0, n - 13); i < n; i++) ix.push(i); return ix; }
  function chart(list, title){
    var ix = last13(), S = ix.map(function(i){ return agg(list, ['w' + i]); }), t = T(), all = [];
    S.forEach(function(o){ if (o.sph != null) all.push(o.sph); if (o.ly != null) all.push(o.ly); });
    var mx = Math.max.apply(null, all.concat([t + 1])), mn = Math.min.apply(null, all.concat([t - 3])) - 1, ht = function(v){ return Math.max(4, Math.round((v - mn) / (mx - mn) * 100)); };
    var h = '<div class="sph-card"><div class="sph-ch"><h3>' + title + '</h3><div class="sph-leg"><span><i></i>This year</span><span><b></b>Last year</span><span><b class="t"></b>Target</span></div></div><div class="sph-bars" style="--t:' + ((t - mn) / (mx - mn)).toFixed(3) + '">';
    S.forEach(function(o, j){ var v = o.sph, l = o.ly, w = D.weeks[ix[j]];
      h += '<div class="sb" title="w/c ' + dm(w) + ': ' + (v == null ? 'n/a' : '£' + v.toFixed(2)) + ', last year ' + (l == null ? 'n/a' : '£' + l.toFixed(2)) + '"><div class="v">' + (v == null ? '' : v.toFixed(2)) + '</div><div class="bw"><div class="b ' + rag(v) + '" style="height:' + (v == null ? 0 : ht(v)) + '%"></div>' + (l == null ? '' : '<i class="ly" style="bottom:' + ht(l) + '%"></i>') + '</div><div class="t">' + dm(w) + '</div></div>'; });
    return h + '</div></div>';
  }
  function wowTable(list, P, id, toggle){
    var ix = last13(), open = !toggle || ST.wow !== false, rows = ix.slice().reverse().map(function(i){ var a = agg(list, ['w' + i]), p = i > 0 ? agg(list, ['w' + (i - 1)]) : { sph: null }, w = D.weeks[i];
      return '<tr' + (P.selW.indexOf(w) >= 0 ? ' class="sph-sel"' : '') + '><td data-v="' + w + '"><b>w/c ' + dm(w) + '</b></td>' + cell(a.sph, '<b>' + money(a.sph) + '</b>') + cell(diff(a.sph, T()), chg(a.sph, T())) + cell(diff(a.sph, p.sph), chg(a.sph, p.sph)) + cell(a.ly, '<b>' + money(a.ly) + '</b>', 'lyc') + cell(a.d, chg(a.ly == null ? null : a.lty, a.ly)) + '</tr>'; });
    return '<div class="sph-card"><div class="sph-ch' + (toggle ? ' sph-tog" data-wow="1' : '') + '"><h3>Week on week</h3><div class="sph-chips">' + pill('n', 'Last 13 weeks') + (toggle ? '<button class="sph-btn">' + (open ? 'Close' : 'Open') + '</button>' : '') + '</div></div>' + (open ? tbl('wow' + id, ['Week', 'SPH', 'Against target', 'Against the week before', 'Last year', 'Against last year'], rows) : '') + '</div>';
  }
  function dayTable(list, id){
    if (!D.wtd) return ''; var dk = Object.keys(D.dsph || {}).sort().filter(function(d){ return d >= D.wtd.wc; }); if (!dk.length) return '';
    var rows = dk.map(function(d){ var a = agg(list, ['d' + d]); return '<tr><td data-v="' + d + '"><b>' + dayName(d) + ' ' + dm(d) + '</b></td>' + cell(a.sph, '<b>' + money(a.sph) + '</b>') + cell(diff(a.sph, T()), chg(a.sph, T())) + cell(a.ly, '<b>' + money(a.ly) + '</b>', 'lyc') + cell(a.d, chg(a.ly == null ? null : a.lty, a.ly)) + '</tr>'; });
    return '<div class="sph-card"><div class="sph-ch"><h3>This week day by day</h3>' + pill('n', 'Each day lands the next morning') + '</div>' + tbl('day' + id, ['Day', 'SPH', 'Against target', 'Last year', 'Against last year'], rows) + '</div>';
  }
  function blocks(list, P, id, group){
    if (P.per === 'mo') return momTable(list, P, id);
    if (P.per === 'yoy') return yoyTable(list, id) + chart(list, 'Year on year · week by week');
    if (P.per === 'wv') return chart(list, 'SPH week by week') + wowTable(list, P, id, true);
    if (P.per === 'wk') return dayTable(list, id);
    return '';
  }

  /* ---------- all sites for the chosen period: place, 13 week line, SPH with arrows, then the upsells ---------- */
  function ord(n){ var v = n % 100, s = ['th', 'st', 'nd', 'rd']; return n + (s[(v - 20) % 10] || s[v] || s[0]); }
  function ranked(list, units){ var R = {}; list.map(function(s){ return [s.code, agg([s], units).sph]; }).filter(function(x){ return x[1] != null; }).sort(function(x, y){ return y[1] - x[1]; }).forEach(function(x, i){ R[x[0]] = i + 1; }); return R; }
  function posOf(s, P){ var R = ranked(sites(), P.units), n = Object.keys(R).length; return R[s.code] ? ord(R[s.code]) + ' of ' + n + (ST.cluster === 'all' ? ' sites' : ' in the region') : ''; }
  function spark(vals){
    var v = vals.filter(function(x){ return x != null; }); if (v.length < 2) return '';
    var t = T(), lo = Math.min.apply(null, v.concat([t])) - .3, hi = Math.max.apply(null, v.concat([t])) + .3, W = 96, H = 26, n = vals.length;
    var x = function(i){ return 2 + i * (W - 4) / (n - 1); }, y = function(q){ return H - 3 - (q - lo) / (hi - lo) * (H - 6); };
    var pts = [], lastI = -1; vals.forEach(function(q, i){ if (q != null) { pts.push(x(i).toFixed(1) + ',' + y(q).toFixed(1)); lastI = i; } });
    return '<svg class="sph-spark" width="' + W + '" height="' + H + '" viewBox="0 0 ' + W + ' ' + H + '" aria-hidden="true"><line x1="0" x2="' + W + '" y1="' + y(t).toFixed(1) + '" y2="' + y(t).toFixed(1) + '" stroke="#E94E1B" stroke-width="1" stroke-dasharray="3 3" opacity=".7"/><polyline fill="none" stroke="#0f172a" stroke-width="1.6" stroke-linejoin="round" stroke-linecap="round" points="' + pts.join(' ') + '"/><circle cx="' + x(lastI).toFixed(1) + '" cy="' + y(vals[lastI]).toFixed(1) + '" r="2.6" fill="#E94E1B"/></svg>';
  }
  /* upsells for a list of sites over the period's own units (a day, the week so far, closed weeks). Same figures as the
     Site CC Live tab: eat in, staff tabs out, units only. u = still, sparkling, edamame, kimchi; t = bills; bb = bills
     with ramen and sushi together. */
  function upAgg(list, units){
    var U = D.ups || { weeks: {}, days: {} }, G = { u: [0, 0, 0, 0, 0], t: 0, bb: 0, n: 0, m: 0, pr: 0, mok: true };      /* 14/12/2026 (Michael: the updated maths, 1 main + 1 roll, same as the Site CC): main + sushi = main + sushi pairs / mains. A main is a ramen, katsu curry, donburi or yaki soba; per table the pairs are the lower of its mains and its sushi. m, pr on the site lines, columns 11 and 12 on the people rows; a week counts only when every day of it carries them (mk == d), otherwise n/a. */
    units.forEach(function(un){ var src = un === 'wtd' ? (D.wtd ? U.weeks[D.wtd.wc] : null) : un.charAt(0) === 'd' ? U.days[un.slice(1)] : U.weeks[D.weeks[+un.slice(1)]]; if (!src) return;
      var rows = un === 'wtd' ? (U.srv || {})[D.wtd.wc] : un.charAt(0) === 'd' ? (U.srv_days || {})[un.slice(1)] : (U.srv || {})[D.weeks[+un.slice(1)]];
      list.forEach(function(s){ var a = src[s.code]; if (!a) return; G.n++; G.t += a.t || 0; G.bb += a.bb || 0; if (a.m == null || (a.mk != null && a.mk !== a.d)) G.mok = false; else { G.m += a.m; G.pr += a.pr || 0; } for (var i = 0; i < 5; i++) G.u[i] += a.u[i] || 0;
        /* 09/12/2026 (Michael: leave out all QR code bills, same as the Site CC): the QR code line comes off the site's bills, ramen + sushi bills and units */
        var nm = (U.names || {})[s.code] || {}; ((rows || {})[s.code] || []).forEach(function(r){ if (true) return; /* 09/12/2026 15:23 (Michael: add the QR line so everything adds up): QR code orders stay in the site figures, shown as their own line on the Site CC */ G.t -= r[5] || 0; G.bb -= r[7] || 0; for (var i = 0; i < 4; i++) G.u[i] -= r[i + 1] || 0; }); }); });
    G.tot = G.u[0] + G.u[1] + G.u[2] + G.u[3] + G.u[4]; return G.n ? G : null;
  }
  function pct(n, d){ return d ? n / d * 100 : null; }
  function pcs(v){ return v == null ? NA : v.toFixed(1) + '%'; }
  function msv(g){ return g && g.mok && g.m ? g.pr / g.m * 100 : null; }
  function upCells(g){ if (!g) return cell(null, NA) + cell(null, NA) + cell(null, NA); var a = pct(g.tot, g.t), b = msv(g); return cell(g.tot, '<b>' + g.tot.toLocaleString('en-GB') + '</b>') + cell(a, pcs(a)) + cell(b, pcs(b)); }
  function siteTable(P){
    var L = sites(), R = ranked(L, P.units), R0 = ranked(L, P.prev), ix = last13();
    var tail = function(list, a, p){ return cell(a.sph, '<b>' + money(a.sph) + '</b>') + cell(diff(a.sph, T()), chg(a.sph, T())) + cell(diff(a.sph, p.sph), chg(a.sph, p.sph)) + cell(a.d, chg(a.ly == null ? null : a.lty, a.ly)) + cell(a.sph, light(a.sph)) + upCells(upAgg(list, P.units)); };
    var line = function(list){ var v = ix.map(function(i){ return agg(list, ['w' + i]).sph; }), l = null; v.forEach(function(x){ if (x != null) l = x; }); return cell(l, spark(v)); };
    var rows = L.map(function(s){ var a = agg([s], P.units), p = agg([s], P.prev), r = R[s.code], r0 = R0[s.code], mv = r && r0 ? r0 - r : null;
      return { r: r || 999, h: '<tr class="sph-p" data-open="' + esc(s.code) + '" title="Click for ' + esc(s.name) + '’s own figures"><td class="sph-rk" data-v="' + (r || '') + '">' + (r || '') + '</td>'
        + '<td data-v="' + (mv == null ? '' : mv) + '"><span class="sph-mv ' + (mv == null || mv === 0 ? 'sph-na' : mv > 0 ? 'sph-up' : 'sph-dn') + '">' + (mv == null ? (r ? 'new' : '') : mv === 0 ? '=' : (mv > 0 ? '▲ ' : '▼ ') + Math.abs(mv)) + '</span></td>'
        + '<td style="text-align:left"><b>' + esc(s.code) + '</b> ' + esc(s.name) + (ST.cluster === 'all' ? '<span class="sph-cl" title="' + esc(s.cluster) + '">' + esc(clAb(s.cluster)) + '</span>' : '') + '</td>' + line([s]) + tail([s], a, p) + '</tr>' }; }).sort(function(x, y){ return x.r - y.r; }).map(function(x){ return x.h; });
    rows.push('<tr class="sph-tot"><td></td><td></td><td style="text-align:left">' + esc(scope()) + '</td>' + line(L) + tail(L, agg(L, P.units), agg(L, P.prev)) + '</tr>');
    var key = '<div class="sph-leg"><span><span class="sph-light g"></span>£' + T().toFixed(2) + ' or above</span><span><span class="sph-light a"></span>within £2.00</span><span><span class="sph-light r"></span>more than £2.00 under</span><span style="font-weight:600">Click a site for its own figures</span></div>';
    return '<div class="sph-card"><div class="sph-ch"><h3>' + (ST.cluster === 'all' ? 'All sites' : esc(ST.cluster)) + ' · ' + P.lab + '</h3>' + key + '</div>'
      + tbl('sites', ['#', 'Moved', 'Site', 'Last 13<br>weeks', 'SPH', 'Against<br>target', 'Against<br>' + P.prevLab, 'Against<br>last year', 'Light', 'Items<br>sold', 'Upsells<br>vs bills', 'Main + sushi<br>per cover'], rows)
      + '<div class="sph-note" style="margin-top:8px">Moved is places gained or lost against ' + P.prevLab + '. The dotted line on each 13 week run is £' + T().toFixed(2) + '. Items sold is still, sparkling, edamame, kimchi and miso soup for ' + P.lab.split(' · ')[0].toLowerCase() + '; upsells vs bills is of all eat in bills, each bill counted once, QR code orders included (same as the Site CC site line); main + sushi is main + sushi pairs against mains (ramen, katsu curry, donburi, yaki soba), so 100% is a sushi with every main. Paid for only: comp, waste and staff are out, and a free item is not an upsell.</div></div>';
  }
  /* 10/12/2026 (Michael: click the site line on Upsells by item to see who was working and how much each upsold in total).
     One line per person for the period picked, same rules as Individuals: QR code and back of house logins hidden, and a
     login on under 5 bills at 100% is a one off ring through, not a server. */
  function upPeople(s, units){
    var U = D.ups || {}, N = (U.names || {})[s.code] || {}, B = (U.boh || {})[s.code] || [], M = {}, hid = 0, allOk = true;
    units.forEach(function(un){ var set = un === 'wtd' ? (D.wtd ? (U.srv || {})[D.wtd.wc] : null) : un.charAt(0) === 'd' ? (U.srv_days || {})[un.slice(1)] : (U.srv || {})[D.weeks[+un.slice(1)]];
      var wk_ = un === 'wtd' ? (D.wtd ? D.wtd.wc : null) : un.charAt(0) === 'd' ? null : D.weeks[+un.slice(1)], wa = wk_ ? ((U.weeks || {})[wk_] || {})[s.code] : null, ok = un.charAt(0) === 'd' ? true : !!(wa && wa.d > 0 && wa.mk === wa.d); if ((set || {})[s.code] && !ok) allOk = false;
      ((set || {})[s.code] || []).forEach(function(r){ var n = N[r[0]] || r[0], it = r[1] + r[2] + r[3] + r[4] + (r[10] || 0); if (n === 'QR code' || /^restaurant\b/i.test(n) || B.indexOf(r[0]) >= 0) { hid += it; return; }
        var p = M[n] = M[n] || { n: n, u: [0, 0, 0, 0, 0], t: 0, bb: 0, tot: 0, m: 0, pr: 0, mok: true }; for (var i = 0; i < 4; i++) p.u[i] += r[1 + i]; p.u[4] += r[10] || 0; p.tot += it; p.t += r[5]; p.bb += r[7]; if (ok && r.length >= 13) { p.m += r[11]; p.pr += r[12] || 0; } else p.mok = false; }); });
    if (!allOk) Object.keys(M).forEach(function(k){ M[k].mok = false; });
    var L = Object.keys(M).map(function(k){ return M[k]; }).filter(function(p){ if (p.t < 1) return false; if (p.t < 5 && (Math.round(p.tot / p.t * 100) >= 100 || (p.mok && p.m && Math.round(p.pr / p.m * 100) >= 100))) { hid += p.tot; return false; } return true; }).sort(function(x, y){ return y.tot - x.tot || y.t - x.t; });
    return { L: L, hid: hid };
  }
  function upPeopleRow(s, P){
    var R = upPeople(s, P.units); if (!R.L.length) return '<tr class="sph-d"><td colspan="10"><div class="sph-note" style="padding-bottom:10px">No one on file for ' + esc(s.name) + ' for this period.</div></td></tr>';
    var rows = R.L.map(function(p){ var a = pct(p.tot, p.t), b = msv(p); return '<tr><td style="text-align:left"><b>' + esc(p.n) + '</b></td><td>' + p.u[0] + '</td><td>' + p.u[1] + '</td><td>' + p.u[2] + '</td><td>' + p.u[3] + '</td><td>' + p.u[4] + '</td>' + cell(p.tot, '<b>' + p.tot.toLocaleString('en-GB') + '</b>') + cell(p.t, p.t.toLocaleString('en-GB')) + cell(a, '<b>' + pcs(a) + '</b>') + cell(b, pcs(b)) + '</tr>'; });
    return '<tr class="sph-d"><td colspan="10">' + tbl('upp_' + s.code, ['Who was working', 'Still', 'Sparkling', 'Edamame', 'Kimchi', 'Miso soup', 'Total upsold', 'Bills', 'Upsells vs bills', 'Main + sushi per cover'], rows)
      + '<div class="sph-note" style="margin:8px 0 10px">' + R.L.length + (R.L.length === 1 ? ' person' : ' people') + ' rang eat in bills at ' + esc(s.name) + ', ' + P.lab.split(' · ')[0].toLowerCase() + '. A table rung by two people counts for both, so their bills add up to more than the site’s.' + (R.hid ? ' ' + R.hid + (R.hid === 1 ? ' item' : ' items') + ' on QR code or kitchen logins not shown.' : '') + '</div></td></tr>';
  }
  /* upsells by item for the same period: every site in the filter (closed until opened), or the one site picked (always open) */
  function upsItems(list, P, one){
    var open = one || ST.upo, h = '<div class="sph-card"><div class="sph-ch' + (one ? '' : ' sph-tog" data-upo="1') + '"><h3>Upsells by item · ' + P.lab + '</h3><div class="sph-chips">' + pill('n', 'Eat in, paid bills only, staff and comp out') + pill('n', 'Click a site for who sold what') + (one ? '' : '<button class="sph-btn">' + (open ? 'Close' : 'Open') + '</button>') + '</div></div>';
    if (!open) return h + '</div>';
    var line = function(lab, g, attr){ var a = pct(g.tot, g.t), b = msv(g); return '<tr' + attr + '><td style="text-align:left">' + lab + '</td><td>' + g.u[0] + '</td><td>' + g.u[1] + '</td><td>' + g.u[2] + '</td><td>' + g.u[3] + '</td><td>' + g.u[4] + '</td>' + cell(g.tot, '<b>' + g.tot.toLocaleString('en-GB') + '</b>') + cell(g.t, g.t.toLocaleString('en-GB')) + cell(a, '<b>' + pcs(a) + '</b>') + cell(b, pcs(b)) + '</tr>'; };
    var rows = list.map(function(s){ var g = upAgg([s], P.units); if (!g) return null; var on = !!ST.upx[s.code]; return { v: g.tot, h: line('<span class="sph-car">' + (on ? '▾' : '▸') + '</span> <b>' + esc(s.code) + '</b> ' + esc(s.name), g, ' class="sph-p' + (on ? ' on' : '') + '" data-upx="' + esc(s.code) + '" title="Click to see who was working and what each upsold"') + (on ? upPeopleRow(s, P) : '') }; }).filter(Boolean).sort(function(x, y){ return y.v - x.v; }).map(function(x){ return x.h; });
    if (!rows.length) return h + '<div class="sph-empty">No upsell days on file for this period.</div></div>';
    if (!one) rows.push(line(esc(scope()), upAgg(list, P.units), ' class="sph-tot"'));
    return h + tbl('ups', ['Site', 'Still', 'Sparkling', 'Edamame', 'Kimchi', 'Miso soup', 'Items sold', 'Bills', 'Upsells vs bills', 'Main + sushi per cover'], rows) + '</div>';
  }

  /* ---------- sorting: click a header to sort its table (numbers high to low first, text A to Z), click again to reverse.
     An opened site travels with its row; the group line stays at the bottom. ---------- */
  function sval(td){ if (!td) return null; var a = td.getAttribute('data-v'), s = (a != null ? a : td.textContent).trim(); if (s === '' || /^n\/a$/i.test(s)) return null; if (/^-?\d+(\.\d+)?$/.test(s)) return parseFloat(s); var m = s.replace(/[£,\s]/g, '').match(/^[+\-]?\d+(\.\d+)?/); return a == null && m ? parseFloat(m[0]) : s.toLowerCase(); }
  function applySort(){
    Array.prototype.forEach.call(ROOT.querySelectorAll('table.sph-t'), function(tb){ var st = ST.sort[tb.getAttribute('data-k')]; if (!st) return; var body = tb.tBodies[0], G = [], tail = [];
      Array.prototype.slice.call(body.rows).forEach(function(r){ if (r.classList.contains('sph-tot')) tail.push(r); else if (r.classList.contains('sph-d') && G.length) G[G.length - 1].x.push(r); else G.push({ r: r, x: [], v: sval(r.cells[st.c]) }); });
      if (!st.d) st.d = G.some(function(g){ return typeof g.v === 'number'; }) ? -1 : 1;
      G.sort(function(a, b){ if (a.v == null || b.v == null) return a.v == null ? (b.v == null ? 0 : 1) : -1; var na = typeof a.v === 'number', nb = typeof b.v === 'number'; if (na !== nb) return na ? -1 : 1; return (a.v < b.v ? -1 : a.v > b.v ? 1 : 0) * st.d; });
      G.forEach(function(g){ body.appendChild(g.r); g.x.forEach(function(x){ body.appendChild(x); }); }); tail.forEach(function(r){ body.appendChild(r); });
      var th = tb.tHead.rows[0].cells[st.c]; if (th) th.setAttribute('aria-sort', st.d > 0 ? 'ascending' : 'descending'); });
  }

  function liveTag(){ var dk = Object.keys(D.dsph || {}).sort(), d = dk.length ? dk[dk.length - 1] : null; return d ? '<span class="sph-live" title="Last finished day on file' + (D.generated ? ', built ' + esc(D.generated.replace('T', ' ').replace('Z', ' UTC')) : '') + '">Live to ' + dayName(d) + ' ' + dm(d) + '</span>' : ''; }
  function HEAD(){ return '<div class="sph-head"><h2>SPH</h2>' + liveTag() + [['site', 'Site'], ['indiv', 'Individuals']].map(function(o){ return '<button data-view="' + o[0] + '" aria-pressed="' + (ST.view === o[0]) + '">' + o[1] + '</button>'; }).join('') + '</div>'; }
  function render(){
    if (!ROOT) return; css();
    if (!D) { ROOT.innerHTML = '<div class="sph-card"><div class="sph-empty">' + (ERR ? 'The SPH feed could not be read (' + esc(ERR) + '). Nothing is wrong with the tills: try again in a minute.' : 'Loading SPH') + '</div></div>'; return; }
    if (D.sites.every(function(s){ return s.cluster !== ST.cluster; })) ST.cluster = 'all';
    var IR = document.getElementById('indivRoot');
    if (ST.view === 'indiv' && IR && window.INDIV_VIEW) { ROOT.innerHTML = HEAD(); IR.style.display = ''; window.INDIV_VIEW.show(); return; }
    if (ST.view !== 'site') ST.view = 'site';
    if (IR) IR.style.display = 'none';
    var P = period(), cl = []; D.sites.forEach(function(s){ if (cl.indexOf(s.cluster) < 0) cl.push(s.cluster); });
    var seg = function(attr, opts, cur, cls){ return '<div class="sph-seg' + (cls || '') + '">' + opts.map(function(o){ return '<button data-' + attr + '="' + esc(o[0]) + '" aria-pressed="' + (cur === o[0]) + '">' + esc(o[1]) + '</button>'; }).join('') + '</div>'; };
    if (ST.site && !sites().some(function(s){ return s.code === ST.site; })) ST.site = null;
    var one = ST.site ? sites().filter(function(s){ return s.code === ST.site; }) : null;
    var h = HEAD();

    h += '<div class="sph-bar"><div class="sph-top">' + seg('per', [['yd', 'Yesterday'], ['wk', 'This week'], ['wv', 'Week view'], ['mo', 'Month'], ['yoy', 'YOY']], ST.per) + seg('cl', [['all', 'All regions']].concat(cl.map(function(c){ return [c, c]; })), ST.cluster, ' rg') + '</div>' + (P.subs.length ? seg('sub', P.subs, ST.sub[ST.per], ' sub') : '');
    h += '<div class="sph-seg pick">' + [['', ST.cluster === 'all' ? 'All sites' : 'Whole region']].concat(sites().map(function(s){ return [s.code, s.code + ' ' + s.name]; })).map(function(o){ return '<button data-pick="' + esc(o[0]) + '" aria-pressed="' + ((ST.site || '') === o[0]) + '">' + esc(o[1]) + '</button>'; }).join('') + '</div>';
    h += '</div>';
    if (one) h += cards(one, P, one[0].code + ' ' + one[0].name, posOf(one[0], P)) + upsItems(one, P, true) + blocks(one, P, '_' + one[0].code, false);
    else h += cards(sites(), P, scope()) + siteTable(P) + upsItems(sites(), P, false) + blocks(sites(), P, '', true);
    ROOT.innerHTML = h; applySort();
  }
  function load(force){
    if (LOADING || (D && !force)) { render(); return; }
    LOADING = true; render();
    fetch('data/sph/sph.json?t=' + Math.floor(Date.now() / 600000), { cache: 'no-store' }).then(function(r){ if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then(function(d){ D = d; ERR = null; }).catch(function(e){ ERR = String(e && e.message || e); }).then(function(){ LOADING = false; render(); });
  }
  function init(){
    ROOT = document.getElementById('sphRoot'); if (!ROOT) return;
    ROOT.addEventListener('click', function(e){
      var t = e.target, b; if (!t.closest) return;
      if ((b = t.closest('th')) && b.closest('table.sph-t')) { var k = b.closest('table.sph-t').getAttribute('data-k'), o = ST.sort[k]; ST.sort[k] = o && o.c === b.cellIndex ? { c: o.c, d: -o.d } : { c: b.cellIndex, d: 0 }; }
      else if ((b = t.closest('tr[data-upx]'))) { var ux = b.getAttribute('data-upx'); ST.upx[ux] = !ST.upx[ux]; }
      else if ((b = t.closest('[data-view]'))) ST.view = b.getAttribute('data-view');
      else if ((b = t.closest('[data-pick]'))) ST.site = b.getAttribute('data-pick') || null;
      else if ((b = t.closest('tr[data-open]'))) { ST.site = b.getAttribute('data-open'); ST.view = 'site'; window.scrollTo(0, 0); }
      else if ((b = t.closest('[data-per]'))) ST.per = b.getAttribute('data-per');
      else if ((b = t.closest('[data-sub]'))) ST.sub[ST.per] = b.getAttribute('data-sub');
      else if ((b = t.closest('[data-cl]'))) { ST.cluster = b.getAttribute('data-cl'); save(); }
      else if (t.closest('[data-wow]')) ST.wow = ST.wow === false;
      else if (t.closest('[data-upo]')) ST.upo = !ST.upo;
      else return;
      var y = window.scrollY; render(); window.scrollTo(0, y);
    });
    Array.prototype.forEach.call(document.querySelectorAll('.tabbtn[data-tab="sph"]'), function(b){ b.addEventListener('click', function(){ load(false); }); });
    var pn = document.getElementById('tab-sph'); if (pn && pn.classList.contains('active')) load(false);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
  window.SPH_VIEW = { reload: function(){ load(true); } };
})();
