"""Tool that lists every table in a given schema."""

from framework.agent import Tool
from framework.schema_catalog import get_catalog


def list_tables(schema_name: str) -> str:
    """Return the tables in ``schema_name``, one per line."""
    catalog = get_catalog()
    tables = catalog.tables(schema_name)
    if tables is None:
        available = ", ".join(catalog.schemas())
        return (
            f"Unknown schema '{schema_name}'. "
            f"Available schemas: {available}"
        )
    if not tables:
        return f"Schema '{schema_name}' has no tables."
    return "\n".join(tables)


LIST_TABLES: Tool = Tool(
    name="list_tables",
    description=(
        "List every table in a given schema. Use this after list_schemas "
        "to discover which tables live inside a schema of interest."
    ),
    parameters={
        "type": "object",
        "properties": {
            "schema_name": {
                "type": "string",
                "description": (
                    "Name of the schema whose tables should be listed "
                    "(e.g. 'financial')."
                ),
            },
        },
        "required": ["schema_name"],
    },
    function=list_tables,
)
