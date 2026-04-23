## 4890832 - SQL instructions

- be more specific about how to create the right calculation, not being overly restrictive with WHERE clauses, and confirming the output shape matches the instructions

(eval hard: 32/64)
(eval easy: 43/64)

## a574dc7 - Application of business rules and additional instructions for tool calling

- more specific about when a business rule should be applied
- specific instructions about repeated tool calls, bump up max_iterations

## ec2c545 — Add sample_table tool for schema disambiguation

Adds `tools/sample_table.py`: a new tool that executes
`SELECT * FROM schema.table LIMIT 10` and returns the results in the
same pipe-separated format as `execute_sql`. This lets the agent inspect
real data values from candidate tables before committing to a schema,
addressing the most common failure pattern where the agent selected the
wrong schema (e.g. `financial.trans` vs `Credit.charge`) when
`find_tables_by_column` returned matches in multiple schemas.

Updates the system prompt Step 2 to mention `sample_table` and instructs
the agent to call it on each candidate table when `find_tables_by_column`
returns multi-schema matches. Registered in both `interactive.py` and
`evaluation/evaluate.py`.

(hard first 5: 3/5 correct)

---

## fc0de1a — Add LLM-based schema resolution for guide files without explicit headers

4 guide files (`financial_operations.md`, `basketball_reporting.md`,
`hockey_analytics.md`, `yelp_review_standards.md`) have no parenthetical schema
declaration in their first line and were previously uncatalogued. Adds
`_resolve_schemas_via_llm()` to `schema_catalog.py`: when a guide file's header
can't be parsed, the LLM is given the full file content and the complete list of
schema names and asked to return a JSON array of schemas the rules explicitly
apply to (no speculation).

The API key is propagated to the catalog build via a new `register_api_key()`
function. `Agent.__init__` calls `register_api_key()` so the key is always set
before any tool triggers `get_catalog()`. The catalog is built exactly once
(protected by the existing `_catalog_lock`), so LLM resolution runs at most once
per process regardless of thread count. If no key is registered (e.g. during
tests), the 4 files are skipped as before.

(hard first 5: 3/5 correct)
(hard: 26/64)
(easy: 40/64)

---

## 109d350 — Add guide catalog and get_schema_rules tool for business-rule retrieval

Extends `SchemaCatalog` in `framework/schema_catalog.py` to load all business-rule
markdown files from `evaluation/data/guides/` at catalog build time. Each file's
first line is parsed for a parenthetical schema declaration (e.g.
`(employee Database)` or `(world / Countries Databases)`) to determine which
schemas it applies to; files without a parseable declaration are skipped
gracefully (4 of 50 files fall into this category due to non-conforming headers).
The 46 parseable files are indexed by lowercased schema name for case-insensitive
lookup.

Adds a `get_schema_rules` tool that returns the full markdown rule set(s) for a
given schema, and updates the system prompt to make it step 1 of the mandatory
tool sequence — ensuring the agent always reads applicable business rules before
writing SQL. Registered in `interactive.py` and `evaluation/evaluate.py`.

(hard first 5: 3/5 correct)

---

## 2f7e216 — Add find_tables_by_column tool for cross-warehouse column search

Adds a tool that does a case-insensitive substring search across every schema
and table in the in-memory `SchemaCatalog`, returning `(schema, table)` pairs
where any column name contains the search term, along with the specific matching
column names. This lets the agent locate relevant tables by concept (e.g.
"carrier", "district", "status") instead of iterating through all 76 schemas
manually. Registered in `interactive.py` and `evaluation/evaluate.py`.

(easy first 5: 5/5 correct)
(hard first 5: 2/5 correct)

---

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
