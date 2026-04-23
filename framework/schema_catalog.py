"""In-memory snapshot of the DuckDB warehouse's structural metadata and business rules.

The catalog is built once per process on first access. Subsequent lookups
(used by the agent's schema-inspection tools) are served from memory rather
than reopening a DuckDB connection on every tool call.

Business-rule guide files in GUIDES_PATH are parsed at build time and indexed
by schema name. Files whose first-line header has no parenthetical schema
declaration are resolved via an LLM call if an API key has been registered
(via register_api_key) before the first get_catalog() call.
"""

from __future__ import annotations

import json
import logging
import re
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import duckdb

from framework.database import DATABASE_PATH
from framework.llm import OpenRouterClient, OpenRouterConfig

_logger = logging.getLogger(__name__)

# Directory containing per-schema business-rule markdown files.
GUIDES_PATH = Path(__file__).parent.parent / "evaluation" / "data" / "guides"

# API key registered by Agent.__init__ so the catalog build can make LLM calls
# for guide files whose schema cannot be determined from the header alone.
_pending_api_key: str | None = None
_api_key_lock = threading.Lock()


def register_api_key(api_key: str) -> None:
    """Register the OpenRouter API key for use during catalog build.

    Called by Agent.__init__ before any tool can trigger get_catalog().
    Idempotent — all agents share the same key, so repeated calls are harmless.
    """
    global _pending_api_key
    with _api_key_lock:
        _pending_api_key = api_key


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


# ---------------------------------------------------------------------------
# Guide loading helpers
# ---------------------------------------------------------------------------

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


def _extract_json_array(text: str) -> list[Any]:
    """Parse a JSON array from text, with a regex fallback for wrapped output."""
    try:
        result = json.loads(text.strip())
        if isinstance(result, list):
            return result
    except json.JSONDecodeError:
        pass
    m = re.search(r"\[.*?\]", text, re.DOTALL)
    if m:
        try:
            result = json.loads(m.group())
            if isinstance(result, list):
                return result
        except json.JSONDecodeError:
            pass
    return []


def _resolve_schemas_via_llm(
    content: str,
    all_schemas: list[str],
    api_key: str,
) -> list[str]:
    """Ask an LLM which schemas a guide file applies to.

    Used only for files whose first-line header has no parseable schema
    declaration. Returns a (possibly empty) list of validated schema names.
    """
    config = OpenRouterConfig(
        api_key=api_key,
        temperature=0.0,
        max_tokens=256,
        first_token_timeout=60.0,
    )
    client = OpenRouterClient(config)

    schema_list = "\n".join(f"- {s}" for s in sorted(all_schemas))
    messages: list[dict[str, Any]] = [
        {
            "role": "system",
            "content": (
                "You are a database schema classifier. Given a business rules document "
                "and a list of database schema names, identify which schemas these rules "
                "explicitly apply to. Return ONLY a JSON array of schema name strings "
                "(may be empty: []). Do not speculate — only include schemas that are "
                "directly and clearly referenced in the document."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Business rules document:\n\n{content}\n\n"
                f"Available schemas:\n{schema_list}\n\n"
                'Which schemas do these rules apply to? Respond with a JSON array only, '
                'e.g. ["financial"] or ["Basketball_women", "Hockey"] or [].'
            ),
        },
    ]

    try:
        full_content = ""
        for chunk in client.chat_completion_stream(messages):
            if chunk.content:
                full_content += chunk.content
        schemas = _extract_json_array(full_content.strip())
        valid = [s for s in schemas if isinstance(s, str) and s in all_schemas]
        return valid
    except Exception as exc:
        _logger.warning("LLM schema resolution failed: %s", exc)
        return []
    finally:
        client.close()


def _load_guides(
    guides_path: Path,
    all_schemas: list[str],
    api_key: str | None = None,
) -> dict[str, list[str]]:
    """Read every .md file in guides_path and index them by schema name.

    Files whose first line contains no parseable parenthetical schema declaration
    are resolved via LLM if api_key is provided, otherwise skipped silently.
    The returned dict is keyed by schema.lower() for case-insensitive lookups.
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

        if not schemas:
            if api_key:
                _logger.info(
                    "No schema header in %s — resolving via LLM...", md_file.name
                )
                schemas = _resolve_schemas_via_llm(text, all_schemas, api_key)
                _logger.info(
                    "LLM resolved %s → %s",
                    md_file.name,
                    schemas if schemas else "(no schemas)",
                )
            else:
                continue

        for schema in schemas:
            guides.setdefault(schema.lower(), []).append(text)

    return guides


# ---------------------------------------------------------------------------
# Catalog build and singleton
# ---------------------------------------------------------------------------

def _build_catalog(
    database_path: Path,
    guides_path: Path,
    api_key: str | None = None,
) -> SchemaCatalog:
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

    all_schemas = list(entries.keys())
    guides = _load_guides(guides_path, all_schemas, api_key)
    return SchemaCatalog(entries, guides)


_catalog_lock = threading.Lock()
_catalog: SchemaCatalog | None = None


def get_catalog() -> SchemaCatalog:
    """Return the process-wide schema catalog, building it on first access.

    If register_api_key() has been called before this point, the catalog
    build will include LLM-based schema resolution for guide files that
    lack a parseable header declaration.
    """
    global _catalog
    if _catalog is not None:
        return _catalog
    with _catalog_lock:
        if _catalog is None:
            with _api_key_lock:
                api_key = _pending_api_key
            _catalog = _build_catalog(DATABASE_PATH, GUIDES_PATH, api_key)
    return _catalog
