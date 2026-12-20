# Data Analyst Agent

A sales analysis project built in small, testable steps. The current version is a local CLI with deterministic Pandas summaries. It does not use an LLM yet.

## Setup on Windows

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

To analyze another file

```powershell
.\.venv\Scripts\python.exe app.py --csv path\to\sales.csv
```

## Supported summaries

| Summary | Required columns |
| --- | --- |
| Total revenue | quantity, unit_price |
| Profit by product | product, quantity, unit_price, unit_cost |
| Monthly revenue | date, quantity, unit_price |
| Revenue by segment | segment, quantity, unit_price |

Dates use YYYY-MM-DD. Revenue is quantity times unit price. Profit is quantity times the difference between unit price and unit cost. Monetary units follow the input data.

A missing column or invalid value skips only summaries that need it. No rows are silently dropped. Numeric calculations currently use floating point, which is suitable for this learning prototype and may need decimal or integer minor units for accounting.

## Components

- `src/data_loader.py` reads CSV files.
- `src/data_validator.py` reports missing columns from the full sample schema.
- `src/sales_analysis.py` checks each summary's requirements and calculates available results.
- `app.py` connects the components and prints the report.
- `tests/` checks calculations and partial-data behavior.

## SQLite cross-check

When total revenue is available, the CLI calculates it again with
`SELECT SUM(quantity * unit_price) FROM sales` in an in-memory SQLite database.
It reports the two totals and whether they match within a floating-point tolerance.
The check shares input validation with Pandas. Agreement does not prove that the
business definition or input data is correct.

`src/sql_analysis.py` owns the temporary database and query. The CLI exits with
status 2 if verification fails or the totals disagree.

## Read-only SQL executor

`src/sql_executor.py` loads a DataFrame into a fresh in-memory SQLite database
and executes one query. It restricts reads to the sales table and allows a limited
set of functions. It returns column names, rows, truncation status and elapsed
query time. The default limit is 200 rows and 2 seconds. Loading the DataFrame is
outside that time limit. This is a local prototype, not a hardened sandbox for
untrusted multi-user workloads. Arbitrary Python execution is unsupported.

The revenue cross-check now uses the executor. Tests cover valid queries, rejected
writes and access attempts, timeouts and result truncation.

## Model interface

`src/agent_contract.py` builds messages from column names and Pandas dtypes
without including data rows. It defines a `run_sql` tool and dispatches requests
through the read-only executor. The tool returns SQL, columns, rows, truncation
status and elapsed time.

This is a provider-independent contract. No model API is connected yet. A future
adapter will translate the tool definition into the provider's format, send
messages and return tool results to the model. Query results may contain sensitive
data, so review what is sent before enabling an external API.
