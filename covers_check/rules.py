"""Covers check rules (18/12/2026, Michael). Pure functions, no network.

Minimum guests on a bill = mains. Short = that minimum less the covers keyed. Sides, sushi sets, rolls, nigiri, extras
and drinks never count (18/12/2026 Michael: sets are supplementary to covers, a set to share is normal), so the figure is a floor. A kids meal is a main (a child is a cover).
Rolls and nigiri are NOT used for anything (18/12/2026 Michael: "we can leave the sushi list alone").
"""
import re

MAIN_RX = re.compile(r'ramen|tonkotsu|tantan|paitan|\bhell\b|yaki ?soba|katsu curry|teriyaki rice|black pepper (beef|chicken)'
                     r'|tom ?yum|halal steak tataki|kids bento'
                     r'|vegantan|^\s*vegan (chicken|tofu)\s*$|christmas set menu', re.I)      # 18/12/2026 Michael: count these as a main
NOT_MAIN_RX = re.compile(r'^\s*(extra|frozen)\b|\broll\b|nigiri|sashimi|hosomaki|cook book|voucher', re.I)
KIDS_RX = re.compile(r'kids bento', re.I)
SET_RX = re.compile(r'\bset\s*$', re.I)


def classify(name):
    """-> 'main', 'kids' (a main that is a kids meal), 'set' or '' (does not count as a guest)."""
    n = (name or '').strip()
    if SET_RX.search(n): return 'set'
    if MAIN_RX.search(n) and not NOT_MAIN_RX.search(n): return 'kids' if KIDS_RX.search(n) else 'main'
    return ''


def count(items):
    """items: [(qty, name, unit_price)] -> dict mains, sets, kids (kids are inside mains)."""
    m = s = k = 0
    for q, n, *_ in items:
        c = classify(n)
        if c in ('main', 'kids'): m += q
        if c == 'kids': k += q
        if c == 'set': s += q
    return {'mains': m, 'sets': s, 'kids': k}


def flag(covers, mains, sets, kids):
    """covers None = left blank. -> (flag, covers_short). Flags: OK, Clear, Child not counted, No covers keyed, No covers keyed, 2+ guests.
    18/12/2026 Michael: a sushi set is supplementary (two covers and a set to share is normal), so sets NEVER count as a guest. Mains only."""
    need = mains
    if covers is None: return ('No covers keyed, 2+ guests' if need >= 2 else 'No covers keyed'), 0
    if need <= covers: return 'OK', 0
    if mains - kids > covers: return 'Clear', need - covers
    return 'Child not counted', need - covers
