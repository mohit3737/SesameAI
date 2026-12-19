"""
Database initialization & safe schema migration for SesameAI
(SQLite local fallback & PostgreSQL ready).
"""
from __future__ import annotations

import logging
import sqlite3
from pathlib import Path

from config import SCHEMA_PATH, SQLITE_DB_PATH

logger = logging.getLogger(__name__)


def _ensure_column(conn: sqlite3.Connection, table: str, column: str, col_def: str) -> None:
    """Safely add a column to an existing SQLite table if missing."""
    cols = {row[1] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    if column not in cols:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {col_def}")


def init_sqlite_db(db_path: str | Path = SQLITE_DB_PATH) -> None:
    """Initialize SQLite database tables from schema.sql and migrate columns if needed."""
    schema_file = Path(SCHEMA_PATH)
    if not schema_file.exists():
        raise FileNotFoundError(f"Schema file not found: {schema_file}")

    sql = schema_file.read_text(encoding="utf-8")
    conn = sqlite3.connect(str(db_path))
    try:
        conn.executescript(sql)
        _ensure_column(conn, "farms", "user_id", "INTEGER")
        _ensure_column(conn, "prediction_history", "user_id", "INTEGER")
        conn.commit()
        logger.info("SQLite database initialized at %s", db_path)
    finally:
        conn.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    init_sqlite_db()
