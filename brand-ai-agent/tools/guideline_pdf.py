"""
Premium editorial brand guideline PDF generator.
Exact Scratchie Brand Identity Guidelines 2025 layout replica.

Layout anatomy (every page):
┌─────────────────────────────────────────────────────┐
│  (light gray bg #f5f5f5)                            │
│                                                     │
│              SECTION TITLE (centered, bold)          │
│                                                     │
│  ┌────────────────────┐  ┌────────────────────┐     │
│  │                    │  │                    │     │
│  │   CARD LEFT        │  │   CARD RIGHT       │     │
│  │   (white, rounded) │  │   (white, rounded) │     │
│  │                    │  │                    │     │
│  └────────────────────┘  └────────────────────┘     │
│                                                     │
│  02      BRAND TOOLKIT        VERSION 1.0 — 2025    │
└─────────────────────────────────────────────────────┘
"""

from __future__ import annotations

import html as _html
import re
from datetime import datetime
from pathlib import Path

from playwright.sync_api import sync_playwright

from models.guideline_schema import BrandGuidelineStructured


# ─── color helpers ───────────────────────────────────────────

def _hx(h, fb="#F97316"):
    if not h: return fb
    h = h.strip()
    if re.match(r"^#[0-9A-Fa-f]{6}$", h): return h
    m = re.search(r"#[0-9A-Fa-f]{6}", h)
    return m.group(0) if m else fb

def _rgb_t(h):
    h = _hx(h).lstrip("#")
    return int(h[0:2],16), int(h[2:4],16), int(h[4:6],16)

def _light(h, f=0.35):
    r,g,b = _rgb_t(h)
    return f"#{int(r+(255-r)*f):02x}{int(g+(255-g)*f):02x}{int(b+(255-b)*f):02x}"

def _dark(h, f=0.25):
    r,g,b = _rgb_t(h)
    return f"#{int(r*(1-f)):02x}{int(g*(1-f)):02x}{int(b*(1-f)):02x}"

def _lum(h):
    r,g,b = _rgb_t(h)
    return (0.299*r + 0.587*g + 0.114*b) / 255

def _tc(bg):
    return "#ffffff" if _lum(bg) < 0.55 else "#0f0f0f"

def _e(s):
    return _html.escape(s or "", quote=True)

def _w(s, n):
    w = (s or "").split()
    return " ".join(w[:n]) + ("\u2026" if len(w) > n else "") if w else ""

def _shades(base):
    return [
        ("50",  _light(base, 0.93)),
        ("100", _light(base, 0.82)),
        ("200", _light(base, 0.62)),
        ("300", _light(base, 0.42)),
        ("400", _light(base, 0.18)),
        ("500", _hx(base)),
        ("600", _dark(base, 0.12)),
        ("700", _dark(base, 0.28)),
        ("800", _dark(base, 0.42)),
        ("900", _dark(base, 0.58)),
    ]


# ─── logo html ──────────────────────────────────────────────

def _logo(d, ov, mega=False, dark=True):
    raw = (ov or d.cover.logo or "").strip()
    name = d.cover.brand_name or "Brand"
    if raw.startswith("http") or raw.startswith("data:"):
        cls = "logo-mega" if mega else "logo-sm"
        f = "brightness(0) invert(1)" if dark else "none"
        return f'<img class="{cls}" src="{_e(raw)}" style="filter:{f};"/>'
    col = "#fff" if dark else "#0f0f0f"
    sz = "wm-mega" if mega else "wm-sm"
    txt = raw if (raw and len(raw) < 400) else name
    return f'<div class="{sz}" style="color:{col}">{_e(txt)}</div>'


def _has_uploaded_logo_image(d, ov: str | None) -> bool:
    raw = (ov or d.cover.logo or "").strip()
    return bool(raw.startswith("http") or raw.startswith("data:"))


def _page_topstrip_html(d, ov: str | None) -> str:
    """White strip at top of each page when a logo URL or short wordmark is set (Scratchie-style)."""
    raw = (ov or d.cover.logo or "").strip()
    if not raw:
        return ""
    if raw.startswith("http") or raw.startswith("data:"):
        return (
            f'<div class="pg-topstrip" role="presentation">'
            f'<img class="logo-head" src="{_e(raw)}" alt=""/>'
            f"</div>"
        )
    if len(raw) < 400:
        return (
            f'<div class="pg-topstrip pg-topstrip--text" role="presentation">'
            f'<div class="brand-wordmark-head">{_e(raw)}</div>'
            f"</div>"
        )
    return ""


# ─── CSS ─────────────────────────────────────────────────────

_CSS = """
@page { size: A4 landscape; margin: 0; }
*  { box-sizing: border-box; margin: 0; padding: 0; }
html, body {
  height: 100%;
  font-family: 'Inter', 'Segoe UI', sans-serif;
  font-size: 3.5mm;
  color: #0f0f0f;
  background: #f5f5f5;
  -webkit-print-color-adjust: exact;
  print-color-adjust: exact;
  word-break: break-word;
  word-wrap: break-word;
  
}

/* ── PAGE FRAME ── */
.pg {
  width: 297mm; height: 210mm;
  page-break-after: always;
  position: relative;
  overflow: hidden;
  display: flex; flex-direction: column;
}
.pg-pad {
  display: flex; flex-direction: column;
  flex: 1; padding: 12mm 14mm 6mm;
}

/* ── PAGE TITLE (top center) ── */
.pg-title {
  font-family: 'Inter', sans-serif;
  font-size: 5.4mm;
  font-weight: 800;
  text-align: center;
  letter-spacing: 0.05em;
  margin-bottom: 5mm;
  text-transform: uppercase;
}
.pg-title span {
  padding-bottom: 1.5mm;
  border-bottom: 0.8mm solid currentColor;
}

/* ── FOOTER (Scratchie Style) ── */
.pg-foot {
  display: grid;
  grid-template-columns: 1fr 2fr 1fr;
  align-items: center;
  font-size: 2.7mm;
  font-weight: 700;
  letter-spacing: 0.06em;
  padding-top: 4mm;
  line-height: 1;
}
.pg-foot .sec { text-align: center; text-transform: uppercase; }
.pg-foot .ver { text-align: right; opacity: 0.6; }

/* ── CARDS & LAYOUT ── */
.card {
  border-radius: 4mm;
  overflow: hidden;
  position: relative;
  box-shadow: 0 0.5mm 2.5mm rgba(0, 0, 0, 0.07);
  border: 0.1mm solid rgba(0, 0, 0, 0.06);
}
.split {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 3mm;
  flex: 1;
  min-height: 0;
}
.single-card {
  flex: 1;
  display: flex;
  min-height: 0;
}

/* ── THE SCRATCH (Zigzag) ── */
.scratch-box {
  position: relative;
  background: currentColor;
  color: #fff;
  display: flex; align-items: center; justify-content: center;
  mask-image: url("data:image/svg+xml,%3Csvg width='100' height='100' viewBox='0 0 100 100' xmlns='http://www.w3.org/2000/svg'%3E%3Cpath d='M0,10 L10,0 L20,10 L30,0 L40,10 L50,0 L60,10 L70,0 L80,10 L90,0 L100,10 V90 L90,100 L80,90 L70,100 L60,90 L50,100 L40,90 L30,100 L20,90 L10,100 L0,90 Z' fill='black'/%3E%3C/svg%3E");
  mask-size: 40mm 40mm;
}
.scratch-side {
  mask-image: url("data:image/svg+xml,%3Csvg width='100' height='100' viewBox='0 0 100 100' xmlns='http://www.w3.org/2000/svg'%3E%3Cpath d='M10,0 L0,10 L10,20 L0,30 L10,40 L0,50 L10,60 L0,70 L10,80 L0,90 L10,100 H100 V0 Z' fill='black'/%3E%3C/svg%3E");
  mask-size: 30mm 30mm;
}

/* ── COVER ── */
.cover-inner {
  display: flex; flex-direction: column;
  align-items: flex-start; justify-content: flex-end;
  flex: 1; padding: 20mm;
}
.cover-brand {
  font-family: 'Bebas Neue', Impact, sans-serif;
  font-size: 80mm; line-height: 0.75;
  letter-spacing: -0.02em;
  margin-top: -10mm;
}
.cover-meta {
  position: absolute; top: 12mm; right: 14mm;
  font-size: 2.5mm; font-weight: 800; letter-spacing: 0.1em;
}

/* ── TYPOGRAPHY ── */
.mega { font-family: 'Bebas Neue', sans-serif; font-size: 48mm; line-height: 0.8; }
.xl   { font-family: 'Bebas Neue', sans-serif; font-size: 28mm; line-height: 0.85; }
.lbl  { font-size: 3.2mm; font-weight: 800; letter-spacing: 0.18em; text-transform: uppercase; margin-bottom: 2mm; }

/* ── TOC (Grid based) ── */
.toc-grid { display: grid; grid-template-columns: 1fr 1fr 1fr 1fr; gap: 4mm; flex: 1; margin-top: 10mm; }
.toc-col  { background: #fff; border-radius: 4mm; padding: 10mm 8mm; display: flex; flex-direction: column;
  box-shadow: 0 0.5mm 2.5mm rgba(0, 0, 0, 0.06); border: 0.1mm solid rgba(0,0,0,0.05); }
.toc-head { font-family: 'Bebas Neue', sans-serif; font-size: 15mm; line-height: 0.9; margin-bottom: 8mm; }
.toc-item { display: flex; justify-content: space-between; font-size: 3.6mm; font-weight: 700; padding: 2.2mm 0; border-bottom: 0.1mm solid #eee; }

/* ── COLOURS ── */
.clr-card { border-radius: 6mm; padding: 10mm; display: flex; flex-direction: column; justify-content: space-between; position: relative; }
.clr-hex  { font-family: monospace; font-size: 5mm; font-weight: 800; }
.clr-data { font-size: 3mm; font-weight: 700; opacity: 0.85; margin-top: 2mm; line-height: 1.45; }

/* ── IMAGERY ── */
.img-cont { border-radius: 6mm; overflow: hidden; background: #eee; position: relative; }
.img-cont img { width: 100%; height: 100%; object-fit: cover; }

/* ── LOGO SIZES ── */
.logo-mega { max-height: 35mm; object-fit: contain; }
.logo-sm   { max-height: 20mm; object-fit: contain; }
.wm-mega { font-family: 'Bebas Neue', sans-serif; font-size: 28mm; letter-spacing: 0.04em; }

/* hrule */
.hrule { width: 45mm; height: 1.5mm; border-radius: 1mm; margin-top: 6mm; }
"""


# ─── HTML builder ────────────────────────────────────────────

# ─── HTML builder ────────────────────────────────────────────

def _build(d: BrandGuidelineStructured, logo_ov: str | None) -> str:
    p_raw = d.colors.primary[0].hex if d.colors.primary else ""
    p = _hx(p_raw or None, "#f97115")
    # Secondary: use structured palette, or derive from primary (no hard-coded green)
    if d.colors.secondary and getattr(d.colors.secondary[0], "hex", "").strip():
        sc = _hx(d.colors.secondary[0].hex.strip(), p)
    else:
        sc = _light(p, 0.38)
    yl = _light(p, 0.62)
    bl = _light(sc, 0.52)
    ink   = "#170E0A"
    gray  = "#f5f5f5"
    white = "#ffffff"
    brand = d.cover.brand_name or "SCRATCHIE"
    year  = datetime.now().year
    tag   = d.cover.tagline or "Winning at work"

    pages = []
    num = [0]

    # ── helper: wrap a page ────────────────
    def PG(section, body, title=None, bg=white, fg=ink, hide_foot=False):
        num[0] += 1
        n = num[0]
        topstrip = _page_topstrip_html(d, logo_ov)
        title_html = f'<div class="pg-title" style="color:{fg}"><span>{_e(title)}</span></div>' if title else ''
        footer = "" if hide_foot else (
            f'<div class="pg-foot" style="color:{fg};">'
            f'<span>{n:02d}</span>'
            f'<span class="sec">{_e(section)}</span>'
            f'<span class="ver">VERSION 1.0 — {year}</span>'
            f'</div>'
        )
        return (
            f'<section class="pg" style="background:{bg}; color:{fg};">'
            f'<div class="pg-pad">'
            f'{topstrip}'
            f'{title_html}'
            f'<div style="flex:1;display:flex;flex-direction:column;min-height:0;">{body}</div>'
            f'{footer}'
            f'</div></section>'
        )

    # 01  COVER (Page 1) — logo ribbon at top when uploaded; hero image logo omitted when already in strip
    _show_hero_logo = not _has_uploaded_logo_image(d, logo_ov)
    _cover_top = _page_topstrip_html(d, logo_ov)
    pages.append(
        f'<section class="pg" style="background:{p}; color:#fff;">'
        f'<div class="cover-meta">VERSION 1.0 — {year}</div>'
        f'<div class="pg-pad">'
        f'{_cover_top}'
        f'<div style="flex:1;">'
        f'<div class="lbl" style="font-size:5.5mm; margin-bottom:0;">Brand Guidelines</div>'
        f'</div>'
        f'{(_logo(d, logo_ov, mega=True, dark=True) if _show_hero_logo else "")}'
        f'<h1 class="cover-brand" style="margin-left:-2mm;">{_e(brand.upper())}</h1>'
        f'</div></section>'
    )

    # 02  WELCOME (Page 2)
    pages.append(PG(
        "BRAND TOOLKIT",
        f'<div style="flex:1; display:flex; flex-direction:column; align-items:center; justify-content:center; text-align:center; padding:0 40mm;">'
        f'<h2 class="xl" style="font-size:22mm; margin-bottom:10mm;">A new system is in play</h2>'
        f'<p style="font-size:5.6mm; line-height:1.55; color:rgba(255,255,255,0.92);">'
        f'Welcome to the world of {brand}. This is your guide to how we show up – how we look, how we sound, how we move – and why it all matters.'
        f'</p></div>',
        bg=p, fg="#fff"
    ))

    # 03  TOC (Page 3)
    toc_data = [
        ("BRAND STRATEGY", ["Our purpose", "Our vision", "Our mission", "Our values", "Our audience"]),
        ("CREATIVE STRATEGY", ["Brand story", "Brand idea", "Brand character", "Tagline", "Brand messaging"]),
        ("BRAND TOOLKIT", ["Brand logo", "Brand symbol", "Colour", "Typography", "Iconography"]),
        ("BRAND APPLICATION", ["Print collateral", "Digital", "OOH", "Merchandise"]),
    ]
    cols = ""
    for head, items in toc_data:
        items_html = "".join(f'<div class="toc-item"><span>{it}</span></div>' for it in items)
        cols += f'<div class="toc-col"><div class="toc-head" style="color:{p};">{head.replace(" ", "<br/>")}</div>{items_html}</div>'
    
    pages.append(PG(
        "BRAND TOOLKIT",
        f'<div class="toc-grid">{cols}</div>',
        bg=p, fg="#fff"
    ))

    # 04  SECTION DIVIDER (Page 4)
    pages.append(PG(
        "BRAND STRATEGY",
        f'<div style="flex:1; display:flex; flex-direction:column; justify-content:space-between;">'
        f'<h1 class="mega" style="font-size:60mm; color:#fff;">BRAND<br/>STRATEGY</h1>'
        f'<div style="width:50mm;">'
        f'<div class="toc-item" style="color:#fff; border-bottom:none;"><span>Our purpose</span></div>'
        f'<div class="toc-item" style="color:#fff; border-bottom:none;"><span>Our vision</span></div>'
        f'</div></div>',
        bg=p, fg="#fff", hide_foot=True
    ))

    # 05  MISSION (Full Bleed Orange)
    pages.append(PG(
        "BRAND STRATEGY",
        f'<div style="flex:1; display:flex; flex-direction:column; align-items:center; justify-content:center; text-align:center;">'
        f'<div class="lbl" style="border-bottom:1mm solid #fff; padding-bottom:1mm; margin-bottom:15mm;">What we are</div>'
        f'<h2 class="mega" style="font-size:35mm; color:#fff;">{_e((d.overview.mission or "We create big workplace change").upper())}</h2>'
        f'</div>',
        bg=p, fg="#fff"
    ))

    # 06  COLOUR PRIMARY (Page 27)
    pages.append(PG(
        "BRAND TOOLKIT",
        f'<div class="split" style="gap:5mm;">'
        f'<div class="clr-card" style="background:{p}; color:#fff; flex:1;">'
        f'<div class="xl" style="font-size:20mm;">CARROT</div>'
        f'<div class="clr-data">HEX: {p.upper()}<br/>RGB: {_rgb_t(p)}</div>'
        f'</div>'
        f'<div class="clr-card" style="background:{sc}; color:#fff; flex:1;">'
        f'<div class="xl" style="font-size:20mm;">CASH</div>'
        f'<div class="clr-data">HEX: {sc.upper()}<br/>RGB: {_rgb_t(sc)}</div>'
        f'</div>'
        f'</div>'
        f'<div class="split" style="margin-top:5mm; height:30%;">'
        f'<div class="clr-card" style="background:{_light(p, 0.4)}; color:{p};">HEX: {_light(p, 0.4).upper()}</div>'
        f'<div class="clr-card" style="background:{_light(sc, 0.4)}; color:{sc};">HEX: {_light(sc, 0.4).upper()}</div>'
        f'</div>',
        title="Primary Colour"
    ))

    # 07 TYPOGRAPHY (Page 30)
    pages.append(PG(
        "BRAND TOOLKIT",
        f'<div class="card scratch-box" style="background:{p}; flex:1; padding:20mm;">'
        f'<div style="text-align:center; width:100%">'
        f'<div class="lbl" style="color:#fff; margin-bottom:10mm;">Headline - Bebas Neue</div>'
        f'<div class="mega" style="font-size:45mm; color:#fff; letter-spacing:0.02em;">A NEW SYSTEM<br/>IS IN PLAY</div>'
        f'</div></div>',
        title="Typography Headline"
    ))

    # 08 TYPOGRAPHY Hierarchy (Page 32)
    pages.append(PG(
        "BRAND TOOLKIT",
        f'<div class="card" style="background:#fff; border:0.3mm solid #eee; flex:1; padding:15mm;">'
        f'<div class="lbl" style="color:{p};">Headline — Bebas Neue</div>'
        f'<div class="mega" style="font-size:25mm; color:{ink}; margin-bottom:10mm;">PROVEN WINNERS</div>'
        f'<div class="lbl" style="color:{p};">Body — Inter</div>'
        f'<p style="font-size:7mm; line-height:1.48; color:{ink}; max-width:180mm;">'
        f'Transforming Safety and Efficiency: How {brand} revolutionized the workplace, yielding 28% improvement in attitudes.'
        f'</p></div>',
        title="Typography Hierarchy"
    ))

    # 09 BRAND APPLICATION (OOH)
    pages.append(PG(
        "BRAND APPLICATION",
        f'<div class="img-cont" style="flex:1;">'
        f'<div class="scratch-box" style="position:absolute; inset:20mm; background:{yl}; color:{ink}; display:flex; flex-direction:column;">'
        f'<div class="mega" style="font-size:38mm; line-height:0.9;">WINNING<br/><span style="color:{p};">AT WORK</span></div>'
        f'</div>'
        f'</div>',
        title="Out of Home"
    ))

    # Back Cover
    _back_strip_inner = (
        f'<img class="logo-head" src="{_e((logo_ov or d.cover.logo or "").strip())}" alt="" '
        f'style="filter:brightness(0) invert(1);max-height:10mm;"/>'
        if _has_uploaded_logo_image(d, logo_ov)
        else f'<div class="brand-wordmark-head" style="color:#fff;">{_e(brand)}</div>'
    )
    pages.append(
        f'<section class="pg" style="background:{ink}; color:#fff;">'
        f'<div class="pg-pad">'
        f'<div class="pg-topstrip" style="background:rgba(255,255,255,0.08); border-color:rgba(255,255,255,0.2);">'
        f"{_back_strip_inner}"
        f'</div>'
        f'<h1 class="mega" style="font-size:50mm; margin-top:12mm;">THANK YOU</h1>'
        f'<div style="flex:1; display:flex; align-items:flex-end;">'
        f'<div style="font-size:3.6mm; line-height:1.55; opacity:0.65;">'
        f'For any queries regarding these guidelines, please contact:<br/>'
        f'hello@{brand.lower()}.com'
        f'</div>'
        f'</div>'
        f'</div></section>'
    )

    # ── assemble ──
    body = "\n".join(pages)

    return (
        f'<!DOCTYPE html><html><head><meta charset="utf-8"/>'
        f'<link href="https://fonts.googleapis.com/css2?family=Bebas+Neue&family=Inter:wght@400;500;600;700;800;900&display=swap" rel="stylesheet"/>'
        f'<style>{_CSS}</style></head><body>'
        f'{body}'
        f'</body></html>'
    )


# ══════════════════════════════════════════════════════════════
# Playwright → PDF
# ══════════════════════════════════════════════════════════════

def render_brand_guideline_pdf(
    data: BrandGuidelineStructured,
    output_path: str | Path,
    *,
    logo_data_uri: str | None = None,
) -> str:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    override = logo_data_uri.strip() if logo_data_uri else None
    html_doc = _build(data, override)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            page = browser.new_page(viewport={"width": 1920, "height": 1080})
            page.set_content(html_doc, wait_until="load", timeout=120_000)
            # Default: A4 landscape (matches @page + .pg 297×210mm). prefer_css_page_size
            # ensures Chromium honours CSS @page; landscape/format are explicit fallback.
            page.pdf(
                path=str(path),
                format="A4",
                landscape=True,
                print_background=True,
                prefer_css_page_size=True,
                margin={"top": "0", "right": "0", "bottom": "0", "left": "0"},
            )
        finally:
            browser.close()
    return str(path.resolve())
