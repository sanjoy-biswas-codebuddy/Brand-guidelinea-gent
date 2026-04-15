"""Agno agents — premium brand toolkit content (Behance-style structure)."""

from __future__ import annotations

import json
import os
import re
from typing import Any

from agno.agent import Agent
from pydantic import BaseModel, Field, ValidationError

from agents.openai_config import openai_model
from models.guideline_schema import BrandGuidelineStructured, ColorEntry


def _model_id() -> str:
    return os.getenv("OPENAI_MODEL", "gpt-4o-mini")


def _coerce_text(response: Any) -> str:
    if isinstance(response, str):
        return response
    for a in ("content", "output", "response", "text"):
        v = getattr(response, a, None)
        if isinstance(v, str) and v.strip():
            return v
    if getattr(response, "messages", None):
        last = response.messages[-1]
        c = getattr(last, "content", None)
        if isinstance(c, str) and c.strip():
            return c
    return str(response)


def _json_block(raw: str) -> str:
    m = re.search(r"```json\s*(\{.*?\})\s*```", raw, re.DOTALL)
    if m:
        return m.group(1)
    m2 = re.search(r"(\{.*\})", raw, re.DOTALL)
    return m2.group(1) if m2 else ""


def _parse_out(response: Any, cls: type[BaseModel]) -> BaseModel:
    if hasattr(response, "content") and response.content is not None:
        c = response.content
        if isinstance(c, cls):
            return c
        if isinstance(c, str):
            try:
                return cls.model_validate_json(_json_block(c) or c)
            except ValidationError:
                pass
    raw = _coerce_text(response)
    js = _json_block(raw) or raw
    return cls.model_validate_json(js)


class BrandIntelligenceOut(BaseModel):
    suggested_brand_name: str = ""
    short_description: str = ""
    mission: str = ""
    vision: str = ""
    values: list[str] = Field(default_factory=list)
    audience_summary: str = ""
    audience_segments: list[str] = Field(default_factory=list)
    brand_goals: list[str] = Field(default_factory=list)
    tone_type: str = ""
    tone_examples: list[str] = Field(default_factory=list)
    imagery_style: str = ""
    icon_style: str = ""
    ui_patterns: list[str] = Field(default_factory=list)
    button_style: str = ""
    card_style: str = ""
    layout_feel: str = ""


class DesignSystemOut(BaseModel):
    primary_colors: list[ColorEntry] = Field(default_factory=list)
    secondary_colors: list[ColorEntry] = Field(default_factory=list)
    heading_font: str = ""
    body_font: str = ""
    style_direction: str = ""
    hierarchy: list[str] = Field(default_factory=list)
    logo_primary_description: str = ""
    logo_variations: list[str] = Field(default_factory=list)
    spacing_rules: str = ""
    background_usage: str = ""
    ui_notes: list[str] = Field(default_factory=list)


DESIGNER_SYSTEM = """You are a Senior Brand Designer and Editorial Layout Specialist.
Your task is to define a premium brand identity that feels like a high-end design system (magazine/Behance style).

Core Objectives:
- VISUAL-FIRST: Output concise, professional copy ready for massive typography.
- EDITORIAL STYLE: Use short lines, strong statements, and clear content blocks (Title, Subtitle, Description).
- HIERARCHY: Focus on the contrast between HUGE headlines and small, clean supporting text.
- PUNCHY: Use highlight statements or punchlines instead of long paragraphs.
- BREATHING SPACE: Maintain a sense of luxury through whitespace and minimalist structure.

Match website or reference-doc colors and typography exactly when possible.
If no logo is provided, describe a modern text-based wordmark concept (font/style)."""


def run_brand_intelligence(*, context: str) -> BrandIntelligenceOut:
    mid = _model_id()
    agent = Agent(
        name="Brand Intelligence",
        model=openai_model(mid),
        instructions=[
            DESIGNER_SYSTEM,
            "Analyze the source to define the brand soul: personality traits, target audience segments, and core goals.",
            "Identify UI patterns (buttons, cards, feel) and imagery/icon styles that match the premium editorial direction.",
            "brand_goals: 3–5 sharp, bullet-style strings.",
            "audience_segments: high-level labels (e.g. 'THE MODERN MINIMALIST').",
            "Return JSON matching BrandIntelligenceOut only.",
        ],
        output_schema=BrandIntelligenceOut,
    )
    r = agent.run(f"Source material:\n\n{context[:28_000]}")
    return _parse_out(r, BrandIntelligenceOut)  # type: ignore[return-value]


def run_design_system(*, context: str, brand_intel: BrandIntelligenceOut) -> DesignSystemOut:
    mid = _model_id()
    agent = Agent(
        name="Design System",
        model=openai_model(mid),
        instructions=[
            DESIGNER_SYSTEM,
            "Define the visual toolkit: HEX colors (Primary/Secondary/Neutral), Typefaces, and Logo usage rules.",
            "Ensure the color palette is extracted from the source or suggested to match the premium goal.",
            "Return JSON matching DesignSystemOut only.",
        ],
        output_schema=DesignSystemOut,
    )
    payload = json.dumps(
        {"brand": brand_intel.model_dump(), "signals": context[:20_000]},
        indent=2,
    )
    r = agent.run(f"Context:\n{payload}")
    return _parse_out(r, DesignSystemOut)  # type: ignore[return-value]


STRUCTURE_PROMPT = """Map all gathered intelligence into a 11-page premium Brand Guideline structure.

Page-by-Page Logic:
1. COVER: Huge Brand Name + Sharp Tagline.
2. OVERVIEW: What the brand is + 1-2 strong highlight lines (Brand Statement).
3. AUDIENCE: Who they are (breakdown/segments).
4. GOALS: Key objectives in a clean bullet style.
5. PERSONALITY: Tone + 4-5 traits with descriptions.
6. LOGO: Primary mark usage + placement rules.
7. COLORS: Primary/Secondary HEX + usage guidance.
8. TYPOGRAPHY: Heading/Body fonts + Hierarchy rules.
9. UI STYLE: Buttons & Cards (layout feel).
10. IMAGERY: Photography direction + Icon style.
11. VOICE: Communication style + Example phrases.

Guidelines:
- Keep every field scannable for PDF layout.
- NO fluff, NO long essays.
- Focus on clarity and visual rhythm."""


def run_content_structuring(
    *,
    context: str,
    brand_intel: BrandIntelligenceOut,
    design: DesignSystemOut,
) -> BrandGuidelineStructured:
    mid = _model_id()
    agent = Agent(
        name="Content Structuring",
        model=openai_model(mid),
        instructions=[DESIGNER_SYSTEM, STRUCTURE_PROMPT, "Return JSON matching BrandGuidelineStructured only."],
        output_schema=BrandGuidelineStructured,
    )
    bundle = {
        "context_excerpt": context[:18_000],
        "brand_intelligence": brand_intel.model_dump(),
        "design_system": design.model_dump(),
    }
    r = agent.run(json.dumps(bundle, indent=2))
    return _parse_out(r, BrandGuidelineStructured)  # type: ignore[return-value]
