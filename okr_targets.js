/* 2027 OKR bands shared by the AM Control Centre and the Site Control Centres.
   ONE place to change a number: edit it here and both control centres follow.
   14/12/2026 (Michael): the control centres swap to the 2027 OKR set from w/c 04/01/2027.
   Weeks before that keep the bands they were judged on.
   Mirrors the FULL SET tab of "OKR 2027 Questions and Answers"
   (1GOyMRKlGjUHh61_ffJnr0O2YM1hdMOOU9efu2bp1QKE). */
(function (g) {
  var T = {
    start: '2027-01-04',
    /* RO2 KR 1: operational wage. Green to 23.00%, amber to 24.00%, red above. */
    wage: { green: 23, amber: 24 },
    /* NSO3 KR 1 / RO1 KR 2: SPH. Red below the target, no amber. A step applies from the first Monday of its month. */
    sph: [['2027-01-04', 23.5], ['2027-04-05', 25.5], ['2027-07-05', 28]],
    /* 14/12/2026 (Michael): Ikigai SPH target is 22.50 (was 21). Flat, no steps ruled. */
    sphSite: { IKI2: 22.5 },
    /* NSO2 KR 1 / RO3 KR 1: Google. Green 4.70+, amber 4.60 to 4.69, red below 4.60. */
    google: { green: 4.7, amber: 4.6 },
    /* RO5 KR 1: Deliveroo rating. 4.50 hit or miss, no amber. */
    rooRating: { green: 4.5 },
    /* RO2 KR 5 and KR 7: food and drinks variance. Within 5% either way, beyond is red, no amber. */
    variance: { green: 5 },
    /* OO5 KR 1 and KR 2: factory broth density (pork 6.5 ruled 14/12/2026; range is the Control Centre spec). */
    broth: { pork: [6, 7], chicken: [5, 6] }
  };
  function iso(d) { return d.getFullYear() + '-' + ('0' + (d.getMonth() + 1)).slice(-2) + '-' + ('0' + d.getDate()).slice(-2); }
  /* wk = ISO date of the week (its Monday) or of the day being judged; with none, today is used. */
  function key(wk) { return (typeof wk === 'string' && /^\d{4}-\d\d-\d\d/.test(wk)) ? wk.slice(0, 10) : iso(new Date()); }
  T.on = function (wk) { return key(wk) >= T.start; };
  T.sphT = function (wk, code) { if (code != null && T.sphSite[code] != null) return T.sphSite[code]; var k = key(wk), v = null, i; for (i = 0; i < T.sph.length; i++) if (k >= T.sph[i][0]) v = T.sph[i][1]; return v; };
  g.OKR27 = T;
})(typeof window !== 'undefined' ? window : this);
