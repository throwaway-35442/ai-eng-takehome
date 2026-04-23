"""Tool for previewing a small sample of rows from a table."""

from framework.agent import Tool
from framework.database import execute_query


def sample_table(schema_name: str, table_name: str) -> str:
    result = execute_query(f'SELECT * FROM "{schema_name}"."{table_name}" LIMIT 10')
    if not result.is_success:
        return f"Error sampling {schema_name}.{table_name}: {result.error_message}"
    df = result.dataframe
    assert df is not None
    nrows, ncols = df.shape
    header = " | ".join(df.columns)
    rows = "\n".join(" | ".join(str(v) for v in row) for row in df.iter_rows())
    return f"{nrows} rows × {ncols} cols\n{header}\n{rows}"


SAMPLE_TABLE: Tool = Tool(
    name="sample_table",
    description=(
        "Return up to 10 sample rows from a table so you can inspect real data values. "
        "Use this during schema exploration when find_tables_by_column returns matches "
        "in multiple schemas and you need to determine which schema's data actually "
        "matches the question. Call it for each candidate table before committing to "
        "a schema. Do not use this as a substitute for execute_sql when writing your "
        "final answer."
    ),
    parameters={
        "type": "object",
        "properties": {
            "schema_name": {
                "type": "string",
                "description": "The schema containing the table.",
            },
            "table_name": {
                "type": "string",
                "description": "The table to sample.",
            },
        },
        "required": ["schema_name", "table_name"],
    },
    function=sample_table,
)
