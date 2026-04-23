## b49c5d2 — Add validate_sql and execute_sql tools; enforce validate→execute→submit workflow

Adds two new agent tools wrapping `framework.database` helpers:
- `validate_sql`: checks SQL syntax via SQLGlot before execution
- `execute_sql`: runs the query against DuckDB and returns a preview of up to 20 rows so the agent can confirm the results are correct

Updates the system prompt to mandate the `validate_sql → execute_sql → submit_answer` sequence on every query, and updates the `submit_answer` tool description to make those prerequisites explicit. Both tools are registered in `interactive.py` and `evaluation/evaluate.py`.

---

## 7a0a545 — Add schema-inspection tools backed by an in-memory catalog

Introduced three new agent tools — `list_schemas`, `list_tables`, and
`describe_table` — so the agent can discover the warehouse at runtime
instead of guessing table or column names. All three are served from a
process-wide `SchemaCatalog` in `framework/schema_catalog.py` that loads
every `(schema, table, column)` row in a single `information_schema`
query on first access, so subsequent tool calls do not reopen the DuckDB
file. The tools are registered in both `interactive.py` and
`evaluation/evaluate.py` alongside `submit_answer`.

(easy first 5: 3/5 right)
