"""Tool for validating a SQL query before execution."""

from framework.agent import Tool
from framework.database import validate_query


def validate_sql(query: str) -> str:
    """Validate a SQL query for syntax errors using SQLGlot.

    Returns a success message or a description of the syntax error.
    """
    result = validate_query(query)
    if result.is_valid:
        return "SQL is valid."
    return f"SQL syntax error: {result.error_message}"


VALIDATE_SQL: Tool = Tool(
    name="validate_sql",
    description=(
        "Validate a SQL query for syntax errors before executing or submitting it. "
        "ALWAYS call this tool on your final query before calling execute_sql or "
        "submit_answer. Fix any reported errors before proceeding."
    ),
    parameters={
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "The SQL query string to validate.",
            },
        },
        "required": ["query"],
    },
    function=validate_sql,
)
