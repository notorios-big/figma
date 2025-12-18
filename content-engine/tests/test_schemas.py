"""
Tests for CarouselSpec schema validation.
"""

import pytest
from datetime import datetime
from pydantic import ValidationError

import sys
sys.path.insert(0, str(__file__).rsplit('/tests', 1)[0])

from apps.content_host.schemas import (
    CarouselSpec,
    Brand,
    Goal,
    EditorType,
    Slide,
    TemplateConfig,
    TemplateBindings,
    RenderConfig,
    ComplianceReport,
    SpecStatus,
    SpecState,
)


class TestSlide:
    """Tests for Slide model."""

    def test_valid_slide(self):
        slide = Slide(
            index=0,
            headline="This is a headline",
            body="This is the body text for the slide."
        )
        assert slide.index == 0
        assert slide.headline == "This is a headline"
        assert slide.body == "This is the body text for the slide."

    def test_slide_with_optional_fields(self):
        slide = Slide(
            index=1,
            headline="Headline",
            body="Body",
            note="Designer note here",
            image_prompt="A futuristic city"
        )
        assert slide.note == "Designer note here"
        assert slide.image_prompt == "A futuristic city"

    def test_headline_too_long(self):
        with pytest.raises(ValidationError) as exc_info:
            Slide(
                index=0,
                headline="A" * 70,  # Exceeds 60 chars
                body="Body text"
            )
        assert "Headline must be <= 60 chars" in str(exc_info.value)

    def test_empty_headline(self):
        with pytest.raises(ValidationError) as exc_info:
            Slide(
                index=0,
                headline="   ",  # Empty after strip
                body="Body text"
            )
        assert "Headline cannot be empty" in str(exc_info.value)

    def test_body_too_long(self):
        with pytest.raises(ValidationError) as exc_info:
            Slide(
                index=0,
                headline="Headline",
                body="A" * 350  # Exceeds 300 chars
            )
        assert "Body must be <= 300 chars" in str(exc_info.value)


class TestTemplateConfig:
    """Tests for TemplateConfig model."""

    def test_valid_with_template_node_name(self):
        config = TemplateConfig(template_node_name="SlideTemplate")
        assert config.template_node_name == "SlideTemplate"
        assert config.page_name == "TEMPLATES"

    def test_valid_with_component_key(self):
        config = TemplateConfig(component_key="abc123")
        assert config.component_key == "abc123"

    def test_must_have_template_source(self):
        with pytest.raises(ValidationError) as exc_info:
            TemplateConfig(
                template_node_name=None,
                component_key=None
            )
        assert "Must specify either component_key or template_node_name" in str(exc_info.value)


class TestCarouselSpec:
    """Tests for CarouselSpec model."""

    @pytest.fixture
    def valid_slides(self):
        return [
            Slide(index=0, headline="Hook slide", body="This is the hook"),
            Slide(index=1, headline="Content slide", body="Main content here"),
            Slide(index=2, headline="CTA slide", body="Call to action"),
        ]

    def test_valid_spec(self, valid_slides):
        spec = CarouselSpec(
            brand=Brand.NOTORIOS,
            topic="AI automation myths",
            goal=Goal.VIRAL,
            slides=valid_slides,
            caption="Check out these AI myths! #ai #automation",
            cta="Link in bio for more",
            hashtags=["#ai", "#automation", "#tech"]
        )
        assert spec.brand == Brand.NOTORIOS
        assert spec.topic == "AI automation myths"
        assert len(spec.slides) == 3
        assert spec.id is not None  # Auto-generated

    def test_spec_with_explicit_id(self, valid_slides):
        spec = CarouselSpec(
            id="custom-id-123",
            brand=Brand.LEJUSTE,
            topic="Perfume tips",
            goal=Goal.EDUCATIONAL,
            slides=valid_slides,
            caption="Learn about perfumes",
            cta="Visit our store"
        )
        assert spec.id == "custom-id-123"

    def test_cta_validation_single(self, valid_slides):
        # Valid single CTA
        spec = CarouselSpec(
            brand=Brand.NOTORIOS,
            topic="Topic",
            goal=Goal.VIRAL,
            slides=valid_slides,
            caption="Caption",
            cta="Visit our website"
        )
        assert spec.cta == "Visit our website"

    def test_cta_validation_multiple_rejected(self, valid_slides):
        # Multiple CTAs should be rejected
        with pytest.raises(ValidationError) as exc_info:
            CarouselSpec(
                brand=Brand.NOTORIOS,
                topic="Topic",
                goal=Goal.VIRAL,
                slides=valid_slides,
                caption="Caption",
                cta="Visit website y también suscríbete"
            )
        assert "CTA should be single action" in str(exc_info.value)

    def test_hashtags_cleanup(self, valid_slides):
        spec = CarouselSpec(
            brand=Brand.NOTORIOS,
            topic="Topic",
            goal=Goal.VIRAL,
            slides=valid_slides,
            caption="Caption",
            cta="CTA",
            hashtags=["ai", "#tech", "auto mation", "  spaces  "]
        )
        # Should add # and remove spaces
        assert "#ai" in spec.hashtags
        assert "#tech" in spec.hashtags
        assert "#automation" in spec.hashtags
        assert "#spaces" in spec.hashtags

    def test_slides_reindexing(self):
        slides = [
            Slide(index=5, headline="First", body="Body 1"),
            Slide(index=10, headline="Second", body="Body 2"),
        ]
        spec = CarouselSpec(
            brand=Brand.NOTORIOS,
            topic="Topic",
            goal=Goal.VIRAL,
            slides=slides,
            caption="Caption",
            cta="CTA"
        )
        # Slides should be reindexed to 0, 1
        assert spec.slides[0].index == 0
        assert spec.slides[1].index == 1

    def test_minimum_one_slide(self):
        with pytest.raises(ValidationError):
            CarouselSpec(
                brand=Brand.NOTORIOS,
                topic="Topic",
                goal=Goal.VIRAL,
                slides=[],  # Empty
                caption="Caption",
                cta="CTA"
            )

    def test_to_json_safe(self, valid_slides):
        spec = CarouselSpec(
            brand=Brand.NOTORIOS,
            topic="Topic",
            goal=Goal.VIRAL,
            slides=valid_slides,
            caption="Caption",
            cta="CTA"
        )
        json_dict = spec.to_json_safe()
        assert isinstance(json_dict, dict)
        assert json_dict["brand"] == "notorios"
        assert json_dict["goal"] == "viral"
        assert "created_at" in json_dict


class TestComplianceReport:
    """Tests for ComplianceReport model."""

    def test_passed_report(self):
        report = ComplianceReport(passed=True)
        assert report.passed is True
        assert report.issues == []
        assert report.suggestions == []

    def test_failed_report(self):
        report = ComplianceReport(
            passed=False,
            issues=["Found prohibited claim"],
            suggestions=["Use alternative wording"]
        )
        assert report.passed is False
        assert len(report.issues) == 1
        assert len(report.suggestions) == 1


class TestSpecState:
    """Tests for SpecState model."""

    def test_initial_state(self):
        state = SpecState(spec_id="abc123")
        assert state.spec_id == "abc123"
        assert state.status == SpecStatus.CREATED
        assert state.figma_node_ids == []
        assert state.error_message is None

    def test_completed_state(self):
        state = SpecState(
            spec_id="abc123",
            status=SpecStatus.COMPLETED,
            figma_node_ids=["node1", "node2"]
        )
        assert state.status == SpecStatus.COMPLETED
        assert len(state.figma_node_ids) == 2

    def test_failed_state(self):
        state = SpecState(
            spec_id="abc123",
            status=SpecStatus.FAILED,
            error_message="Template not found"
        )
        assert state.status == SpecStatus.FAILED
        assert state.error_message == "Template not found"
