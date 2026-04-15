"""Website extraction via Playwright (sync)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlparse

from playwright.sync_api import sync_playwright

_HEX = re.compile(r"#([0-9A-Fa-f]{6})\b")
_FONT_FAMILY = re.compile(r"font-family\s*:\s*([^;}{]+)", re.IGNORECASE)


@dataclass
class ScrapedWebsite:
    url: str
    title: str = ""
    meta_description: str = ""
    colors: list[str] = field(default_factory=list)
    fonts: list[str] = field(default_factory=list)
    logo_urls: list[str] = field(default_factory=list)
    text_sample: str = ""


def _norm_hex(h: str) -> str:
    return f"#{h}".upper() if len(h) == 6 else h


def _dedupe(seq: list[str], n: int) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for x in seq:
        k = x.strip()
        if k and k not in seen:
            seen.add(k)
            out.append(k)
            if len(out) >= n:
                break
    return out


def _guess_logos(base: str, html: str) -> list[str]:
    urls: list[str] = []
    og = re.search(
        r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']',
        html,
        re.I,
    )
    if og:
        urls.append(urljoin(base, og.group(1).strip()))
    for m in re.finditer(
        r'href=["\']([^"\']*logo[^"\']*\.(?:png|jpg|jpeg|svg|webp))["\']',
        html,
        re.I,
    ):
        urls.append(urljoin(base, m.group(1).strip()))
    return _dedupe(urls, 6)


def scrape_website_sync(url: str, *, timeout_ms: int = 25_000) -> ScrapedWebsite:
    parsed = urlparse(url)
    if not parsed.scheme or not parsed.netloc:
        raise ValueError("Invalid URL — include https://")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            ctx = browser.new_context(
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "Chrome/120.0.0.0 Safari/537.36"
                )
            )
            page = ctx.new_page()
            page.set_default_timeout(timeout_ms)
            page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
            title = page.title()
            meta = page.evaluate(
                """() => {
                const m = document.querySelector('meta[name="description"]');
                return m ? (m.getAttribute('content') || '') : '';
            }"""
            )
            html = page.content()
            body = page.evaluate(
                """() => (document.body ? document.body.innerText : '').slice(0, 12000)"""
            )
            css = page.evaluate(
                """() => {
                let s = '';
                for (const st of document.querySelectorAll('style')) {
                  s += st.textContent || '';
                  if (s.length > 60000) break;
                }
                return s.slice(0, 60000);
            }"""
            )
        finally:
            browser.close()

    colors = _dedupe([_norm_hex(m) for m in _HEX.findall(css + html[:40_000])], 20)
    fonts: list[str] = []
    for m in _FONT_FAMILY.finditer(css + html[:40_000]):
        first = m.group(1).split(",")[0].strip().strip('"').strip("'")
        if first and first not in ("inherit", "sans-serif", "serif"):
            fonts.append(first)
    fonts = _dedupe(fonts, 10)

    return ScrapedWebsite(
        url=url,
        title=title or "",
        meta_description=(meta or "")[:500],
        colors=colors,
        fonts=fonts,
        logo_urls=_guess_logos(url, html[:180_000]),
        text_sample=body.strip()[:8000],
    )
