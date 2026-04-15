"""Professional PDF generator for the brand guideline document.

Produces a clean brand guideline with only essential design sections:
  • Cover page
  • Table of contents
  • Brand Overview (name, goal, audience, promise)
  • Brand Strategy (personality, voice, positioning)
  • Color Palette (swatches + spec table)
  • Typography (type direction + hierarchy)
  • Grid & Layout (responsive grid system)
  • Logo & Visual Identity (concept, usage, UI/icon style)
  • Iconography (preferred library, style)
  • Design Principles

All chrome colours (banners, accents, headings) are derived dynamically
from the AI-generated brand colour palette so every project gets a
unique look.
"""

from __future__ import annotations

import re
import textwrap
from dataclasses import dataclass, field
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
from reportlab.lib.pagesizes import LETTER, A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm, cm, inch
from reportlab.platypus import (
    Flowable,
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# ── Neutral / fixed colours ──────────────────────────────────────
DARK_TEXT = colors.HexColor("#1A1A2E")
MID_TEXT = colors.HexColor("#4B5563")
LIGHT_TEXT = colors.HexColor("#9CA3AF")
SUBTLE_TEXT = colors.HexColor("#6B7280")
VERY_LIGHT = colors.HexColor("#F8F9FC")
CARD_BG = colors.HexColor("#F3F4F8")
DIVIDER = colors.HexColor("#E5E7EB")
WHITE = colors.white

# Default: A4 landscape (same mood as HTML/Playwright brand book — wide editorial spread)
PAGE_W, PAGE_H = landscape(A4)
MARGIN_L = 18 * mm
MARGIN_R = 18 * mm
MARGIN_T = 18 * mm
MARGIN_B = 20 * mm
# SimpleDocTemplate uses Frame(..., leftPadding=6, ...) by default — flowables must fit the inner box.
_FRAME_PAD = 6
_PAGE_INNER_W = PAGE_W - MARGIN_L - MARGIN_R
CONTENT_W = _PAGE_INNER_W - 2 * _FRAME_PAD
_FRAME_INNER_H = PAGE_H - MARGIN_T - MARGIN_B - 2 * _FRAME_PAD


# ═══════════════════════════════════════════════════════════════════
# Brand Theme — derived from AI colour palette
# ═══════════════════════════════════════════════════════════════════

def _hex_to_rgb_tuple(hex_code: str) -> tuple[int, int, int]:
    """Convert '#RRGGBB' → (R, G, B) integers."""
    h = hex_code.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _darken_hex(hex_code: str, factor: float = 0.5) -> str:
    """Return a darker version of a hex colour (factor 0→black, 1→original)."""
    r, g, b = _hex_to_rgb_tuple(hex_code)
    return f"#{int(r*factor):02x}{int(g*factor):02x}{int(b*factor):02x}"


def _lighten_hex(hex_code: str, factor: float = 0.6) -> str:
    """Return a lighter version of a hex colour (factor 0→original, 1→white)."""
    r, g, b = _hex_to_rgb_tuple(hex_code)
    r2 = min(255, int(r + (255 - r) * factor))
    g2 = min(255, int(g + (255 - g) * factor))
    b2 = min(255, int(b + (255 - b) * factor))
    return f"#{r2:02x}{g2:02x}{b2:02x}"


def _tint_hex(hex_code: str, factor: float = 0.92) -> str:
    """Return a very-light tint suitable for quote/card backgrounds."""
    return _lighten_hex(hex_code, factor)


def _color_to_hex(c: colors.Color) -> str:
    """Convert a ReportLab Color back to '#RRGGBB'."""
    return f"#{int(c.red*255):02x}{int(c.green*255):02x}{int(c.blue*255):02x}"


def _luminance(hex_code: str) -> float:
    """Return relative luminance (0 = black, 1 = white) of a hex colour."""
    r, g, b = _hex_to_rgb_tuple(hex_code)
    return (0.299 * r + 0.587 * g + 0.114 * b) / 255


def _text_on(bg_hex: str) -> str:
    """Return white or dark text colour depending on background luminance."""
    return "#FFFFFF" if _luminance(bg_hex) < 0.55 else "#1A1A2E"


def _ensure_dark(hex_code: str) -> str:
    """If the colour is too light to read on white, darken it."""
    if _luminance(hex_code) > 0.5:
        return _darken_hex(hex_code, 0.45)
    return hex_code


def _generate_9_variants(hex_code: str) -> list[tuple[str, str]]:
    """Generate 9 shade/tint variants of a colour (50, 100, 200 … 900).

    Returns list of (label, hex) tuples from lightest (50) to darkest (900).
    The 500 variant is the base colour itself.
    """
    # Lighten factors for 50→400 (lighter end) and darken factors for 600→900
    variants: list[tuple[str, str]] = []
    # 50  — very light tint
    variants.append(("50",  _lighten_hex(hex_code, 0.90)))
    # 100 — light tint
    variants.append(("100", _lighten_hex(hex_code, 0.78)))
    # 200 — medium-light tint
    variants.append(("200", _lighten_hex(hex_code, 0.62)))
    # 300 — soft tint
    variants.append(("300", _lighten_hex(hex_code, 0.42)))
    # 400 — slight tint
    variants.append(("400", _lighten_hex(hex_code, 0.20)))
    # 500 — base colour
    variants.append(("500", hex_code.upper()))
    # 600 — slight shade
    variants.append(("600", _darken_hex(hex_code, 0.82)))
    # 700 — medium shade
    variants.append(("700", _darken_hex(hex_code, 0.65)))
    # 800 — dark shade
    variants.append(("800", _darken_hex(hex_code, 0.48)))
    # 900 — very dark
    variants.append(("900", _darken_hex(hex_code, 0.32)))
    return variants


@dataclass
class BrandTheme:
    """Holds the derived colour palette used throughout the PDF chrome."""

    primary_hex: str = "#6C5CE7"
    accent_hex: str = "#00CEC9"

    # ReportLab Color objects (computed in __post_init__)
    primary: colors.Color = field(init=False)
    primary_dark: colors.Color = field(init=False)
    primary_light: colors.Color = field(init=False)
    accent: colors.Color = field(init=False)
    accent_dark: colors.Color = field(init=False)
    dark_bg: colors.Color = field(init=False)
    tint_bg: colors.Color = field(init=False)

    # Hex strings for inline Paragraph font-color attributes
    primary_dark_hex: str = field(init=False)
    primary_light_hex: str = field(init=False)
    accent_dark_hex: str = field(init=False)
    dark_bg_hex: str = field(init=False)
    tint_hex: str = field(init=False)

    def __post_init__(self) -> None:
        self.primary = colors.HexColor(self.primary_hex)
        self.primary_dark_hex = _darken_hex(self.primary_hex, 0.35)
        self.primary_dark = colors.HexColor(self.primary_dark_hex)
        self.primary_light_hex = _lighten_hex(self.primary_hex, 0.55)
        self.primary_light = colors.HexColor(self.primary_light_hex)
        self.accent = colors.HexColor(self.accent_hex)
        self.accent_dark_hex = _darken_hex(self.accent_hex, 0.7)
        self.accent_dark = colors.HexColor(self.accent_dark_hex)
        self.dark_bg_hex = _darken_hex(self.primary_hex, 0.12)
        self.dark_bg = colors.HexColor(self.dark_bg_hex)
        self.tint_hex = _tint_hex(self.primary_hex, 0.92)
        self.tint_bg = colors.HexColor(self.tint_hex)


def _entry_to_str(entry) -> str:
    """Normalise a palette entry (str or dict) to a flat string."""
    if isinstance(entry, str):
        return entry
    if isinstance(entry, dict):
        parts = []
        if entry.get("name"):
            parts.append(str(entry["name"]))
        if entry.get("hex"):
            parts.append(str(entry["hex"]))
        if entry.get("usage"):
            parts.append(f"— {entry['usage']}")
        return " ".join(parts)
    return str(entry)


def _extract_palette_hex(palette: list) -> list[str]:
    """Pull every hex code from the AI palette list (strings or dicts)."""
    codes: list[str] = []
    for entry in palette:
        text = _entry_to_str(entry)
        m = re.search(r"#[0-9A-Fa-f]{6}", text)
        if m:
            codes.append(m.group(0).upper())
    return codes


def _harmonized_secondary_fallback(primary_hex: str) -> str:
    """Companion colour when the palette has only one swatch — avoids generic teal (#00CEC9)."""
    return _lighten_hex(primary_hex, 0.34)


def derive_brand_theme(
    palette: list,
    user_primary: str = "",
    user_secondary: str = "",
) -> BrandTheme:
    """Build a BrandTheme from the AI-generated colour palette entries.

    If the user provided explicit primary/secondary colours, those
    take precedence over the palette entries.
    """
    codes = _extract_palette_hex(palette)
    # Use user colors only if they're provided (non-empty), otherwise use AI-generated colors from palette
    # The AI palette is generated based on business goal by the design_system agent
    primary = user_primary.strip() if user_primary and user_primary.strip() else (codes[0] if codes else "#6C5CE7")
    if user_secondary and user_secondary.strip():
        accent = user_secondary.strip()
    elif len(codes) >= 2:
        accent = codes[1]
    else:
        accent = _harmonized_secondary_fallback(primary)
    return BrandTheme(primary_hex=primary, accent_hex=accent)


def _primary_label_for_pdf(palette: list, user_primary: str) -> str:
    """Prefer neutral 'Primary' when the user picked a colour (avoids mismatched AI names like 'Ocean Green')."""
    if user_primary and user_primary.strip():
        return "Primary"
    if palette:
        return _clean_label(palette[0])
    return "Primary"


def _secondary_label_for_pdf(palette: list, user_secondary: str) -> str:
    if user_secondary and user_secondary.strip():
        return "Secondary"
    if len(palette) >= 2:
        return _clean_label(palette[1])
    return "Secondary"


# ── Font extraction helper ────────────────────────────────────────

# Well-known Google / web fonts the AI typically recommends
_KNOWN_FONTS = [
    "Inter", "Roboto", "Open Sans", "Lato", "Montserrat", "Oswald",
    "Playfair Display", "Merriweather", "Source Sans Pro", "PT Sans",
    "Roboto Slab", "Poppins", "Raleway", "Nunito", "Work Sans",
    "DM Sans", "Fira Sans", "IBM Plex Sans", "IBM Plex Serif",
    "Rubik", "Barlow", "Manrope", "Space Grotesk", "Outfit",
    "Plus Jakarta Sans", "Sora", "Archivo", "Urbanist",
    "Noto Sans", "Noto Serif", "Libre Franklin", "Libre Baskerville",
    "Josefin Sans", "Quicksand", "Karla", "Mulish", "Cabin",
    "Bitter", "Lora", "Crimson Text", "EB Garamond", "Cormorant Garamond",
    "Spectral", "Vollkorn", "Alegreya", "Zilla Slab",
]


def _extract_font_name(typography_text, role: str = "heading") -> str:
    """Try to pull a known font name from the AI typography description.

    *role* should be ``"heading"`` or ``"body"`` to guide which part of the
    text we prefer.  Returns an empty string if nothing found.
    
    Handles both dict (with "heading_font"/"body_font" keys) and string formats.
    """
    if not typography_text:
        return ""
    
    # If it's a dict, extract directly from keys
    if isinstance(typography_text, dict):
        if role == "heading":
            return str(typography_text.get("heading_font", ""))
        else:
            return str(typography_text.get("body_font", ""))
    
    # Otherwise treat as string and search for known fonts
    text_str = str(typography_text)
    # Look for known fonts (longest first to match "Source Sans Pro" before "Sans")
    sorted_fonts = sorted(_KNOWN_FONTS, key=len, reverse=True)
    found: list[str] = []
    text_lower = text_str.lower()
    for font in sorted_fonts:
        if font.lower() in text_lower:
            found.append(font)
    if not found:
        return ""
    # If only one match, return it regardless of role
    if len(found) == 1:
        return found[0]
    # With multiple matches: for "heading" return the first match, for "body" the second
    if role == "body" and len(found) >= 2:
        return found[1]
    return found[0]


# ═══════════════════════════════════════════════════════════════════
# Custom Flowables
# ═══════════════════════════════════════════════════════════════════

class MiniSwatch(Flowable):
    """Small inline colour swatch for use inside tables."""

    def __init__(self, hex_code: str, w: float = 6 * mm, h: float = 6 * mm):
        super().__init__()
        self.hex_code = hex_code
        self.width = w
        self.height = h
        self._w = w
        self._h = h

    def draw(self):
        try:
            c = colors.HexColor(self.hex_code)
        except Exception:
            c = colors.HexColor("#CCCCCC")
        self.canv.setFillColor(c)
        self.canv.roundRect(0, 0, self._w, self._h, 1.2 * mm, fill=1, stroke=0)
        self.canv.setStrokeColor(colors.HexColor("#D1D5DB"))
        self.canv.setLineWidth(0.3)
        self.canv.roundRect(0, 0, self._w, self._h, 1.2 * mm, fill=0, stroke=1)


class ColorSwatchCard(Flowable):
    """Large colour swatch card with hex, RGB, and label."""

    def __init__(self, hex_code: str, label: str, usage: str = "",
                 w: float = 0, h: float = 38 * mm, theme: BrandTheme | None = None):
        super().__init__()
        self.hex_code = hex_code.upper()
        self.label = label
        self.usage = usage
        self.w = w if w else 42 * mm
        self.h = h
        self.width = self.w
        self.height = h + 24 * mm
        self._theme = theme

    def _hex_to_rgb(self, hex_str: str) -> str:
        try:
            h = hex_str.lstrip("#")
            r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
            return f"RGB({r}, {g}, {b})"
        except Exception:
            return "RGB(204, 204, 204)"

    def draw(self):
        try:
            c = colors.HexColor(self.hex_code)
        except Exception:
            c = colors.HexColor("#CCCCCC")

        # Filled swatch rectangle
        self.canv.setFillColor(c)
        self.canv.roundRect(0, 24 * mm, self.w, self.h, 3 * mm, fill=1, stroke=0)
        self.canv.setStrokeColor(colors.HexColor("#D1D5DB"))
        self.canv.setLineWidth(0.4)
        self.canv.roundRect(0, 24 * mm, self.w, self.h, 3 * mm, fill=0, stroke=1)

        # Text below swatch
        t = self._theme
        primary_c = t.primary if t else colors.HexColor("#6C5CE7")

        y = 19 * mm
        self.canv.setFillColor(DARK_TEXT)
        self.canv.setFont("Helvetica-Bold", 8)
        # Wrap label across two lines if needed
        swatch_chars = max(1, int((self.w - 4) / 3.5))  # ~chars that fit
        label_text = self.label
        if len(label_text) > swatch_chars:
            line1, line2 = label_text[:swatch_chars], label_text[swatch_chars:swatch_chars * 2]
            self.canv.drawString(2, y, line1)
            y -= 3 * mm
            self.canv.drawString(2, y, line2)
        else:
            self.canv.drawString(2, y, label_text)
        y -= 4 * mm

        self.canv.setFillColor(primary_c)
        self.canv.setFont("Helvetica-Bold", 8)
        self.canv.drawString(2, y, self.hex_code)
        y -= 3.5 * mm

        self.canv.setFillColor(SUBTLE_TEXT)
        self.canv.setFont("Helvetica", 7)
        self.canv.drawString(2, y, self._hex_to_rgb(self.hex_code))
        y -= 3.5 * mm

        if self.usage:
            self.canv.setFillColor(LIGHT_TEXT)
            self.canv.setFont("Helvetica", 6)
            # Wrap usage across two lines
            usage_chars = max(1, int((self.w - 4) / 3))
            if len(self.usage) > usage_chars:
                self.canv.drawString(2, y, self.usage[:usage_chars])
                y -= 2.5 * mm
                self.canv.drawString(2, y, self.usage[usage_chars:usage_chars * 2])
            else:
                self.canv.drawString(2, y, self.usage)


class HRule(Flowable):
    """Thin horizontal rule."""

    def __init__(self, width: float = CONTENT_W, color=DIVIDER, thickness: float = 0.5):
        super().__init__()
        self.width = width
        self.color = color
        self.thickness = thickness
        self.height = 1

    def draw(self):
        self.canv.setStrokeColor(self.color)
        self.canv.setLineWidth(self.thickness)
        self.canv.line(0, 0, self.width, 0)


class AccentLine(Flowable):
    """Short coloured accent line (below headings)."""

    def __init__(self, width: float = 40 * mm, color: colors.Color | None = None,
                 thickness: float = 2.5):
        super().__init__()
        self.width = width
        self.color = color if color is not None else colors.HexColor("#6C5CE7")
        self.thickness = thickness
        self.height = 3

    def draw(self):
        self.canv.setStrokeColor(self.color)
        self.canv.setLineWidth(self.thickness)
        self.canv.setLineCap(1)
        self.canv.line(0, 0, self.width, 0)


class SectionBanner(Flowable):
    """Full-width coloured banner for section titles."""

    def __init__(self, title: str, number: str = "", width: float = CONTENT_W,
                 theme: BrandTheme | None = None):
        super().__init__()
        self.title = title
        self.number = number
        self._width = width
        self.height = 20 * mm
        self.width = width
        self._theme = theme

    def draw(self):
        t = self._theme
        bg = t.primary_dark if t else colors.HexColor("#2D2B55")
        stripe = t.accent if t else colors.HexColor("#00CEC9")

        self.canv.setFillColor(bg)
        self.canv.roundRect(0, 0, self._width, self.height, 3 * mm, fill=1, stroke=0)
        self.canv.setFillColor(stripe)
        self.canv.roundRect(0, 0, 5 * mm, self.height, 3 * mm, fill=1, stroke=0)
        self.canv.rect(3 * mm, 0, 2 * mm, self.height, fill=1, stroke=0)
        if self.number:
            self.canv.setFillColor(colors.HexColor("#FFFFFF60"))
            self.canv.setFont("Helvetica-Bold", 28)
            self.canv.drawString(10 * mm, 4 * mm, self.number)
        self.canv.setFillColor(WHITE)
        self.canv.setFont("Helvetica-Bold", 16)
        x_offset = 10 * mm if not self.number else 30 * mm
        self.canv.drawString(x_offset, 7 * mm, self.title.upper())


class TypographySample(Flowable):
    """Typography sample block showing a font at various sizes."""

    def __init__(self, font_name: str, display_name: str, description: str,
                 width: float = CONTENT_W, theme: BrandTheme | None = None):
        super().__init__()
        self.font_name = font_name
        self.display_name = display_name
        self.description = description
        self._width = width
        self.width = width
        self.height = 52 * mm
        self._theme = theme

    def draw(self):
        t = self._theme
        primary_c = t.primary if t else colors.HexColor("#6C5CE7")

        self.canv.setFillColor(VERY_LIGHT)
        self.canv.roundRect(0, 0, self._width, self.height, 3 * mm, fill=1, stroke=0)
        y = self.height - 8 * mm

        self.canv.setFillColor(primary_c)
        self.canv.setFont("Helvetica-Bold", 8)
        self.canv.drawString(6 * mm, y, self.display_name.upper())
        y -= 5 * mm

        self.canv.setFillColor(SUBTLE_TEXT)
        self.canv.setFont("Helvetica", 7.5)
        for line in textwrap.wrap(self.description, width=90)[:3]:
            self.canv.drawString(6 * mm, y, line)
            y -= 3.5 * mm
        y -= 3 * mm

        sample = "The quick brown fox jumps over the lazy dog"
        sizes = [("Display — 24pt", 24), ("Heading — 18pt", 18),
                 ("Subheading — 14pt", 14), ("Body — 11pt", 11), ("Caption — 8pt", 8)]
        for label, size in sizes:
            if y < 4 * mm:
                break
            self.canv.setFillColor(LIGHT_TEXT)
            self.canv.setFont("Helvetica", 6)
            self.canv.drawString(6 * mm, y, label)
            self.canv.setFillColor(DARK_TEXT)
            font = "Helvetica-Bold" if size >= 18 else "Helvetica"
            self.canv.setFont(font, min(size, 16))
            y -= (size * 0.4 + 2) * mm
            self.canv.drawString(6 * mm, max(y, 2 * mm), sample)
            y -= 3 * mm


class LogoShowcaseCard(Flowable):
    """A large rounded-corner card showing the logo on a coloured background.

    If *logo_path* is a valid image, it is centered inside the card.
    Otherwise a bold text wordmark is rendered using the brand name.
    """

    def __init__(
        self,
        brand_name: str,
        logo_path: str = "",
        bg_hex: str = "#FF740C",
        text_hex: str = "#FFFFFF",
        width: float = CONTENT_W * 0.62,
        height: float = 85 * mm,
        corner_radius: float = 5 * mm,
    ):
        super().__init__()
        self.brand_name = brand_name
        self.logo_path = logo_path
        self.bg_hex = bg_hex
        self.text_hex = text_hex
        self.width = width
        self.height = height
        self._cr = corner_radius

    def draw(self):
        c = self.canv
        c.saveState()
        c.setFillColor(colors.HexColor(self.bg_hex))
        c.roundRect(0, 0, self.width, self.height, self._cr, fill=1, stroke=0)

        # Try to draw uploaded logo image
        if self.logo_path and Path(self.logo_path).exists():
            try:
                from reportlab.lib.utils import ImageReader
                img = ImageReader(self.logo_path)
                iw, ih = img.getSize()
                max_w = self.width * 0.6
                max_h = self.height * 0.5
                scale = min(max_w / iw, max_h / ih)
                draw_w, draw_h = iw * scale, ih * scale
                x = (self.width - draw_w) / 2
                y = (self.height - draw_h) / 2
                c.drawImage(
                    self.logo_path, x, y, draw_w, draw_h,
                    preserveAspectRatio=True, mask="auto",
                )
            except Exception:
                self._draw_text_logo(c)
        else:
            self._draw_text_logo(c)

        c.restoreState()

    def _draw_text_logo(self, c):
        """Draw a bold text-based logo centred in the card."""
        name = self.brand_name.upper()
        font_size = min(42, int(self.width * 0.8 / max(len(name), 1) * 1.6))
        font_size = max(18, font_size)
        c.setFillColor(colors.HexColor(self.text_hex))
        c.setFont("Helvetica-Bold", font_size)
        c.drawCentredString(self.width / 2, self.height / 2 - font_size * 0.3, name)


class LogoSplitPage(Flowable):
    """Full-width split layout: left 1/3 has text, right 2/3 has a visual card.

    Used for the brand logo subsections (wordmark, colour, symbol, sizing).
    This is drawn as a single flowable to keep the layout coherent.
    """

    def __init__(
        self,
        title: str,
        subtitle: str,
        body_lines: list[str],
        brand_name: str = "",
        logo_path: str = "",
        card_bg: str = "#FF740C",
        card_text: str = "#FFFFFF",
        show_dark_variant: bool = False,
        show_light_variant: bool = False,
        show_sizes: bool = False,
        show_favicon_grid: bool = False,
        theme: BrandTheme | None = None,
        page_height: float = 200 * mm,
    ):
        super().__init__()
        self.title = title
        self.subtitle = subtitle
        self.body_lines = body_lines
        self.brand_name = brand_name
        self.logo_path = logo_path
        self.card_bg = card_bg
        self.card_text = card_text
        self.show_dark_variant = show_dark_variant
        self.show_light_variant = show_light_variant
        self.show_sizes = show_sizes
        self.show_favicon_grid = show_favicon_grid
        self._theme = theme
        self.width = CONTENT_W
        self.height = min(page_height, _FRAME_INNER_H)

    def draw(self):
        c = self.canv
        c.saveState()

        t = self._theme
        primary_hex = t.primary_hex if t else "#6C5CE7"
        accent_hex = t.accent_hex if t else "#00CEC9"

        left_w = self.width * 0.32
        right_w = self.width * 0.65
        right_x = left_w + self.width * 0.03

        # ── Left panel text ──
        y = self.height - 8 * mm
        c.setFillColor(DARK_TEXT)
        c.setFont("Helvetica-Bold", 18)
        c.drawString(0, y, self.title)

        if self.subtitle:
            y -= 7 * mm
            c.setFillColor(colors.HexColor(primary_hex))
            c.setFont("Helvetica-Bold", 15)
            c.drawString(0, y, self.subtitle)

        y -= 10 * mm
        c.setFillColor(MID_TEXT)
        c.setFont("Helvetica", 10.5)
        for line in self.body_lines:
            for wrapped in textwrap.wrap(line, width=38):
                if y < 4 * mm:
                    break
                c.drawString(0, y, wrapped)
                y -= 4 * mm
            y -= 3 * mm

        # ── Right panel — logo showcase ──
        card_h = self.height - 4 * mm

        if self.show_dark_variant or self.show_light_variant:
            # Two cards stacked: dark bg + light bg
            half_h = (card_h - 6 * mm) / 2

            # Top card (dark background)
            dark_bg = "#1A1A1A"
            c.setFillColor(colors.HexColor(dark_bg))
            c.roundRect(right_x, card_h - half_h, right_w, half_h, 4 * mm, fill=1, stroke=0)
            self._draw_logo_in_rect(c, right_x, card_h - half_h, right_w, half_h, "#FFFFFF")

            # Bottom card (light background)
            light_bg = "#F4F4F4"
            c.setFillColor(colors.HexColor(light_bg))
            c.roundRect(right_x, 0, right_w, half_h, 4 * mm, fill=1, stroke=0)
            self._draw_logo_in_rect(c, right_x, 0, right_w, half_h, "#1A1A1A")

        elif self.show_sizes:
            # Show logo at 3 different sizes on dark bg
            c.setFillColor(colors.HexColor("#1A1A1A"))
            c.roundRect(right_x, 0, right_w, card_h, 4 * mm, fill=1, stroke=0)

            sizes_data = [
                (0.20, card_h * 0.78),  # Small
                (0.50, card_h * 0.45),  # Medium
                (0.80, card_h * 0.10),  # Large
            ]
            for scale_factor, y_pos in sizes_data:
                self._draw_logo_in_rect(
                    c, right_x, y_pos, right_w, card_h * 0.25,
                    "#FFFFFF", scale_override=scale_factor,
                )
        elif self.show_favicon_grid:
            # 2×2 app-icon / favicon suite (Scratchie-style): same mark on brand-derived backgrounds
            gap = 3 * mm
            cell_w = (right_w - gap) / 2
            cell_h = (card_h - gap) / 2
            cell_bgs = [
                "#1A1A1A",
                primary_hex,
                accent_hex,
                _lighten_hex(primary_hex, 0.86),
            ]
            fav_labels = ["Boost", "Rewards", "Freeze", "Prize"]
            for i in range(4):
                col = i % 2
                row = i // 2
                y_bottom = card_h - (row + 1) * cell_h - row * gap
                x_cell = right_x + col * (cell_w + gap)
                bg = cell_bgs[i]
                c.setFillColor(colors.HexColor(bg))
                c.roundRect(x_cell, y_bottom, cell_w, cell_h, 4 * mm, fill=1, stroke=0)
                tc = _text_on(bg)
                logo_h = cell_h * 0.72
                self._draw_logo_in_rect(
                    c, x_cell, y_bottom + cell_h * 0.22, cell_w, logo_h,
                    tc, scale_override=0.5,
                )
                c.setFillColor(colors.HexColor(tc))
                c.setFont("Helvetica-Bold", 8.5)
                lab = fav_labels[i]
                tw = c.stringWidth(lab, "Helvetica-Bold", 8.5)
                c.drawString(x_cell + (cell_w - tw) / 2, y_bottom + 2.2 * mm, lab)
        else:
            # Single card with brand primary bg
            c.setFillColor(colors.HexColor(self.card_bg))
            c.roundRect(right_x, 0, right_w, card_h, 4 * mm, fill=1, stroke=0)
            self._draw_logo_in_rect(c, right_x, 0, right_w, card_h, self.card_text)

        c.restoreState()

    def _draw_logo_in_rect(self, c, rx, ry, rw, rh, text_color, scale_override=None):
        """Draw the logo (image or text) centred in a rectangular area."""
        if self.logo_path and Path(self.logo_path).exists():
            try:
                from reportlab.lib.utils import ImageReader
                img = ImageReader(self.logo_path)
                iw, ih = img.getSize()
                if iw <= 0 or ih <= 0:
                    raise ValueError("invalid image dimensions")
                # Use a generous scale for the logo
                base_scale = 0.7 if scale_override is None else scale_override
                max_w = rw * base_scale
                max_h = rh * 0.65
                scale = min(max_w / iw, max_h / ih)
                draw_w, draw_h = iw * scale, ih * scale
                x = rx + (rw - draw_w) / 2
                y = ry + (rh - draw_h) / 2
                c.drawImage(
                    self.logo_path, x, y, draw_w, draw_h,
                    preserveAspectRatio=True, mask="auto",
                )
            except Exception:
                self._draw_text_in_rect(c, rx, ry, rw, rh, text_color, scale_override)
        else:
            self._draw_text_in_rect(c, rx, ry, rw, rh, text_color, scale_override)

    def _draw_text_in_rect(self, c, rx, ry, rw, rh, text_color, scale_override=None):
        """Draw brand name as text centred in rect. Supports multi-line."""
        # Typography showcase pages keep original casing; others uppercase
        is_typo_page = self.title.lower().startswith("typograph")
        name = self.brand_name if is_typo_page else self.brand_name.upper()
        lines = name.split("\n") if "\n" in name else [name]
        longest = max(len(l) for l in lines) if lines else 1
        base_size = min(38, int(rw * 0.8 / max(longest, 1) * 1.6))
        if scale_override is not None:
            base_size = max(10, int(base_size * scale_override))
        base_size = max(12, base_size)
        c.setFillColor(colors.HexColor(text_color))
        c.setFont("Helvetica-Bold", base_size)
        total_h = len(lines) * base_size * 1.25
        start_y = ry + rh / 2 + total_h / 2 - base_size * 0.3
        for i, line in enumerate(lines):
            c.drawCentredString(rx + rw / 2, start_y - i * base_size * 1.25, line)

        # If this is a logo page (not typography) and no logo was uploaded, add a hint
        if not is_typo_page and not self.logo_path:
            c.setFont("Helvetica", 8)
            try:
                lum = _luminance(text_color) if text_color.startswith("#") else 0.5
            except Exception:
                lum = 0.5
            hint_c = text_color if lum < 0.7 else "#999999"
            c.setFillColor(colors.HexColor(hint_c))
            c.drawCentredString(
                rx + rw / 2, start_y - total_h - 6 * mm,
                "(Upload a logo for an accurate preview)"
            )


# ═══════════════════════════════════════════════════════════════════
# Styles
# ═══════════════════════════════════════════════════════════════════

def _build_styles(theme: BrandTheme) -> dict:
    base = getSampleStyleSheet()
    return {
        "cover_title": ParagraphStyle(
            "cover_title", parent=base["Title"],
            fontSize=48, leading=56, textColor=WHITE,
            alignment=TA_CENTER, fontName="Helvetica-Bold",
        ),
        "cover_subtitle": ParagraphStyle(
            "cover_subtitle", parent=base["Normal"],
            fontSize=16, leading=24, textColor=theme.primary_light,
            alignment=TA_CENTER, fontName="Helvetica",
        ),
        "cover_meta": ParagraphStyle(
            "cover_meta", parent=base["Normal"],
            fontSize=10, leading=14, textColor=colors.HexColor("#6B7280"),
            alignment=TA_CENTER, fontName="Helvetica",
        ),
        "toc_title": ParagraphStyle(
            "toc_title", parent=base["Heading1"],
            fontSize=28, leading=34, textColor=theme.primary_dark,
            fontName="Helvetica-Bold", spaceAfter=6 * mm,
        ),
        "toc_item": ParagraphStyle(
            "toc_item", parent=base["Normal"],
            fontSize=13, leading=28, textColor=MID_TEXT,
            fontName="Helvetica", leftIndent=4 * mm,
        ),
        "toc_number": ParagraphStyle(
            "toc_number", parent=base["Normal"],
            fontSize=13, leading=28, textColor=theme.primary,
            fontName="Helvetica-Bold",
        ),
        "section_title": ParagraphStyle(
            "section_title", parent=base["Heading2"],
            fontSize=20, leading=26, textColor=theme.primary_dark,
            fontName="Helvetica-Bold", spaceBefore=8 * mm, spaceAfter=3 * mm,
        ),
        "sub_heading": ParagraphStyle(
            "sub_heading", parent=base["Heading3"],
            fontSize=14, leading=20, textColor=theme.primary_dark,
            fontName="Helvetica-Bold", spaceBefore=6 * mm, spaceAfter=2 * mm,
        ),
        "label": ParagraphStyle(
            "label", parent=base["Normal"],
            fontSize=9, leading=13, textColor=theme.primary,
            fontName="Helvetica-Bold", spaceAfter=2 * mm,
        ),
        "value": ParagraphStyle(
            "value", parent=base["Normal"],
            fontSize=12.5, leading=19, textColor=DARK_TEXT,
            fontName="Helvetica", spaceAfter=4 * mm,
        ),
        "body": ParagraphStyle(
            "body", parent=base["BodyText"],
            fontSize=12.5, leading=20, textColor=DARK_TEXT,
            fontName="Helvetica", spaceAfter=3 * mm, alignment=TA_JUSTIFY,
        ),
        "body_light": ParagraphStyle(
            "body_light", parent=base["BodyText"],
            fontSize=11.5, leading=18, textColor=MID_TEXT,
            fontName="Helvetica", spaceAfter=2 * mm,
        ),
        "bullet": ParagraphStyle(
            "bullet", parent=base["BodyText"],
            fontSize=12.5, leading=20, textColor=DARK_TEXT,
            fontName="Helvetica", leftIndent=12 * mm,
            bulletIndent=5 * mm, spaceAfter=2 * mm,
        ),
    }


# ═══════════════════════════════════════════════════════════════════
# Helper builders
# ═══════════════════════════════════════════════════════════════════

def _bullet_list(items: list[str], styles: dict, theme: BrandTheme) -> list:
    """Return a list of bullet-point paragraphs."""
    ph = theme.primary_hex
    return [
        Paragraph(
            f'<font color="{ph}"><b>•</b></font>&nbsp;&nbsp;{item}',
            styles["bullet"],
        )
        for item in items
    ]


def _hex_to_cmyk(hex_code: str) -> str:
    """Convert hex colour to approximate CMYK string."""
    try:
        r, g, b = _hex_to_rgb_tuple(hex_code)
        r2, g2, b2 = r / 255.0, g / 255.0, b / 255.0
        k = 1 - max(r2, g2, b2)
        if k >= 1.0:
            return "0.0.0.100"
        c = round((1 - r2 - k) / (1 - k) * 100)
        m = round((1 - g2 - k) / (1 - k) * 100)
        y = round((1 - b2 - k) / (1 - k) * 100)
        k_pct = round(k * 100)
        return f"{c}.{m}.{y}.{k_pct}"
    except Exception:
        return "0.0.0.0"


def _extract_hex(text) -> str | None:
    """Try to find a hex colour code in a string or dict."""
    if isinstance(text, dict):
        if text.get("hex"):
            return str(text["hex"])
        text = _entry_to_str(text)
    m = re.search(r"#[0-9A-Fa-f]{6}", str(text))
    return m.group(0) if m else None


def _clean_label(text) -> str:
    """Extract just the colour name (remove hex code)."""
    if isinstance(text, dict):
        return str(text.get("name", "Color"))
    cleaned = re.sub(r"#[0-9A-Fa-f]{6}", "", str(text)).strip(" -–—:()").strip()
    return cleaned if cleaned else str(text)


def _extract_usage(text) -> str:
    """Try to extract usage description after the colour name/hex."""
    if isinstance(text, dict):
        return str(text.get("usage", ""))
    text = str(text)
    m = re.search(r"[-–—]\s*(.+)$", text)
    if m:
        return m.group(1).strip()
    m = re.search(r"(?:for|used\s+(?:for|in|as))\s+(.+)", text, re.IGNORECASE)
    if m:
        return m.group(0).strip()
    return ""


# ═══════════════════════════════════════════════════════════════════
# Page templates (factories that capture theme)
# ═══════════════════════════════════════════════════════════════════

def _make_page_footer(theme: BrandTheme):
    """Return a footer-drawing callback bound to the current theme."""

    def _page_footer(canvas, doc):
        canvas.saveState()
        canvas.setStrokeColor(DIVIDER)
        canvas.setLineWidth(0.4)
        canvas.line(MARGIN_L, 14 * mm, PAGE_W - MARGIN_R, 14 * mm)

        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(LIGHT_TEXT)
        canvas.drawString(MARGIN_L, 9 * mm, "Brand Guideline")

        canvas.setFillColor(theme.primary)
        canvas.circle(PAGE_W / 2, 10.5 * mm, 1.5, fill=1, stroke=0)

        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(LIGHT_TEXT)
        canvas.drawRightString(PAGE_W - MARGIN_R, 9 * mm, f"Page {doc.page}")
        canvas.restoreState()

    return _page_footer


def _make_cover_background(theme: BrandTheme):
    """Return a cover-page callback bound to the current theme.

    Split layout: left ⅓ = dark panel (always dark), right ⅔ = clean white.
    The left panel is always forced dark so white text is always readable.
    """

    # Force the left panel to be dark regardless of brand colour brightness
    panel_bg_hex = _darken_hex(theme.primary_hex, 0.22)       # always very dark
    panel_top_hex = _darken_hex(theme.primary_hex, 0.35)      # slightly lighter
    accent_hex = theme.accent_hex

    def _cover_background(canvas, doc):
        canvas.saveState()

        # ── White base ──
        canvas.setFillColor(WHITE)
        canvas.rect(0, 0, PAGE_W, PAGE_H, fill=1, stroke=0)

        # ── Left panel (⅓ width, always dark) ──
        panel_w = PAGE_W * 0.33
        canvas.setFillColor(colors.HexColor(panel_bg_hex))
        canvas.rect(0, 0, panel_w, PAGE_H, fill=1, stroke=0)

        # Slightly lighter zone in top portion of panel
        canvas.setFillColor(colors.HexColor(panel_top_hex))
        canvas.rect(0, PAGE_H - 80 * mm, panel_w, 80 * mm, fill=1, stroke=0)

        # Thin accent stripe on very left edge
        canvas.setFillColor(colors.HexColor(accent_hex))
        canvas.rect(0, 0, 2.5 * mm, PAGE_H, fill=1, stroke=0)

        # ── Bottom bar ──
        canvas.setFillColor(colors.HexColor("#111118"))
        canvas.rect(0, 0, PAGE_W, 9 * mm, fill=1, stroke=0)
        # Primary colour line on top of bottom bar
        canvas.setFillColor(theme.primary)
        canvas.rect(panel_w, 9 * mm, PAGE_W - panel_w, 0.6, fill=1, stroke=0)

        # ── Footer text on bottom bar ──
        canvas.setFont("Helvetica", 6.5)
        canvas.setFillColor(colors.HexColor("#FFFFFF66"))
        canvas.drawCentredString(panel_w / 2, 3 * mm, "Brand AI Agent")

        canvas.restoreState()

    return _cover_background


# ═══════════════════════════════════════════════════════════════════
# Main generator
# ═══════════════════════════════════════════════════════════════════

def generate_brand_guideline_pdf(
    *,
    data: dict,
    output_path: str = "brand_guideline.pdf",
) -> str:
    """Build a professional brand guideline PDF.

    Sections: Brand Overview, Brand Strategy, Color Palette,
    Typography, Grid & Layout, Logo & Visual Identity, Iconography,
    Design Principles.

    All chrome colours are derived from the AI-generated palette.
    """
    target = Path(output_path).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)

    brand_name = data.get("brand_name", "Brand Guideline")
    brief = data.get("brand_brief", {})
    strategy = data.get("brand_strategy", {})
    design = data.get("design_system", {})
    logo_path = data.get("logo_path", "")

    # ── Derive brand theme from palette (with optional user overrides) ──
    palette = design.get("color_palette", [])
    user_primary = data.get("user_primary_color", "")
    user_secondary = data.get("user_secondary_color", "")
    theme = derive_brand_theme(palette, user_primary=user_primary, user_secondary=user_secondary)
    ph = theme.primary_hex          # shorthand for inline font-color
    adh = theme.accent_dark_hex

    styles = _build_styles(theme)
    story: list[Flowable] = []

    # ══════════════════════════════════════════════════════════
    # 1. COVER PAGE
    # ══════════════════════════════════════════════════════════
    import datetime as _dt
    year_str = str(_dt.date.today().year)

    # Cover uses a split layout:
    #   Left ⅓  = always-dark panel (background callback)
    #   Right ⅔ = white area with dark text
    # Contrast-safe: all text colours checked for readability.

    panel_w = PAGE_W * 0.33   # must match background
    right_w = CONTENT_W - panel_w + MARGIN_L

    # Contrast-safe colour for the right-side tag/labels (must be readable on white)
    safe_primary_hex = _ensure_dark(theme.primary_hex)
    safe_primary = colors.HexColor(safe_primary_hex)

    # ── Left column: on the ALWAYS-DARK panel → white text ──
    left_content = []
    left_content.append(Spacer(1, 88 * mm))
    left_content.append(Paragraph(
        year_str,
        ParagraphStyle("cl_year", fontName="Helvetica", fontSize=9,
                       leading=12, textColor=colors.HexColor("#FFFFFF77"),
                       alignment=TA_LEFT),
    ))
    left_content.append(Spacer(1, 5 * mm))
    left_content.append(Paragraph(
        "BRAND<br/>GUIDELINE",
        ParagraphStyle("cl_label", fontName="Helvetica-Bold", fontSize=11,
                       leading=16, textColor=WHITE, alignment=TA_LEFT),
    ))
    left_content.append(Spacer(1, 10 * mm))
    for sec in ["Strategy", "Colors", "Typography", "Grid", "Icons", "Principles"]:
        left_content.append(Paragraph(
            sec,
            ParagraphStyle(f"cl_{sec}", fontName="Helvetica", fontSize=7.5,
                           leading=14, textColor=colors.HexColor("#FFFFFF99"),
                           alignment=TA_LEFT),
        ))

    # ── Right column: on WHITE background → dark text (logo first when uploaded)
    right_content = []
    if logo_path and Path(logo_path).exists():
        _cov_logo = Image(logo_path, width=52 * mm)
        _cov_logo.hAlign = "LEFT"
        right_content.append(_cov_logo)
        right_content.append(Spacer(1, 10 * mm))
        right_content.append(Spacer(1, 26 * mm))
    else:
        right_content.append(Spacer(1, 48 * mm))

    # Tag line — uses contrast-safe primary
    right_content.append(Paragraph(
        "BRAND IDENTITY &amp; DESIGN SYSTEM",
        ParagraphStyle("cr_tag", fontName="Helvetica-Bold", fontSize=8,
                       leading=11, textColor=safe_primary,
                       alignment=TA_LEFT),
    ))
    right_content.append(Spacer(1, 5 * mm))

    # Brand name — always solid dark
    right_content.append(Paragraph(
        brand_name,
        ParagraphStyle("cr_title", fontName="Helvetica-Bold", fontSize=44,
                       leading=52, textColor=colors.HexColor("#111118"),
                       alignment=TA_LEFT),
    ))
    right_content.append(Spacer(1, 4 * mm))

    # Accent line — uses contrast-safe primary
    right_content.append(AccentLine(width=45 * mm, color=safe_primary, thickness=2.5))
    right_content.append(Spacer(1, 7 * mm))

    # Subtitle — neutral grey, always readable
    right_content.append(Paragraph(
        "Brand Guideline",
        ParagraphStyle("cr_sub", fontName="Helvetica", fontSize=16,
                       leading=22, textColor=colors.HexColor("#6B7280"),
                       alignment=TA_LEFT),
    ))
    right_content.append(Spacer(1, 18 * mm))

    # Info rows — labels use safe primary, values always dark grey
    cover_fields = [
        ("BRAND", brand_name),
        ("GOAL", brief.get("business_goal", "—")),
        ("AUDIENCE", ", ".join(brief.get("target_audience", [])) or "—"),
    ]
    for lbl, val in cover_fields:
        right_content.append(Paragraph(
            f'<b>{lbl}</b>',
            ParagraphStyle(f"ci_l_{lbl}", fontName="Helvetica-Bold", fontSize=7,
                           leading=10, textColor=safe_primary, spaceAfter=1 * mm),
        ))
        right_content.append(Paragraph(
            val,
            ParagraphStyle(f"ci_v_{lbl}", fontName="Helvetica", fontSize=11.5,
                           leading=17, textColor=colors.HexColor("#374151"),
                           spaceAfter=3 * mm),
        ))
        right_content.append(HRule())
        right_content.append(Spacer(1, 2.5 * mm))

    # ── Assemble 2-column layout ──
    def _wrap_flowables(items, w):
        rows = [[f] for f in items]
        t = Table(rows, colWidths=[w])
        t.setStyle(TableStyle([
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ]))
        return t

    left_w = panel_w - MARGIN_L - 4 * mm
    right_inner_w = right_w - 12 * mm

    cover_layout = Table(
        [[_wrap_flowables(left_content, left_w),
          _wrap_flowables(right_content, right_inner_w)]],
        colWidths=[panel_w - MARGIN_L, right_w],
    )
    cover_layout.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (0, 0), 4 * mm),
        ("LEFTPADDING", (1, 0), (1, 0), 12 * mm),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    story.append(cover_layout)
    story.append(PageBreak())

    # ══════════════════════════════════════════════════════════
    # 2. TABLE OF CONTENTS
    # ══════════════════════════════════════════════════════════
    story.append(Spacer(1, 10 * mm))
    story.append(Paragraph("Contents", styles["toc_title"]))
    story.append(AccentLine(width=55 * mm, color=theme.primary))
    story.append(Spacer(1, 10 * mm))

    toc_data = [
        ("01", "Brand Overview", "Brand name, goal, audience & brand promise"),
        ("02", "Brand Strategy", "Positioning, personality, voice & identity"),
        ("03", "Color Palette", "Primary, secondary & accent colors with usage"),
        ("04", "Typography", "Font families, sizes, weights & hierarchy"),
        ("05", "Grid & Layout", "Responsive grid system for desktop, tablet & mobile"),
        ("06", "Logo & Visual Identity", "Logo concept, usage guidelines & visual style"),
        ("07", "Iconography", "Icon style, preferred library & usage guidelines"),
        ("08", "Design Principles", "Core guiding design principles"),
    ]
    for num, title, desc in toc_data:
        toc_row = Table(
            [[
                Paragraph(f'<font color="{ph}"><b>{num}</b></font>', styles["toc_number"]),
                Paragraph(f'<b>{title}</b><br/><font size="9" color="#9CA3AF">{desc}</font>', styles["toc_item"]),
            ]],
            colWidths=[16 * mm, CONTENT_W - 16 * mm],
        )
        toc_row.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ]))
        story.append(toc_row)
        story.append(HRule(color=colors.HexColor("#F0F0F5")))
        story.append(Spacer(1, 1.5 * mm))

    story.append(PageBreak())

    # ══════════════════════════════════════════════════════════
    # 3. BRAND OVERVIEW
    # ══════════════════════════════════════════════════════════
    story.append(SectionBanner("Brand Overview", "01", theme=theme))
    story.append(Spacer(1, 10 * mm))

    # Brand name & goal — two-column layout
    name_val = brief.get("brand_name", brand_name)
    goal_val = brief.get("business_goal", "—")

    col_half = CONTENT_W / 2 - 3 * mm
    info_table = Table(
        [[
            Table(
                [[Paragraph("BRAND NAME", styles["label"])],
                 [Paragraph(f'<b>{name_val}</b>', styles["value"])]],
                colWidths=[col_half],
            ),
            Table(
                [[Paragraph("BUSINESS GOAL", styles["label"])],
                 [Paragraph(goal_val, styles["value"])]],
                colWidths=[col_half],
            ),
        ]],
        colWidths=[CONTENT_W / 2, CONTENT_W / 2],
    )
    info_table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("BACKGROUND", (0, 0), (-1, -1), VERY_LIGHT),
        ("TOPPADDING", (0, 0), (-1, -1), 4 * mm),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3 * mm),
        ("LEFTPADDING", (0, 0), (0, 0), 5 * mm),
        ("LEFTPADDING", (1, 0), (1, 0), 5 * mm),
    ]))
    story.append(info_table)
    story.append(Spacer(1, 6 * mm))

    # Brand promise
    promise = brief.get("brand_promise", "—")
    promise_table = Table(
        [[Paragraph(
            f'<font color="{ph}" size="8"><b>BRAND PROMISE</b></font><br/><br/>'
            f'<font size="12"><i>"{promise}"</i></font>',
            ParagraphStyle("promise", fontName="Helvetica", fontSize=12,
                           leading=18, textColor=DARK_TEXT, alignment=TA_LEFT),
        )]],
        colWidths=[CONTENT_W - 10 * mm],
    )
    promise_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), theme.tint_bg),
        ("LEFTPADDING", (0, 0), (-1, -1), 6 * mm),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6 * mm),
        ("TOPPADDING", (0, 0), (-1, -1), 5 * mm),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5 * mm),
        ("LINEBEFORE", (0, 0), (0, -1), 3, theme.primary),
    ]))
    story.append(promise_table)
    story.append(Spacer(1, 6 * mm))
    story.append(HRule())
    story.append(Spacer(1, 5 * mm))

    # Target audience
    story.append(Paragraph("TARGET AUDIENCE", styles["label"]))
    audience = brief.get("target_audience", [])
    if isinstance(audience, list) and audience:
        story.extend(_bullet_list(audience, styles, theme))
    else:
        story.append(Paragraph(str(audience) if audience else "—", styles["value"]))

    story.append(PageBreak())

    # ══════════════════════════════════════════════════════════
    # 4. BRAND STRATEGY
    # ══════════════════════════════════════════════════════════
    story.append(SectionBanner("Brand Strategy", "02", theme=theme))
    story.append(Spacer(1, 10 * mm))

    # Brand overview
    overview = strategy.get("brand_overview", "—")
    story.append(Paragraph("BRAND OVERVIEW", styles["label"]))
    story.append(Paragraph(overview, styles["body"]))
    story.append(Spacer(1, 3 * mm))
    story.append(HRule())
    story.append(Spacer(1, 5 * mm))

    # Brand personality — styled tags
    personality = strategy.get("brand_personality", [])
    if personality:
        story.append(Paragraph("BRAND PERSONALITY", styles["label"]))
        story.append(Spacer(1, 3 * mm))

        tag_cells = []
        row: list = []
        for trait in personality:
            cell = Paragraph(
                f'<font color="{ph}"><b>{trait}</b></font>',
                ParagraphStyle("tag", fontName="Helvetica-Bold", fontSize=11,
                               leading=16, textColor=theme.primary, alignment=TA_CENTER),
            )
            row.append(cell)
            if len(row) == 4:
                tag_cells.append(row)
                row = []
        if row:
            while len(row) < 4:
                row.append(Paragraph("", styles["body"]))
            tag_cells.append(row)

        if tag_cells:
            tag_col_w = CONTENT_W / 4
            tag_table = Table(tag_cells, colWidths=[tag_col_w] * 4)
            tag_table.setStyle(TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("BACKGROUND", (0, 0), (-1, -1), VERY_LIGHT),
                ("TOPPADDING", (0, 0), (-1, -1), 4 * mm),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4 * mm),
                ("GRID", (0, 0), (-1, -1), 0.5, DIVIDER),
            ]))
            story.append(tag_table)
        story.append(Spacer(1, 5 * mm))
        story.append(HRule())
        story.append(Spacer(1, 5 * mm))

    # Brand voice
    voice = strategy.get("brand_voice", "—")
    story.append(Paragraph("BRAND VOICE", styles["label"]))
    story.append(Paragraph(voice, styles["body"]))
    story.append(Spacer(1, 3 * mm))
    story.append(HRule())
    story.append(Spacer(1, 5 * mm))

    # Positioning statement
    positioning = strategy.get("positioning", "—")
    story.append(Paragraph("POSITIONING STATEMENT", styles["label"]))
    story.append(Spacer(1, 2 * mm))

    pos_table = Table(
        [[Paragraph(
            f'<font size="13"><i>"{positioning}"</i></font>',
            ParagraphStyle("quote", fontName="Helvetica-Oblique", fontSize=13,
                           leading=20, textColor=theme.primary_dark, leftIndent=3 * mm),
        )]],
        colWidths=[CONTENT_W - 10 * mm],
    )
    pos_table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BACKGROUND", (0, 0), (-1, -1), theme.tint_bg),
        ("LEFTPADDING", (0, 0), (-1, -1), 6 * mm),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6 * mm),
        ("TOPPADDING", (0, 0), (-1, -1), 5 * mm),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5 * mm),
        ("LINEBEFORE", (0, 0), (0, -1), 3, theme.primary),
    ]))
    story.append(pos_table)

    story.append(PageBreak())

    # ══════════════════════════════════════════════════════════
    # 5. COLOR PALETTE — Scratchie-style split (no SectionBanner here:
    #    banner + spacer + full-height flowable exceeded one page and left a blank sheet.)
    # ══════════════════════════════════════════════════════════
    story.append(Paragraph(
        '<font size="9" color="#9CA3AF">SECTION 03 — </font>'
        '<font size="10"><b>COLOR PALETTE</b></font>',
        ParagraphStyle(
            "cp_sec_lbl", fontName="Helvetica-Bold", fontSize=10, leading=14,
            textColor=DARK_TEXT, spaceAfter=2 * mm,
        ),
    ))

    # Identify primary, secondary, accent from palette
    palette_hex_list = _extract_palette_hex(palette)
    primary_hex = theme.primary_hex
    accent_hex = theme.accent_hex
    # Accent = 3rd colour in palette, or derive from primary
    accent_color_hex = palette_hex_list[2] if len(palette_hex_list) >= 3 else _lighten_hex(primary_hex, 0.4)

    def _palette_entry_hex(i: int, fallback: str) -> str:
        if len(palette) > i:
            h = _extract_hex(palette[i])
            if h:
                return h
        return fallback

    # ── 5a. Colour — Primary (canvas-drawn split layout) ──
    class ColorSplitPage(Flowable):
        """Full-width split: left text, right has 2 colour columns with 3 tints each.

        Drawn directly on canvas to avoid nested-table overflow issues.
        """
        def __init__(self, title, subtitle, body_lines,
                     c1_name, c1_hex, c2_name, c2_hex, theme_ref):
            super().__init__()
            self.title = title
            self.subtitle = subtitle
            self.body_lines = body_lines
            self.c1_name = c1_name
            self.c1_hex = c1_hex
            self.c2_name = c2_name
            self.c2_hex = c2_hex
            self._theme = theme_ref
            self.width = CONTENT_W
            self.height = min(190 * mm, _FRAME_INNER_H)

        def draw(self):
            c = self.canv
            c.saveState()

            ph_hex = self._theme.primary_hex if self._theme else "#6C5CE7"
            left_w = self.width * 0.24
            right_x = left_w + self.width * 0.04
            right_w = self.width - right_x

            # ── Left text panel ──
            y = self.height - 4 * mm
            c.setFillColor(DARK_TEXT)
            c.setFont("Helvetica-Bold", 18)
            c.drawString(0, y, self.title)
            y -= 7 * mm
            c.setFillColor(colors.HexColor(ph_hex))
            c.setFont("Helvetica-Bold", 15)
            c.drawString(0, y, self.subtitle)
            y -= 10 * mm
            c.setFillColor(MID_TEXT)
            c.setFont("Helvetica", 10.5)
            for line in self.body_lines:
                for wrapped in textwrap.wrap(line, width=36):
                    c.drawString(0, y, wrapped)
                    y -= 4 * mm
                y -= 2 * mm

            # ── Right colour columns ──
            # If only one color provided, center it; otherwise show two side-by-side
            if not self.c2_hex or self.c2_hex == "":
                # Single color - center it and use full width
                col_w = right_w
                cx = right_x
                self._draw_color_column(c, cx, col_w, self.c1_name, self.c1_hex)
            else:
                # Two colors - side by side
                col_gap = 4 * mm
                col_w = (right_w - col_gap) / 2
                for idx, (cname, chex) in enumerate([(self.c1_name, self.c1_hex),
                                                     (self.c2_name, self.c2_hex)]):
                    cx = right_x + idx * (col_w + col_gap)
                    self._draw_color_column(c, cx, col_w, cname, chex)

            c.restoreState()

        def _draw_color_column(self, c, x, w, cname, chex):
            """Draw a single colour column: 100% card, 50% tint, 10% tint."""
            radius = 3 * mm
            total_h = self.height - 4 * mm

            # Heights: 100% = 55%, 50% = 25%, 10% = 17%, gaps = 3%
            gap = 2 * mm
            h100 = total_h * 0.55
            h50 = total_h * 0.25
            h10 = total_h - h100 - h50 - 2 * gap

            # ── 100% card ──
            y100 = total_h - h100
            c.setFillColor(colors.HexColor(chex))
            c.roundRect(x, y100, w, h100, radius, fill=1, stroke=0)

            txt_c = _text_on(chex)
            r, g, b = _hex_to_rgb_tuple(chex)

            # Reserve 100px (≈28mm) from the right for RGB/HEX/CMYK info
            reserved_right = 28 * mm
            name_available_w = w - reserved_right - 5 * mm  # Leave 5mm padding on left too
            
            # Colour name — LARGE text on LEFT side, vertically centered
            c.setFillColor(colors.HexColor(txt_c))
            display_name = cname.upper()
            # Use large font size like reference (24-28pt)
            name_font_size = 26
            # Scale down if name is too long to fit in available space
            while c.stringWidth(display_name, "Helvetica-Bold", name_font_size) > name_available_w and name_font_size > 14:
                name_font_size -= 1
            c.setFont("Helvetica-Bold", name_font_size)
            # Center vertically on the left side
            name_y = y100 + h100 / 2 - name_font_size * 0.35
            c.drawString(x + 5 * mm, name_y, display_name)

            # RGB / HEX / CMYK — TOP-RIGHT corner (reserved 100px/28mm from right edge)
            info_x_start = x + w - reserved_right  # Start info 28mm from right edge
            c.setFont("Helvetica", 7)
            info_lines = [
                f"RGB: {r}, {g}, {b}",
                chex.upper(),
                f"CMYK {_hex_to_cmyk(chex)}",
            ]
            info_y = y100 + h100 - 6 * mm  # Start from top
            for il in info_lines:
                tw = c.stringWidth(il, "Helvetica", 7)
                # Right-align within the reserved right section
                c.drawString(info_x_start + (reserved_right - tw - 2 * mm), info_y, il)
                info_y -= 3.2 * mm

            # ── 50% tint card ──
            tint50 = _lighten_hex(chex, 0.5)
            y50 = y100 - gap - h50
            c.setFillColor(colors.HexColor(tint50))
            c.roundRect(x, y50, w, h50, radius, fill=1, stroke=0)

            r2, g2, b2 = _hex_to_rgb_tuple(tint50)
            txt_c50 = _text_on(tint50)
            c.setFillColor(colors.HexColor(txt_c50))
            c.setFont("Helvetica", 7)
            info50 = [f"RGB: {r2}, {g2}, {b2}", tint50.upper(), f"CMYK: {_hex_to_cmyk(tint50)}"]
            iy = y50 + h50 - 5 * mm
            for il in info50:
                tw = c.stringWidth(il, "Helvetica", 7)
                c.drawString(x + w - tw - 4 * mm, iy, il)
                iy -= 3.5 * mm

            # ── 10% tint card ──
            tint10 = _lighten_hex(chex, 0.85)
            y10 = y50 - gap - h10
            c.setFillColor(colors.HexColor(tint10))
            c.roundRect(x, y10, w, h10, radius, fill=1, stroke=0)

            r3, g3, b3 = _hex_to_rgb_tuple(tint10)
            c.setFillColor(MID_TEXT)
            c.setFont("Helvetica", 7)
            info10 = [f"RGB: {r3}, {g3}, {b3}", tint10.upper(), f"CMYK: {_hex_to_cmyk(tint10)}"]
            iy = y10 + h10 - 5 * mm
            for il in info10:
                tw = c.stringWidth(il, "Helvetica", 7)
                c.drawString(x + w - tw - 4 * mm, iy, il)
                iy -= 3.5 * mm

    class ColorSecondaryScratchie(Flowable):
        """Scratchie-style secondary page: sidebar + full-width white + 3 rows (main + 2 tints each)."""

        def __init__(
            self,
            title: str,
            subtitle: str,
            body_lines: list[str],
            theme_ref: BrandTheme,
            row_bases: list[tuple[str, str]],
        ):
            super().__init__()
            self.title = title
            self.subtitle = subtitle
            self.body_lines = body_lines
            self._theme = theme_ref
            self.row_bases = row_bases[:3]
            self.width = CONTENT_W
            self.height = min(190 * mm, _FRAME_INNER_H)

        def _draw_h_row(self, c, x, y, w, h, cname: str, chex: str) -> None:
            gap = 2 * mm
            inner = w - 2 * gap
            w0 = inner * 0.5
            w1 = inner * 0.25
            w2 = inner * 0.25
            x0 = x + gap
            x1 = x0 + w0 + gap
            x2 = x1 + w1 + gap
            radius = 3 * mm
            h50 = _lighten_hex(chex, 0.5)
            h85 = _lighten_hex(chex, 0.85)
            cells = [(x0, w0, chex, True), (x1, w1, h50, False), (x2, w2, h85, False)]

            for xa, wa, hx, show_name in cells:
                c.setFillColor(colors.HexColor(hx))
                c.roundRect(xa, y, wa, h, radius, fill=1, stroke=0)
                r, g, b = _hex_to_rgb_tuple(hx)
                tc = _text_on(hx)
                c.setFillColor(colors.HexColor(tc))
                if show_name:
                    fs = min(16, max(10, int(wa / max(len(cname), 4) * 2.0)))
                    c.setFont("Helvetica-Bold", fs)
                    c.drawString(xa + 3 * mm, y + h / 2 - 2 * mm, cname.upper()[:22])
                c.setFont("Helvetica", 6.5)
                lines = [f"RGB: {r}, {g}, {b}", hx.upper(), f"CMYK {_hex_to_cmyk(hx)}"]
                iy = y + h - 4 * mm
                for il in lines:
                    tw = c.stringWidth(il, "Helvetica", 6.5)
                    c.drawString(xa + wa - tw - 3 * mm, iy, il)
                    iy -= 2.8 * mm

        def draw(self) -> None:
            c = self.canv
            c.saveState()
            ph_hex = self._theme.primary_hex if self._theme else "#6C5CE7"
            left_w = self.width * 0.24
            right_x = left_w + self.width * 0.04
            right_w = self.width - right_x
            total_h = self.height - 4 * mm
            gap = 2 * mm
            radius = 3 * mm

            y = self.height - 4 * mm
            c.setFillColor(DARK_TEXT)
            c.setFont("Helvetica-Bold", 18)
            c.drawString(0, y, self.title)
            y -= 7 * mm
            c.setFillColor(colors.HexColor(ph_hex))
            c.setFont("Helvetica-Bold", 15)
            c.drawString(0, y, self.subtitle)
            y -= 10 * mm
            c.setFillColor(MID_TEXT)
            c.setFont("Helvetica", 10.5)
            for line in self.body_lines:
                for wrapped in textwrap.wrap(line, width=36):
                    c.drawString(0, y, wrapped)
                    y -= 4 * mm
                y -= 2 * mm

            h0 = total_h * 0.15
            y0 = total_h - h0
            c.setFillColor(WHITE)
            c.setStrokeColor(DIVIDER)
            c.setLineWidth(0.4)
            c.roundRect(right_x, y0, right_w, h0, radius, fill=1, stroke=1)
            c.setFillColor(DARK_TEXT)
            c.setFont("Helvetica-Bold", 16)
            c.drawString(right_x + 5 * mm, y0 + h0 / 2 - 2 * mm, "WHITE")
            c.setFont("Helvetica", 7)
            info_x = right_x + right_w - 28 * mm
            cy = y0 + h0 - 5 * mm
            for il in ["RGB: 255, 255, 255", "#FFFFFF", f"CMYK {_hex_to_cmyk('#FFFFFF')}"]:
                tw = c.stringWidth(il, "Helvetica", 7)
                c.drawString(info_x + (28 * mm - tw - 2 * mm), cy, il)
                cy -= 3.2 * mm

            h_rem = total_h - h0 - gap
            h_row = (h_rem - 2 * gap) / 3.0
            yb = y0 - gap
            for name, hx in self.row_bases:
                yb -= h_row
                self._draw_h_row(c, right_x, yb, right_w, h_row, name, hx)
                yb -= gap

            c.restoreState()

    # Get colour names — user-picked colours use neutral labels so AI names (e.g. "Ocean Green") don't clash with hex
    primary_name = _primary_label_for_pdf(palette, user_primary)
    secondary_name = _secondary_label_for_pdf(palette, user_secondary)
    ph0 = _palette_entry_hex(0, primary_hex)
    ph1 = _palette_entry_hex(1, accent_hex)
    ph2 = _palette_entry_hex(2, accent_color_hex)
    _show_primary_pair = len(palette) >= 2 or (ph0.upper() != ph1.upper())

    # ── Primary colour page (two columns — Scratchie reference) ──
    story.append(ColorSplitPage(
        "Colour", "Primary",
        [
            "Our colour palette begins with a vibrant, bold base. "
            "This primary colour is a key part of our visual system.",
            "Please follow all specifications and ensure it is "
            "applied clearly and consistently across every use.",
        ],
        primary_name,
        ph0,
        secondary_name if _show_primary_pair else "",
        ph1 if _show_primary_pair else "",
        theme,
    ))
    story.append(PageBreak())

    # ── Secondary colour page — white row + three horizontal tint rows (Scratchie reference) ──
    sec_rows = [
        (secondary_name, ph1),
        (
            _clean_label(palette[2]) if len(palette) >= 3 else "Accent",
            ph2 if len(palette) >= 3 else accent_hex,
        ),
        ("Neutral", "#1A1A2E"),
    ]
    story.append(ColorSecondaryScratchie(
        "Colour", "Secondary",
        [
            "Our secondary palette adds flexibility: neutrals, accents, and supporting hues.",
            "Use these colours to build hierarchy, contrast, and clarity across print and digital.",
        ],
        theme,
        sec_rows,
    ))
    story.append(PageBreak())

    def _build_variant_strip_v2(title: str, base_hex: str, base_name: str,
                                 variants: list[tuple[str, str]]):
        """Build a variant strip with HEX + CMYK for each swatch."""
        elements: list = []
        elements.append(Paragraph(
            f'{title} — <font color="{_ensure_dark(base_hex)}"><b>{base_name}</b></font>',
            styles["sub_heading"],
        ))
        elements.append(AccentLine(width=30 * mm, color=colors.HexColor(base_hex), thickness=1.5))
        elements.append(Spacer(1, 4 * mm))

        col_count = len(variants)
        swatch_col_w = CONTENT_W / col_count

        colour_cells = []
        for _label, vhex in variants:
            colour_cells.append(
                MiniSwatch(vhex, w=swatch_col_w - 2 * mm, h=14 * mm)
            )

        label_cells = []
        for label, _vhex in variants:
            is_base = label == "500"
            label_cells.append(Paragraph(
                f'<b>{label}</b>' if is_base else label,
                ParagraphStyle(f"v2_lbl_{label}", fontName="Helvetica-Bold" if is_base else "Helvetica",
                               fontSize=7, leading=9,
                               textColor=colors.HexColor(_ensure_dark(base_hex)) if is_base else MID_TEXT,
                               alignment=TA_CENTER),
            ))

        hex_cells = []
        for _label, vhex in variants:
            safe_hex = _ensure_dark(vhex)
            hex_cells.append(Paragraph(
                f'<font color="{safe_hex}"><b>{vhex.upper()}</b></font>',
                ParagraphStyle(f"v2_hex_{_label}", fontName="Helvetica-Bold", fontSize=6,
                               leading=8, alignment=TA_CENTER),
            ))

        cmyk_cells = []
        for _label, vhex in variants:
            cmyk_cells.append(Paragraph(
                _hex_to_cmyk(vhex),
                ParagraphStyle(f"v2_cmyk_{_label}", fontName="Helvetica", fontSize=5.5,
                               leading=7, textColor=LIGHT_TEXT, alignment=TA_CENTER),
            ))

        strip_table = Table(
            [colour_cells, label_cells, hex_cells, cmyk_cells],
            colWidths=[swatch_col_w] * col_count,
        )
        strip_cmds = [
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("TOPPADDING", (0, 0), (-1, 0), 0),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 1 * mm),
            ("TOPPADDING", (0, 1), (-1, 1), 2 * mm),
            ("BOTTOMPADDING", (0, 1), (-1, 1), 0),
            ("TOPPADDING", (0, 2), (-1, 2), 1),
            ("BOTTOMPADDING", (0, 2), (-1, 2), 0),
            ("TOPPADDING", (0, 3), (-1, 3), 0),
            ("BOTTOMPADDING", (0, 3), (-1, 3), 0),
            ("LEFTPADDING", (0, 0), (-1, -1), 1 * mm),
            ("RIGHTPADDING", (0, 0), (-1, -1), 1 * mm),
        ]
        base_idx = 5
        strip_cmds.append(("BACKGROUND", (base_idx, 1), (base_idx, 3), VERY_LIGHT))
        strip_table.setStyle(TableStyle(strip_cmds))
        elements.append(strip_table)
        elements.append(Spacer(1, 8 * mm))
        return KeepTogether(elements)

    if palette:
        # ── 5b. 9 Variants for Primary ──
        primary_variants = _generate_9_variants(primary_hex)
        secondary_variants = _generate_9_variants(accent_hex)

        story.append(_build_variant_strip_v2("PRIMARY COLOR VARIANTS", primary_hex, primary_name, primary_variants))
        story.append(_build_variant_strip_v2("SECONDARY COLOR VARIANTS", accent_hex, secondary_name, secondary_variants))

        story.append(PageBreak())

        # ── 5c. Color specification table with RGB, HEX, CMYK (coloured) ──
        story.append(Paragraph("COLOR SPECIFICATIONS", styles["sub_heading"]))
        story.append(AccentLine(width=30 * mm, color=theme.accent, thickness=1.5))
        story.append(Spacer(1, 5 * mm))

        spec_meta = []
        for entry in palette:
            hex_code = _extract_hex(entry) or "#CCCCCC"
            label_text = _clean_label(entry) or "Color"
            usage_text = _extract_usage(entry) or "Brand element"
            try:
                h = hex_code.lstrip("#")
                r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
                rgb_str = f"{r}, {g}, {b}"
            except Exception:
                rgb_str = "204, 204, 204"
            cmyk_str = _hex_to_cmyk(hex_code)
            spec_meta.append((hex_code, label_text, rgb_str, cmyk_str, usage_text))

        spec_col_widths = [10 * mm, CONTENT_W * 0.18, CONTENT_W * 0.14,
                           CONTENT_W * 0.15, CONTENT_W * 0.15, CONTENT_W * 0.28]

        header_cells = []
        for hdr in ["", "COLOR NAME", "HEX CODE", "RGB", "CMYK", "USAGE"]:
            header_cells.append(Paragraph(
                f'<b>{hdr}</b>',
                ParagraphStyle("spec_hdr_v2", fontName="Helvetica-Bold", fontSize=7,
                               leading=10, textColor=WHITE),
            ))
        spec_rows = [header_cells]

        for hex_code, label_text, rgb_str, cmyk_str, usage_text in spec_meta:
            # Hex & CMYK coloured per the actual swatch colour
            safe_c = _ensure_dark(hex_code)
            spec_rows.append([
                MiniSwatch(hex_code, w=7 * mm, h=7 * mm),
                Paragraph(label_text, ParagraphStyle("sn2", fontName="Helvetica-Bold",
                          fontSize=8.5, leading=13, textColor=DARK_TEXT)),
                Paragraph(f'<font color="{safe_c}"><b>{hex_code.upper()}</b></font>',
                          ParagraphStyle("sh2", fontName="Helvetica-Bold",
                          fontSize=8.5, leading=13)),
                Paragraph(rgb_str, ParagraphStyle("sr2", fontName="Helvetica",
                          fontSize=8.5, leading=13, textColor=MID_TEXT)),
                Paragraph(f'<font color="{safe_c}">{cmyk_str}</font>',
                          ParagraphStyle("sc2", fontName="Helvetica",
                          fontSize=8.5, leading=13)),
                Paragraph(usage_text, ParagraphStyle("su2", fontName="Helvetica",
                          fontSize=8, leading=12, textColor=DARK_TEXT)),
            ])

        spec_table = Table(spec_rows, colWidths=spec_col_widths)
        spec_cmds = [
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 3 * mm),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3 * mm),
            ("LEFTPADDING", (0, 0), (-1, -1), 3 * mm),
            ("RIGHTPADDING", (0, 0), (-1, -1), 2 * mm),
            ("BACKGROUND", (0, 0), (-1, 0), theme.primary_dark),
            ("LINEBELOW", (0, 0), (-1, 0), 1, theme.primary),
        ]
        for r in range(1, len(spec_rows)):
            if r % 2 == 0:
                spec_cmds.append(("BACKGROUND", (0, r), (-1, r), VERY_LIGHT))
            spec_cmds.append(("LINEBELOW", (0, r), (-1, r), 0.3, DIVIDER))
        spec_table.setStyle(TableStyle(spec_cmds))
        story.append(spec_table)

    else:
        pv = _generate_9_variants(primary_hex)
        av = _generate_9_variants(accent_hex)
        story.append(_build_variant_strip_v2("PRIMARY COLOR VARIANTS", primary_hex, "Primary", pv))
        story.append(_build_variant_strip_v2("ACCENT COLOR VARIANTS", accent_hex, "Accent", av))

    story.append(PageBreak())

    # ══════════════════════════════════════════════════════════
    # 6. TYPOGRAPHY — Split-page showcase layout (like reference)
    # ══════════════════════════════════════════════════════════
    story.append(Paragraph(
        '<font size="9" color="#9CA3AF">SECTION 04 — </font>'
        '<font size="10"><b>TYPOGRAPHY</b></font>',
        ParagraphStyle(
            "tp_sec_lbl", fontName="Helvetica-Bold", fontSize=10, leading=14,
            textColor=DARK_TEXT, spaceAfter=2 * mm,
        ),
    ))

    typography = design.get("typography", "—")

    user_heading_font = data.get("user_heading_font", "")
    user_body_font = data.get("user_body_font", "")
    heading_font_name = user_heading_font or _extract_font_name(typography, "heading") or "Inter"
    body_font_name = user_body_font or _extract_font_name(typography, "body") or "Inter"

    # ── 6a. Headline showcase (split: left text, right big sample on primary bg) ──
    story.append(LogoSplitPage(
        title="Typography",
        subtitle="Headline",
        body_lines=[
            f"Our primary brand typeface is {heading_font_name}. "
            "It gives our headlines a bold, confident voice — clear, impactful, and full of character.",
            "All headlines are set in uppercase to bring energy, urgency, and a sense of fun. "
            "They are short, sharp, and straight to the point — designed to lead with confidence "
            "and make a strong first impression.",
        ],
        brand_name="A NEW SYSTEM\nIS IN PLAY",
        logo_path="",
        card_bg=theme.primary_hex,
        card_text="#FFFFFF",
        theme=theme,
        page_height=170 * mm,
    ))

    story.append(PageBreak())

    # ── 6b. Sub-headline showcase (split: left text, right sample on light tint) ──
    tint_bg_hex = _lighten_hex(theme.primary_hex, 0.85)
    story.append(LogoSplitPage(
        title="Typography",
        subtitle="Sub-headline",
        body_lines=[
            f"Our secondary typeface is {heading_font_name} in bold. "
            "Sub-headlines bring their own impact — reinforcing our energy and tone of voice.",
            "These are set in sentence case to create contrast with our uppercase headlines, "
            "bringing a little rhythm and variation to the page. They are confident, clear, "
            "and act as strong lead-ins to the stories that follow.",
        ],
        brand_name=f"{brand_name} improves\nuser experience.\nBut that's just the start",
        logo_path="",
        card_bg=tint_bg_hex,
        card_text="#1A1A2E",
        theme=theme,
        page_height=170 * mm,
    ))

    story.append(PageBreak())

    # ── 6c. Hierarchy page (split: left text, right shows Headline / Sub / Body) ──

    # Build the right panel as a table with 3 tiers
    hierarchy_elements: list = []

    # Left text
    left_w_h = CONTENT_W * 0.30
    right_w_h = CONTENT_W * 0.67

    left_h_parts = [
        Paragraph('<b>Typography</b>', ParagraphStyle("th_title", fontName="Helvetica-Bold",
                  fontSize=18, leading=22, textColor=DARK_TEXT)),
        Paragraph(f'<b>Hierarchy</b>', ParagraphStyle("th_sub", fontName="Helvetica-Bold",
                  fontSize=15, leading=20, textColor=colors.HexColor(primary_hex))),
        Spacer(1, 5 * mm),
        Paragraph(
            "Our typefaces work together in harmony to convey different messages, "
            "each bringing a unique voice to our visual identity. The hierarchy ensures clarity, "
            "consistency, and the right tone for every application.",
            ParagraphStyle("th_body", fontName="Helvetica", fontSize=11, leading=16, textColor=MID_TEXT),
        ),
        Spacer(1, 4 * mm),
        Paragraph(
            f"Our body typeface, <b>{body_font_name}</b>, is used to complement our heading type, "
            "bringing balance and clarity to large bodies of copy. Available in several weights, "
            "it offers flexibility to adapt seamlessly across different applications — "
            "ensuring readability and consistency.",
            ParagraphStyle("th_body2", fontName="Helvetica", fontSize=11, leading=16, textColor=MID_TEXT),
        ),
    ]

    # Right panel — grey card with 3 sections
    h_display = f"{heading_font_name} Bold"
    b_display = f"{body_font_name}"

    right_h_content = []
    # Headline tier
    right_h_content.append(Paragraph(
        f'<font color="{ph}" size="8"><b>Headline</b></font>'
        f' <font size="8">{h_display}</font>'
        f'<font color="{ph}" size="8"> &nbsp;&nbsp;&nbsp; Leading 90-100%</font>',
        ParagraphStyle("rh_h_meta", fontName="Helvetica", fontSize=8, leading=12, textColor=MID_TEXT,
                       alignment=TA_LEFT),
    ))
    right_h_content.append(HRule(width=right_w_h - 12 * mm, color=DIVIDER, thickness=0.3))
    right_h_content.append(Spacer(1, 4 * mm))
    right_h_content.append(Paragraph(
        "PROVEN WINNERS",
        ParagraphStyle("rh_h_sample", fontName="Helvetica-Bold", fontSize=36,
                       leading=42, textColor=DARK_TEXT),
    ))
    right_h_content.append(Spacer(1, 20 * mm))

    # Sub-headline tier
    right_h_content.append(Paragraph(
        f'<font color="{ph}" size="8"><b>Sub-headline</b></font>'
        f' <font size="8">{h_display}</font>'
        f'<font color="{ph}" size="8"> &nbsp;&nbsp;&nbsp; Leading 75-85%</font>',
        ParagraphStyle("rh_s_meta", fontName="Helvetica", fontSize=8, leading=12, textColor=MID_TEXT),
    ))
    right_h_content.append(HRule(width=right_w_h - 12 * mm, color=DIVIDER, thickness=0.3))
    right_h_content.append(Spacer(1, 4 * mm))
    right_h_content.append(Paragraph(
        f"Winning with {brand_name}",
        ParagraphStyle("rh_s_sample", fontName="Helvetica-Bold", fontSize=22,
                       leading=28, textColor=DARK_TEXT),
    ))
    right_h_content.append(Spacer(1, 18 * mm))

    # Body tier
    right_h_content.append(Paragraph(
        f'<font color="{ph}" size="8"><b>Body</b></font>'
        f' <font size="8">{b_display}</font>'
        f'<font color="{ph}" size="8"> &nbsp;&nbsp;&nbsp; Leading 120-140%</font>',
        ParagraphStyle("rh_b_meta", fontName="Helvetica", fontSize=8, leading=12, textColor=MID_TEXT),
    ))
    right_h_content.append(HRule(width=right_w_h - 12 * mm, color=DIVIDER, thickness=0.3))
    right_h_content.append(Spacer(1, 4 * mm))
    right_h_content.append(Paragraph(
        f"Transforming operations and efficiency: How {brand_name} "
        "delivers measurable results through consistent design, yielding "
        "improvements in user engagement and significant time savings.",
        ParagraphStyle("rh_b_sample", fontName="Helvetica", fontSize=13,
                       leading=20, textColor=DARK_TEXT),
    ))

    right_h_table = Table(
        [[right_h_content]],
        colWidths=[right_w_h],
    )
    right_h_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), VERY_LIGHT),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6 * mm),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6 * mm),
        ("TOPPADDING", (0, 0), (-1, -1), 6 * mm),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10 * mm),
        ("ROUNDEDCORNERS", [3 * mm, 3 * mm, 3 * mm, 3 * mm]),
    ]))

    hierarchy_table = Table(
        [[left_h_parts, right_h_table]],
        colWidths=[left_w_h + CONTENT_W * 0.03, right_w_h],
    )
    hierarchy_table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
    ]))
    story.append(hierarchy_table)

    story.append(PageBreak())

    # ══════════════════════════════════════════════════════════
    # 7. GRID & LAYOUT
    # ══════════════════════════════════════════════════════════
    story.append(SectionBanner("Grid & Layout", "05", theme=theme))
    story.append(Spacer(1, 10 * mm))

    story.append(Paragraph(
        "A responsive grid system ensures consistent layouts across desktop, tablet, "
        "and mobile devices. These specifications guide the structural foundation of every page.",
        styles["body_light"],
    ))
    story.append(Spacer(1, 6 * mm))

    # AI-generated grid description
    grid_system = design.get("grid_system", "")
    if grid_system:
        story.append(Paragraph("GRID SYSTEM OVERVIEW", styles["label"]))
        story.append(Paragraph(grid_system, styles["body"]))
        story.append(Spacer(1, 4 * mm))
        story.append(HRule())
        story.append(Spacer(1, 6 * mm))

    # Breakpoints table
    story.append(Paragraph("RESPONSIVE BREAKPOINTS", styles["sub_heading"]))
    story.append(AccentLine(width=30 * mm, color=theme.accent, thickness=1.5))
    story.append(Spacer(1, 5 * mm))

    bp_data = [
        ["DEVICE", "BREAKPOINT", "COLUMNS", "GUTTERS", "MARGINS"],
        ["Desktop (Large)", "≥ 1280 px", "12", "24 px", "Auto (max 1200 px)"],
        ["Desktop", "≥ 1024 px", "12", "24 px", "48 px"],
        ["Tablet (Landscape)", "≥ 768 px", "8", "20 px", "32 px"],
        ["Tablet (Portrait)", "≥ 600 px", "8", "16 px", "24 px"],
        ["Mobile", "< 600 px", "4", "16 px", "16 px"],
    ]

    bp_col_w = [CONTENT_W * 0.24, CONTENT_W * 0.18, CONTENT_W * 0.14,
                CONTENT_W * 0.16, CONTENT_W * 0.28]
    bp_rows = []
    for row_idx, row_data in enumerate(bp_data):
        cells = []
        for cell_val in row_data:
            if row_idx == 0:
                cells.append(Paragraph(
                    f'<b>{cell_val}</b>',
                    ParagraphStyle("bp_hdr", fontName="Helvetica-Bold", fontSize=7.5,
                                   leading=10, textColor=WHITE),
                ))
            else:
                cells.append(Paragraph(
                    cell_val,
                    ParagraphStyle("bp_cell", fontName="Helvetica", fontSize=9,
                                   leading=14, textColor=DARK_TEXT),
                ))
        bp_rows.append(cells)

    bp_table = Table(bp_rows, colWidths=bp_col_w)
    bp_cmds = [
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3 * mm),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3 * mm),
        ("LEFTPADDING", (0, 0), (-1, -1), 4 * mm),
        ("BACKGROUND", (0, 0), (-1, 0), theme.primary_dark),
        ("LINEBELOW", (0, 0), (-1, 0), 1, theme.primary),
    ]
    for r in range(1, len(bp_rows)):
        if r % 2 == 0:
            bp_cmds.append(("BACKGROUND", (0, r), (-1, r), VERY_LIGHT))
        bp_cmds.append(("LINEBELOW", (0, r), (-1, r), 0.3, DIVIDER))
    bp_table.setStyle(TableStyle(bp_cmds))
    story.append(bp_table)

    story.append(Spacer(1, 8 * mm))

    # Layout guidelines
    story.append(Paragraph("LAYOUT GUIDELINES", styles["sub_heading"]))
    story.append(AccentLine(width=30 * mm, color=theme.primary, thickness=1.5))
    story.append(Spacer(1, 4 * mm))

    layout_rules = [
        "Use 8 px increments for all spacing values (padding, margin, gap)",
        "Maximum content width: 1200 px on desktop for readability",
        "Minimum touch target size: 44 × 44 px for mobile interactions",
        "Consistent section padding: 48–64 px vertical on desktop, 24–32 px on mobile",
        "Maintain a clear visual hierarchy with whitespace between content blocks",
    ]
    story.extend(_bullet_list(layout_rules, styles, theme))

    story.append(PageBreak())

    # ══════════════════════════════════════════════════════════
    # 8. LOGO & VISUAL IDENTITY  (4 subsections)
    # ══════════════════════════════════════════════════════════
    logo_concept = design.get("logo_concept", "—")

    story.append(Paragraph(
        '<font size="9" color="#9CA3AF">SECTION 06 — </font>'
        '<font size="10"><b>BRAND LOGO</b></font>',
        ParagraphStyle(
            "bl_sec_lbl", fontName="Helvetica-Bold", fontSize=10, leading=14,
            textColor=DARK_TEXT, spaceAfter=2 * mm,
        ),
    ))

    # ── 8a. Brand Logo — Wordmark ──
    story.append(LogoSplitPage(
        title="Brand logo",
        subtitle="",
        body_lines=[
            "Our wordmark is our first impression. Applied consistently, it builds a memorable "
            "and recognisable visual identity across every brand touchpoint.",
            logo_concept,
        ],
        brand_name=brand_name,
        logo_path=logo_path,
        card_bg=theme.primary_hex,
        card_text=_text_on(theme.primary_hex),
        theme=theme,
        page_height=170 * mm,
    ))

    story.append(PageBreak())

    # ── 8b. Brand Logo — Colour Variations ──
    story.append(LogoSplitPage(
        title="Brand logo",
        subtitle="Colour",
        body_lines=[
            "Our logo is designed to look great wherever it is used. We have two "
            "logo variations where it works on dark backgrounds, and a black (reversed) "
            "version which is perfect for light backgrounds.",
            "This makes it clear and easy to read while staying true to our brand's look and feel.",
        ],
        brand_name=brand_name,
        logo_path=logo_path,
        show_dark_variant=True,
        show_light_variant=True,
        theme=theme,
        page_height=170 * mm,
    ))

    story.append(PageBreak())

    # ── 8c. Brand Logo — Symbol / favicon suite (Scratchie-style 2×2 grid) ──
    story.append(LogoSplitPage(
        title="Brand logo",
        subtitle="Symbol",
        body_lines=[
            "Our symbol works as a favicon, app icon, and compact mark across digital touchpoints.",
            "Use the same approved asset in each context. The grid shows typical placements on "
            "dark, primary, accent, and light brand backgrounds — keep clear space around the mark.",
        ],
        brand_name=brand_name[:2] if len(brand_name) >= 2 else brand_name,
        logo_path=logo_path,
        show_favicon_grid=True,
        card_bg="#1A1A1A",
        card_text=theme.primary_hex,
        theme=theme,
        page_height=170 * mm,
    ))

    story.append(PageBreak())

    # ── 8d. Brand Logo — Sizing ──
    story.append(LogoSplitPage(
        title="Brand logo",
        subtitle="Sizing",
        body_lines=[
            "To keep things clear and legible, our logo should never appear smaller "
            "than 20 mm in width.",
            "This minimum size helps maintain impact and must always be followed.",
        ],
        brand_name=brand_name,
        logo_path=logo_path,
        show_sizes=True,
        theme=theme,
        page_height=170 * mm,
    ))

    story.append(PageBreak())

    # ── 8e. Logo Usage Guidelines ──
    story.append(Paragraph("LOGO USAGE GUIDELINES", styles["sub_heading"]))
    story.append(AccentLine(width=30 * mm, color=theme.accent, thickness=1.5))
    story.append(Spacer(1, 6 * mm))

    logo_dos = [
        "Maintain minimum clear space around the logo",
        "Use the full-color logo on white or light backgrounds",
        "Use the white/reversed logo on dark backgrounds",
        "Maintain the original aspect ratio when scaling",
    ]
    logo_donts = [
        "Do not stretch, skew, or distort the logo",
        "Do not change the logo colors outside the approved palette",
        "Do not place the logo on busy or low-contrast backgrounds",
        "Do not add effects like shadows, outlines, or gradients",
    ]

    story.append(Paragraph(f'<font color="{adh}"><b>✓  DO</b></font>', styles["label"]))
    story.extend(_bullet_list(logo_dos, styles, theme))
    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph('<font color="#E17055"><b>✗  DON\'T</b></font>', styles["label"]))
    story.extend(_bullet_list(logo_donts, styles, theme))
    story.append(Spacer(1, 8 * mm))

    # UI Style
    ui_style = design.get("ui_style", "—")
    story.append(HRule())
    story.append(Spacer(1, 6 * mm))
    story.append(Paragraph("UI STYLE", styles["section_title"]))
    story.append(AccentLine(width=35 * mm, color=theme.accent))
    story.append(Spacer(1, 5 * mm))
    story.append(Paragraph(ui_style, styles["body"]))

    story.append(PageBreak())

    # ══════════════════════════════════════════════════════════
    # 9. ICONOGRAPHY
    # ══════════════════════════════════════════════════════════
    story.append(SectionBanner("Iconography", "07", theme=theme))
    story.append(Spacer(1, 10 * mm))

    story.append(Paragraph(
        "A consistent icon system reinforces the brand personality across all interfaces. "
        "Icons should be clear, recognizable, and work at multiple sizes.",
        styles["body_light"],
    ))
    story.append(Spacer(1, 6 * mm))

    # Preferred icon library
    icon_library = design.get("icon_library", "")
    if icon_library:
        lib_table = Table(
            [[Paragraph(
                f'<font color="{ph}" size="8"><b>PREFERRED ICON LIBRARY</b></font><br/><br/>'
                f'<font size="12"><b>{icon_library}</b></font>',
                ParagraphStyle("lib_info", fontName="Helvetica", fontSize=12,
                               leading=18, textColor=DARK_TEXT, alignment=TA_LEFT),
            )]],
            colWidths=[CONTENT_W - 10 * mm],
        )
        lib_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), theme.tint_bg),
            ("LEFTPADDING", (0, 0), (-1, -1), 6 * mm),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6 * mm),
            ("TOPPADDING", (0, 0), (-1, -1), 5 * mm),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5 * mm),
            ("LINEBEFORE", (0, 0), (0, -1), 3, theme.primary),
        ]))
        story.append(lib_table)
        story.append(Spacer(1, 6 * mm))
        story.append(HRule())
        story.append(Spacer(1, 6 * mm))

    # Icon style direction
    icon_style = design.get("icon_style", "—")
    story.append(Paragraph("ICON STYLE DIRECTION", styles["label"]))
    story.append(Paragraph(icon_style, styles["body"]))
    story.append(Spacer(1, 6 * mm))
    story.append(HRule())
    story.append(Spacer(1, 6 * mm))

    # Icon usage guidelines
    story.append(Paragraph("ICON USAGE GUIDELINES", styles["sub_heading"]))
    story.append(AccentLine(width=30 * mm, color=theme.accent, thickness=1.5))
    story.append(Spacer(1, 4 * mm))

    icon_guidelines = [
        "Use a single icon library across all products for visual consistency",
        "Default icon size: 24 × 24 px (with 20 px and 16 px variants)",
        "Maintain 2 px stroke width for outlined icons at default size",
        "Use brand primary color for active/selected icons, muted gray for inactive",
        "Ensure all icons have an accessible label or tooltip",
        "Do not mix filled and outlined styles within the same context",
    ]
    story.extend(_bullet_list(icon_guidelines, styles, theme))

    story.append(PageBreak())

    # ══════════════════════════════════════════════════════════
    # 10. BUTTONS & INTERACTIVE ELEMENTS
    # ══════════════════════════════════════════════════════════
    story.append(SectionBanner("Buttons", "08", theme=theme))
    story.append(Spacer(1, 10 * mm))

    story.append(Paragraph(
        "Buttons are a critical interactive element. Consistent styling ensures users "
        "can always recognise actions across the product. All buttons follow our colour "
        "palette and typography rules.",
        styles["body_light"],
    ))
    story.append(Spacer(1, 6 * mm))

    # ── Button Flowable ──
    class _ButtonSample(Flowable):
        """Draw a single button sample (rounded rectangle with label)."""
        def __init__(self, label, bg_hex, text_hex, w=48*mm, h=12*mm,
                     border_hex="", border_w=0, radius=2*mm):
            super().__init__()
            self.label = label
            self.bg_hex = bg_hex
            self.text_hex = text_hex
            self.w = w
            self.h = h
            self.border_hex = border_hex
            self.border_w = border_w
            self.radius = radius
            self.width = w
            self.height = h

        def draw(self):
            c = self.canv
            c.saveState()
            if self.bg_hex and self.bg_hex != "transparent":
                c.setFillColor(colors.HexColor(self.bg_hex))
            else:
                c.setFillColor(WHITE)
            if self.border_hex and self.border_w:
                c.setStrokeColor(colors.HexColor(self.border_hex))
                c.setLineWidth(self.border_w)
                c.roundRect(0, 0, self.w, self.h, self.radius, fill=1, stroke=1)
            else:
                c.roundRect(0, 0, self.w, self.h, self.radius, fill=1, stroke=0)
            c.setFillColor(colors.HexColor(self.text_hex))
            c.setFont("Helvetica-Bold", 10)
            tw = c.stringWidth(self.label, "Helvetica-Bold", 10)
            c.drawString((self.w - tw) / 2, self.h / 2 - 3, self.label)
            c.restoreState()

    btn_w = 50 * mm
    btn_h = 12 * mm
    sec_hex = accent_hex if accent_hex else _darken_hex(primary_hex, 0.7)
    prim_dark_hex = _darken_hex(primary_hex, 0.7)

    # Row of buttons: Primary, Secondary, Outline, Ghost/Text, Disabled
    btn_samples = [
        ("PRIMARY", _ButtonSample("Primary Action", primary_hex, "#FFFFFF", w=btn_w, h=btn_h, radius=2*mm)),
        ("SECONDARY", _ButtonSample("Secondary", sec_hex, "#FFFFFF", w=btn_w, h=btn_h, radius=2*mm)),
        ("OUTLINE", _ButtonSample("Outline", "transparent", primary_hex, w=btn_w, h=btn_h,
                                  border_hex=primary_hex, border_w=1.2, radius=2*mm)),
        ("GHOST / TEXT", _ButtonSample("Text Link", "transparent", primary_hex, w=btn_w, h=btn_h, radius=2*mm)),
        ("DISABLED", _ButtonSample("Disabled", "#E5E7EB", "#9CA3AF", w=btn_w, h=btn_h, radius=2*mm)),
    ]

    # Render 3 per row
    btn_row_1 = []
    btn_row_2 = []
    for i, (lbl, samp) in enumerate(btn_samples):
        cell = [
            Paragraph(f'<font color="{ph}" size="7"><b>{lbl}</b></font>',
                      ParagraphStyle(f"btn_lbl_{i}", fontName="Helvetica-Bold",
                                     fontSize=7, leading=10, textColor=colors.HexColor(primary_hex))),
            Spacer(1, 2 * mm),
            samp,
        ]
        if i < 3:
            btn_row_1.append(cell)
        else:
            btn_row_2.append(cell)
    while len(btn_row_2) < 3:
        btn_row_2.append([Spacer(btn_w, 1)])

    btn_col_w = CONTENT_W / 3
    btn_table_1 = Table([btn_row_1], colWidths=[btn_col_w] * 3)
    btn_table_1.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 2 * mm),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2 * mm),
        ("TOPPADDING", (0, 0), (-1, -1), 3 * mm),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5 * mm),
    ]))
    story.append(btn_table_1)

    btn_table_2 = Table([btn_row_2], colWidths=[btn_col_w] * 3)
    btn_table_2.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 2 * mm),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2 * mm),
        ("TOPPADDING", (0, 0), (-1, -1), 3 * mm),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5 * mm),
    ]))
    story.append(btn_table_2)
    story.append(Spacer(1, 6 * mm))
    story.append(HRule())
    story.append(Spacer(1, 5 * mm))

    # ── Button Specs Table ──
    story.append(Paragraph("BUTTON SPECIFICATIONS", styles["sub_heading"]))
    story.append(AccentLine(width=30 * mm, color=theme.accent, thickness=1.5))
    story.append(Spacer(1, 5 * mm))

    btn_spec_hdr = ["VARIANT", "BACKGROUND", "TEXT COLOR", "BORDER", "BORDER RADIUS", "FONT"]
    btn_spec_data = [
        ["Primary", primary_hex.upper(), "#FFFFFF", "None", "8 px", f"{heading_font_name} Bold, 14px"],
        ["Secondary", sec_hex.upper(), "#FFFFFF", "None", "8 px", f"{heading_font_name} Bold, 14px"],
        ["Outline", "Transparent", primary_hex.upper(), f"1px solid {primary_hex.upper()}", "8 px",
         f"{heading_font_name} Bold, 14px"],
        ["Ghost / Text", "Transparent", primary_hex.upper(), "None", "—", f"{body_font_name}, 14px"],
        ["Disabled", "#E5E7EB", "#9CA3AF", "None", "8 px", f"{body_font_name}, 14px"],
    ]

    btn_spec_col_w = [CONTENT_W * 0.12, CONTENT_W * 0.16, CONTENT_W * 0.14,
                      CONTENT_W * 0.22, CONTENT_W * 0.12, CONTENT_W * 0.24]

    btn_hdr_cells = [Paragraph(f'<b>{h}</b>', ParagraphStyle("bsh", fontName="Helvetica-Bold",
                     fontSize=7, leading=10, textColor=WHITE)) for h in btn_spec_hdr]
    btn_rows_t = [btn_hdr_cells]

    for brow in btn_spec_data:
        bg_val = brow[1]
        tc_val = brow[2]
        bg_c = _ensure_dark(bg_val) if bg_val.startswith("#") else MID_TEXT
        tc_c = _ensure_dark(tc_val) if tc_val.startswith("#") else MID_TEXT
        btn_rows_t.append([
            Paragraph(f'<b>{brow[0]}</b>', ParagraphStyle("bsv", fontName="Helvetica-Bold",
                      fontSize=8, leading=12, textColor=DARK_TEXT)),
            Paragraph(f'<font color="{bg_c}"><b>{brow[1]}</b></font>',
                      ParagraphStyle("bsbg", fontName="Helvetica-Bold", fontSize=8, leading=12)),
            Paragraph(f'<font color="{tc_c}"><b>{brow[2]}</b></font>',
                      ParagraphStyle("bstc", fontName="Helvetica-Bold", fontSize=8, leading=12)),
            Paragraph(brow[3], ParagraphStyle("bsbd", fontName="Helvetica",
                      fontSize=7.5, leading=11, textColor=MID_TEXT)),
            Paragraph(brow[4], ParagraphStyle("bsbr", fontName="Helvetica",
                      fontSize=8, leading=12, textColor=MID_TEXT)),
            Paragraph(brow[5], ParagraphStyle("bsf", fontName="Helvetica",
                      fontSize=7.5, leading=11, textColor=MID_TEXT)),
        ])

    btn_spec_table = Table(btn_rows_t, colWidths=btn_spec_col_w)
    btn_cmds = [
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3 * mm),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3 * mm),
        ("LEFTPADDING", (0, 0), (-1, -1), 2 * mm),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2 * mm),
        ("BACKGROUND", (0, 0), (-1, 0), theme.primary_dark),
        ("LINEBELOW", (0, 0), (-1, 0), 1, theme.primary),
    ]
    for br in range(1, len(btn_rows_t)):
        if br % 2 == 0:
            btn_cmds.append(("BACKGROUND", (0, br), (-1, br), VERY_LIGHT))
        btn_cmds.append(("LINEBELOW", (0, br), (-1, br), 0.3, DIVIDER))
    btn_spec_table.setStyle(TableStyle(btn_cmds))
    story.append(btn_spec_table)

    story.append(Spacer(1, 8 * mm))

    # ── Button Guidelines ──
    story.append(Paragraph("BUTTON GUIDELINES", styles["sub_heading"]))
    story.append(AccentLine(width=30 * mm, color=theme.accent, thickness=1.5))
    story.append(Spacer(1, 4 * mm))

    button_rules = [
        "Use the Primary button for the most important action on any page (e.g. Submit, Buy Now, Get Started).",
        "Secondary buttons are for supporting actions (e.g. Learn More, View Details).",
        "Outline buttons should be used when you need a de-emphasised but visible call-to-action.",
        "Ghost / Text buttons are for low-priority actions like Cancel or Skip.",
        "Never place two Primary buttons side by side — pair Primary with Secondary or Outline.",
        "Maintain a minimum touch target of 44 × 44 px on mobile devices.",
        "Button label text should be action-oriented: use verbs like 'Save', 'Continue', 'Download'.",
        "Ensure a minimum contrast ratio of 4.5:1 between button text and background for accessibility.",
    ]
    story.extend(_bullet_list(button_rules, styles, theme))

    story.append(PageBreak())

    # ══════════════════════════════════════════════════════════
    # 11. DESIGN PRINCIPLES
    # ══════════════════════════════════════════════════════════
    story.append(SectionBanner("Design Principles", "09", theme=theme))
    story.append(Spacer(1, 10 * mm))

    story.append(Paragraph(
        "These guiding principles define how the brand should be expressed "
        "across every touchpoint.",
        styles["body_light"],
    ))
    story.append(Spacer(1, 6 * mm))

    principles = design.get("design_principles", [])
    if principles:
        for idx, principle in enumerate(principles, 1):
            p_table = Table(
                [[
                    Paragraph(
                        f'<font color="#FFFFFF" size="18"><b>{idx:02d}</b></font>',
                        ParagraphStyle("p_num", fontName="Helvetica-Bold", fontSize=18,
                                       leading=24, textColor=WHITE, alignment=TA_CENTER),
                    ),
                    Paragraph(
                        principle,
                        ParagraphStyle("p_text", fontName="Helvetica", fontSize=11,
                                       leading=18, textColor=DARK_TEXT),
                    ),
                ]],
                colWidths=[18 * mm, CONTENT_W - 18 * mm - 6 * mm],
            )
            p_table.setStyle(TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("BACKGROUND", (0, 0), (0, 0), theme.primary),
                ("BACKGROUND", (1, 0), (1, 0), VERY_LIGHT),
                ("TOPPADDING", (0, 0), (-1, -1), 4 * mm),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4 * mm),
                ("LEFTPADDING", (0, 0), (-1, -1), 3 * mm),
                ("RIGHTPADDING", (1, 0), (1, 0), 5 * mm),
            ]))
            story.append(p_table)
            story.append(Spacer(1, 3 * mm))

    story.append(Spacer(1, 10 * mm))

    # ── Closing statement ──
    story.append(HRule(color=theme.primary, thickness=1.5))
    story.append(Spacer(1, 12 * mm))

    closing_table = Table(
        [[Paragraph(
            f'<font size="14"><b>Thank you</b></font><br/><br/>'
            f'This brand guideline was generated for <b>{brand_name}</b>. '
            f'It provides a foundation for building a consistent and impactful brand.',
            ParagraphStyle("closing", fontName="Helvetica", fontSize=11, leading=18,
                           textColor=DARK_TEXT, alignment=TA_CENTER),
        )]],
        colWidths=[CONTENT_W - 20 * mm],
    )
    closing_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), VERY_LIGHT),
        ("TOPPADDING", (0, 0), (-1, -1), 8 * mm),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8 * mm),
        ("LEFTPADDING", (0, 0), (-1, -1), 10 * mm),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10 * mm),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
    ]))
    story.append(closing_table)

    # ══════════════════════════════════════════════════════════
    # BUILD
    # ══════════════════════════════════════════════════════════
    doc = SimpleDocTemplate(
        str(target),
        pagesize=(PAGE_W, PAGE_H),  # Custom wider page size
        leftMargin=MARGIN_L,
        rightMargin=MARGIN_R,
        topMargin=MARGIN_T,
        bottomMargin=MARGIN_B,
    )

    doc.build(
        story,
        onFirstPage=_make_cover_background(theme),
        onLaterPages=_make_page_footer(theme),
    )

    return str(target)
