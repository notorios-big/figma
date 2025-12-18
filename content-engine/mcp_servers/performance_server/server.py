"""
Performance MCP Server - Provides historical performance data and patterns.
"""

import csv
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn


app = FastAPI(
    title="Performance MCP Server",
    description="MCP server for content performance analytics",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

DATA_DIR = Path(__file__).parent / "data"
DB_PATH = DATA_DIR / "performance.db"


def init_db():
    """Initialize SQLite database."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            brand TEXT NOT NULL,
            post_id TEXT UNIQUE,
            post_type TEXT,
            pattern TEXT,
            hook TEXT,
            likes INTEGER DEFAULT 0,
            comments INTEGER DEFAULT 0,
            shares INTEGER DEFAULT 0,
            saves INTEGER DEFAULT 0,
            reach INTEGER DEFAULT 0,
            engagement_rate REAL DEFAULT 0,
            posted_at TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_posts_brand ON posts(brand)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_posts_pattern ON posts(pattern)
    """)

    conn.commit()
    conn.close()


def load_csv_data():
    """Load sample CSV data into database."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    for csv_file in DATA_DIR.glob("sample_posts_*.csv"):
        brand = csv_file.stem.replace("sample_posts_", "")

        with open(csv_file, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    cursor.execute("""
                        INSERT OR IGNORE INTO posts
                        (brand, post_id, post_type, pattern, hook, likes, comments, shares, saves, reach, engagement_rate, posted_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        brand,
                        row.get("post_id", ""),
                        row.get("post_type", "carousel"),
                        row.get("pattern", ""),
                        row.get("hook", ""),
                        int(row.get("likes", 0)),
                        int(row.get("comments", 0)),
                        int(row.get("shares", 0)),
                        int(row.get("saves", 0)),
                        int(row.get("reach", 0)),
                        float(row.get("engagement_rate", 0)),
                        row.get("posted_at", "")
                    ))
                except Exception:
                    pass  # Skip invalid rows

    conn.commit()
    conn.close()


# Initialize on startup
init_db()
load_csv_data()


class TopPatternsRequest(BaseModel):
    brand: str
    window: str = "30d"


class BestHooksRequest(BaseModel):
    brand: str


def parse_window(window: str) -> int:
    """Parse window string to days."""
    if window.endswith("d"):
        return int(window[:-1])
    elif window.endswith("w"):
        return int(window[:-1]) * 7
    elif window.endswith("m"):
        return int(window[:-1]) * 30
    return 30


@app.post("/tools/top_patterns")
async def top_patterns(request: TopPatternsRequest) -> list:
    """
    MCP Tool: Get top performing content patterns.

    Returns patterns ranked by engagement rate within the specified window.
    """
    days = parse_window(request.window)
    cutoff_date = (datetime.utcnow() - timedelta(days=days)).isoformat()

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            pattern,
            COUNT(*) as count,
            AVG(engagement_rate) as avg_engagement,
            AVG(likes) as avg_likes,
            AVG(comments) as avg_comments
        FROM posts
        WHERE brand = ? AND (posted_at >= ? OR posted_at IS NULL OR posted_at = '')
        GROUP BY pattern
        HAVING pattern != ''
        ORDER BY avg_engagement DESC
        LIMIT 10
    """, (request.brand, cutoff_date))

    rows = cursor.fetchall()
    conn.close()

    patterns = []
    for row in rows:
        patterns.append({
            "pattern": row[0],
            "count": row[1],
            "engagement_rate": round(row[2], 4),
            "avg_likes": round(row[3], 1),
            "avg_comments": round(row[4], 1)
        })

    return patterns


@app.post("/tools/best_hooks")
async def best_hooks(request: BestHooksRequest) -> list:
    """
    MCP Tool: Get best performing hooks.

    Returns hooks ranked by engagement rate.
    """
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            hook,
            engagement_rate,
            likes,
            comments
        FROM posts
        WHERE brand = ? AND hook != ''
        ORDER BY engagement_rate DESC
        LIMIT 20
    """, (request.brand,))

    rows = cursor.fetchall()
    conn.close()

    hooks = []
    for row in rows:
        hooks.append({
            "hook": row[0],
            "engagement_rate": round(row[1], 4),
            "likes": row[2],
            "comments": row[3]
        })

    return hooks


@app.get("/tools/stats")
async def get_stats(brand: str) -> dict:
    """Get overall stats for a brand."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            COUNT(*) as total_posts,
            AVG(engagement_rate) as avg_engagement,
            SUM(likes) as total_likes,
            SUM(comments) as total_comments
        FROM posts
        WHERE brand = ?
    """, (brand,))

    row = cursor.fetchone()
    conn.close()

    return {
        "brand": brand,
        "total_posts": row[0],
        "avg_engagement_rate": round(row[1] or 0, 4),
        "total_likes": row[2] or 0,
        "total_comments": row[3] or 0
    }


# Health check
@app.get("/health")
async def health():
    return {"status": "healthy", "server": "performance_server"}


def main():
    """Run the server."""
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=7333)
    parser.add_argument("--host", type=str, default="127.0.0.1")
    args = parser.parse_args()

    uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
