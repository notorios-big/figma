"""
LLM Provider interface supporting OpenAI and dummy mode for testing.
"""

import json
import os
from abc import ABC, abstractmethod
from typing import Any, Optional

import httpx


class LLMProvider(ABC):
    """Abstract base class for LLM providers."""

    @abstractmethod
    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2000,
        json_mode: bool = False
    ) -> str:
        """Generate text completion."""
        pass

    @abstractmethod
    async def generate_structured(
        self,
        prompt: str,
        schema: dict,
        system_prompt: Optional[str] = None,
        temperature: float = 0.5
    ) -> dict:
        """Generate structured output matching schema."""
        pass


class OpenAIProvider(LLMProvider):
    """OpenAI API provider."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "gpt-4o",
        base_url: str = "https://api.openai.com/v1"
    ):
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        if not self.api_key:
            raise ValueError("OpenAI API key required. Set OPENAI_API_KEY env var.")
        self.model = model
        self.base_url = base_url
        self.client = httpx.AsyncClient(
            base_url=base_url,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            },
            timeout=60.0
        )

    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2000,
        json_mode: bool = False
    ) -> str:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens
        }

        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        response = await self.client.post("/chat/completions", json=payload)
        response.raise_for_status()
        data = response.json()
        return data["choices"][0]["message"]["content"]

    async def generate_structured(
        self,
        prompt: str,
        schema: dict,
        system_prompt: Optional[str] = None,
        temperature: float = 0.5
    ) -> dict:
        schema_prompt = f"""
You must respond with valid JSON that matches this schema:
{json.dumps(schema, indent=2)}

Important: Your response must be ONLY valid JSON, no markdown or explanation.
"""
        full_system = f"{system_prompt}\n\n{schema_prompt}" if system_prompt else schema_prompt

        response = await self.generate(
            prompt=prompt,
            system_prompt=full_system,
            temperature=temperature,
            json_mode=True
        )

        return json.loads(response)

    async def close(self):
        await self.client.aclose()


class DummyProvider(LLMProvider):
    """
    Dummy LLM provider for testing.
    Returns predictable outputs based on the prompt.
    """

    def __init__(self, delay: float = 0.1):
        self.delay = delay
        self._call_count = 0

    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2000,
        json_mode: bool = False
    ) -> str:
        import asyncio
        await asyncio.sleep(self.delay)
        self._call_count += 1

        if json_mode:
            return json.dumps({
                "response": f"Dummy response #{self._call_count}",
                "prompt_preview": prompt[:100]
            })

        return f"[DUMMY] Response to: {prompt[:100]}..."

    async def generate_structured(
        self,
        prompt: str,
        schema: dict,
        system_prompt: Optional[str] = None,
        temperature: float = 0.5
    ) -> dict:
        import asyncio
        await asyncio.sleep(self.delay)
        self._call_count += 1

        # Generate dummy data based on schema
        return self._generate_from_schema(schema)

    def _generate_from_schema(self, schema: dict) -> Any:
        """Generate dummy data from JSON schema."""
        schema_type = schema.get("type", "string")

        if schema_type == "object":
            result = {}
            properties = schema.get("properties", {})
            for key, prop_schema in properties.items():
                result[key] = self._generate_from_schema(prop_schema)
            return result

        elif schema_type == "array":
            items_schema = schema.get("items", {"type": "string"})
            return [self._generate_from_schema(items_schema) for _ in range(3)]

        elif schema_type == "string":
            return f"dummy_{self._call_count}"

        elif schema_type == "number" or schema_type == "integer":
            return self._call_count

        elif schema_type == "boolean":
            return True

        return None


class AnthropicProvider(LLMProvider):
    """Anthropic Claude API provider."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "claude-sonnet-4-20250514"
    ):
        self.api_key = api_key or os.getenv("ANTHROPIC_API_KEY")
        if not self.api_key:
            raise ValueError("Anthropic API key required. Set ANTHROPIC_API_KEY env var.")
        self.model = model
        self.client = httpx.AsyncClient(
            base_url="https://api.anthropic.com",
            headers={
                "x-api-key": self.api_key,
                "Content-Type": "application/json",
                "anthropic-version": "2023-06-01"
            },
            timeout=60.0
        )

    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2000,
        json_mode: bool = False
    ) -> str:
        payload = {
            "model": self.model,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": [{"role": "user", "content": prompt}]
        }

        if system_prompt:
            payload["system"] = system_prompt

        response = await self.client.post("/v1/messages", json=payload)
        response.raise_for_status()
        data = response.json()
        return data["content"][0]["text"]

    async def generate_structured(
        self,
        prompt: str,
        schema: dict,
        system_prompt: Optional[str] = None,
        temperature: float = 0.5
    ) -> dict:
        schema_prompt = f"""
Respond with valid JSON matching this schema:
{json.dumps(schema, indent=2)}

Your response must be ONLY valid JSON, no markdown code blocks.
"""
        full_system = f"{system_prompt}\n\n{schema_prompt}" if system_prompt else schema_prompt

        response = await self.generate(
            prompt=prompt,
            system_prompt=full_system,
            temperature=temperature
        )

        # Clean response if wrapped in markdown
        response = response.strip()
        if response.startswith("```"):
            lines = response.split("\n")
            response = "\n".join(lines[1:-1])

        return json.loads(response)

    async def close(self):
        await self.client.aclose()


def get_llm_provider(provider_type: Optional[str] = None) -> LLMProvider:
    """
    Factory function to get LLM provider.

    Args:
        provider_type: One of 'openai', 'anthropic', 'dummy'.
                      If None, uses LLM_PROVIDER env var or defaults to 'openai'.
    """
    provider_type = provider_type or os.getenv("LLM_PROVIDER", "openai")

    if provider_type == "dummy":
        return DummyProvider()
    elif provider_type == "anthropic":
        return AnthropicProvider()
    elif provider_type == "openai":
        return OpenAIProvider()
    else:
        raise ValueError(f"Unknown provider type: {provider_type}")
