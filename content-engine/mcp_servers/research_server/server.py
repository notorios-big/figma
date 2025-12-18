"""
Research MCP Server - Provides content angles and hook variants.
Uses local cache, no external scraping.
"""

import hashlib
import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn


app = FastAPI(
    title="Research MCP Server",
    description="MCP server for content research (angles and hooks)",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

CACHE_PATH = Path(__file__).parent / "cache.sqlite"


def init_cache():
    """Initialize SQLite cache."""
    conn = sqlite3.connect(CACHE_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS angle_cache (
            cache_key TEXT PRIMARY KEY,
            brand TEXT NOT NULL,
            topic TEXT NOT NULL,
            angles TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS hook_cache (
            cache_key TEXT PRIMARY KEY,
            brand TEXT NOT NULL,
            angle TEXT NOT NULL,
            hooks TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Pre-populate with sample data
    _populate_sample_data(cursor)

    conn.commit()
    conn.close()


def _populate_sample_data(cursor):
    """Populate cache with sample research data."""
    # Sample angles for common topics
    sample_angles = {
        "notorios": {
            "ai": [
                {"angle": "contrarian_myth_busting", "hook_potential": 0.92, "description": "Challenge common AI misconceptions"},
                {"angle": "behind_the_scenes", "hook_potential": 0.88, "description": "Show how AI really works"},
                {"angle": "future_predictions", "hook_potential": 0.85, "description": "What's coming in AI"},
                {"angle": "practical_tips", "hook_potential": 0.82, "description": "Actionable AI advice"},
                {"angle": "comparison", "hook_potential": 0.78, "description": "Compare AI tools/approaches"},
            ],
            "automation": [
                {"angle": "time_savings", "hook_potential": 0.90, "description": "How much time you can save"},
                {"angle": "roi_focused", "hook_potential": 0.87, "description": "Business impact of automation"},
                {"angle": "mistake_prevention", "hook_potential": 0.84, "description": "Errors automation prevents"},
            ],
            "productivity": [
                {"angle": "workflow_optimization", "hook_potential": 0.89, "description": "Optimize daily workflows"},
                {"angle": "tool_stack", "hook_potential": 0.85, "description": "Best tools combined"},
                {"angle": "before_after", "hook_potential": 0.83, "description": "Transformation stories"},
            ],
        },
        "lejuste": {
            "perfume": [
                {"angle": "scent_psychology", "hook_potential": 0.91, "description": "Psychology behind fragrance choice"},
                {"angle": "occasion_matching", "hook_potential": 0.88, "description": "Right scent for the moment"},
                {"angle": "layering_tips", "hook_potential": 0.85, "description": "How to layer fragrances"},
                {"angle": "seasonal_guide", "hook_potential": 0.82, "description": "Scents for each season"},
            ],
            "luxury": [
                {"angle": "value_perception", "hook_potential": 0.89, "description": "What makes luxury worth it"},
                {"angle": "insider_secrets", "hook_potential": 0.87, "description": "Industry insider knowledge"},
                {"angle": "quality_markers", "hook_potential": 0.84, "description": "How to spot quality"},
            ],
            "gift": [
                {"angle": "personality_matching", "hook_potential": 0.90, "description": "Match scent to personality"},
                {"angle": "price_tiers", "hook_potential": 0.86, "description": "Best at every price point"},
                {"angle": "unboxing_experience", "hook_potential": 0.83, "description": "The gifting experience"},
            ],
        }
    }

    # Sample hooks for angles
    sample_hooks = {
        "notorios": {
            "contrarian_myth_busting": [
                "Everyone's doing AI wrong. Here's why.",
                "Stop believing these AI myths",
                "The AI advice killing your business",
                "What 'AI experts' won't tell you",
                "Your AI strategy is probably backwards",
            ],
            "behind_the_scenes": [
                "How we actually use AI (no BS)",
                "Inside our AI workflow",
                "What happens when AI fails",
                "The real process behind AI results",
            ],
            "practical_tips": [
                "5 AI prompts that save us 10 hours/week",
                "Copy this AI workflow",
                "The only AI tools you actually need",
                "Start here if you're new to AI",
            ],
        },
        "lejuste": {
            "scent_psychology": [
                "Your fragrance says more than you think",
                "Why certain scents attract certain people",
                "The science behind first impressions",
                "What your signature scent reveals",
            ],
            "occasion_matching": [
                "The scent you need for [occasion]",
                "Wrong fragrance for the moment? Let's fix that",
                "Date night vs. office: different vibes, different scents",
                "One perfume cannot do it all",
            ],
            "value_perception": [
                "Why cheap perfume costs you more",
                "The hidden cost of discount fragrances",
                "What you're really paying for in luxury perfume",
            ],
        }
    }

    # Insert angles
    for brand, topics in sample_angles.items():
        for topic, angles in topics.items():
            cache_key = hashlib.md5(f"{brand}:{topic}".encode()).hexdigest()
            try:
                cursor.execute("""
                    INSERT OR IGNORE INTO angle_cache (cache_key, brand, topic, angles)
                    VALUES (?, ?, ?, ?)
                """, (cache_key, brand, topic, json.dumps(angles)))
            except sqlite3.Error:
                pass

    # Insert hooks
    for brand, angles in sample_hooks.items():
        for angle, hooks in angles.items():
            cache_key = hashlib.md5(f"{brand}:{angle}".encode()).hexdigest()
            try:
                cursor.execute("""
                    INSERT OR IGNORE INTO hook_cache (cache_key, brand, angle, hooks)
                    VALUES (?, ?, ?, ?)
                """, (cache_key, brand, angle, json.dumps(hooks)))
            except sqlite3.Error:
                pass


# Initialize on startup
init_cache()


class AngleBankRequest(BaseModel):
    brand: str
    topic: str


class HookVariantsRequest(BaseModel):
    brand: str
    angle: str


def get_cache_key(brand: str, item: str) -> str:
    """Generate cache key."""
    return hashlib.md5(f"{brand}:{item}".encode()).hexdigest()


@app.post("/tools/angle_bank")
async def angle_bank(request: AngleBankRequest) -> list:
    """
    MCP Tool: Get content angles for a topic.

    Returns angles with hook potential scores.
    """
    cache_key = get_cache_key(request.brand, request.topic)

    conn = sqlite3.connect(CACHE_PATH)
    cursor = conn.cursor()

    # Try exact match first
    cursor.execute("""
        SELECT angles FROM angle_cache
        WHERE cache_key = ?
    """, (cache_key,))
    row = cursor.fetchone()

    if row:
        conn.close()
        return json.loads(row[0])

    # Try partial match on topic
    cursor.execute("""
        SELECT angles FROM angle_cache
        WHERE brand = ? AND topic LIKE ?
        ORDER BY created_at DESC
        LIMIT 1
    """, (request.brand, f"%{request.topic.split()[0]}%"))
    row = cursor.fetchone()

    if row:
        conn.close()
        return json.loads(row[0])

    conn.close()

    # Return generic angles if no match
    return [
        {"angle": f"educational_{request.topic}", "hook_potential": 0.80, "description": f"Teach about {request.topic}"},
        {"angle": f"contrarian_{request.topic}", "hook_potential": 0.85, "description": f"Challenge assumptions about {request.topic}"},
        {"angle": f"practical_{request.topic}", "hook_potential": 0.82, "description": f"Actionable tips for {request.topic}"},
        {"angle": f"story_{request.topic}", "hook_potential": 0.78, "description": f"Tell a story about {request.topic}"},
    ]


@app.post("/tools/hook_variants")
async def hook_variants(request: HookVariantsRequest) -> list:
    """
    MCP Tool: Get hook variants for an angle.

    Returns hook text variants optimized for engagement.
    """
    cache_key = get_cache_key(request.brand, request.angle)

    conn = sqlite3.connect(CACHE_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT hooks FROM hook_cache
        WHERE cache_key = ?
    """, (cache_key,))
    row = cursor.fetchone()

    if row:
        conn.close()
        return json.loads(row[0])

    # Try partial match
    cursor.execute("""
        SELECT hooks FROM hook_cache
        WHERE brand = ? AND angle LIKE ?
        ORDER BY created_at DESC
        LIMIT 1
    """, (request.brand, f"%{request.angle.split('_')[0]}%"))
    row = cursor.fetchone()

    if row:
        conn.close()
        return json.loads(row[0])

    conn.close()

    # Return generic hooks if no match
    angle_clean = request.angle.replace("_", " ")
    return [
        f"The truth about {angle_clean}",
        f"Stop making this {angle_clean} mistake",
        f"What nobody tells you about {angle_clean}",
        f"{angle_clean}: a thread",
        f"Why {angle_clean} matters more than you think",
    ]


@app.post("/tools/save_angle")
async def save_angle(brand: str, topic: str, angles: list) -> dict:
    """Save angles to cache."""
    cache_key = get_cache_key(brand, topic)

    conn = sqlite3.connect(CACHE_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        INSERT OR REPLACE INTO angle_cache (cache_key, brand, topic, angles, created_at)
        VALUES (?, ?, ?, ?, ?)
    """, (cache_key, brand, topic, json.dumps(angles), datetime.utcnow().isoformat()))
    conn.commit()
    conn.close()

    return {"success": True, "cache_key": cache_key}


@app.post("/tools/save_hooks")
async def save_hooks(brand: str, angle: str, hooks: list) -> dict:
    """Save hooks to cache."""
    cache_key = get_cache_key(brand, angle)

    conn = sqlite3.connect(CACHE_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        INSERT OR REPLACE INTO hook_cache (cache_key, brand, angle, hooks, created_at)
        VALUES (?, ?, ?, ?, ?)
    """, (cache_key, brand, angle, json.dumps(hooks), datetime.utcnow().isoformat()))
    conn.commit()
    conn.close()

    return {"success": True, "cache_key": cache_key}


# Health check
@app.get("/health")
async def health():
    return {"status": "healthy", "server": "research_server"}


def main():
    """Run the server."""
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=7334)
    parser.add_argument("--host", type=str, default="127.0.0.1")
    args = parser.parse_args()

    uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
