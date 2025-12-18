"""
Brand MCP Server - Exposes brand context and configuration.
"""

import os
from pathlib import Path
from typing import Optional

import yaml
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn


app = FastAPI(
    title="Brand MCP Server",
    description="MCP server for brand context and configuration",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Load brand configurations
BRANDS_DIR = Path(__file__).parent / "brands"
_brand_cache: dict = {}


def load_brand(brand: str) -> dict:
    """Load brand configuration from YAML."""
    if brand in _brand_cache:
        return _brand_cache[brand]

    brand_file = BRANDS_DIR / f"{brand}.yaml"
    if not brand_file.exists():
        raise ValueError(f"Brand not found: {brand}")

    with open(brand_file, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)

    _brand_cache[brand] = data
    return data


class GetBrandContextRequest(BaseModel):
    brand: str


class GetBrandContextResponse(BaseModel):
    brand: str
    name: str
    voice: str
    taboos: list[str]
    claims_prohibited: list[str]
    value_propositions: list[str]
    ctas: list[str]
    carousel_style: dict
    examples: list[dict]


# MCP Tool endpoint
@app.post("/tools/get_brand_context")
async def get_brand_context(request: GetBrandContextRequest) -> dict:
    """
    MCP Tool: Get full brand context.

    Returns brand voice, taboos, prohibited claims, value propositions,
    CTAs, carousel style, and examples.
    """
    try:
        brand_data = load_brand(request.brand)
        return brand_data
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


# MCP Resource endpoint
@app.get("/resources")
async def get_resource(uri: str) -> dict:
    """
    MCP Resource: Get brand resource by URI.

    URI format: brand://{brand}/brief
    """
    if not uri.startswith("brand://"):
        raise HTTPException(status_code=400, detail="Invalid URI scheme")

    # Parse URI: brand://{brand}/brief
    parts = uri.replace("brand://", "").split("/")
    if len(parts) < 2:
        raise HTTPException(status_code=400, detail="Invalid URI format")

    brand = parts[0]
    resource_type = parts[1]

    try:
        brand_data = load_brand(brand)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

    if resource_type == "brief":
        return {
            "uri": uri,
            "type": "brief",
            "content": {
                "name": brand_data.get("name"),
                "voice": brand_data.get("voice"),
                "summary": brand_data.get("summary", ""),
                "key_messages": brand_data.get("key_messages", []),
            }
        }
    else:
        raise HTTPException(status_code=404, detail=f"Unknown resource type: {resource_type}")


# Health check
@app.get("/health")
async def health():
    return {"status": "healthy", "server": "brand_server"}


# List available brands
@app.get("/brands")
async def list_brands():
    """List all available brands."""
    brands = []
    for yaml_file in BRANDS_DIR.glob("*.yaml"):
        brands.append(yaml_file.stem)
    return {"brands": brands}


def main():
    """Run the server."""
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=7331)
    parser.add_argument("--host", type=str, default="127.0.0.1")
    args = parser.parse_args()

    uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
