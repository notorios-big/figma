"""
CarouselSpec schema definition with Pydantic validators.
Robust data contract for Figma Carousel Engine.
"""

from datetime import datetime
from enum import Enum
from typing import Optional
from uuid import uuid4

from pydantic import BaseModel, Field, field_validator, model_validator


class Brand(str, Enum):
    NOTORIOS = "notorios"
    LEJUSTE = "lejuste"


class EditorType(str, Enum):
    BUZZ = "buzz"
    DESIGN = "design"
    AUTO = "auto"


class Goal(str, Enum):
    VIRAL = "viral"
    EDUCATIONAL = "educational"
    CONTROVERSIAL_VERIFIED = "controversial_verified"
    PROMOTIONAL = "promotional"
    STORYTELLING = "storytelling"


class Slide(BaseModel):
    """Individual slide in the carousel."""

    index: int = Field(..., ge=0, description="Slide position (0-indexed)")
    headline: str = Field(..., max_length=60, description="Main headline text")
    body: str = Field(..., max_length=300, description="Body text content")
    note: Optional[str] = Field(None, max_length=200, description="Note for designer")
    image_prompt: Optional[str] = Field(None, max_length=500, description="AI image generation prompt")

    @field_validator("headline")
    @classmethod
    def validate_headline_length(cls, v: str) -> str:
        if len(v.strip()) == 0:
            raise ValueError("Headline cannot be empty")
        if len(v) > 60:
            raise ValueError(f"Headline must be <= 60 chars, got {len(v)}")
        return v.strip()

    @field_validator("body")
    @classmethod
    def validate_body_length(cls, v: str) -> str:
        if len(v.strip()) == 0:
            raise ValueError("Body cannot be empty")
        if len(v) > 300:
            raise ValueError(f"Body must be <= 300 chars, got {len(v)}")
        return v.strip()


class TemplateBindings(BaseModel):
    """Node name bindings for Figma template."""

    headline_node_name: str = Field(default="txt_headline", description="Name of headline text node")
    body_node_name: str = Field(default="txt_body", description="Name of body text node")
    image_node_name: Optional[str] = Field(default="img_main", description="Name of image node (optional)")
    slide_root_name: str = Field(default="slide", description="Name of slide root frame/component")


class TemplateConfig(BaseModel):
    """Configuration for finding and using Figma template."""

    file_key: Optional[str] = Field(None, description="Figma file key (optional)")
    page_name: str = Field(default="TEMPLATES", description="Page containing templates")
    component_key: Optional[str] = Field(None, description="Published component key (preferred)")
    template_node_name: Optional[str] = Field(default="SlideTemplate", description="Local frame name to duplicate")
    bindings: TemplateBindings = Field(default_factory=TemplateBindings)

    @model_validator(mode="after")
    def validate_template_source(self):
        """Ensure at least one template source is specified."""
        if not self.component_key and not self.template_node_name:
            raise ValueError("Must specify either component_key or template_node_name")
        return self


class RenderConfig(BaseModel):
    """Render configuration for carousel slides."""

    width: int = Field(default=1080, ge=100, le=4096)
    height: int = Field(default=1350, ge=100, le=4096)
    safe_margin: int = Field(default=96, ge=0, le=200)
    slides_per_carousel: int = Field(default=10, ge=1, le=20)


class CarouselSpec(BaseModel):
    """
    Complete specification for generating an Instagram carousel in Figma.
    This is the main data contract between the content engine and Figma plugin.
    """

    id: str = Field(default_factory=lambda: str(uuid4()), description="Unique spec identifier")
    version: str = Field(default="1.0.0", description="Schema version")
    created_at: datetime = Field(default_factory=datetime.utcnow)

    # Brand and editor
    brand: Brand
    editor: EditorType = Field(default=EditorType.AUTO)

    # Content metadata
    topic: str = Field(..., min_length=3, max_length=200)
    goal: Goal

    # Slides content
    slides: list[Slide] = Field(..., min_length=1, max_length=20)

    # Caption and engagement
    caption: str = Field(..., min_length=10, max_length=2200)
    cta: str = Field(..., min_length=3, max_length=150, description="Single call-to-action")
    hashtags: list[str] = Field(default_factory=list, max_length=30)

    # Template configuration
    template: TemplateConfig = Field(default_factory=TemplateConfig)
    render: RenderConfig = Field(default_factory=RenderConfig)

    @field_validator("cta")
    @classmethod
    def validate_single_cta(cls, v: str) -> str:
        """Ensure CTA is a single, clear call-to-action."""
        if not v.strip():
            raise ValueError("CTA cannot be empty")
        # Check for multiple CTAs (simple heuristic)
        cta_indicators = ["y también", "además", " | ", " - "]
        for indicator in cta_indicators:
            if indicator.lower() in v.lower():
                raise ValueError(f"CTA should be single action, found potential multiple CTAs: '{indicator}'")
        return v.strip()

    @field_validator("hashtags")
    @classmethod
    def validate_hashtags(cls, v: list[str]) -> list[str]:
        """Validate and clean hashtags."""
        cleaned = []
        for tag in v:
            tag = tag.strip()
            if not tag.startswith("#"):
                tag = f"#{tag}"
            # Remove spaces within hashtag
            tag = tag.replace(" ", "")
            if len(tag) > 1:  # More than just #
                cleaned.append(tag)
        return cleaned[:30]  # Instagram limit

    @field_validator("slides")
    @classmethod
    def validate_slides_order(cls, v: list[Slide]) -> list[Slide]:
        """Ensure slides are properly indexed."""
        for i, slide in enumerate(v):
            if slide.index != i:
                slide.index = i
        return v

    @model_validator(mode="after")
    def validate_brand_consistency(self):
        """Validate that brand-specific rules are followed."""
        # Brand determines which prompts/rules to use
        # This is validated at runtime by compliance server
        return self

    def to_json_safe(self) -> dict:
        """Convert to JSON-serializable dict."""
        return self.model_dump(mode="json")

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class ComplianceReport(BaseModel):
    """Report from compliance check."""

    passed: bool
    issues: list[str] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)
    rewritten_text: Optional[str] = None


class SpecStatus(str, Enum):
    CREATED = "created"
    PUBLISHED = "published"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class SpecState(BaseModel):
    """State tracking for a carousel spec."""

    spec_id: str
    status: SpecStatus = SpecStatus.CREATED
    figma_node_ids: list[str] = Field(default_factory=list)
    error_message: Optional[str] = None
    updated_at: datetime = Field(default_factory=datetime.utcnow)
