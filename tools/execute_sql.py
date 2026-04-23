"""Tool for executing a SQL query against the warehouse and previewing results."""

from framework.agent import Tool
from framework.database import execute_query

# Maximum number of result rows to show in the tool output.
_MAX_DISPLAY_ROWS = 20


def execute_sql(query: str) -> str:
    """Execute a SQL query and return a preview of the results.

    Shows up to 20 rows. Returns an error message if execution fails.
    """
    result = execute_query(query)
    if not result.is_success:
        return f"Execution error: {result.error_message}"

    df = result.dataframe
    if df is None:
        return "Execution error: no data returned."

    total_rows, total_cols = df.shape
    col_names = df.columns

    lines: list[str] = [
        f"{total_rows} row(s) × {total_cols} column(s)",
        "",
    ]

    # Header row
    lines.append(" | ".join(col_names))
    lines.append("-+-".join("-" * max(len(c), 6) for c in col_names))

    display_rows = min(total_rows, _MAX_DISPLAY_ROWS)
    for i in range(display_rows):
        row_vals = [str(df[col][i]) for col in col_names]
        lines.append(" | ".join(row_vals))

    if total_rows > _MAX_DISPLAY_ROWS:
        lines.append(f"... ({total_rows - _MAX_DISPLAY_ROWS} more rows not shown)")

    return "\n".join(lines)


EXECUTE_SQL: Tool = Tool(
    name="execute_sql",
    description=(
        "Execute a SQL query against the warehouse and preview up to 20 rows of "
        "results. ALWAYS call validate_sql first, then call this tool to confirm "
        "the query runs without errors and returns the expected data. Only call "
        "submit_answer after this tool confirms the results look correct."
    ),
    parameters={
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "The SQL query to execute.",
            },
        },
        "required": ["query"],
    },
    function=execute_sql,
)
