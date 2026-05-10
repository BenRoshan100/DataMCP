"""Tool error logger — writes errors to a SQLite table for inspection."""

import sqlite3
import json
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "data" / "ecommerce.db"


def _ensure_table():
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("""
        CREATE TABLE IF NOT EXISTS error_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            tool_name TEXT,
            error_code TEXT,
            raw_input TEXT,
            user_message TEXT
        )
    """)
    conn.commit()
    conn.close()


_ensure_table()


def log_error(tool_name: str, error_code: str, raw_input: dict, user_message: str):
    """Log a tool error to the error_log table."""
    conn = sqlite3.connect(str(DB_PATH))
    try:
        conn.execute(
            "INSERT INTO error_log (timestamp, tool_name, error_code, raw_input, user_message) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                datetime.utcnow().isoformat(),
                tool_name,
                error_code,
                json.dumps(raw_input, default=str),
                user_message,
            ),
        )
        conn.commit()
    finally:
        conn.close()


def get_recent_errors(limit: int = 20) -> list[dict]:
    """Retrieve recent errors from the log."""
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    try:
        cursor = conn.execute(
            "SELECT * FROM error_log ORDER BY id DESC LIMIT ?", (limit,)
        )
        return [dict(row) for row in cursor.fetchall()]
    finally:
        conn.close()
