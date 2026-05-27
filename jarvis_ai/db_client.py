from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any


def query_sqlite(database_path: str, query: str, limit: int = 50) -> str:
    db_path = Path(database_path)
    if not db_path.exists():
        return f"Database not found: {database_path}"
    conn = None
    try:
        conn = sqlite3.connect(str(db_path))
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute(query)
        rows = cursor.fetchmany(limit)
        if not rows:
            return "Query returned no results."

        col_names = [desc[0] for desc in cursor.description]
        header = " | ".join(col_names)
        separator = "-" * len(header)
        lines = [header, separator]
        for row in rows:
            values = [str(v) if v is not None else "NULL" for v in row]
            lines.append(" | ".join(values))

        result = "\n".join(lines)
        if len(cursor.description) > limit:
            result += f"\n\n... (showing {limit} of more rows)"
        return result
    except sqlite3.Error as e:
        return f"SQLite error: {e}"
    except Exception as e:
        return f"Database error: {e}"
    finally:
        if conn:
            conn.close()


def list_tables_sqlite(database_path: str) -> str:
    return query_sqlite(
        database_path,
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name",
    )


def get_table_schema_sqlite(database_path: str, table_name: str) -> str:
    return query_sqlite(
        database_path,
        f"PRAGMA table_info('{table_name.replace(chr(39), chr(39)*2)}')",
    )
