"""In-memory snapshot of the DuckDB warehouse's structural metadata.

The catalog is built once per process on first access. Subsequent lookups
(used by the agent's schema-inspection tools) are served from memory rather
than reopening a DuckDB connection on every tool call.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from pathlib import Path

import duckdb

from framework.database import DATABASE_PATH


@dataclass(frozen=True, slots=True)
class ColumnInfo:
    """A single column's structural metadata."""

    name: str
    data_type: str
    nullable: bool


class SchemaCatalog:
    """Immutable snapshot of schemas → tables → ordered columns."""

    def __init__(self, entries: dict[str, dict[str, list[ColumnInfo]]]) -> None:
        self._entries = entries

    def schemas(self) -> list[str]:
        """Return all schema names, sorted."""
        return sorted(self._entries.keys())

    def tables(self, schema: str) -> list[str] | None:
        """Tables in a schema, sorted. Returns None if the schema is unknown."""
        schema_tables = self._entries.get(schema)
        if schema_tables is None:
            return None
        return sorted(schema_tables.keys())

    def columns(self, schema: str, table: str) -> list[ColumnInfo] | None:
        """Ordered columns for a table. Returns None if schema or table is unknown."""
        schema_tables = self._entries.get(schema)
        if schema_tables is None:
            return None
        return schema_tables.get(table)

    @staticmethod
    def format_columns(columns: list[ColumnInfo]) -> list[str]:
        """Format columns as 'name (TYPE[, nullable])' strings."""
        result: list[str] = []
        for col in columns:
            nullable_str = ", nullable" if col.nullable else ""
            result.append(f"{col.name} ({col.data_type}{nullable_str})")
        return result


def _build_catalog(database_path: Path) -> SchemaCatalog:
    """Load every schema/table/column in a single query and build a catalog."""
    conn = duckdb.connect(str(database_path), read_only=True)
    try:
        rows = conn.execute(
            """
            SELECT
                c.table_schema,
                c.table_name,
                c.column_name,
                c.data_type,
                c.is_nullable
            FROM information_schema.columns AS c
            JOIN information_schema.tables AS t
              ON c.table_schema = t.table_schema
             AND c.table_name = t.table_name
            WHERE t.table_type = 'BASE TABLE'
              AND c.table_schema NOT IN ('information_schema', 'pg_catalog')
            ORDER BY c.table_schema, c.table_name, c.ordinal_position
            """
        ).fetchall()
    finally:
        conn.close()

    entries: dict[str, dict[str, list[ColumnInfo]]] = {}
    for schema_name, table_name, col_name, data_type, is_nullable in rows:
        schema_tables = entries.setdefault(schema_name, {})
        column_list = schema_tables.setdefault(table_name, [])
        column_list.append(
            ColumnInfo(
                name=col_name,
                data_type=data_type,
                nullable=(is_nullable == "YES"),
            )
        )
    return SchemaCatalog(entries)


_catalog_lock = threading.Lock()
_catalog: SchemaCatalog | None = None


def get_catalog() -> SchemaCatalog:
    """Return the process-wide schema catalog, building it on first access."""
    global _catalog
    if _catalog is not None:
        return _catalog
    with _catalog_lock:
        if _catalog is None:
            _catalog = _build_catalog(DATABASE_PATH)
    return _catalog
