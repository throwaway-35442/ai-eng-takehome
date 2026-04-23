"""Tool for retrieving business rules and data conventions for a schema."""

from framework.agent import Tool
from framework.schema_catalog import get_catalog

_SEPARATOR = "\n\n---\n\n"


def get_schema_rules(schema_name: str) -> str:
    """Return all business-rule markdown for the given schema (case-insensitive).

    Multiple guide files may apply to the same schema; they are joined with a
    separator. Returns an informational message when no rules are found.
    """
    guides = get_catalog().get_guides(schema_name)
    if not guides:
        return (
            f"No business rules found for schema '{schema_name}'. "
            "Proceed using standard SQL conventions."
        )
    return _SEPARATOR.join(guides) + f"---\n\n(You do not need to call get_schema_rules again for {schema_name} — the rules above are complete.)"


GET_SCHEMA_RULES: Tool = Tool(
    name="get_schema_rules",
    description=(
        "Retrieve the business rules and data conventions that apply to a given "
        "schema. ALWAYS call this tool before writing any SQL query for a schema "
        "to ensure your query respects the documented rules (e.g. which statuses "
        "to include, how to classify records, aggregation conventions). "
        "Returns the full markdown rule set(s), or a message if no rules are "
        "registered for that schema."
    ),
    parameters={
        "type": "object",
        "properties": {
            "schema_name": {
                "type": "string",
                "description": (
                    "Name of the schema to look up rules for (case-insensitive). "
                    "E.g. 'financial', 'employee', 'ErgastF1'."
                ),
            },
        },
        "required": ["schema_name"],
    },
    function=get_schema_rules,
)
