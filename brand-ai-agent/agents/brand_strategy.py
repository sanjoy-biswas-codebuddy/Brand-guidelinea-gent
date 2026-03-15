"""Brand Strategy agent — defines brand overview, audience, personality, voice, and positioning."""

from __future__ import annotations

import json
import re
from typing import Any

from agno.agent import Agent
from agno.models.openai import OpenAIResponses
from pydantic import BaseModel, Field


class BrandStrategyResult(BaseModel):
    """Structured brand strategy output."""

    brand_overview: str = Field(description="Short description of the brand and its purpose.")
    target_audience: str = Field(description="Audience definition and behavioral insight.")
    brand_personality: list[str] = Field(description="Core personality traits (e.g. bold, trustworthy, playful).")
    brand_voice: str = Field(description="Recommended tone of voice with examples.")
    positioning: str = Field(description="Clear market positioning statement.")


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


def create_brand_strategy_agent(model_id: str) -> Agent:
    """Create the brand strategy agent."""
    instructions = [
        "You are a senior brand strategist creating a brand guideline.",
        "Use the brand brief and competitor analysis to define a clear, differentiated brand strategy.",
        (
            "Carefully consider the INDUSTRY and BUSINESS GOAL when defining brand personality. "
            "For example a children's education brand should be playful and warm, "
            "while a fintech brand should be trustworthy and modern. "
            "The personality traits you choose will directly influence the colour "
            "palette and typography selected later, so be specific and intentional."
        ),
        (
            "If reference brand guidelines or websites were provided, draw inspiration "
            "from their positioning, voice, and visual direction while ensuring the "
            "new brand is distinct and improved."
        ),
        "Return a single JSON object only, with no markdown or commentary.",
        (
            "Use this JSON schema exactly: "
            "{"
            '"brand_overview": "string", '
            '"target_audience": "string", '
            '"brand_personality": ["string"], '
            '"brand_voice": "string", '
            '"positioning": "string"'
            "}"
        ),
    ]

    return Agent(
        name="Brand Strategy",
        model=OpenAIResponses(id=model_id),
        instructions=instructions,
        output_schema=BrandStrategyResult,
    )


def build_brand_strategy(
    *, model_id: str, brand_brief: str, competitor_analysis: str
) -> BrandStrategyResult:
    """Generate a brand strategy from the brand brief and market context."""
    agent = create_brand_strategy_agent(model_id=model_id)
    prompt = f"""
Build a brand strategy for the following brand guideline project.

Brand Brief:
{brand_brief}

Competitor Analysis:
{competitor_analysis}
""".strip()

    try:
        response = agent.run(prompt)
        if hasattr(response, "content") and isinstance(response.content, BrandStrategyResult):
            return response.content
        
        response_text = _coerce_response_text(response)
        if "insufficient_quota" in response_text or "exceeded your current quota" in response_text:
            raise ValueError("OpenAI API Quota Exceeded.")

        json_str = _extract_json_block(response_text)
        if json_str:
            payload = json.loads(json_str)
            return BrandStrategyResult.model_validate(payload)
            
        raise ValueError(f"Brand Strategy failed. Agent returned: {response_text[:200]}...")
    except Exception as e:
        if "quota" in str(e).lower():
            raise ValueError("OpenAI API Quota Exceeded.")
        raise ValueError(f"Brand Strategy error: {e}")
