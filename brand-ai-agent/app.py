"""Orchestrator — runs the full brand guideline agent pipeline."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

from agents.brand_strategy import build_brand_strategy
from agents.competitor_research import research_competitors
from agents.design_system import build_design_system
from agents.requirement_analyzer import analyze_brand
from tools.pdf_generator import generate_brand_guideline_pdf

load_dotenv()

DEFAULT_MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")


# ── Input dataclass ──────────────────────────────────────────────
@dataclass(slots=True)
class BrandInput:
    """Everything the UI / API collects from the user."""

    project_name: str
    target_users: str
    goal: str
    competitors: list[str] | None = None
    uploaded_content: str = ""
    reference_links: list[str] | None = None
    primary_color: str = ""
    secondary_color: str = ""
    heading_font: str = ""
    body_font: str = ""
    logo_path: str = ""


# ── Guards ───────────────────────────────────────────────────────
def ensure_openai_configuration() -> None:
    if not os.getenv("OPENAI_API_KEY"):
        raise EnvironmentError(
            "OPENAI_API_KEY is not set. Add it to your environment or .env file."
        )


# ── Human-readable text (for the chat UI preview) ───────────────
def format_brand_guideline_text(
    *,
    brand_name: str,
    brand_brief: dict,
    competitor_analysis: dict,
    brand_strategy: dict,
    design_system: dict,
) -> str:
    """Combine all agent outputs into plain-text for the chat preview."""
    comp_blocks = []
    for comp in competitor_analysis.get("competitors", []):
        strengths = ", ".join(comp.get("strengths", []))
        weaknesses = ", ".join(comp.get("weaknesses", []))
        comp_blocks.append("\n".join([
            f"Name: {comp.get('name', '—')}",
            f"Positioning: {comp.get('positioning', '—')}",
            f"Brand Voice: {comp.get('brand_voice', '—')}",
            f"Visual Identity: {comp.get('visual_identity', '—')}",
            f"Strengths: {strengths}",
            f"Weaknesses: {weaknesses}",
        ]))

    sections = [
        f"Brand Name\n{brand_name}",
        (
            "Brand Brief\n"
            f"Business Goal: {brand_brief.get('business_goal', '—')}\n"
            f"Target Audience: {', '.join(brand_brief.get('target_audience', []))}\n"
            f"Brand Promise: {brand_brief.get('brand_promise', '—')}\n"
            f"Key Offerings: {', '.join(brand_brief.get('key_offerings', []))}\n"
            f"Constraints: {', '.join(brand_brief.get('constraints', []))}\n"
            f"Success Metrics: {', '.join(brand_brief.get('success_metrics', []))}\n"
            f"Additional Notes: {', '.join(brand_brief.get('additional_notes', []))}"
        ),
        (
            "Competitor Research\n"
            + "\n\n".join(comp_blocks)
            + f"\n\nWhitespace Opportunities: {', '.join(competitor_analysis.get('whitespace_opportunities', []))}\n"
            + f"Strategic Takeaways: {', '.join(competitor_analysis.get('strategic_takeaways', []))}"
        ),
        (
            "Brand Strategy\n"
            f"Brand Overview: {brand_strategy.get('brand_overview', '—')}\n"
            f"Target Audience: {brand_strategy.get('target_audience', '—')}\n"
            f"Brand Personality: {', '.join(brand_strategy.get('brand_personality', []))}\n"
            f"Brand Voice: {brand_strategy.get('brand_voice', '—')}\n"
            f"Positioning: {brand_strategy.get('positioning', '—')}"
        ),
        (
            "Design System\n"
            f"Color Palette: {', '.join(design_system.get('color_palette', []))}\n"
            f"Typography: {design_system.get('typography', '—')}\n"
            f"Logo Concept: {design_system.get('logo_concept', '—')}\n"
            f"UI Style: {design_system.get('ui_style', '—')}\n"
            f"Icon Style: {design_system.get('icon_style', '—')}\n"
            f"Design Principles: {', '.join(design_system.get('design_principles', []))}"
        ),
    ]
    return "\n\n".join(sections)


# ── Pipeline ─────────────────────────────────────────────────────
def generate_brand_guideline(request: BrandInput) -> dict[str, str | dict]:
    """Run the full multi-agent pipeline and generate the PDF."""
    ensure_openai_configuration()

    comp_names = ", ".join(request.competitors) if request.competitors else "N/A"
    brand_context = (
        f"Brand Name: {request.project_name}\n"
        f"Business Goal: {request.goal}\n"
        f"Target Users: {request.target_users}\n"
        f"Competitors: {comp_names}"
    )
    reference_material = request.uploaded_content or ""

    extra_notes_parts: list[str] = []
    if request.reference_links:
        links = "\n".join(f"- {u}" for u in request.reference_links if u.strip())
        if links:
            extra_notes_parts.append(f"Reference websites:\n{links}")
    additional_notes = "\n\n".join(extra_notes_parts)

    # Step 1 — Brand Discovery
    brand_brief = analyze_brand(
        model_id=DEFAULT_MODEL,
        brand_context=brand_context,
        reference_material=reference_material,
        additional_notes=additional_notes,
    )

    # Merge competitor field + reference links
    all_competitors = list(request.competitors or [])
    if request.reference_links:
        for link in request.reference_links:
            link = link.strip()
            if link and link not in all_competitors:
                all_competitors.append(link)

    # Step 2 — Competitor Research
    competitor_analysis = research_competitors(
        model_id=DEFAULT_MODEL,
        competitors=all_competitors,
        project_context=brand_brief.model_dump_json(indent=2),
    )

    # Step 3 — Brand Strategy
    brand_strategy = build_brand_strategy(
        model_id=DEFAULT_MODEL,
        brand_brief=brand_brief.model_dump_json(indent=2),
        competitor_analysis=competitor_analysis.model_dump_json(indent=2),
    )

    # Step 4 — Design System
    design_system = build_design_system(
        model_id=DEFAULT_MODEL,
        brand_brief=brand_brief.model_dump_json(indent=2),
        competitor_analysis=competitor_analysis.model_dump_json(indent=2),
        brand_strategy=brand_strategy.model_dump_json(indent=2),
        brand_name=request.project_name,
        business_goal=request.goal,
        user_primary_color=request.primary_color,
        user_secondary_color=request.secondary_color,
        user_heading_font=request.heading_font,
        user_body_font=request.body_font,
    )

    # Structured data for the PDF generator
    brief_dict = brand_brief.model_dump()
    comp_dict = competitor_analysis.model_dump()
    strat_dict = brand_strategy.model_dump()
    design_dict = design_system.model_dump()

    pdf_data = {
        "brand_name": request.project_name,
        "brand_brief": brief_dict,
        "competitor_analysis": comp_dict,
        "brand_strategy": strat_dict,
        "design_system": design_dict,
        "user_primary_color": request.primary_color,
        "user_secondary_color": request.secondary_color,
        "user_heading_font": request.heading_font,
        "user_body_font": request.body_font,
        "logo_path": request.logo_path,
    }

    # Step 5 — Generate PDF (named after the project)
    safe_name = re.sub(r"[^\w\s-]", "", request.project_name).strip().replace(" ", "_")
    pdf_filename = f"{safe_name}_Brand_Guideline.pdf" if safe_name else "brand_guideline.pdf"
    output_path = Path(pdf_filename).resolve()
    pdf_file = generate_brand_guideline_pdf(
        data=pdf_data, output_path=str(output_path)
    )

    # Plain-text version for the chat UI preview
    content_text = format_brand_guideline_text(
        brand_name=request.project_name,
        brand_brief=brief_dict,
        competitor_analysis=comp_dict,
        brand_strategy=strat_dict,
        design_system=design_dict,
    )

    return {
        "message": "Brand guideline generated",
        "pdf_file": pdf_file,
        "content": content_text,
    }


# ── CLI entrypoint ───────────────────────────────────────────────
def main() -> None:
    """Example terminal execution."""
    sample = BrandInput(
        project_name="Nova Health",
        target_users="Busy professionals looking for quick digital health support",
        goal="Create a trustworthy and premium digital health brand",
        reference_links=["https://headspace.com", "https://calm.com"],
    )
    result = generate_brand_guideline(sample)
    print(result["message"])
    print(f"PDF file: {result['pdf_file']}")


if __name__ == "__main__":
    main()
