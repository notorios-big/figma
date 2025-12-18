"""
Content generation pipeline for carousel creation.
Orchestrates MCP servers and LLM to generate CarouselSpecs.
"""

import json
from pathlib import Path
from typing import Optional
from uuid import uuid4

from .llm_provider import LLMProvider
from .mcp_client import MCPClient
from .schemas import (
    Brand,
    CarouselSpec,
    ComplianceReport,
    Goal,
    RenderConfig,
    Slide,
    TemplateBindings,
    TemplateConfig,
)
from .storage import SpecStorage


class CarouselPipeline:
    """
    Main pipeline for generating carousel specs.
    Coordinates brand context, research, LLM generation, and compliance.
    """

    def __init__(
        self,
        llm: LLMProvider,
        mcp_client: MCPClient,
        storage: SpecStorage,
        prompts_dir: Path = Path("prompts")
    ):
        self.llm = llm
        self.mcp = mcp_client
        self.storage = storage
        self.prompts_dir = prompts_dir

    def _load_prompt(self, brand: str, prompt_name: str) -> str:
        """Load a prompt template for a brand."""
        prompt_path = self.prompts_dir / brand / f"{prompt_name}.md"
        if not prompt_path.exists():
            # Fallback to default
            prompt_path = self.prompts_dir / "default" / f"{prompt_name}.md"
        if prompt_path.exists():
            return prompt_path.read_text(encoding="utf-8")
        return ""

    async def generate(
        self,
        brand: Brand,
        topic: str,
        goal: Goal,
        num_slides: int = 7,
        variants: int = 1
    ) -> list[CarouselSpec]:
        """
        Generate carousel spec(s) for a topic.

        Args:
            brand: Target brand
            topic: Content topic
            goal: Content goal (viral, educational, etc.)
            num_slides: Number of slides (default 7)
            variants: Number of variants to generate

        Returns:
            List of generated CarouselSpecs
        """
        specs = []

        # Step 1: Load brand context
        brand_context = await self.mcp.get_brand_context(brand.value)

        # Step 2: Get performance patterns
        patterns = await self.mcp.get_top_patterns(brand.value)
        best_hooks = await self.mcp.get_best_hooks(brand.value)

        # Step 3: Generate angles and hooks
        angles = await self.mcp.get_angle_bank(brand.value, topic)
        hooks = []
        if angles:
            hooks = await self.mcp.get_hook_variants(brand.value, angles[0].get("angle", topic))

        # Step 4: Load prompts
        system_prompt = self._load_prompt(brand.value, "system")
        carousel_prompt = self._load_prompt(brand.value, "carousel")
        hooks_prompt = self._load_prompt(brand.value, "hooks")

        # Step 5: Generate variants
        for i in range(variants):
            spec = await self._generate_single(
                brand=brand,
                topic=topic,
                goal=goal,
                num_slides=num_slides,
                brand_context=brand_context,
                patterns=patterns,
                best_hooks=best_hooks,
                angles=angles,
                hooks=hooks,
                system_prompt=system_prompt,
                carousel_prompt=carousel_prompt,
                variant_index=i
            )

            # Step 6: Compliance check
            spec = await self._ensure_compliance(spec, brand)

            # Step 7: Save and publish
            self.storage.save(spec)
            await self.mcp.publish_spec(spec.to_json_safe())

            specs.append(spec)

        return specs

    async def _generate_single(
        self,
        brand: Brand,
        topic: str,
        goal: Goal,
        num_slides: int,
        brand_context: dict,
        patterns: list,
        best_hooks: list,
        angles: list,
        hooks: list,
        system_prompt: str,
        carousel_prompt: str,
        variant_index: int
    ) -> CarouselSpec:
        """Generate a single carousel spec."""

        # Build generation prompt
        generation_prompt = f"""
{carousel_prompt}

## Brand Context
{json.dumps(brand_context, indent=2, ensure_ascii=False)}

## Top Performing Patterns
{json.dumps(patterns[:5], indent=2, ensure_ascii=False)}

## Best Hooks
{json.dumps(best_hooks[:5], indent=2, ensure_ascii=False)}

## Available Angles
{json.dumps(angles[:3], indent=2, ensure_ascii=False)}

## Hook Variants
{json.dumps(hooks[:5], indent=2, ensure_ascii=False)}

## Task
Create a {goal.value} carousel about: {topic}
Number of slides: {num_slides}
Variant: {variant_index + 1}

Generate the carousel content as JSON with this structure:
{{
    "slides": [
        {{"headline": "...", "body": "...", "note": "..."}}
    ],
    "caption": "...",
    "cta": "...",
    "hashtags": ["tag1", "tag2", ...]
}}
"""

        # Generate with LLM
        result = await self.llm.generate_structured(
            prompt=generation_prompt,
            schema={
                "type": "object",
                "properties": {
                    "slides": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "headline": {"type": "string"},
                                "body": {"type": "string"},
                                "note": {"type": "string"}
                            },
                            "required": ["headline", "body"]
                        }
                    },
                    "caption": {"type": "string"},
                    "cta": {"type": "string"},
                    "hashtags": {"type": "array", "items": {"type": "string"}}
                },
                "required": ["slides", "caption", "cta", "hashtags"]
            },
            system_prompt=system_prompt,
            temperature=0.7 + (variant_index * 0.1)  # More creative for later variants
        )

        # Build slides
        slides = []
        for idx, slide_data in enumerate(result.get("slides", [])):
            slides.append(Slide(
                index=idx,
                headline=slide_data.get("headline", "")[:60],
                body=slide_data.get("body", "")[:300],
                note=slide_data.get("note"),
                image_prompt=slide_data.get("image_prompt")
            ))

        # Create spec
        spec = CarouselSpec(
            id=str(uuid4()),
            brand=brand,
            topic=topic,
            goal=goal,
            slides=slides,
            caption=result.get("caption", "")[:2200],
            cta=result.get("cta", "More info in bio")[:150],
            hashtags=result.get("hashtags", []),
            template=TemplateConfig(
                page_name="TEMPLATES",
                template_node_name="SlideTemplate",
                bindings=TemplateBindings()
            ),
            render=RenderConfig()
        )

        return spec

    async def _ensure_compliance(self, spec: CarouselSpec, brand: Brand) -> CarouselSpec:
        """Check compliance and rewrite if needed."""

        # Check full spec compliance
        report = await self.mcp.check_spec_compliance(brand.value, spec.to_json_safe())

        if report.get("passed", True):
            return spec

        # Rewrite non-compliant content
        issues = report.get("issues", [])

        # Rewrite slides that have issues
        new_slides = []
        for slide in spec.slides:
            full_text = f"{slide.headline} {slide.body}"
            slide_report = await self.mcp.check_claims(brand.value, full_text)

            if not slide_report.get("passed", True):
                # Rewrite headline
                new_headline = await self.mcp.rewrite_safe(brand.value, slide.headline)
                new_body = await self.mcp.rewrite_safe(brand.value, slide.body)
                new_slides.append(Slide(
                    index=slide.index,
                    headline=new_headline[:60],
                    body=new_body[:300],
                    note=slide.note,
                    image_prompt=slide.image_prompt
                ))
            else:
                new_slides.append(slide)

        # Rewrite caption if needed
        caption_report = await self.mcp.check_claims(brand.value, spec.caption)
        new_caption = spec.caption
        if not caption_report.get("passed", True):
            new_caption = await self.mcp.rewrite_safe(brand.value, spec.caption)

        # Create new compliant spec
        return CarouselSpec(
            id=spec.id,
            brand=spec.brand,
            topic=spec.topic,
            goal=spec.goal,
            slides=new_slides,
            caption=new_caption[:2200],
            cta=spec.cta,
            hashtags=spec.hashtags,
            template=spec.template,
            render=spec.render
        )

    async def regenerate_slide(
        self,
        spec_id: str,
        slide_index: int,
        instruction: Optional[str] = None
    ) -> CarouselSpec:
        """Regenerate a specific slide in an existing spec."""
        spec = self.storage.get(spec_id)
        if not spec:
            raise ValueError(f"Spec not found: {spec_id}")

        brand_context = await self.mcp.get_brand_context(spec.brand.value)
        system_prompt = self._load_prompt(spec.brand.value, "system")

        # Generate new slide
        prompt = f"""
Regenerate slide {slide_index + 1} for this carousel about: {spec.topic}

Current slide:
Headline: {spec.slides[slide_index].headline}
Body: {spec.slides[slide_index].body}

Brand context:
{json.dumps(brand_context, indent=2, ensure_ascii=False)}

{f"Additional instruction: {instruction}" if instruction else ""}

Generate a new version as JSON:
{{"headline": "...", "body": "...", "note": "..."}}
"""

        result = await self.llm.generate_structured(
            prompt=prompt,
            schema={
                "type": "object",
                "properties": {
                    "headline": {"type": "string"},
                    "body": {"type": "string"},
                    "note": {"type": "string"}
                },
                "required": ["headline", "body"]
            },
            system_prompt=system_prompt
        )

        # Update slide
        new_slide = Slide(
            index=slide_index,
            headline=result.get("headline", "")[:60],
            body=result.get("body", "")[:300],
            note=result.get("note")
        )

        spec.slides[slide_index] = new_slide

        # Save updated spec
        self.storage.save(spec)

        return spec
