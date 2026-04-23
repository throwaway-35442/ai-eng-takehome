"""Tool for finding schemas and tables that contain a given column name."""

from framework.agent import Tool
from framework.schema_catalog import get_catalog


def find_tables_by_column(column_name: str) -> str:
    """Return every (schema, table) whose columns contain ``column_name`` as a substring.

    Matching is case-insensitive. Results include the matching column names
    so the caller knows which columns triggered the match.
    """
    term = column_name.lower()
    catalog = get_catalog()

    lines: list[str] = []
    for schema in catalog.schemas():
        tables = catalog.tables(schema)
        if not tables:
            continue
        for table in tables:
            columns = catalog.columns(schema, table)
            if not columns:
                continue
            matched = [col.name for col in columns if term in col.name.lower()]
            if matched:
                cols_str = ", ".join(matched)
                lines.append(f"({schema}, {table})  — matching columns: {cols_str}")

    if not lines:
        return f"No tables found with a column matching '{column_name}'."
    return "\n".join(lines)


FIND_TABLES_BY_COLUMN: Tool = Tool(
    name="find_tables_by_column",
    description=(
        "Search every schema and table for columns whose names contain the given "
        "substring (case-insensitive). Returns a list of (schema, table) pairs "
        "together with the matching column names. Useful for locating which tables "
        "hold a particular concept (e.g. 'carrier', 'district', 'status') without "
        "having to inspect every schema manually."
    ),
    parameters={
        "type": "object",
        "properties": {
            "column_name": {
                "type": "string",
                "description": (
                    "Column name substring to search for (case-insensitive). "
                    "E.g. 'account' matches account_id, account_no, savings_account."
                ),
            },
        },
        "required": ["column_name"],
    },
    function=find_tables_by_column,
)
