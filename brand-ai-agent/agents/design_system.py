"""Design System agent — generates color, typography, logo, UI, icon, and design principles.

IMPORTANT: The agent is instructed to choose colors and typography that
match the *type* of project/industry (e.g. warm earth tones for food,
clinical blues for healthcare, vibrant gradients for tech startups).
Reference websites and uploaded documents further influence the palette.
"""

from __future__ import annotations

import json
import re
from typing import Any

from agno.agent import Agent
from agno.models.openai import OpenAIResponses
from pydantic import BaseModel, Field


class DesignSystemResult(BaseModel):
    """Structured design system recommendations for the brand guideline."""

    color_palette: list[str] = Field(description="Brand colors with hex codes and usage rationale.")
    typography: str = Field(description="Recommended font families and typographic direction.")
    logo_concept: str = Field(description="Logo concept, mark direction, and usage guidance.")
    ui_style: str = Field(description="Recommended UI / visual style for digital products.")
    icon_style: str = Field(description="Icon treatment and style guidance.")
    icon_library: str = Field(
        default="Lucide Icons — lightweight, consistent, and open-source SVG icon set.",
        description="Preferred icon library name with brief reason for choosing it.",
    )
    grid_system: str = Field(
        default="12-column responsive grid with 24px gutters. Desktop 1280px, Tablet 768px, Mobile 375px.",
        description="Responsive grid system specs for desktop, tablet, and mobile.",
    )
    design_principles: list[str] = Field(description="Core guiding design principles.")


def _extract_json_block(raw_text: str) -> str:
    fenced_match = re.search(r"```json\s*(\{.*?\})\s*```", raw_text, re.DOTALL)
    if fenced_match:
        return fenced_match.group(1)
    object_match = re.search(r"(\{.*\})", raw_text, re.DOTALL)
    if object_match:
        return object_match.group(1)
    return ""


def _coerce_response_text(response: Any) -> str:
    if isinstance(response, str):
        return response
    for attribute in ("content", "output", "response", "text"):
        value = getattr(response, attribute, None)
        if isinstance(value, str) and value.strip():
            return value
    return str(response)


def create_design_system_agent(model_id: str) -> Agent:
    """Create the design system agent."""
    instructions = [
        "You are a senior brand designer and design systems expert creating a brand guideline.",
        # ── Colour selection guidance ──
        (
            "CRITICAL — Choose the colour palette based on the business goal, "
            "industry, and emotional tone of the brand. DO NOT default to blue/purple/gray. "
            "Examples: "
            "• Health & wellness → calming greens, teals, soft whites. "
            "• Food & restaurant → warm reds, oranges, earth tones, creamy neutrals. "
            "• Finance & banking → deep navy, gold, dark greens, trust-evoking tones. "
            "• Tech / AI startup → electric blues, vivid gradients, neon accents. "
            "• Fashion / luxury → black, gold, muted pastels, elegant contrasts. "
            "• Children / education → bright primaries, playful yellows, cheerful pinks. "
            "• Eco / sustainability → leaf greens, sky blues, natural browns. "
            "Always pick colours that emotionally resonate with the target audience "
            "and align with the business goal."
        ),
        # ── Typography guidance ──
        (
            "Choose typography that matches the brand personality: "
            "modern sans-serif for tech, elegant serif for luxury, rounded/friendly for kids, "
            "geometric sans for corporate, humanist for healthcare. "
            "Provide specific Google Font or system font recommendations."
        ),
        # ── Reference material ──
        (
            "If the user provided reference websites or uploaded brand documents, "
            "extract their visual direction (colours, fonts, layout style) and use that "
            "as strong inspiration. Adapt and improve — do NOT copy blindly."
        ),
        "Use the brand brief, competitor analysis, and brand strategy to define a cohesive design system.",
        "Provide specific hex color codes (at least 5 colours), concrete font recommendations, "
        "actionable design guidance, and a clear grid system for desktop and mobile.",
        "Recommend a preferred icon library or style for the entire site.",
        "Return a single JSON object only, with no markdown or extra commentary.",
        (
            "Use this JSON schema exactly: "
            "{"
            '"color_palette": ["string — format: ColorName #HEXCODE — usage description"], '
            '"typography": "string", '
            '"logo_concept": "string", '
            '"ui_style": "string", '
            '"icon_style": "string", '
            '"icon_library": "string (preferred icon library name + reason)", '
            '"grid_system": "string (responsive grid specs for desktop, tablet, mobile)", '
            '"design_principles": ["string"]'
            "}"
        ),
    ]

    return Agent(
        name="Design System",
        model=OpenAIResponses(id=model_id),
        instructions=instructions,
        output_schema=DesignSystemResult,
    )


def _detect_industry_hint(goal: str, name: str) -> str:
    """Provide an explicit colour-direction hint based on keywords in the goal."""
    text = f"{goal} {name}".lower()
    hints = {
        "health|wellness|fitness|medical|pharma|clinic": (
            "Use calming, trust-evoking greens, teals, and clean whites."
        ),
        "food|restaurant|recipe|cook|bakery|cafe|coffee|kitchen": (
            "Use warm appetising reds, oranges, earth tones, and creamy neutrals."
        ),
        "finance|bank|insur|invest|payment|fintech|money|crypto": (
            "Use deep navy, gold, dark green — colours that convey trust and stability."
        ),
        "fashion|luxury|beauty|cosmetic|apparel|cloth": (
            "Use elegant blacks, golds, muted pastels, and sophisticated contrasts."
        ),
        "kids|child|baby|toy|learn|education|school|student": (
            "Use bright, cheerful primaries — vivid yellows, sky blues, playful pinks."
        ),
        "eco|green|sustain|organic|nature|environment|plant": (
            "Use leaf greens, sky blues, warm browns — nature-inspired palette."
        ),
        "tech|ai|software|saas|app|digital|startup|data|cloud|cyber": (
            "Use modern electric blues, vivid gradients, and neon/accent colours."
        ),
        "sport|athlet|gym|outdoor|adventure|travel": (
            "Use bold, energetic colours — bright red, orange, electric blue, black."
        ),
        "real.?estate|property|home|interior|architect|construct": (
            "Use warm neutrals, navy, gold, deep brown — professional and grounded."
        ),
        "entertain|music|game|media|stream|video|creative": (
            "Use vibrant, high-contrast colours — neon pinks, electric purple, bright accents."
        ),
    }
    import re as _re
    for pattern, hint in hints.items():
        if _re.search(pattern, text):
            return hint
    return "Choose colours that emotionally match the business goal below."


def build_design_system(
    *,
    model_id: str,
    brand_brief: str,
    competitor_analysis: str,
    brand_strategy: str,
    brand_name: str = "",
    business_goal: str = "",
    user_primary_color: str = "",
    user_secondary_color: str = "",
    user_heading_font: str = "",
    user_body_font: str = "",
) -> DesignSystemResult:
    """Generate a design system recommendation for the brand guideline."""
    agent = create_design_system_agent(model_id=model_id)

    colour_hint = _detect_industry_hint(business_goal, brand_name)

    # Build user-preference overrides section
    user_overrides: list[str] = []
    if user_primary_color:
        user_overrides.append(
            f"🔒 The user has CHOSEN a PRIMARY colour: {user_primary_color.upper()}. "
            f"You MUST use this as the first colour in color_palette."
        )
    if user_secondary_color:
        user_overrides.append(
            f"🔒 The user has CHOSEN a SECONDARY colour: {user_secondary_color.upper()}. "
            f"You MUST use this as the second colour in color_palette."
        )
    if user_heading_font:
        user_overrides.append(
            f"🔒 The user has CHOSEN a HEADING font: {user_heading_font}. "
            f"Incorporate this into the typography recommendation."
        )
    if user_body_font:
        user_overrides.append(
            f"🔒 The user has CHOSEN a BODY font: {user_body_font}. "
            f"Incorporate this into the typography recommendation."
        )
    user_block = "\n".join(user_overrides) if user_overrides else "No user overrides — choose freely based on the business goal."

    prompt = f"""
Create a design system for the following brand guideline project.

══════════════════════════════════════════════════
⚠ COLOUR DIRECTION (read this FIRST)
══════════════════════════════════════════════════
Brand Name : {brand_name}
Business Goal : {business_goal}
Colour Hint : {colour_hint}

The color_palette you return MUST visually match this business goal.
Do NOT use generic blue (#6C5CE7) or gray. Choose at least 5 distinct
colours with specific hex codes that a designer would expect for this
kind of brand.

══════════════════════════════════════════════════
⚠ USER PREFERENCES (MUST HONOUR)
══════════════════════════════════════════════════
{user_block}

Build the rest of the palette / typography to complement these choices.
══════════════════════════════════════════════════

Brand Brief:
{brand_brief}

Competitor Analysis:
{competitor_analysis}

Brand Strategy:
{brand_strategy}
""".strip()

    try:
        response = agent.run(prompt)
        if hasattr(response, "content") and isinstance(response.content, DesignSystemResult):
            return response.content
        
        response_text = _coerce_response_text(response)
        if "insufficient_quota" in response_text or "exceeded your current quota" in response_text:
            raise ValueError("OpenAI API Quota Exceeded.")

        json_str = _extract_json_block(response_text)
        if json_str:
            payload = json.loads(json_str)
            return DesignSystemResult.model_validate(payload)
            
        raise ValueError(f"Design System failed. Agent returned: {response_text[:200]}...")
    except Exception as e:
        if "quota" in str(e).lower():
            raise ValueError("OpenAI API Quota Exceeded.")
        raise ValueError(f"Design System error: {e}")
