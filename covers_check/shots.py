"""Covers check: a picture of each bill, exactly as Kobas prints the receipt, for the site documents (18/12/2026 Michael:
"remember the PDFs, with the bills to match"). Rendered from the receipt page already read. Nothing is saved or logged."""
import re


def render(pages):
    """pages: {key: receipt html} -> {key: jpeg bytes}. A bill that fails to render is simply left out."""
    out = {}
    if not pages: return out
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={'width': 330, 'height': 500}, device_scale_factor=2)
        for k, h in pages.items():
            try:
                h = re.sub(r'<(img|script|link)\b[^>]*>', '', h, flags=re.I)
                pg.set_content(h, wait_until='domcontentloaded', timeout=15000)
                out[k] = pg.screenshot(full_page=True, type='jpeg', quality=72)
            except Exception:
                pass
        b.close()
    return out
