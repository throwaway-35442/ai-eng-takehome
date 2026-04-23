- The agent takes a query and needs to produce working sql that queries into the provided database.
- We want to support arbitrary datasets, so we need to be able to read or search the schema
  - the provided data has 672 tables across 77 schema
  - we have some functions already to list schemas, tables, and describe tables. make tools for reading those into context
- The business rules have a header that says which schema they apply to, need to parse that
  - preprocess all this into in-memory data?
  - readme describes running multi-threaded, probably don't want to continually re-open/close the database. can load all the schemas/indexes/business-rules into memory once at start
- we need to produce correct sql, so make a tool to run the query against the database and return any errors

BASIC TOOLS:

- shema query tool(s)
- run_sql tool
- business rules query tool - based on desired schema, load rules into context
