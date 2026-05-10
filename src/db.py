"""SQLite connection and parameterised query helpers."""

import sqlite3
from pathlib import Path
from typing import Any

DB_PATH = Path(__file__).parent.parent / "data" / "ecommerce.db"


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def execute_query(
    query: str,
    params: tuple[Any, ...] = (),
) -> list[dict]:
    """Execute a parameterised query and return results as list of dicts."""
    conn = get_connection()
    try:
        cursor = conn.execute(query, params)
        columns = [desc[0] for desc in cursor.description] if cursor.description else []
        rows = [dict(zip(columns, row)) for row in cursor.fetchall()]
        return rows
    finally:
        conn.close()


def execute_scalar(query: str, params: tuple[Any, ...] = ()) -> Any:
    """Execute a query and return a single scalar value."""
    conn = get_connection()
    try:
        cursor = conn.execute(query, params)
        row = cursor.fetchone()
        return row[0] if row else None
    finally:
        conn.close()


def get_table_info(table_name: str) -> list[dict]:
    """Get column info for a table using PRAGMA."""
    conn = get_connection()
    try:
        cursor = conn.execute(f"PRAGMA table_info({table_name})")
        columns = [desc[0] for desc in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]
    finally:
        conn.close()


def get_sample_values(table_name: str, column_name: str, limit: int = 3) -> list[str]:
    """Get sample distinct values from a column."""
    conn = get_connection()
    try:
        # table_name and column_name are validated before reaching here
        cursor = conn.execute(
            f"SELECT DISTINCT [{column_name}] FROM [{table_name}] "
            f"WHERE [{column_name}] IS NOT NULL LIMIT ?",
            (limit,),
        )
        return [str(row[0]) for row in cursor.fetchall()]
    finally:
        conn.close()
