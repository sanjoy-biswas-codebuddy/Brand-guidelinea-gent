"""Structured brand guideline JSON — 10-section toolkit (API + PDF)."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field


class InputMode(StrEnum):
    WEBSITE = "website"
    DOCUMENT = "document"


class CoverSection(BaseModel):
    brand_name: str = ""
    tagline: str = ""
    """Text logo concept, image URL, or data-URI if logo file uploaded."""
    logo: str = ""
    short_description: str = ""


class OverviewSection(BaseModel):
    short_description: str = ""
    mission: str = ""
    vision: str = ""
    values: list[str] = Field(default_factory=list)


class AudienceSection(BaseModel):
    summary: str = ""
    """Short persona lines e.g. Leaders, Manual teams."""
    segments: list[str] = Field(default_factory=list)


class GoalsSection(BaseModel):
    items: list[str] = Field(default_factory=list)


class LogoUsageSection(BaseModel):
    primary: str = ""
    variations: list[str] = Field(default_factory=list)
    spacing_rules: str = ""
    background_usage: str = ""


class ColorEntry(BaseModel):
    name: str = ""
    hex: str = ""
    rgb: str = ""
    usage: str = ""


class ColorsSection(BaseModel):
    primary: list[ColorEntry] = Field(default_factory=list)
    secondary: list[ColorEntry] = Field(default_factory=list)


class TypographySection(BaseModel):
    heading_font: str = ""
    body_font: str = ""
    style_direction: str = ""
    hierarchy: list[str] = Field(default_factory=list)


class UISection(BaseModel):
    button_style: str = ""
    card_style: str = ""
    layout_feel: str = ""
    notes: list[str] = Field(default_factory=list)


class ImagerySection(BaseModel):
    style: str = ""
    icon_style: str = ""
    ui_patterns: list[str] = Field(default_factory=list)


class ToneSection(BaseModel):
    type: str = ""
    examples: list[str] = Field(default_factory=list)


class BrandGuidelineStructured(BaseModel):
    """Full brand toolkit — matches designer PDF sections."""

    cover: CoverSection = Field(default_factory=CoverSection)
    overview: OverviewSection = Field(default_factory=OverviewSection)
    audience: AudienceSection = Field(default_factory=AudienceSection)
    goals: GoalsSection = Field(default_factory=GoalsSection)
    logo_usage: LogoUsageSection = Field(default_factory=LogoUsageSection)
    colors: ColorsSection = Field(default_factory=ColorsSection)
    typography: TypographySection = Field(default_factory=TypographySection)
    ui: UISection = Field(default_factory=UISection)
    imagery: ImagerySection = Field(default_factory=ImagerySection)
    tone: ToneSection = Field(default_factory=ToneSection)

    model_config = {"extra": "ignore"}


class PipelineStep(StrEnum):
    INPUT_ANALYZER = "input_analyzer"
    DATA_EXTRACTION = "data_extraction"
    BRAND_INTELLIGENCE = "brand_intelligence"
    DESIGN_SYSTEM = "design_system"
    CONTENT_STRUCTURING = "content_structuring"
    PDF_GENERATION = "pdf_generation"
