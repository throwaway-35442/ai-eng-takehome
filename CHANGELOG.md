## 7a0a545 — Add schema-inspection tools backed by an in-memory catalog

Introduced three new agent tools — `list_schemas`, `list_tables`, and
`describe_table` — so the agent can discover the warehouse at runtime
instead of guessing table or column names. All three are served from a
process-wide `SchemaCatalog` in `framework/schema_catalog.py` that loads
every `(schema, table, column)` row in a single `information_schema`
query on first access, so subsequent tool calls do not reopen the DuckDB
file. The tools are registered in both `interactive.py` and
`evaluation/evaluate.py` alongside `submit_answer`.
