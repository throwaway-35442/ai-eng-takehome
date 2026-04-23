"""Tool that lists every schema (database) available in the warehouse."""

from framework.agent import Tool
from framework.schema_catalog import get_catalog


def list_schemas() -> str:
    """Return the names of every schema in the warehouse, one per line."""
    schemas = get_catalog().schemas()
    if not schemas:
        return "No schemas available."
    return "\n".join(schemas)


LIST_SCHEMAS: Tool = Tool(
    name="list_schemas",
    description=(
        "List every schema (database) available in the warehouse. "
        "Call this first to discover what data is available before "
        "drilling into tables or columns."
    ),
    parameters={
        "type": "object",
        "properties": {},
    },
    function=list_schemas,
)
