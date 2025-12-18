"""
MCP Client for connecting to MCP servers.
Provides typed interfaces to brand, compliance, performance, research, and figma bridge servers.
"""

import json
from typing import Any, Optional

import httpx


class MCPClientError(Exception):
    """Error communicating with MCP server."""
    pass


class MCPClient:
    """
    Client for communicating with MCP servers.
    Uses HTTP transport for simplicity (servers expose REST endpoints).
    """

    def __init__(
        self,
        brand_server_url: str = "http://127.0.0.1:7331",
        compliance_server_url: str = "http://127.0.0.1:7332",
        performance_server_url: str = "http://127.0.0.1:7333",
        research_server_url: str = "http://127.0.0.1:7334",
        figma_bridge_url: str = "http://127.0.0.1:7337",
        timeout: float = 30.0
    ):
        self.servers = {
            "brand": brand_server_url,
            "compliance": compliance_server_url,
            "performance": performance_server_url,
            "research": research_server_url,
            "figma_bridge": figma_bridge_url
        }
        self.timeout = timeout
        self._client: Optional[httpx.AsyncClient] = None

    async def __aenter__(self):
        self._client = httpx.AsyncClient(timeout=self.timeout)
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self._client:
            await self._client.aclose()

    async def _call_tool(self, server: str, tool: str, params: dict) -> Any:
        """Call a tool on an MCP server."""
        if not self._client:
            raise MCPClientError("Client not initialized. Use async context manager.")

        url = f"{self.servers[server]}/tools/{tool}"
        try:
            response = await self._client.post(url, json=params)
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as e:
            raise MCPClientError(f"HTTP error calling {tool}: {e}")
        except httpx.RequestError as e:
            raise MCPClientError(f"Request error calling {tool}: {e}")

    async def _get_resource(self, server: str, resource_uri: str) -> Any:
        """Get a resource from an MCP server."""
        if not self._client:
            raise MCPClientError("Client not initialized. Use async context manager.")

        url = f"{self.servers[server]}/resources"
        try:
            response = await self._client.get(url, params={"uri": resource_uri})
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as e:
            raise MCPClientError(f"HTTP error getting resource: {e}")
        except httpx.RequestError as e:
            raise MCPClientError(f"Request error getting resource: {e}")

    # Brand Server Methods
    async def get_brand_context(self, brand: str) -> dict:
        """Get full brand context."""
        return await self._call_tool("brand", "get_brand_context", {"brand": brand})

    async def get_brand_brief(self, brand: str) -> dict:
        """Get brand brief resource."""
        return await self._get_resource("brand", f"brand://{brand}/brief")

    # Compliance Server Methods
    async def check_claims(self, brand: str, text: str) -> dict:
        """Check text for compliance issues."""
        return await self._call_tool("compliance", "check_claims", {
            "brand": brand,
            "text": text
        })

    async def check_spec_compliance(self, brand: str, spec: dict) -> dict:
        """Check full carousel spec for compliance."""
        return await self._call_tool("compliance", "check_spec", {
            "brand": brand,
            "spec": spec
        })

    async def rewrite_safe(self, brand: str, text: str) -> str:
        """Rewrite text to be compliant."""
        result = await self._call_tool("compliance", "rewrite_safe", {
            "brand": brand,
            "text": text
        })
        return result.get("text", text)

    # Performance Server Methods
    async def get_top_patterns(self, brand: str, window: str = "30d") -> list:
        """Get top performing content patterns."""
        return await self._call_tool("performance", "top_patterns", {
            "brand": brand,
            "window": window
        })

    async def get_best_hooks(self, brand: str) -> list:
        """Get best performing hooks."""
        return await self._call_tool("performance", "best_hooks", {"brand": brand})

    # Research Server Methods
    async def get_angle_bank(self, brand: str, topic: str) -> list:
        """Get content angles for a topic."""
        return await self._call_tool("research", "angle_bank", {
            "brand": brand,
            "topic": topic
        })

    async def get_hook_variants(self, brand: str, angle: str) -> list:
        """Get hook variants for an angle."""
        return await self._call_tool("research", "hook_variants", {
            "brand": brand,
            "angle": angle
        })

    # Figma Bridge Methods
    async def publish_spec(self, spec: dict) -> dict:
        """Publish spec to Figma bridge."""
        if not self._client:
            raise MCPClientError("Client not initialized. Use async context manager.")

        url = f"{self.servers['figma_bridge']}/spec"
        try:
            response = await self._client.post(url, json=spec)
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as e:
            raise MCPClientError(f"HTTP error publishing spec: {e}")
        except httpx.RequestError as e:
            raise MCPClientError(f"Request error publishing spec: {e}")

    async def get_spec(self, spec_id: str) -> dict:
        """Get spec from Figma bridge."""
        if not self._client:
            raise MCPClientError("Client not initialized. Use async context manager.")

        url = f"{self.servers['figma_bridge']}/spec/{spec_id}"
        try:
            response = await self._client.get(url)
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as e:
            raise MCPClientError(f"HTTP error getting spec: {e}")

    async def get_latest_spec(self, brand: Optional[str] = None) -> dict:
        """Get latest spec from Figma bridge."""
        if not self._client:
            raise MCPClientError("Client not initialized. Use async context manager.")

        url = f"{self.servers['figma_bridge']}/spec/latest"
        params = {"brand": brand} if brand else {}
        try:
            response = await self._client.get(url, params=params)
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as e:
            raise MCPClientError(f"HTTP error getting latest spec: {e}")

    async def update_status(self, spec_id: str, status: str, figma_node_ids: Optional[list] = None, error: Optional[str] = None):
        """Update spec status (from Figma plugin)."""
        if not self._client:
            raise MCPClientError("Client not initialized. Use async context manager.")

        url = f"{self.servers['figma_bridge']}/status/{spec_id}"
        payload = {"status": status}
        if figma_node_ids:
            payload["figma_node_ids"] = figma_node_ids
        if error:
            payload["error_message"] = error

        try:
            response = await self._client.post(url, json=payload)
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as e:
            raise MCPClientError(f"HTTP error updating status: {e}")


class OfflineMCPClient(MCPClient):
    """
    Offline MCP client for testing or when servers are not available.
    Returns mock data.
    """

    def __init__(self):
        super().__init__()
        self._mock_data = {}

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        pass

    async def get_brand_context(self, brand: str) -> dict:
        return {
            "brand": brand,
            "voice": "Professional, innovative, results-driven",
            "taboos": ["guaranteed results", "automatic perfection"],
            "style": {
                "carousel": {
                    "tone": "engaging",
                    "format": "educational"
                }
            }
        }

    async def check_claims(self, brand: str, text: str) -> dict:
        return {
            "passed": True,
            "issues": [],
            "suggestions": []
        }

    async def check_spec_compliance(self, brand: str, spec: dict) -> dict:
        return {
            "passed": True,
            "issues": [],
            "suggestions": []
        }

    async def rewrite_safe(self, brand: str, text: str) -> str:
        return text

    async def get_top_patterns(self, brand: str, window: str = "30d") -> list:
        return [
            {"pattern": "problem-solution", "engagement_rate": 0.08},
            {"pattern": "myth-busting", "engagement_rate": 0.07},
            {"pattern": "tips-list", "engagement_rate": 0.06}
        ]

    async def get_best_hooks(self, brand: str) -> list:
        return [
            "Stop doing [X] if you want [Y]",
            "[N] mistakes killing your [X]",
            "The truth about [X] nobody tells you"
        ]

    async def get_angle_bank(self, brand: str, topic: str) -> list:
        return [
            {"angle": f"contrarian_{topic}", "hook_potential": 0.9},
            {"angle": f"educational_{topic}", "hook_potential": 0.8},
            {"angle": f"case_study_{topic}", "hook_potential": 0.7}
        ]

    async def get_hook_variants(self, brand: str, angle: str) -> list:
        return [
            f"Hook variant 1 for {angle}",
            f"Hook variant 2 for {angle}",
            f"Hook variant 3 for {angle}"
        ]

    async def publish_spec(self, spec: dict) -> dict:
        spec_id = spec.get("id", "mock-id")
        return {
            "spec_id": spec_id,
            "url": f"http://127.0.0.1:7337/spec/{spec_id}"
        }

    async def get_spec(self, spec_id: str) -> dict:
        return {"id": spec_id, "brand": "notorios"}

    async def get_latest_spec(self, brand: Optional[str] = None) -> dict:
        return {"id": "latest-mock", "brand": brand or "notorios"}

    async def update_status(self, spec_id: str, status: str, figma_node_ids: Optional[list] = None, error: Optional[str] = None):
        return {"success": True}
