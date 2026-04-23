"""Tool that describes a table's columns and their data types."""

from framework.agent import Tool
from framework.schema_catalog import get_catalog


def describe_table(schema_name: str, table_name: str) -> str:
    """Return one line per column formatted as ``name (TYPE[, nullable])``."""
    catalog = get_catalog()
    tables = catalog.tables(schema_name)
    if tables is None:
        available = ", ".join(catalog.schemas())
        return (
            f"Unknown schema '{schema_name}'. "
            f"Available schemas: {available}"
        )
    columns = catalog.columns(schema_name, table_name)
    if columns is None:
        siblings = ", ".join(tables) if tables else "(none)"
        return (
            f"Unknown table '{schema_name}.{table_name}'. "
            f"Tables in '{schema_name}': {siblings}"
        )
    if not columns:
        return f"Table '{schema_name}.{table_name}' has no columns."
    return "\n".join(catalog.format_columns(columns))


DESCRIBE_TABLE: Tool = Tool(
    name="describe_table",
    description=(
        "Describe a table's columns and their data types. Returns one "
        "line per column formatted as 'name (TYPE[, nullable])'. Use "
        "this before writing a SQL query so column names and types are "
        "known rather than guessed."
    ),
    parameters={
        "type": "object",
        "properties": {
            "schema_name": {
                "type": "string",
                "description": "Schema containing the table (e.g. 'financial').",
            },
            "table_name": {
                "type": "string",
                "description": "Name of the table to describe (e.g. 'account').",
            },
        },
        "required": ["schema_name", "table_name"],
    },
    function=describe_table,
)
