"""Competitor Research agent — analyzes competitor brands for positioning insights."""

from __future__ import annotations

import json
import re
from typing import Any

from agno.agent import Agent
from agno.models.openai import OpenAIResponses
from pydantic import BaseModel, Field


class CompetitorProfile(BaseModel):
    """Single competitor brand summary."""

    name: str = Field(description="Competitor brand name or website.")
    positioning: str = Field(description="How the competitor positions its brand.")
    brand_voice: str = Field(description="Observed tone and voice.")
    visual_identity: str = Field(description="Observed design language and visual cues.")
    strengths: list[str] = Field(description="What the competitor brand does well.")
    weaknesses: list[str] = Field(description="Where the competitor brand falls short.")


class CompetitorResearchResult(BaseModel):
    """Aggregated competitor research output."""

    competitors: list[CompetitorProfile] = Field(description="Profiles for the requested competitors.")
    whitespace_opportunities: list[str] = Field(description="Brand positioning gaps the new brand can own.")
    strategic_takeaways: list[str] = Field(description="Insights useful for brand strategy and identity.")  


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


def create_competitor_research_agent(model_id: str) -> Agent:
    """Create the competitor research agent."""
    instructions = [
        "You are a senior brand strategist specializing in competitor brand analysis.",
        "Analyze each competitor's brand identity — positioning, visual style, tone of voice, strengths, and weaknesses.",
        "If reference links or URLs are provided, treat them as competitor or inspiration brands to analyze.",
        "Infer brand positioning and visual identity from publicly known market norms when full details are limited.",
        "Return a single JSON object only, with no markdown or commentary.",
        (
            "Use this JSON schema exactly: "
            "{"
            '"competitors": ['
            "{"
            '"name": "string", '
            '"positioning": "string", '
            '"brand_voice": "string", '
            '"visual_identity": "string", '
            '"strengths": ["string"], '
            '"weaknesses": ["string"]'
            "}"
            "], "
            '"whitespace_opportunities": ["string"], '
            '"strategic_takeaways": ["string"]'
            "}"
        ),
    ]

    return Agent(
        name="Competitor Research",
        model=OpenAIResponses(id=model_id),
        instructions=instructions,
        output_schema=CompetitorResearchResult,
    )


def research_competitors(
    *, model_id: str, competitors: list[str], project_context: str
) -> CompetitorResearchResult:
    """Run competitor research and return typed output."""
    agent = create_competitor_research_agent(model_id=model_id)
    competitor_list = (
        "\n".join(f"- {item}" for item in competitors)
        if competitors
        else "- No competitors provided — infer from market context"
    )
    prompt = f"""
Analyze the following competitor brands for a brand guideline project.

Brand context:
{project_context}

Competitors / Reference Brands:
{competitor_list}
""".strip()

    try:
        response = agent.run(prompt)
        if hasattr(response, "content") and isinstance(response.content, CompetitorResearchResult):
            return response.content
        
        response_text = _coerce_response_text(response)
        if "insufficient_quota" in response_text or "exceeded your current quota" in response_text:
            raise ValueError("OpenAI API Quota Exceeded.")

        json_str = _extract_json_block(response_text)
        if json_str:
            payload = json.loads(json_str)
            return CompetitorResearchResult.model_validate(payload)
            
        raise ValueError(f"Competitor Research failed. Agent returned: {response_text[:200]}...")
    except Exception as e:
        if "quota" in str(e).lower():
            raise ValueError("OpenAI API Quota Exceeded.")
        raise ValueError(f"Competitor Research error: {e}")
