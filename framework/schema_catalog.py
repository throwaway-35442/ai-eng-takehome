"""In-memory snapshot of the DuckDB warehouse's structural metadata and business rules.

The catalog is built once per process on first access. Subsequent lookups
(used by the agent's schema-inspection tools) are served from memory rather
than reopening a DuckDB connection on every tool call.

Business-rule guide files in GUIDES_PATH are parsed at build time and indexed
by schema name so the agent can retrieve relevant rules without loading all
50 guides into every prompt.
"""

from __future__ import annotations

import re
import threading
from dataclasses import dataclass
from pathlib import Path

import duckdb

from framework.database import DATABASE_PATH

# Directory containing per-schema business-rule markdown files.
GUIDES_PATH = Path(__file__).parent.parent / "evaluation" / "data" / "guides"


@dataclass(frozen=True, slots=True)
class ColumnInfo:
    """A single column's structural metadata."""

    name: str
    data_type: str
    nullable: bool


class SchemaCatalog:
    """Immutable snapshot of schemas → tables → ordered columns, plus business rules."""

    def __init__(
        self,
        entries: dict[str, dict[str, list[ColumnInfo]]],
        guides: dict[str, list[str]] | None = None,
    ) -> None:
        self._entries = entries
        # Keys are stored lowercase for case-insensitive lookup.
        self._guides: dict[str, list[str]] = guides or {}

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

    def get_guides(self, schema: str) -> list[str]:
        """Return all markdown rule sets that apply to this schema (case-insensitive).

        Returns an empty list if no rules are registered for the schema.
        A schema may have more than one guide if multiple guide files declared it.
        """
        return self._guides.get(schema.lower(), [])


def _parse_schemas_from_header(first_line: str) -> list[str]:
    """Extract schema names from a guide file's first-line header.

    Handles patterns like:
      # Title (SchemaName Database)
      # Title (SchemaA / SchemaB Databases)
      # Title (SchemaA / SchemaB)          ← no "Database" suffix

    Returns an empty list if no parenthetical is found.
    """
    m = re.search(r"\(([^)]+)\)", first_line)
    if not m:
        return []
    content = re.sub(r"\s+Databases?\s*$", "", m.group(1), flags=re.IGNORECASE).strip()
    return [s.strip() for s in content.split("/") if s.strip()]


def _load_guides(guides_path: Path) -> dict[str, list[str]]:
    """Read every .md file in guides_path and index them by schema name.

    Files whose first line contains no parenthetical schema declaration are
    skipped silently. The returned dict is keyed by schema.lower() so that
    lookups can be case-insensitive.
    """
    guides: dict[str, list[str]] = {}
    if not guides_path.exists():
        return guides

    for md_file in sorted(guides_path.glob("*.md")):
        try:
            text = md_file.read_text(encoding="utf-8")
        except OSError:
            continue

        first_line = text.splitlines()[0] if text else ""
        schemas = _parse_schemas_from_header(first_line)
        for schema in schemas:
            guides.setdefault(schema.lower(), []).append(text)

    return guides


def _build_catalog(database_path: Path, guides_path: Path) -> SchemaCatalog:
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

    guides = _load_guides(guides_path)
    return SchemaCatalog(entries, guides)


_catalog_lock = threading.Lock()
_catalog: SchemaCatalog | None = None


def get_catalog() -> SchemaCatalog:
    """Return the process-wide schema catalog, building it on first access."""
    global _catalog
    if _catalog is not None:
        return _catalog
    with _catalog_lock:
        if _catalog is None:
            _catalog = _build_catalog(DATABASE_PATH, GUIDES_PATH)
    return _catalog
