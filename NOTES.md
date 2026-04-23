- The agent takes a query and needs to produce working sql that queries into the provided database.
- We want to support arbitrary datasets, so we need to be able to read or search the schema
  - the provided data has 672 tables across 77 schema
  - we have some functions already to list schemas, tables, and describe tables. make tools for reading those into context
- The business rules have a header that says which schema they apply to, need to parse that
  - preprocess all this into in-memory data?
  - readme describes running multi-threaded, probably don't want to continually re-open/close the database. can load all the schemas/indexes/business-rules into memory once at start
  - (actually, 6 have missing or differently-formatted headers)
    - ex: basketball_reporting says is refers to "all basketball analytics", and there's a Basketball_women schema. How to encode/store this?
    - ex: IMDB / MovieLens probably should be used with the imdb_MovieLens and also imdb_ijs schemas
  - RAG could be an option here, but that's pretty heavyweight for this exercise
  - going to start with deterministic lookup based on header. could later augment with RAG
- we need to produce correct sql, so make a tool to run the query against the database and return any errors
- seeing the agent try to use the wrong schema and table, when columns are referenced in the question. New tool for looking up schemas and tools from the column names
- check out llm.py config settings
  - adjust temperature?
  - compress_keep_recent=3, just 3 tool results is pretty low

(skipping tests for this in the interest of time)

BASIC TOOLS:

- schema query tool(s)
  - schema search by column name
- run_sql tool (and validate)
- business rules query tool - based on desired schema, load rules into context

later idea:
give claude access to evaluation script, tell it to generate ideas and implement as needed to iterate against the metrics
