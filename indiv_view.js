/* =====================================================================
   INDIVIDUALS TAB  (AM Control Centre, 08/12/2026, Michael)
   ---------------------------------------------------------------------
   Who sold what, one line per person. Reads data/sph/sph.json (the SPH tab's feed: ups.srv per week and site,
   ups.srv_days, ups.srv_day, ups.names). Fills #indivRoot, which sits inside the SPH tab (#tab-sph) and is shown by sph_view.js under its Individuals header (19:41 ruling).
   Rulings 08/12/2026 (Michael):
     - individuals keep their own tab (19:21), laid out like the SPH tab: Yesterday, This week, Week view (Last week,
       Last 4 weeks, Last 13 weeks), Month (last six months, Quarter to date, Last quarter) and Week on week
       (last week against the week before, person by person)
     - names are first name + surname initial (public repo, never a full surname)
     - columns: still, sparkling, edamame, kimchi, total upsells, bills, upsells vs bills (%), ramen + sushi on 1 bill
     - no ramen bills, ramen bowls or sushi counts; CIC is QR code payments, not a person: left out
     - every header sorts, filter by region, search a name, click a person for day by day or week by week
   ===================================================================== */
(function(){
  var ROOT, D = null, ERR = null, LOADING = false;
  var ST = { per: 'wk', sub: {}, cluster: 'all', sort: { people: { c: 0, d: -1 }, wow: { c: 5, d: -1 } }, open: null, q: '' };
  try { var sv = JSON.parse(localStorage.getItem('amcc_indiv_v2') || '{}'); if (sv.cluster) ST.cluster = sv.cluster; } catch (e) {}
  function save(){ try { localStorage.setItem('amcc_indiv_v2', JSON.stringify({ cluster: ST.cluster })); } catch (e) {} }
  var MON3 = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'], DOW = ['Sunday','Monday','Tuesday','Wednesday','Thursday','Friday','Saturday'];
  var MONTHS = ['January','February','March','April','May','June','July','August','September','October','November','December'];
  var NA = '<span class="sph-na">n/a</span>';
  function dt(iso){ return new Date(iso + 'T00:00:00Z'); }
  function dm(iso){ var x = dt(iso); return x.getUTCDate() + ' ' + MON3[x.getUTCMonth()]; }
  function dayName(iso){ return DOW[dt(iso).getUTCDay()]; }
  function esc(s){ return String(s == null ? '' : s).replace(/[&<>"]/g, function(c){ return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function pill(c, t){ return '<span class="sph-pill ' + c + '">' + t + '</span>'; }
  function rate(n, d){ return d ? n / d * 100 : null; }
  function pct(v){ return v == null ? NA : Math.round(v) + '%'; }
  function pts(a, b){ if (a == null || b == null) return NA; var d = a - b; return '<span class="' + (d >= 0 ? 'sph-up' : 'sph-dn') + '">' + (d >= 0 ? '+' : '-') + Math.abs(d).toFixed(1) + ' pts</span>'; }
  function num(v){ return v == null ? '' : (Math.round(v * 1000) / 1000); }
  function cell(v, html){ return '<td data-v="' + num(v) + '">' + html + '</td>'; }
  function tbl(key, heads, rows){ return '<div class="sph-scroll"><table class="sph-t" data-k="' + esc(key) + '"><thead><tr>' + heads.map(function(x){ return '<th>' + x + '</th>'; }).join('') + '</tr></thead><tbody>' + rows.join('') + '</tbody></table></div>'; }
  function SM(){ var m = {}; D.sites.forEach(function(s){ if (ST.cluster === 'all' || s.cluster === ST.cluster) m[s.code] = s; }); return m; }
  function scope(){ return ST.cluster === 'all' ? 'Group' : ST.cluster; }
  function nm(c, i){ var N = (D.ups.names || {})[c] || {}; return N[i] || i; }

  function css(){
    if (document.getElementById('indiv-css')) return;
    var st = document.createElement('style'); st.id = 'indiv-css';
    st.textContent = [
      '#indivRoot{--ly:#2563EB;--ly-bg:#EFF4FF;--mo-deep:#C43E12;--mo-ring:#F6C3B0;font-variant-numeric:tabular-nums}',
      /* 08/12/2026 18:58 (Michael: this can be cleaned up): one control bar. Title, periods and the region filter on one line,
         the sub periods as quiet underlined text beneath. Only the period carries solid orange. */
      '#indivRoot .sph-bar{background:var(--surface);border:1px solid var(--line,#e2e8f0);border-radius:14px;box-shadow:var(--shadow);padding:8px 10px 8px 18px;margin-bottom:14px}',
      '#indivRoot .sph-top{display:flex;align-items:center;gap:8px 18px;flex-wrap:wrap}',
      '#indivRoot .sph-top h2{margin:0;font-size:20px;font-weight:800;letter-spacing:-.01em;color:var(--ink)}',
      '#indivRoot .sph-seg{display:inline-flex;gap:2px;flex-wrap:wrap;background:var(--surface-2);border:1px solid var(--line,#e2e8f0);border-radius:10px;padding:3px}',
      '#indivRoot .sph-seg button{border:0;background:transparent;border-radius:8px;padding:6px 13px;font:inherit;font-size:13px;font-weight:700;color:var(--ink-2);cursor:pointer;transition:background .15s,color .15s}',
      '#indivRoot .sph-seg button:hover{color:var(--ink)}',
      '#indivRoot .sph-seg button[aria-pressed="true"]{background:var(--maki-orange);color:#fff}',
      '#indivRoot .sph-seg.rg{margin-left:auto;background:transparent;border:0;padding:0}',
      '#indivRoot .sph-seg.rg button{font-size:12.5px;font-weight:600;padding:6px 10px}',
      '#indivRoot .sph-seg.rg button[aria-pressed="true"]{background:var(--maki-orange-bg);color:var(--mo-deep);font-weight:700}',
      '#indivRoot .sph-seg.sub{background:transparent;border:0;border-top:1px solid var(--line,#e2e8f0);border-radius:0;padding:6px 0 0;margin-top:8px;gap:4px;display:flex}',
      '#indivRoot .sph-seg.sub button{font-size:12.5px;font-weight:600;padding:3px 10px 5px;border-radius:0;border-bottom:2px solid transparent;color:var(--ink-2)}',
      '#indivRoot .sph-seg.sub button[aria-pressed="true"]{background:transparent;color:var(--ink);font-weight:800;border-bottom-color:var(--maki-orange)}',
      '#indivRoot .sph-card .sph-seg{align-self:flex-start}',
      '#indivRoot .sph-head{display:flex;align-items:flex-end;gap:4px 22px;flex-wrap:wrap;border-bottom:2px solid var(--line,#e2e8f0);margin-bottom:14px}',
      '#indivRoot .sph-head h2{margin:0 0 8px;font-size:24px;font-weight:800;letter-spacing:-.01em;color:var(--ink)}',
      '#indivRoot .sph-head button{border:0;background:transparent;font:inherit;font-size:15px;font-weight:800;color:var(--ink-2);padding:8px 14px 10px;cursor:pointer;border-bottom:3px solid transparent;margin-bottom:-2px}',
      '#indivRoot .sph-head button:hover{color:var(--ink)}#indivRoot .sph-head button[aria-pressed="true"]{color:var(--mo-deep);border-bottom-color:var(--maki-orange)}',
      '#indivRoot .sph-bar{padding-left:10px}',
      '#indivRoot .sph-seg.pick{display:flex;background:transparent;border:0;border-top:1px solid var(--line,#e2e8f0);border-radius:0;padding:8px 0 0;margin-top:8px;gap:4px}',
      '#indivRoot .sph-seg.pick button{font-size:12px;font-weight:700;padding:4px 9px;border:1px solid var(--line,#e2e8f0);border-radius:999px;background:#fff}',
      '#indivRoot .sph-seg.pick button[aria-pressed="true"]{background:var(--ink);border-color:var(--ink);color:#fff}',
      '#indivRoot .sph-mv{font-weight:700;font-size:12px}#indivRoot .sph-rk{color:var(--ink-3);font-weight:700}',
      '#indivRoot .sph-grid{display:grid;gap:14px;grid-template-columns:repeat(4,minmax(0,1fr));margin-bottom:14px}',
      '#indivRoot .sph-card{background:var(--surface);border:1px solid var(--line,#e2e8f0);border-radius:14px;padding:16px 18px;box-shadow:var(--shadow);display:flex;flex-direction:column;gap:8px;min-width:0;margin-bottom:14px}',
      '#indivRoot .sph-grid .sph-card{margin-bottom:0}',
      '#indivRoot .sph-llab{color:var(--ink-2);font-weight:700;font-size:12.5px}',
      '#indivRoot .sph-big{font-size:30px;font-weight:800;letter-spacing:-.02em;line-height:1.05;color:var(--ink)}',
      '#indivRoot .sph-big .sph-pill{vertical-align:6px;margin-left:6px}',
      '#indivRoot .sph-small{color:var(--ink-2);font-size:12.5px}',
      '#indivRoot .sph-card.ly{background:var(--ly-bg);border-color:#C7D7FE}#indivRoot .sph-card.ly .sph-big,#indivRoot .sph-card.ly .sph-llab{color:var(--ly)}',
      '#indivRoot .sph-pill{display:inline-flex;align-items:center;gap:6px;height:24px;padding:0 10px;border-radius:999px;font-size:11.5px;font-weight:700;white-space:nowrap;border:1px solid transparent;letter-spacing:0}',
      '#indivRoot .sph-pill.g{background:var(--green-bg);color:#047857;border-color:var(--green-ring)}#indivRoot .sph-pill.a{background:var(--amber-bg);color:#92400e;border-color:var(--amber-ring)}',
      '#indivRoot .sph-pill.r{background:var(--red-bg);color:#b91c1c;border-color:var(--red-ring)}#indivRoot .sph-pill.n{background:var(--surface-2);color:var(--ink-2);border-color:var(--line,#e2e8f0)}',
      '#indivRoot .sph-ch{display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap}',
      '#indivRoot .sph-ch h3{margin:0;font-size:12px;font-weight:800;letter-spacing:.08em;text-transform:uppercase;color:var(--ink)}',
      '#indivRoot .sph-chips{display:flex;flex-wrap:wrap;gap:8px;align-items:center}',
      '#indivRoot .sph-btn{display:inline-flex;align-items:center;justify-content:center;height:30px;padding:0 14px;border-radius:10px;border:1px solid var(--line,#e2e8f0);background:#fff;color:var(--ink);font:inherit;font-weight:700;font-size:13px;cursor:pointer}',
      '#indivRoot .sph-tog{cursor:pointer}',
      '#indivRoot .sph-scroll{overflow-x:auto}',
      '#indivRoot .sph-t{width:100%;border-collapse:collapse;font-size:13px}',
      '#indivRoot .sph-t th,#indivRoot .sph-t td{padding:6px 10px;text-align:center;border-bottom:1px solid var(--line,#eee);white-space:nowrap;color:var(--ink)}',
      '#indivRoot .sph-t th:first-child,#indivRoot .sph-t td:first-child{text-align:left}',
      '#indivRoot .sph-t th{font-size:11px;text-transform:uppercase;letter-spacing:.04em;color:var(--ink-2);font-weight:600;cursor:pointer;user-select:none;background:transparent}',
      '#indivRoot .sph-t th:hover,#indivRoot .sph-t th[aria-sort]{color:var(--mo-deep)}',
      '#indivRoot .sph-t th[aria-sort="ascending"]:after{content:" \\25B2";font-size:9px}#indivRoot .sph-t th[aria-sort="descending"]:after{content:" \\25BC";font-size:9px}',
      '#indivRoot .sph-t .lyc{color:var(--ly)}',
      '#indivRoot .sph-t tr.sph-p{cursor:pointer}#indivRoot .sph-t tr.sph-p:hover>td,#indivRoot .sph-t tr.sph-p.on>td,#indivRoot .sph-t tr.sph-sel>td{background:var(--maki-orange-bg)}',
      '#indivRoot .sph-t tr.sph-tot>td{font-weight:700;border-top:2px solid var(--line,#e2e8f0);border-bottom:0}',
      '#indivRoot .sph-t tr.sph-d>td{padding:14px 14px 4px;border-left:3px solid var(--maki-orange);background:var(--surface-2);white-space:normal;text-align:left}',
      '#indivRoot .sph-cl{display:inline-block;font-size:10.5px;font-weight:700;color:var(--ink-2);background:var(--surface-2);border:1px solid var(--line,#e2e8f0);border-radius:999px;padding:1px 6px;margin-left:6px}',
      '#indivRoot .sph-up{color:#047857;font-weight:700}#indivRoot .sph-dn{color:#b91c1c;font-weight:700}#indivRoot .sph-na{color:var(--ink-3)}',
      '#indivRoot .sph-light{display:inline-block;width:12px;height:12px;border-radius:50%;vertical-align:middle}',
      '#indivRoot .sph-light.g{background:var(--green)}#indivRoot .sph-light.a{background:var(--amber)}#indivRoot .sph-light.r{background:var(--red)}#indivRoot .sph-light.n{background:var(--ink-3);opacity:.4}',
      '#indivRoot .sph-leg{display:flex;gap:14px;align-items:center;flex-wrap:wrap;font-size:11.5px;font-weight:700;color:var(--ink-2)}#indivRoot .sph-leg span{display:inline-flex;align-items:center;gap:5px}',
      '#indivRoot .sph-leg i{display:inline-block;width:10px;height:10px;border-radius:3px;background:var(--ink-3)}#indivRoot .sph-leg b{display:inline-block;width:14px;border-top:3px solid var(--ly)}#indivRoot .sph-leg b.t{border-top:2px dashed var(--maki-orange)}',
      '#indivRoot .sph-bars{display:flex;align-items:flex-end;gap:8px;height:170px;position:relative;padding-top:6px}',
      '#indivRoot .sph-bars:after{content:"";position:absolute;left:0;right:0;bottom:calc(22px + (100% - 46px) * var(--t));border-top:2px dashed var(--maki-orange);opacity:.7;pointer-events:none}',
      '#indivRoot .sph-bars .sb{flex:1;min-width:0;display:flex;flex-direction:column;align-items:center;height:100%}#indivRoot .sph-bars .v{font-size:11px;font-weight:700;height:18px;color:var(--ink-2)}',
      '#indivRoot .sph-bars .bw{flex:1;width:100%;display:flex;align-items:flex-end;min-height:0;position:relative}#indivRoot .sph-bars .b{width:100%;border-radius:6px 6px 0 0;background:var(--ink-3)}',
      '#indivRoot .sph-bars .b.g{background:var(--green)}#indivRoot .sph-bars .b.a{background:var(--amber)}#indivRoot .sph-bars .b.r{background:var(--red)}',
      '#indivRoot .sph-bars .ly{position:absolute;left:8%;right:8%;border-top:3px solid var(--ly);border-radius:2px;pointer-events:none}',
      '#indivRoot .sph-bars .t{font-size:10.5px;color:var(--ink-3);height:22px;line-height:22px;white-space:nowrap}',
      '#indivRoot .sph-note{font-size:12px;color:var(--ink-2)}',
      '#indivRoot .sph-empty{padding:20px;text-align:center;color:var(--ink-2);font-size:13px}',
      '#indivRoot .sph-q{font:inherit;font-size:13px;padding:6px 11px;border:1px solid var(--line,#e2e8f0);border-radius:10px;background:var(--surface);color:var(--ink);min-width:200px}',
      '#indivRoot .sph-t[data-k="people"]>*>tr>:nth-child(2),#indivRoot .sph-t[data-k="wow"]>*>tr>:nth-child(2){text-align:left}',
      '@media (max-width:1000px){#indivRoot .sph-grid{grid-template-columns:repeat(2,minmax(0,1fr))}}'
    ].join('\n');
    document.head.appendChild(st);
  }


  /* ---------- figures: a set is one week or one day of the feed, { site: [[initials, still, sparkling, edamame, kimchi, bills, .., ramen + sushi bills, ..]] } ---------- */
  /* 14/12/2026 (Michael: the updated maths, 1 main + 1 roll, same as the Site CC): main + sushi = main + sushi pairs / mains. A main is a ramen, katsu curry, donburi or yaki soba; per table the pairs are the lower of its mains and its sushi. m, pr on the site lines, columns 11 and 12 on the people rows; a week counts only when every day of it carries them (mk == d), otherwise n/a. */
  function tagw(set, w){ var o = Object.create({ __ok: function(c){ var a = ((D.ups.weeks || {})[w] || {})[c]; return !!(a && a.d > 0 && a.mk === a.d); } }); Object.keys(set || {}).forEach(function(c){ o[c] = set[c]; }); return o; }
  function msv(p){ return p && p.mok && p.m ? p.pr / p.m * 100 : null; }
  function mst(p){ var v = msv(p); return v == null ? NA : '<b>' + pct(v) + '</b> <span style="opacity:.6">' + p.pr + '/' + p.m + '</span>'; }
  function cw(){ return D.wtd ? D.wtd.wc : null; }
  function closed(){ var c = cw(); return Object.keys(D.ups.srv || {}).sort().filter(function(w){ return w !== c; }); }
  function people(sets, only){
    var S = SM(), M = {}, bad = {};
    sets.forEach(function(set){ Object.keys(set || {}).forEach(function(c){ if (!S[c]) return; var ok = set.__ok ? set.__ok(c) : true; if (!ok) bad[c] = 1; (set[c] || []).forEach(function(r){ var n = nm(c, r[0]); if (n === 'QR code' || /^restaurant\b/i.test(n)) return; if (((D.ups.boh || {})[c] || []).indexOf(r[0]) >= 0) return; /* 09/12/2026 (Michael): back of house logins stay hidden (Kobas rota department) */ var k = c + '|' + n; if (only && k !== only) return;
      var p = M[k] = M[k] || { k: k, c: c, n: n, u: [0, 0, 0, 0, 0], b: 0, bb: 0, tot: 0, m: 0, pr: 0, mok: true }; if (ok && r.length >= 13) { p.m += r[11]; p.pr += r[12] || 0; } else p.mok = false; for (var i = 0; i < 4; i++) { p.u[i] += r[1 + i]; p.tot += r[1 + i]; } p.u[4] += r[10] || 0; p.tot += r[10] || 0; /* miso soup, from 09/12/2026 */ p.b += r[5]; p.bb += r[7]; }); }); });
    /* 09/12/2026 16:19 (Michael: hide everyone on 100%, keep them hidden): a login on under 5 bills whose upsells or ramen + sushi come to 100% of bills
       is a one off ring through (kitchen or a manager), not a server. Left off the list, the cards and the totals. A person opened keeps every day. */
    return Object.keys(M).map(function(k){ var p = M[k]; if (bad[p.c]) p.mok = false; return p; }).filter(function(p){ return p.b >= 1 && (only || !(p.b < 5 && (Math.round(p.tot / p.b * 100) >= 100 || (p.mok && p.m && Math.round(p.pr / p.m * 100) >= 100)))); });
  }
  function sum(L){ var T = { u: [0, 0, 0, 0, 0], b: 0, bb: 0, tot: 0, m: 0, pr: 0, mok: L.length > 0 }; L.forEach(function(p){ for (var i = 0; i < 5; i++) T.u[i] += p.u[i]; T.b += p.b; T.bb += p.bb; T.tot += p.tot; if (!p.mok) T.mok = false; else { T.m += p.m; T.pr += p.pr; } }); return T; }
  function months(){ var M = {}, c = cw(); Object.keys(D.ups.srv || {}).sort().forEach(function(w){ var k = w.slice(0, 7); (M[k] = M[k] || { k: k, w: [], part: false }).w.push(w); if (w === c) M[k].part = true; }); return Object.keys(M).sort().map(function(k){ M[k].lab = MONTHS[+k.slice(5) - 1] + ' ' + k.slice(0, 4); return M[k]; }); }
  function qOf(k){ return k.slice(0, 4) + 'Q' + (Math.floor((+k.slice(5) - 1) / 3) + 1); }
  function period(){
    var U = D.ups, C = closed(), per = ST.per, P = { per: per, subs: [], sets: [], daily: false }, wk = function(W){ return W.map(function(w){ return tagw(U.srv[w] || {}, w); }); };
    if (per === 'yd') { P.sets = [U.srv_day || {}]; P.lab = 'Yesterday' + (U.last ? ' · ' + dayName(U.last) + ' ' + dm(U.last) : ''); P.daily = true; }
    else if (per === 'wv') { P.subs = [['w1', 'Last week'], ['w4', 'Last 4 weeks'], ['w13', 'Last 13 weeks']]; var sw = ST.sub.wv || 'w1'; ST.sub.wv = sw; var k = sw === 'w4' ? 4 : sw === 'w13' ? 13 : 1, W = C.slice(-k);
      P.sets = wk(W); P.lab = (k === 1 ? 'Last week' : 'Last ' + W.length + ' weeks') + (W.length ? ' · w/c ' + dm(W[0]) + (W.length > 1 ? ' to ' + dm(W[W.length - 1]) : '') : ''); }
    else if (per === 'mo') { var MO = months(), cur = MO.length ? MO[MO.length - 1] : null, cq = cur ? qOf(cur.k) : '', qs = MO.map(function(m){ return qOf(m.k); }).filter(function(q, j, a){ return a.indexOf(q) === j; }), pq = qs.indexOf(cq) > 0 ? qs[qs.indexOf(cq) - 1] : null;
      P.subs = MO.slice(-6).reverse().map(function(m){ return [m.k, MON3[+m.k.slice(5) - 1] + (m.part ? ' so far' : '')]; }); if (cq) P.subs.push(['qtd', 'Quarter to date']); if (pq) P.subs.push(['lq', 'Last quarter']);
      var sm = ST.sub.mo && P.subs.some(function(x){ return x[0] === ST.sub.mo; }) ? ST.sub.mo : (cur ? cur.k : null); ST.sub.mo = sm;
      var sel = sm === 'qtd' ? MO.filter(function(m){ return qOf(m.k) === cq; }) : sm === 'lq' ? MO.filter(function(m){ return qOf(m.k) === pq; }) : MO.filter(function(m){ return m.k === sm; }), part = false, ww = [];
      sel.forEach(function(m){ ww = ww.concat(m.w); if (m.part) part = true; }); P.sets = wk(ww); var ql = function(q){ return 'Q' + q.slice(5) + ' ' + q.slice(0, 4); };
      P.lab = sm === 'qtd' ? ql(cq) + ' to date' : sm === 'lq' ? ql(pq) : (sel[0] ? sel[0].lab + (part ? ' so far' : '') : 'Month'); }
    else if (per === 'wow') { P.a = C[C.length - 1]; P.b = C[C.length - 2]; P.sets = P.a ? wk([P.a]) : []; P.prev = P.b ? wk([P.b]) : []; P.lab = 'Week on week' + (P.a ? ' · w/c ' + dm(P.a) + (P.b ? ' against w/c ' + dm(P.b) : '') : ''); }
    else { var c = cw(); P.sets = c && U.srv[c] ? [tagw(U.srv[c], c)] : []; P.lab = 'This week' + (c ? ' · w/c ' + dm(c) : ''); P.daily = true; }
    return P;
  }

  /* ---------- a person opened: day by day on Yesterday and This week, week by week everywhere else ---------- */
  function line(lab, v, p, prev){ return '<tr><td data-v="' + v + '"><b>' + lab + '</b></td><td>' + p.u[0] + '</td><td>' + p.u[1] + '</td><td>' + p.u[2] + '</td><td>' + p.u[3] + '</td><td>' + p.u[4] + '</td><td><b>' + p.tot + '</b></td><td>' + p.b + '</td>' + cell(rate(p.tot, p.b), '<b>' + pct(rate(p.tot, p.b)) + '</b>') + (prev === undefined ? '' : cell(prev && prev.b ? rate(p.tot, p.b) - rate(prev.tot, prev.b) : null, pts(rate(p.tot, p.b), prev && prev.b ? rate(prev.tot, prev.b) : null))) + cell(msv(p), mst(p)) + '</tr>'; }
  function detail(x, P){
    var U = D.ups, H = ['Still', 'Sparkling', 'Edamame', 'Kimchi', 'Miso soup', 'Total upsells', 'Bills', 'Upsells vs bills'], rows = [], one = function(set){ return people([set], x.k)[0] || null; };
    if (P.daily) { var c = cw(), dk = Object.keys(U.srv_days || {}).sort().filter(function(d){ return !c || d >= c; }); dk.forEach(function(d){ var p = one(U.srv_days[d]); if (p) rows.push(line(dayName(d) + ' ' + dm(d), d, p)); });
      return rows.length ? tbl('pd', [esc(x.n) + ', this week day by day'].concat(H, ['Main + sushi per cover']), rows) : '<div class="sph-small">No finished day on file this week for ' + esc(x.n) + '.</div>'; }
    var W = closed().slice(-13), prev = null; W.forEach(function(w){ var p = one(tagw(U.srv[w], w)); if (p) rows.push(line('w/c ' + dm(w), w, p, prev)); prev = p; });
    return rows.length ? tbl('pw', [esc(x.n) + ', week by week'].concat(H, ['Against the week before', 'Main + sushi per cover']), rows.reverse()) : '<div class="sph-small">No closed week on file for ' + esc(x.n) + '.</div>';
  }

  function sval(td){ if (!td) return null; var a = td.getAttribute('data-v'), s = (a != null ? a : td.textContent).trim(); if (s === '' || /^n\/a$/i.test(s)) return null; if (/^-?\d+(\.\d+)?$/.test(s)) return parseFloat(s); var m = s.replace(/[£,\s]/g, '').match(/^[+\-]?\d+(\.\d+)?/); return a == null && m ? parseFloat(m[0]) : s.toLowerCase(); }
  function applySort(){
    Array.prototype.forEach.call(ROOT.querySelectorAll('table.sph-t'), function(tb){ var st = ST.sort[tb.getAttribute('data-k')]; if (!st) return; var body = tb.tBodies[0], G = [], tail = [];
      Array.prototype.slice.call(body.rows).forEach(function(r){ if (r.classList.contains('sph-tot')) tail.push(r); else if (r.classList.contains('sph-d') && G.length) G[G.length - 1].x.push(r); else G.push({ r: r, x: [], v: sval(r.cells[st.c]) }); });
      if (!st.d) st.d = G.some(function(g){ return typeof g.v === 'number'; }) ? -1 : 1;
      G.sort(function(a, b){ if (a.v == null || b.v == null) return a.v == null ? (b.v == null ? 0 : 1) : -1; var na = typeof a.v === 'number', nb = typeof b.v === 'number'; if (na !== nb) return na ? -1 : 1; return (a.v < b.v ? -1 : a.v > b.v ? 1 : 0) * st.d; });
      G.forEach(function(g){ body.appendChild(g.r); g.x.forEach(function(x){ body.appendChild(x); }); }); tail.forEach(function(r){ body.appendChild(r); });
      var th = tb.tHead.rows[0].cells[st.c]; if (th) th.setAttribute('aria-sort', st.d > 0 ? 'ascending' : 'descending'); });
  }

  function render(){
    if (!ROOT) return; css();
    if (!D) { ROOT.innerHTML = '<div class="sph-card"><div class="sph-empty">' + (ERR ? 'The feed could not be read (' + esc(ERR) + '). Nothing is wrong with the tills: try again in a minute.' : 'Loading individuals') + '</div></div>'; return; }
    if (D.sites.every(function(s){ return s.cluster !== ST.cluster; })) ST.cluster = 'all';
    var P = period(), S = SM(), cl = []; D.sites.forEach(function(s){ if (cl.indexOf(s.cluster) < 0) cl.push(s.cluster); });
    var seg = function(attr, opts, cur, cls){ return '<div class="sph-seg' + (cls || '') + '">' + opts.map(function(o){ return '<button data-' + attr + '="' + esc(o[0]) + '" aria-pressed="' + (cur === o[0]) + '">' + esc(o[1]) + '</button>'; }).join('') + '</div>'; };
    var h = '<div class="sph-bar"><div class="sph-top">' + seg('per', [['yd', 'Yesterday'], ['wk', 'This week'], ['wv', 'Week view'], ['mo', 'Month'], ['wow', 'Week on week']], ST.per) + seg('cl', [['all', 'All regions']].concat(cl.map(function(c){ return [c, c]; })), ST.cluster, ' rg') + '</div>' + (P.subs.length ? seg('sub', P.subs, ST.sub[ST.per], ' sub') : '') + '</div>';
    var L = people(P.sets), T = sum(L), q = ST.q.trim().toLowerCase(), show = function(p){ return !q || p.n.toLowerCase().indexOf(q) >= 0 || p.c.toLowerCase().indexOf(q) >= 0 || S[p.c].name.toLowerCase().indexOf(q) >= 0; };
    var card = function(lab, big, small){ return '<div class="sph-card"><div class="sph-llab">' + lab + '</div><div class="sph-big">' + big + '</div><div class="sph-small">' + small + '</div></div>'; };
    var site = function(p){ return '<td><b>' + esc(p.c) + '</b> ' + esc(S[p.c].name) + '</td>'; }, search = '<input class="sph-q" type="search" placeholder="Search a name or site" value="' + esc(ST.q) + '">';
    if (P.per === 'wow') {
      var L0 = people(P.prev || []), T0 = sum(L0), M0 = {}; L0.forEach(function(p){ M0[p.k] = p; });
      var ra = rate(T.tot, T.b), rb = rate(T0.tot, T0.b), up = 0, dn = 0; L.forEach(function(p){ var o = M0[p.k]; if (!o) return; var d = rate(p.tot, p.b) - rate(o.tot, o.b); if (d > 0) up++; else if (d < 0) dn++; });
      h += '<div class="sph-grid">' + card('Upsells vs bills · ' + esc(scope()) + ' · last week', pct(ra), T.tot.toLocaleString('en-GB') + ' upsells on ' + T.b.toLocaleString('en-GB') + ' bills' + (P.a ? ' · w/c ' + dm(P.a) : '')) + card('The week before', pct(rb), T0.tot.toLocaleString('en-GB') + ' upsells on ' + T0.b.toLocaleString('en-GB') + ' bills' + (P.b ? ' · w/c ' + dm(P.b) : ''))
        + card('Week on week', ra == null || rb == null ? NA : (ra - rb >= 0 ? '+' : '-') + Math.abs(ra - rb).toFixed(1) + ' pts ' + pill(ra - rb >= 0 ? 'g' : 'r', ra - rb >= 0 ? 'up' : 'down'), 'upsells ' + (T.tot - T0.tot >= 0 ? '+' : '') + (T.tot - T0.tot)) + card('People', up + ' up · ' + dn + ' down', 'of ' + L.length + ' selling last week') + '</div>';
      var rows = L.filter(show).map(function(p){ var o = M0[p.k], a = rate(p.tot, p.b), b = o ? rate(o.tot, o.b) : null, on = ST.open === p.k;
        return '<tr class="sph-p' + (on ? ' on' : '') + '" data-k="' + esc(p.k) + '"><td><b>' + esc(p.n) + '</b></td>' + site(p) + '<td>' + p.b + '</td>' + cell(a, '<b>' + pct(a) + '</b>') + cell(b, pct(b)) + cell(b == null ? null : a - b, pts(a, b)) + '<td><b>' + p.tot + '</b></td>' + cell(o ? o.tot : null, o ? String(o.tot) : NA) + '</tr>' + (on ? '<tr class="sph-d"><td colspan="8">' + detail(p, P) + '</td></tr>' : ''); });
      h += '<div class="sph-card"><div class="sph-ch"><h3>' + P.lab + '</h3>' + search + '</div>' + (rows.length ? tbl('wow', ['Name', 'Site', 'Bills', 'Last week', 'Week before', 'Change', 'Upsells last week', 'Upsells week before'], rows) : '<div class="sph-empty">Nobody to show.</div>') + '<div class="sph-note">Last week and Week before are upsells as a % of bills. Click a person for their week by week. Eat in only, staff tabs, QR code orders, back of house and one off logins at 100% left out.</div></div>';
    } else {
      /* 14/12/2026 (Michael: remove Kei): no place, no medal, not top upseller; the row stays */ var OUT = { 'M17|Kei C.': 1, 'M19|Kei C.': 1 };
      var best = L.filter(function(p){ return !OUT[p.k] && p.b >= (P.per === 'yd' ? 10 : 20); }).sort(function(a, b){ return b.tot / b.b - a.tot / a.b; })[0];
      h += '<div class="sph-grid">' + card('Upsells vs bills · ' + esc(scope()) + ' · ' + P.lab, pct(rate(T.tot, T.b)), T.tot.toLocaleString('en-GB') + ' upsells on ' + T.b.toLocaleString('en-GB') + ' bills') + card('Total upsells', T.tot.toLocaleString('en-GB'), 'still ' + T.u[0] + ' · sparkling ' + T.u[1] + ' · edamame ' + T.u[2] + ' · kimchi ' + T.u[3] + ' · miso soup ' + T.u[4])
        + card('Main + sushi per cover', pct(msv(T)), msv(T) == null ? 'Arrives once the history has been read again' : T.pr.toLocaleString('en-GB') + ' of ' + T.m.toLocaleString('en-GB') + ' mains had a sushi with them') + card('Top upseller', best ? esc(best.n) : NA, best ? esc(best.c) + ' ' + esc(S[best.c].name) + ' · ' + pct(rate(best.tot, best.b)) + ' on ' + best.b + ' bills' : L.length + ' people selling') + '</div>';
      /* 14/12/2026 (Michael: same format, with ranking): place on upsells vs bills within the scope shown, same bars as the Site CC league (10 bills a day, 25 a week, 20 a week over longer periods, cap 200); gold, silver and bronze for the top three */
      var nSets = P.sets.length, minB = P.per === 'yd' ? 10 : nSets <= 1 ? 25 : Math.min(200, 20 * nSets), RK = L.filter(function(p){ return !OUT[p.k] && p.b >= minB; }).sort(function(a, b){ return b.tot / b.b - a.tot / a.b || b.tot - a.tot || b.b - a.b; }); RK.forEach(function(p, i){ p.rk = i + 1; });
      var place = function(p){ return '<td data-v="' + (p.rk ? -p.rk : '') + '">' + (p.rk === 1 ? '&#129351;' : p.rk === 2 ? '&#129352;' : p.rk === 3 ? '&#129353;' : p.rk ? '<b>' + p.rk + '</b>' : '') + '</td>'; };
      var rows2 = L.filter(show).sort(function(a, b){ return (a.rk || 1e9) - (b.rk || 1e9) || b.tot - a.tot || b.b - a.b; }).map(function(p){ var on = ST.open === p.k;
        return '<tr class="sph-p' + (on ? ' on' : '') + '" data-k="' + esc(p.k) + '">' + place(p) + '<td><b>' + esc(p.n) + '</b></td>' + site(p) + '<td>' + p.u[0] + '</td><td>' + p.u[1] + '</td><td>' + p.u[2] + '</td><td>' + p.u[3] + '</td><td>' + p.u[4] + '</td><td><b>' + p.tot + '</b></td><td>' + p.b + '</td>' + cell(rate(p.tot, p.b), '<b>' + pct(rate(p.tot, p.b)) + '</b>') + cell(msv(p), mst(p)) + '</tr>' + (on ? '<tr class="sph-d"><td colspan="12">' + detail(p, P) + '</td></tr>' : ''); });
      if (rows2.length && !q) rows2.push('<tr class="sph-tot"><td></td><td>' + esc(scope()) + '</td><td>' + L.length + ' people</td><td>' + T.u[0] + '</td><td>' + T.u[1] + '</td><td>' + T.u[2] + '</td><td>' + T.u[3] + '</td><td>' + T.u[4] + '</td><td>' + T.tot + '</td><td>' + T.b + '</td><td>' + pct(rate(T.tot, T.b)) + '</td><td>' + (msv(T) == null ? NA : pct(msv(T))) + '</td></tr>');
      h += '<div class="sph-card"><div class="sph-ch"><h3>Who has sold what · ' + P.lab + '</h3>' + search + '</div>' + (rows2.length ? tbl('people', ['#', 'Name', 'Site', 'Still', 'Sparkling', 'Edamame', 'Kimchi', 'Miso soup', 'Total upsells', 'Bills', 'Upsells vs bills', 'Main + sushi per cover'], rows2) : '<div class="sph-empty">' + (q ? 'Nobody matches that search.' : 'No finished day on file for this period yet.') + '</div>') + '<div class="sph-note">Click a person for their ' + (P.daily ? 'week day by day' : 'week by week') + '. # is the place on upsells vs bills, ' + minB + ' bills or more. Main + sushi is main + sushi pairs against mains (ramen, katsu curry, donburi, yaki soba): 100% is a sushi with every main. Top upseller needs ' + (P.per === 'yd' ? 10 : 20) + ' bills. Eat in only, staff tabs, QR code orders, back of house and one off logins at 100% left out.</div></div>';
    }
    var f = document.activeElement && document.activeElement.classList && document.activeElement.classList.contains('sph-q'), pos = f ? document.activeElement.selectionStart : 0;
    ROOT.innerHTML = h; applySort();
    if (f) { var qi = ROOT.querySelector('.sph-q'); if (qi) { qi.focus(); try { qi.setSelectionRange(pos, pos); } catch (e) {} } }
  }
  function load(force){
    if (LOADING || (D && !force)) { render(); return; }
    LOADING = true; render();
    fetch('data/sph/sph.json?t=' + Math.floor(Date.now() / 600000), { cache: 'no-store' }).then(function(r){ if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then(function(d){ D = d; ERR = null; }).catch(function(e){ ERR = String(e && e.message || e); }).then(function(){ LOADING = false; render(); });
  }
  function init(){
    ROOT = document.getElementById('indivRoot'); if (!ROOT) return;
    ROOT.addEventListener('click', function(e){
      var t = e.target, b; if (!t.closest || t.closest('.sph-q')) return;
      if ((b = t.closest('th')) && b.closest('table.sph-t')) { var k = b.closest('table.sph-t').getAttribute('data-k'), o = ST.sort[k]; ST.sort[k] = o && o.c === b.cellIndex ? { c: o.c, d: -o.d } : { c: b.cellIndex, d: 0 }; }
      else if ((b = t.closest('[data-per]'))) { ST.per = b.getAttribute('data-per'); ST.open = null; }
      else if ((b = t.closest('[data-sub]'))) { ST.sub[ST.per] = b.getAttribute('data-sub'); ST.open = null; }
      else if ((b = t.closest('[data-cl]'))) { ST.cluster = b.getAttribute('data-cl'); ST.open = null; save(); }
      else if (t.closest('tr.sph-d')) return;
      else if ((b = t.closest('tr[data-k]'))) ST.open = ST.open === b.getAttribute('data-k') ? null : b.getAttribute('data-k');
      else return;
      var y = window.scrollY; render(); window.scrollTo(0, y);
    });
    ROOT.addEventListener('input', function(e){ if (e.target.classList && e.target.classList.contains('sph-q')) { ST.q = e.target.value; render(); } });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
  window.INDIV_VIEW = { reload: function(){ load(true); }, show: function(){ load(false); } };
})();
