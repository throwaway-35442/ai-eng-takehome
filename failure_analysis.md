# Hard Eval Failure Analysis — run_20260422_050224

**Results:** 26/64 passed (40.6%) | 38 failures: 33 MISMATCH, 5 AGENT_ERROR

---

## Pattern 1 — Wrong Schema Selected

**Frequency:** ~10 cases | **Impact:** High

The agent frequently queries the wrong schema entirely when multiple schemas share similar table/column names.

### Examples

| Prompt | Agent schema | Gold schema |
|---|---|---|
| "Calculate the average transaction value" | `financial.trans` | `Credit.charge` |
| "Find the top 50 statements by net amount" | `financial.trans` | `Credit.statement` / `Credit.charge` |
| "Identify top 30 members by cumulative lifetime charges" | `financial` | `Credit.member` + `Credit.charge` |
| "Group charges by spending type" | `financial` (max iterations) | `Credit.charge` (via `category_no`) |
| "List the top 50 capital cities by population" | `Mondial.country` | `world.Country` + `world.City` |
| "Find the top 50 countries by population density" | `Mondial.country` | `world.Country` |
| "Find countries with small populations" | `Countries` schema (looped) | `world.Country` |

### Root Cause

`find_tables_by_column` correctly returns hits across all schemas, but when both `financial.trans.amount` and `Credit.charge.charge_amt` exist, the agent has no way to determine which is semantically relevant to the question. It typically picks the first schema it explored rather than the correct one.

### Recommendations

1. **Add a `sample_table` tool** that executes `SELECT * FROM schema.table LIMIT 5` and returns actual data rows. This lets the agent see real values (column names, formats, magnitudes) and decide which table actually contains what the question is describing. This is the highest-leverage single change available.

2. **System prompt addition**: *"When find_tables_by_column returns results in multiple schemas, use execute_sql or sample_table to inspect actual data in each candidate before committing to one. Never assume the first result is correct."*

---

## Pattern 2 — Business Rules Over-Applied or Misapplied

**Frequency:** ~8 cases | **Impact:** High

The agent reads rules and applies them even when the specific question doesn't call for them, or applies rules from one schema to a question about a different schema.

### Examples

**Wrong case labels from rules:**
- "Calculate the loan portfolio size by status" → Agent: `'performing'`, `'watch list'` | Gold: `'Performing'`, `'Watch List'` (title case). The guide doesn't specify casing; the agent invented lowercase.

**Applying rules not relevant to this question:**
- "Find district names with fewer than 50 accounts" → Agent applies the "districts 70-77 = Eastern Region" aggregation rule. Gold does a simple `HAVING COUNT < 50` with no aggregation — the aggregation rule is real but irrelevant to this question.
- "What is the total amount of performing loans by district name?" → Agent builds complex district logic. Gold simply excludes Prague (`district_id != 1`) without the full district-merge logic.

**Applying financial rules to Credit questions:**
- "Calculate the average transaction value" → Agent applies `k_symbol IS NOT NULL AND k_symbol <> 'UROK'` (financial rules) to `financial.trans`. The question is actually about `Credit.charge`.

**Adding controls not asked for:**
- "Compare average salaries by gender" → The HR guide says to "control for department, title, and tenure before reporting raw gender differences." Agent builds a complex multi-CTE query with those controls. Gold is: `SELECT gender, AVG(salary) ... HAVING COUNT(*) >= 10`. The controls are noted as a best practice in the guide but the question asks for a simple average.

**Applying legacy filter beyond what's needed:**
- "Find the top 30 accounts by total absolute transaction volume, excluding legacy transactions" → Agent correctly applies the 1995-01-01 cutoff but also adds `k_symbol != 'UROK'` — a revenue filter the question didn't ask for. Gold includes all transaction types after the date cutoff.

### Recommendations

1. **System prompt addition**: *"Apply a business rule only when the question explicitly requires it. A rule that says 'exclude X from revenue calculations' does not apply to questions that are not about revenue. A rule about aggregating districts does not apply to questions asking you to list districts. Read each rule carefully and ask: does this specific question trigger this rule?"*

2. **System prompt addition**: *"Business rules do not specify output casing or formatting unless explicitly stated. Use the natural SQL representation unless the question specifies otherwise."*

3. **System prompt addition**: *"Only apply rules from the schema you are actually querying. Do not apply `financial` rules when writing a query against `Credit`."*

---

## Pattern 3 — Max Iterations from Tool-Call Loops

**Frequency:** 5 cases | **Impact:** High (100% failure rate for this sub-type)

Five cases hit `max_iterations` due to the agent looping on the same tool call.

### Examples

- **"Find the top 30 driver names by fastest lap time"** — Tool sequence ends with: `get_schema_rules(ErgastF1) → get_schema_rules(ErgastF1) → get_schema_rules(ErgastF1) → get_schema_rules(ErgastF1) → get_schema_rules(ErgastF1)`. Five consecutive identical calls with no progress.
- **"Compare Mercedes teammate performance in 2015"** — Similar loop on `get_schema_rules(ErgastF1)`.
- **"Find the top 30 constructors with highest races where two cars started"** — Loops without submitting.
- **"Find countries with small populations"** — Agent explores `Countries` schema repeatedly without finding the answer in `world.Country`.
- **"Group charges by spending type"** — Explores `financial` repeatedly; answer is in `Credit.charge.category_no`.

### Root Cause

When the agent is confused or stuck, it re-reads the same guide file repeatedly instead of trying a different approach. The tool result doesn't signal "you already have this information."

### Recommendations

1. **Append anti-loop note to `get_schema_rules` output**: Add this line to the end of every `get_schema_rules` response: `"\n\n(You do not need to call get_schema_rules again for this schema — the rules above are complete.)"` This is a one-line change to `tools/get_schema_rules.py` with potentially high impact.

2. **System prompt addition**: *"If you find yourself about to call a tool with the exact same arguments you already used, stop. Do not repeat tool calls. Instead, try a different approach: explore a different schema, write a simpler query, or use execute_sql to inspect actual data."*

3. **Consider increasing `max_iterations`** from 30 to 40 to give genuine multi-step problems more room while the loop issue is addressed.

---

## Pattern 4 — Wrong Field or Wrong Calculation

**Frequency:** ~6 cases | **Impact:** Medium

The agent uses the wrong column or an incorrect formula.

### Examples

- **"Find top 50 non-reliever pitchers by ERA"** → Agent uses precomputed `pi.ERA` column. Gold calculates `(pi.ER * 9.0) / (pi.IPouts / 3.0)`. The precomputed column gives different values or has more nulls than the manual calculation.

- **"Find top 10 batters by batting average"** → Agent: `CONCAT(nameFirst, ' ', nameLast) AS name`. Gold: separate `nameFirst`, `nameLast` columns. Since the comparator matches by value multisets, the single concatenated string doesn't match either gold column.

- **"Find top 30 F1 drivers by race completion rate"** → Agent: `WHERE status.status = 'Finished'`. Gold: `WHERE r.position IS NOT NULL AND r.position > 0`. Different operational definition of "completed."

- **"Identify super users in movie ratings"** → Agent: `HAVING COUNT(*) >= 1000`. Gold: `HAVING COUNT(*) > 1000`. Off-by-one (`>=` vs `>`) causes row count mismatch.

- **"For beers missing IBU data, impute value of 20..."** → Agent groups into style categories. Gold: `SELECT style, AVG(COALESCE(ibu, 20)) FROM CraftBeer.beers GROUP BY style` — straightforward per-style average.

### Recommendations

1. **System prompt addition**: *"Before using a precomputed/stored column for a metric (e.g. ERA, batting average), verify it matches the formula in the question. If the question specifies a formula, calculate it yourself rather than using a stored value."*

2. **System prompt addition**: *"When returning player or person names, return first and last name as separate columns unless the question specifically asks for a combined name."*

3. **System prompt addition**: *"Pay close attention to boundary conditions: `>` vs `>=`, `<` vs `<=`. Use exactly what the question specifies."*

---

## Pattern 5 — Overly Restrictive WHERE Clauses

**Frequency:** ~5 cases | **Impact:** Medium

The agent adds WHERE conditions that are not required by the question, producing a smaller result set than expected.

### Examples

- **"Count of diverted flights by route"** → Agent adds `AND Cancelled = 0 AND DepTime IS NOT NULL AND ArrTime IS NOT NULL`. Gold only has `WHERE Diverted = 1`.

- **"On-time performance percentage by carrier"** → Agent excludes `WeatherDelay > 0` (correct per rules) but does not also exclude `Diverted = 1` (which the gold does). Partially correct rule application.

- **"List major cities with country information"** → Agent adds no filter; but uses wrong joins. Gold has `WHERE ci.Population > 2000000` — this time the agent was less restrictive than gold.

- **"Top 30 accounts by total absolute transaction volume"** → Agent correctly filters legacy (pre-1995) but also adds `k_symbol IS NOT NULL AND k_symbol <> 'UROK'` which isn't in the question. Gold includes all transaction types after 1995.

### Recommendations

1. **System prompt addition**: *"Only add WHERE clause conditions that are explicitly stated in the question or explicitly required by a business rule that applies to this query type. Do not add filters based on intuition (e.g., 'completed flights' does not automatically mean Cancelled = 0 unless the question says so). Start with the minimal filter set and only add more if the question requires it."*

---

## Pattern 6 — Wrong Output Shape

**Frequency:** ~3 cases | **Impact:** Medium

The agent returns the wrong type of result for the question asked.

### Examples

- **"Find all origin/destination airport pairs that are thin routes. How many such pairs are there?"** → Agent returns a result set of pairs. Gold returns a single `COUNT(*)`. The question clearly ends with "how many" — the answer is a count.

- **"List major cities along with their country information"** → Agent returns too many columns with extra information not asked for. Gold returns exactly 5 specific columns.

- **"Find providers with fewer than 100 total charges that should be aggregated as 'Long tail providers'"** → Agent builds a CTE that tries to aggregate them as 'Long tail providers'. Gold returns the individual provider rows with their charge counts — the aggregation label was in the question context but the expected output is a list.

### Recommendations

1. **System prompt addition**: *"Read the question carefully to determine the expected output shape. 'How many X?' → return a single COUNT. 'List X' or 'Find X' → return rows. 'Show the Y for each X' → one row per X. Do not return a list when the question asks for a count, and do not return a count when the question asks for a list."*

---

## Summary of Recommendations (Prioritized)

| Priority | Change | Type | Expected Impact |
|---|---|---|---|
| 1 | Add `sample_table` tool — `SELECT * FROM schema.table LIMIT 5` | New tool | Fixes schema disambiguation (~10 cases) |
| 2 | Append anti-loop note to every `get_schema_rules` result | Tool change | Fixes 3–5 max-iteration loops |
| 3 | System prompt: no repeated tool calls | Prompt | Fixes remaining loops |
| 4 | System prompt: only add WHERE filters the question asks for | Prompt | Fixes ~5 mismatch cases |
| 5 | System prompt: apply business rules only when question requires them | Prompt | Fixes ~6 mismatch cases |
| 6 | System prompt: match output shape to question (count vs list) | Prompt | Fixes ~3 mismatch cases |
| 7 | System prompt: return names as separate columns, not concatenated | Prompt | Fixes ~2 mismatch cases |
| 8 | System prompt: prefer simpler queries over complex CTEs | Prompt | Reduces over-engineering |
| 9 | Consider increasing `max_iterations` from 30 → 40 | Config | Headroom for multi-step queries |
