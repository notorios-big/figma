"""
Storage module for persisting CarouselSpecs.
Uses SQLite for metadata and JSON files for full specs.
"""

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional

from .schemas import CarouselSpec, SpecState, SpecStatus


class SpecStorage:
    """Storage handler for carousel specifications."""

    def __init__(self, db_path: str = "outputs/specs.db", output_dir: str = "outputs"):
        self.db_path = Path(db_path)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self):
        """Initialize SQLite database."""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS specs (
                id TEXT PRIMARY KEY,
                brand TEXT NOT NULL,
                topic TEXT NOT NULL,
                goal TEXT NOT NULL,
                status TEXT DEFAULT 'created',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                file_path TEXT NOT NULL
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS spec_states (
                spec_id TEXT PRIMARY KEY,
                status TEXT NOT NULL,
                figma_node_ids TEXT,
                error_message TEXT,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (spec_id) REFERENCES specs(id)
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

    def save(self, spec: CarouselSpec) -> str:
        """Save a carousel spec to storage."""
        # Save JSON file
        file_name = f"{spec.brand.value}_{spec.id}.json"
        file_path = self.output_dir / file_name
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(spec.to_json_safe(), f, indent=2, ensure_ascii=False)

        # Save metadata to SQLite
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        now = datetime.utcnow().isoformat()
        cursor.execute("""
            INSERT OR REPLACE INTO specs (id, brand, topic, goal, status, created_at, updated_at, file_path)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            spec.id,
            spec.brand.value,
            spec.topic,
            spec.goal.value,
            SpecStatus.CREATED.value,
            spec.created_at.isoformat(),
            now,
            str(file_path)
        ))
        conn.commit()
        conn.close()
        return spec.id

    def get(self, spec_id: str) -> Optional[CarouselSpec]:
        """Retrieve a spec by ID."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT file_path FROM specs WHERE id = ?", (spec_id,))
        row = cursor.fetchone()
        conn.close()

        if not row:
            return None

        file_path = Path(row[0])
        if not file_path.exists():
            return None

        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return CarouselSpec(**data)

    def get_latest(self, brand: Optional[str] = None) -> Optional[CarouselSpec]:
        """Get the most recently created spec, optionally filtered by brand."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        if brand:
            cursor.execute("""
                SELECT file_path FROM specs
                WHERE brand = ?
                ORDER BY created_at DESC
                LIMIT 1
            """, (brand,))
        else:
            cursor.execute("""
                SELECT file_path FROM specs
                ORDER BY created_at DESC
                LIMIT 1
            """)

        row = cursor.fetchone()
        conn.close()

        if not row:
            return None

        file_path = Path(row[0])
        if not file_path.exists():
            return None

        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return CarouselSpec(**data)

    def list_specs(
        self,
        brand: Optional[str] = None,
        limit: int = 20,
        offset: int = 0
    ) -> list[dict]:
        """List specs with optional filtering."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        if brand:
            cursor.execute("""
                SELECT id, brand, topic, goal, status, created_at
                FROM specs
                WHERE brand = ?
                ORDER BY created_at DESC
                LIMIT ? OFFSET ?
            """, (brand, limit, offset))
        else:
            cursor.execute("""
                SELECT id, brand, topic, goal, status, created_at
                FROM specs
                ORDER BY created_at DESC
                LIMIT ? OFFSET ?
            """, (limit, offset))

        rows = cursor.fetchall()
        conn.close()

        return [
            {
                "id": row[0],
                "brand": row[1],
                "topic": row[2],
                "goal": row[3],
                "status": row[4],
                "created_at": row[5]
            }
            for row in rows
        ]

    def update_status(self, spec_id: str, status: SpecStatus):
        """Update spec status."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE specs SET status = ?, updated_at = ?
            WHERE id = ?
        """, (status.value, datetime.utcnow().isoformat(), spec_id))
        conn.commit()
        conn.close()

    def save_state(self, state: SpecState):
        """Save or update spec state (from Figma plugin feedback)."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("""
            INSERT OR REPLACE INTO spec_states (spec_id, status, figma_node_ids, error_message, updated_at)
            VALUES (?, ?, ?, ?, ?)
        """, (
            state.spec_id,
            state.status.value,
            json.dumps(state.figma_node_ids),
            state.error_message,
            state.updated_at.isoformat()
        ))
        conn.commit()
        conn.close()

    def get_state(self, spec_id: str) -> Optional[SpecState]:
        """Get spec state."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("""
            SELECT spec_id, status, figma_node_ids, error_message, updated_at
            FROM spec_states WHERE spec_id = ?
        """, (spec_id,))
        row = cursor.fetchone()
        conn.close()

        if not row:
            return None

        return SpecState(
            spec_id=row[0],
            status=SpecStatus(row[1]),
            figma_node_ids=json.loads(row[2]) if row[2] else [],
            error_message=row[3],
            updated_at=datetime.fromisoformat(row[4])
        )

    def delete(self, spec_id: str) -> bool:
        """Delete a spec."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT file_path FROM specs WHERE id = ?", (spec_id,))
        row = cursor.fetchone()

        if not row:
            conn.close()
            return False

        file_path = Path(row[0])
        if file_path.exists():
            file_path.unlink()

        cursor.execute("DELETE FROM specs WHERE id = ?", (spec_id,))
        cursor.execute("DELETE FROM spec_states WHERE spec_id = ?", (spec_id,))
        conn.commit()
        conn.close()
        return True
