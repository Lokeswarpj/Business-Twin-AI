"""Deterministic SQL migration runner."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.engine import Engine

from app.db import engine

MIGRATIONS_DIR = Path(__file__).resolve().parents[1] / "migrations"


def apply_migrations(target_engine: Engine = engine) -> list[str]:
    """Apply all unapplied *.sql migrations in sorted order."""
    applied: list[str] = []
    migration_files = sorted(MIGRATIONS_DIR.glob("*.sql"))
    with target_engine.begin() as conn:
        conn.execute(
            text(
                "CREATE TABLE IF NOT EXISTS schema_migrations "
                "(version TEXT PRIMARY KEY, applied_at TEXT NOT NULL)"
            )
        )
        existing = {
            row[0]
            for row in conn.execute(text("SELECT version FROM schema_migrations")).fetchall()
        }
        for sql_file in migration_files:
            version = sql_file.stem
            if version in existing:
                continue
            raw_sql = sql_file.read_text(encoding="utf-8")
            raw_conn = conn.connection
            raw_conn.executescript(raw_sql)
            conn.execute(
                text(
                    "INSERT INTO schema_migrations (version, applied_at) VALUES (:v, :ts)"
                ),
                {"v": version, "ts": datetime.now(timezone.utc).isoformat()},
            )
            applied.append(version)
    return applied


if __name__ == "__main__":
    done = apply_migrations()
    print(f"Applied migrations: {done or 'none (up to date)'}")
