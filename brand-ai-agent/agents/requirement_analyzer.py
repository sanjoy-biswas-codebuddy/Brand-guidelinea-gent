"""Brand Discovery agent — extracts a structured brand brief from user inputs."""

from __future__ import annotations

import json
import re
from typing import Any

from agno.agent import Agent
from agno.models.openai import OpenAIResponses
from pydantic import BaseModel, Field


class BrandBrief(BaseModel):
    """Structured brand brief extracted from user-provided context."""

    brand_name: str = Field(description="Name of the brand.")
    business_goal: str = Field(description="Primary business or brand goal.")
    target_audience: list[str] = Field(description="Key audience segments.")
    brand_promise: str = Field(description="Core promise or value proposition.")
    key_offerings: list[str] = Field(description="Main products, services, or experiences.")
    constraints: list[str] = Field(description="Budget, timeline, or brand constraints.")
    success_metrics: list[str] = Field(description="How brand success will be measured.")
    additional_notes: list[str] = Field(description="Any other relevant brand notes.")


def _extract_json_block(raw_text: str) -> str:
    """Extract JSON content from plain text or fenced markdown."""
    fenced_match = re.search(r"```json\s*(\{.*?\})\s*```", raw_text, re.DOTALL)
    if fenced_match:
        return fenced_match.group(1)

    object_match = re.search(r"(\{.*\})", raw_text, re.DOTALL)
    if object_match:
        return object_match.group(1)

    return ""


def _coerce_response_text(response: Any) -> str:
    """Handle minor differences in Agno response objects across versions."""
    if isinstance(response, str):
        return response

    for attribute in ("content", "output", "response", "text"):
        value = getattr(response, attribute, None)
        if isinstance(value, str) and value.strip():
            return value

    if hasattr(response, "messages"):
        messages = getattr(response, "messages")
        if messages:
            last_message = messages[-1]
            content = getattr(last_message, "content", None)
            if isinstance(content, str) and content.strip():
                return content

    return str(response)


def create_brand_discovery_agent(model_id: str) -> Agent:
    """Create the brand discovery agent."""
    instructions = [
        "You are a senior brand strategist and discovery analyst.",
        "Review the brand information, uploaded reference material, and any additional context provided by the user.",
        (
            "If the user uploaded an existing brand guideline PDF or provided reference websites, "
            "treat them as strong visual and strategic inspiration — extract the brand essence, "
            "tone, visual direction (colours, fonts, layout feel), and positioning from them. "
            "Capture any visual cues (e.g. 'warm earth tones', 'modern sans-serif fonts') "
            "in the additional_notes field so downstream agents can use them."
        ),
        "Return a single JSON object only, with no markdown or extra commentary.",
        "Keep every field concise, practical, and brand-strategy friendly.",
        (
            "Use this JSON schema exactly: "
            "{"
            '"brand_name": "string", '
            '"business_goal": "string", '
            '"target_audience": ["string"], '
            '"brand_promise": "string", '
            '"key_offerings": ["string"], '
            '"constraints": ["string"], '
            '"success_metrics": ["string"], '
            '"additional_notes": ["string"]'
            "}"
        ),
    ]

    return Agent(
        name="Brand Discovery",
        model=OpenAIResponses(id=model_id),
        instructions=instructions,
        output_schema=BrandBrief,
    )


def analyze_brand(
    *,
    model_id: str,
    brand_context: str,
    reference_material: str,
    additional_notes: str,
) -> BrandBrief:
    """Run the brand discovery agent and return a typed brief."""
    agent = create_brand_discovery_agent(model_id=model_id)

    parts = [
        "Analyze the following brand information and generate a structured brand brief.",
        "",
        "Brand Context:",
        brand_context,
    ]
    if reference_material.strip():
        parts += [
            "",
            "Reference Material (from uploaded brand guideline or documents):",
            reference_material,
        ]
    if additional_notes.strip():
        parts += [
            "",
            "Additional Notes:",
            additional_notes,
        ]

    prompt = "\n".join(parts).strip()

    try:
        response = agent.run(prompt)
        
        # If Agno returned a parsed object directly
        if hasattr(response, "content") and isinstance(response.content, BrandBrief):
            return response.content
        
        # Fallback for manual parsing if something went wrong but text exists
        response_text = _coerce_response_text(response)
        
        # Check for quota errors in text
        if "insufficient_quota" in response_text or "exceeded your current quota" in response_text:
            raise ValueError("OpenAI API Quota Exceeded. Please check your billing/limits.")

        json_str = _extract_json_block(response_text)
        if json_str:
            payload = json.loads(json_str)
            return BrandBrief.model_validate(payload)
            
        raise ValueError(f"Brand Discovery failed. Agent returned: {response_text[:200]}...")
        
    except Exception as e:
        if "quota" in str(e).lower():
            raise ValueError("OpenAI API Quota Exceeded. Check your OpenAI account billing.")
        raise ValueError(f"Brand Discovery error: {e}")
