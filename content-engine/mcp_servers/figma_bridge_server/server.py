"""
Figma Bridge MCP Server - Bridge between content engine and Figma plugin.
Exposes MCP tools and HTTP API for spec publishing and status tracking.
"""

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn


app = FastAPI(
    title="Figma Bridge MCP Server",
    description="Bridge between content engine and Figma plugin",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

STATE_PATH = Path(__file__).parent / "state.sqlite"
SPECS_DIR = Path(__file__).parent / "specs"


def init_db():
    """Initialize SQLite database."""
    SPECS_DIR.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(STATE_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS specs (
            id TEXT PRIMARY KEY,
            brand TEXT NOT NULL,
            spec_json TEXT NOT NULL,
            status TEXT DEFAULT 'created',
            figma_node_ids TEXT,
            error_message TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_specs_brand ON specs(brand)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_specs_created ON specs(created_at DESC)
    """)

    conn.commit()
    conn.close()


# Initialize on startup
init_db()


class PublishSpecRequest(BaseModel):
    """Request to publish a carousel spec."""
    # Accept full spec as dict
    class Config:
        extra = "allow"


class StatusUpdateRequest(BaseModel):
    """Request to update spec status."""
    status: str
    figma_node_ids: Optional[list[str]] = None
    error_message: Optional[str] = None


class SpecResponse(BaseModel):
    """Response containing a spec."""
    id: str
    brand: str
    status: str
    spec: dict
    created_at: str
    updated_at: str


# HTTP API endpoints (for Figma plugin)

@app.post("/spec")
async def publish_spec(spec: dict) -> dict:
    """
    Publish a carousel spec.

    This is both an MCP tool and HTTP endpoint.
    Accepts a CarouselSpec and stores it for retrieval by Figma plugin.
    """
    spec_id = spec.get("id", str(uuid4()))
    brand = spec.get("brand", "unknown")

    conn = sqlite3.connect(STATE_PATH)
    cursor = conn.cursor()

    now = datetime.utcnow().isoformat()
    cursor.execute("""
        INSERT OR REPLACE INTO specs (id, brand, spec_json, status, created_at, updated_at)
        VALUES (?, ?, ?, 'published', ?, ?)
    """, (spec_id, brand, json.dumps(spec), now, now))

    conn.commit()
    conn.close()

    # Also save to file for backup
    spec_file = SPECS_DIR / f"{spec_id}.json"
    with open(spec_file, "w", encoding="utf-8") as f:
        json.dump(spec, f, indent=2, ensure_ascii=False)

    return {
        "spec_id": spec_id,
        "url": f"http://127.0.0.1:7337/spec/{spec_id}",
        "status": "published"
    }


@app.get("/spec/latest")
async def get_latest_spec(brand: Optional[str] = Query(None)) -> dict:
    """
    Get the latest published spec.

    Optionally filter by brand.
    """
    conn = sqlite3.connect(STATE_PATH)
    cursor = conn.cursor()

    if brand:
        cursor.execute("""
            SELECT id, brand, spec_json, status, created_at, updated_at
            FROM specs
            WHERE brand = ?
            ORDER BY created_at DESC
            LIMIT 1
        """, (brand,))
    else:
        cursor.execute("""
            SELECT id, brand, spec_json, status, created_at, updated_at
            FROM specs
            ORDER BY created_at DESC
            LIMIT 1
        """)

    row = cursor.fetchone()
    conn.close()

    if not row:
        raise HTTPException(status_code=404, detail="No specs found")

    return {
        "id": row[0],
        "brand": row[1],
        "spec": json.loads(row[2]),
        "status": row[3],
        "created_at": row[4],
        "updated_at": row[5]
    }


@app.get("/spec/{spec_id}")
async def get_spec(spec_id: str) -> dict:
    """Get a specific spec by ID."""
    conn = sqlite3.connect(STATE_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id, brand, spec_json, status, figma_node_ids, error_message, created_at, updated_at
        FROM specs
        WHERE id = ?
    """, (spec_id,))

    row = cursor.fetchone()
    conn.close()

    if not row:
        raise HTTPException(status_code=404, detail=f"Spec not found: {spec_id}")

    return {
        "id": row[0],
        "brand": row[1],
        "spec": json.loads(row[2]),
        "status": row[3],
        "figma_node_ids": json.loads(row[4]) if row[4] else [],
        "error_message": row[5],
        "created_at": row[6],
        "updated_at": row[7]
    }


@app.post("/status/{spec_id}")
async def update_status(spec_id: str, request: StatusUpdateRequest) -> dict:
    """
    Update spec status (from Figma plugin).

    Used by plugin to report success/failure and created node IDs.
    """
    conn = sqlite3.connect(STATE_PATH)
    cursor = conn.cursor()

    # Check spec exists
    cursor.execute("SELECT id FROM specs WHERE id = ?", (spec_id,))
    if not cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=404, detail=f"Spec not found: {spec_id}")

    now = datetime.utcnow().isoformat()
    figma_ids_json = json.dumps(request.figma_node_ids) if request.figma_node_ids else None

    cursor.execute("""
        UPDATE specs
        SET status = ?, figma_node_ids = ?, error_message = ?, updated_at = ?
        WHERE id = ?
    """, (request.status, figma_ids_json, request.error_message, now, spec_id))

    conn.commit()
    conn.close()

    return {
        "success": True,
        "spec_id": spec_id,
        "status": request.status
    }


@app.get("/specs")
async def list_specs(
    brand: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    limit: int = Query(20, ge=1, le=100)
) -> list:
    """List specs with optional filtering."""
    conn = sqlite3.connect(STATE_PATH)
    cursor = conn.cursor()

    query = "SELECT id, brand, status, created_at, updated_at FROM specs WHERE 1=1"
    params = []

    if brand:
        query += " AND brand = ?"
        params.append(brand)

    if status:
        query += " AND status = ?"
        params.append(status)

    query += " ORDER BY created_at DESC LIMIT ?"
    params.append(limit)

    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()

    return [
        {
            "id": row[0],
            "brand": row[1],
            "status": row[2],
            "created_at": row[3],
            "updated_at": row[4]
        }
        for row in rows
    ]


@app.delete("/spec/{spec_id}")
async def delete_spec(spec_id: str) -> dict:
    """Delete a spec."""
    conn = sqlite3.connect(STATE_PATH)
    cursor = conn.cursor()

    cursor.execute("DELETE FROM specs WHERE id = ?", (spec_id,))
    deleted = cursor.rowcount > 0
    conn.commit()
    conn.close()

    if not deleted:
        raise HTTPException(status_code=404, detail=f"Spec not found: {spec_id}")

    # Delete file if exists
    spec_file = SPECS_DIR / f"{spec_id}.json"
    if spec_file.exists():
        spec_file.unlink()

    return {"success": True, "deleted": spec_id}


# MCP Tool endpoints (for content engine)

@app.post("/tools/publish_spec")
async def mcp_publish_spec(spec: dict) -> dict:
    """
    MCP Tool: Publish a carousel spec.

    Same as POST /spec but formatted as MCP tool.
    """
    return await publish_spec(spec)


@app.post("/tools/get_status")
async def mcp_get_status(spec_id: str) -> dict:
    """MCP Tool: Get spec status."""
    spec = await get_spec(spec_id)
    return {
        "spec_id": spec["id"],
        "status": spec["status"],
        "figma_node_ids": spec.get("figma_node_ids", []),
        "error_message": spec.get("error_message")
    }


# Health check
@app.get("/health")
async def health():
    return {"status": "healthy", "server": "figma_bridge_server"}


# Root endpoint with API info
@app.get("/")
async def root():
    return {
        "name": "Figma Bridge MCP Server",
        "version": "1.0.0",
        "endpoints": {
            "publish": "POST /spec",
            "get_latest": "GET /spec/latest?brand=...",
            "get_spec": "GET /spec/{id}",
            "update_status": "POST /status/{id}",
            "list": "GET /specs",
            "health": "GET /health"
        }
    }


def main():
    """Run the server."""
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=7337)
    parser.add_argument("--host", type=str, default="127.0.0.1")
    args = parser.parse_args()

    print(f"Starting Figma Bridge Server on http://{args.host}:{args.port}")
    print(f"Figma plugin should connect to: http://127.0.0.1:{args.port}/spec/latest")

    uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
