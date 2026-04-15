"""brand_guideline_agent — multi-step pipeline with designer brief + optional assets."""

from __future__ import annotations

import base64
import re
import tempfile
import uuid
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import agents.openai_config  # noqa: F401

from models.guideline_schema import BrandGuidelineStructured, InputMode, PipelineStep
from pipeline.llm_agents import (
    run_brand_intelligence,
    run_content_structuring,
    run_design_system,
)
from tools.document_parser import parse_document
from tools.guideline_pdf import render_brand_guideline_pdf
from tools.web_scraper import scrape_website_sync


def _slug(s: str) -> str:
    s = re.sub(r"[^\w\s-]", "", s).strip().replace(" ", "_")
    return s or "brand"


def _data_uri_logo(raw: bytes, filename: str) -> str:
    ext = Path(filename).suffix.lower()
    mime = {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp",
        ".gif": "image/gif",
        ".svg": "image/svg+xml",
    }.get(ext, "image/png")
    b64 = base64.b64encode(raw).decode("ascii")
    return f"data:{mime};base64,{b64}"


def _user_brief(
    *,
    website_name: str,
    target_audience: str,
    goal: str,
) -> str:
    parts = ["=== CLIENT BRIEF ==="]
    if website_name.strip():
        parts.append(f"Website / brand name: {website_name.strip()}")
    if target_audience.strip():
        parts.append(f"Target audience: {target_audience.strip()}")
    if goal.strip():
        parts.append(f"Goal: {goal.strip()}")
    return "\n".join(parts)


def _extraction_context(
    *,
    mode: InputMode,
    url: str | None,
    file_name: str | None,
    file_bytes: bytes | None,
    reference_doc_name: str | None,
    reference_doc_bytes: bytes | None,
    extra_brief: str,
    logo_note: str,
) -> str:
    chunks: list[str] = [extra_brief]
    if logo_note:
        chunks.append(f"=== LOGO ===\n{logo_note}")

    if reference_doc_bytes and reference_doc_name:
        ref_text = parse_document(reference_doc_name, reference_doc_bytes)
        chunks.append(
            "=== BRAND GUIDELINE REFERENCE (prioritize colors, type, rules) ===\n"
            + ref_text[:24_000]
        )

    if mode == InputMode.WEBSITE:
        if not url:
            raise ValueError("URL is required for website mode.")
        s = scrape_website_sync(url.strip())
        chunks.append(
            "\n".join(
                [
                    "=== WEBSITE SIGNALS ===",
                    f"URL: {s.url}",
                    f"Title: {s.title}",
                    f"Meta: {s.meta_description}",
                    f"Colors: {', '.join(s.colors[:20])}",
                    f"Fonts: {', '.join(s.fonts[:10])}",
                    f"Logo URLs: {', '.join(s.logo_urls[:6])}",
                    "",
                    s.text_sample,
                ]
            )
        )
        return "\n\n".join(chunks)

    if not file_name or not file_bytes:
        raise ValueError("Upload a document (PDF, DOCX, or TXT).")
    chunks.append(
        "=== UPLOADED DOCUMENT ===\n"
        + parse_document(file_name, file_bytes)[:28_000]
    )
    return "\n\n".join(chunks)


def run_brand_guideline_pipeline(
    *,
    input_mode: InputMode,
    url: str | None = None,
    file_name: str | None = None,
    file_bytes: bytes | None = None,
    website_name: str = "",
    target_audience: str = "",
    goal: str = "",
    logo_filename: str | None = None,
    logo_bytes: bytes | None = None,
    reference_doc_name: str | None = None,
    reference_doc_bytes: bytes | None = None,
    on_step: Callable[[str, str], None] | None = None,
) -> tuple[BrandGuidelineStructured, str, list[dict[str, Any]]]:
    step_log: list[dict[str, Any]] = []

    def emit(step: PipelineStep, status: str) -> None:
        if on_step:
            on_step(step.value, status)
        if status != "completed":
            return
        step_log.append(
            {
                "step": step.value,
                "status": status,
                "at": datetime.now(timezone.utc).isoformat(),
            }
        )

    emit(PipelineStep.INPUT_ANALYZER, "started")
    mode = input_mode
    if mode == InputMode.WEBSITE and not (url or "").strip():
        raise ValueError("Enter a valid website URL.")
    if mode == InputMode.DOCUMENT and (not file_bytes or not file_name):
        raise ValueError("Upload a document.")
    emit(PipelineStep.INPUT_ANALYZER, "completed")

    logo_note = ""
    logo_data_uri: str | None = None
    if logo_bytes and logo_filename:
        logo_data_uri = _data_uri_logo(logo_bytes, logo_filename)
        logo_note = (
            "User supplied a logo image file — use it in cover and logo sections "
            f"(embedded preview available; filename: {logo_filename})."
        )

    brief = _user_brief(
        website_name=website_name,
        target_audience=target_audience,
        goal=goal,
    )

    emit(PipelineStep.DATA_EXTRACTION, "started")
    ctx = _extraction_context(
        mode=mode,
        url=url,
        file_name=file_name,
        file_bytes=file_bytes,
        reference_doc_name=reference_doc_name,
        reference_doc_bytes=reference_doc_bytes,
        extra_brief=brief,
        logo_note=logo_note,
    )
    emit(PipelineStep.DATA_EXTRACTION, "completed")

    emit(PipelineStep.BRAND_INTELLIGENCE, "started")
    bi = run_brand_intelligence(context=ctx)
    emit(PipelineStep.BRAND_INTELLIGENCE, "completed")

    emit(PipelineStep.DESIGN_SYSTEM, "started")
    ds = run_design_system(context=ctx, brand_intel=bi)
    emit(PipelineStep.DESIGN_SYSTEM, "completed")

    emit(PipelineStep.CONTENT_STRUCTURING, "started")
    structured = run_content_structuring(context=ctx, brand_intel=bi, design=ds)
    emit(PipelineStep.CONTENT_STRUCTURING, "completed")

    if website_name.strip():
        structured.cover.brand_name = website_name.strip()
    elif bi.suggested_brand_name and not structured.cover.brand_name:
        structured.cover.brand_name = bi.suggested_brand_name

    if not structured.cover.short_description.strip() and bi.short_description:
        structured.cover.short_description = bi.short_description
    if not structured.overview.short_description.strip() and bi.short_description:
        structured.overview.short_description = bi.short_description
    if not structured.audience.summary.strip():
        structured.audience.summary = bi.audience_summary
    if not structured.audience.segments:
        structured.audience.segments = list(bi.audience_segments or [])
    if not structured.goals.items:
        structured.goals.items = list(bi.brand_goals or [])
    if not structured.tone.examples:
        structured.tone.examples = list(bi.tone_examples or [])
    if not structured.tone.type.strip():
        structured.tone.type = bi.tone_type
    if not structured.imagery.style.strip():
        structured.imagery.style = bi.imagery_style
    if not structured.imagery.icon_style.strip():
        structured.imagery.icon_style = bi.icon_style
    if not structured.imagery.ui_patterns:
        structured.imagery.ui_patterns = list(bi.ui_patterns or [])
    if not structured.ui.button_style.strip():
        structured.ui.button_style = bi.button_style
    if not structured.ui.card_style.strip():
        structured.ui.card_style = bi.card_style
    if not structured.ui.layout_feel.strip():
        structured.ui.layout_feel = bi.layout_feel

    if logo_data_uri:
        structured.cover.logo = logo_data_uri

    emit(PipelineStep.PDF_GENERATION, "started")
    out_dir = Path(tempfile.gettempdir()) / "brand_guidelines"
    out_dir.mkdir(parents=True, exist_ok=True)
    safe = _slug(structured.cover.brand_name or bi.suggested_brand_name or "Brand")
    pdf_name = f"{safe}_{uuid.uuid4().hex[:8]}_Brand_Guidelines.pdf"
    pdf_path = out_dir / pdf_name
    render_brand_guideline_pdf(structured, pdf_path, logo_data_uri=logo_data_uri)
    emit(PipelineStep.PDF_GENERATION, "completed")

    return structured, str(pdf_path.resolve()), step_log
