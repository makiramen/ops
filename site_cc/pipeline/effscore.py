"""Efficiency Score v3, a verbatim copy of efficiency_score() in the AM CC weekly builder (am_rebuild/builders/build_site_json.py),
which mirrors index.html efficiencyScore(). Kept here so the nightly can re-score a site when its stock-take variance moves.
Keep the three in lock-step."""
def r2(x): return None if x is None else round(x, 2)
def wow_pct(cur, prev):
    if cur is None or prev in (None, 0): return None
    return r2((cur - prev) / prev * 100)

# ---- deployed Efficiency Score v3 — VERBATIM PARITY with index.html efficiencyScore() ----
# Weights: Wage 30 / Food 30 / SPH 15 / Sales 10 / Weekly★ 10 / Food Var 5. Each component hard-capped 0–100.
# Canonical formula = index.html efficiencyScore() (~L3345). This builder copy exists so the run /
# sign-off summary matches the live dashboard. Keep the two in lock-step if either changes.
def sph_target(code):
    if code == "MakiNori": return 35   # JS code 'Maki Nori' — Maki Nori format, higher AOV
    if code == "IKI2":     return 21   # Ikigai Ramen, own brand
    return 22                          # Maki & Ramen restaurants

def _jsround(x):  # match JS Math.round (round-half-up); scores are always >= 0
    return int(x + 0.5)

def efficiency_score(sales_actual, sales_target, vs_target_pct, food_pct, wage_pct, week_rating,
                     food_var, sph_cur=None, sph_prev=None, code=None):
    parts = []
    comps = {}
    if vs_target_pct is not None:
        gbp_gap = (sales_actual - sales_target) if (sales_actual is not None and sales_target) else 0
        pct_part = max(0.0, min(100.0, 100 + vs_target_pct))
        gbp_part = max(0.0, min(100.0, 100 + (gbp_gap / 50000.0) * 100))
        v = 0.7 * pct_part + 0.3 * gbp_part
        parts.append((10, v)); comps["sales"] = {"weight":10,"value":r2(v),
            "basis": f"70% (100{vs_target_pct:+.2f}) + 30% (£gap {gbp_gap:+.0f} vs ±£50k cal)"}
    if sph_cur is not None:
        tgt = sph_target(code)
        level = max(0.0, min(100.0, 100 - max(0.0, tgt - sph_cur) * (100 / 6.0)))
        wow = wow_pct(sph_cur, sph_prev)   # same 2dp value the dashboard reads from kpis.sph.wow_pct
        mom = None if wow is None else max(0.0, min(100.0, 50 + wow * 10))
        v = level if mom is None else 0.7 * level + 0.3 * mom
        parts.append((15, v)); comps["sph"] = {"weight":15,"value":r2(v),
            "basis": f"£{sph_cur:.2f} vs £{tgt} tgt — level {level:.0f}"
                     + ("" if mom is None else f", WoW {wow:+.2f}% → mom {mom:.0f}")}
    if food_pct is not None:
        v = max(0.0, min(100.0, 100 - max(0.0, food_pct - 25) * 8))
        parts.append((30, v)); comps["food"] = {"weight":30,"value":r2(v),
            "basis": f"{food_pct:.2f}% vs 25% baseline, -8/pp over"}
    if wage_pct is not None:
        v = max(0.0, min(100.0, 100 - max(0.0, wage_pct - 21) * 15))
        parts.append((30, v)); comps["wage"] = {"weight":30,"value":r2(v),
            "basis": f"{wage_pct:.2f}% vs 21% target, -15/pp over"}
    if week_rating is not None:
        v = max(0.0, min(100.0, ((week_rating - 4.0) / 0.7) * 100))
        parts.append((10, v)); comps["weekly_star"] = {"weight":10,"value":r2(v),
            "basis": f"{week_rating:.2f}★ vs 4.7★ OKR (0 at 4.0★)"}
    if food_var is not None:
        a = abs(food_var); v = 100 if a <= 5 else max(0.0, 100 - (a - 5) * 8)
        parts.append((5, v)); comps["food_var"] = {"weight":5,"value":r2(v),
            "basis": f"{food_var:.2f}% {'inside' if a<=5 else 'outside'} ±5% band"}
    if not parts: return None
    tw = sum(w for w,_ in parts)
    score = _jsround(sum(v*w for w,v in parts) / tw)
    rag = "green" if score >= 95 else "amber" if score >= 80 else "red"
    dropped = [k for k in ("sales","sph","food","wage","weekly_star","food_var") if k not in comps]
    return {"score":score,"rag":rag,
            "scale":"0–100, 100 = at target; bands: green ≥95, amber ≥80, red <80",
            "weights":{"wage":30,"food":30,"sph":15,"sales":10,"weekly_star":10,"food_var":5},
            "components":comps,
            "components_dropped": dropped,
            "formula_ref":"control_centre efficiencyScore() v3 — SPH 15% (level vs per-format target + WoW momentum); each component hard-capped at 100; Lifetime★ excluded"}

