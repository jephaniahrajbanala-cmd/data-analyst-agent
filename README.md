# Data Analyst Agent

A sales analysis project built in small, testable steps. The CLI supports deterministic Pandas summaries and hosted model tool calling with a read-only SQL executor.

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

`src/sql_analysis.py` requests the revenue query through `src/sql_executor.py`, which owns the temporary database. The CLI exits with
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

## Hosted model providers

The CLI defaults to NVIDIA NIM model `nvidia/nemotron-3.5-lightning-30b-a3b`. Override it with `--model` if availability changes. Hosted options are `nvidia`, `openai`,
`gemini` and `anthropic`. OpenAI, Gemini and Claude require a model ID via
`--model`. Gemini and Claude use their OpenAI-compatible chat endpoints, which
have feature limitations. Model availability and tool support vary.

Get a NVIDIA developer API key from https://build.nvidia.com/ and set it in
your current PowerShell session. Never commit a key.

```powershell
$env:NVIDIA_API_KEY = "your-key"
.\.venv\Scripts\python.exe app.py --ask "What is total revenue?"
```

Other providers use `OPENAI_API_KEY`, `GEMINI_API_KEY` or `ANTHROPIC_API_KEY`.
Select one with `--provider` and provide its model ID with `--model`.

Hosted calls send the question, schema and SQL results to the provider. Use
authorized data only. API charges or limits may apply. NVIDIA's developer access
is for prototyping, research and testing. See its terms before production use.

`src/providers.py` handles HTTP and credentials. `src/agent.py` runs a bounded
tool loop and records evidence, token usage and latency. The answer is generated
from tool results but is not yet independently verified. Tests use mocked API
responses and do not make paid calls.

## Evaluation

The five development questions in `benchmarks/sales_v1.json` use the bundled
sales CSV. Expected rows were calculated independently. Check the reference SQL
without making API calls:

```powershell
.\.venv\Scripts\python.exe -m src.evaluate
```

To evaluate a hosted model, explicitly enable live calls:

```powershell
.\.venv\Scripts\python.exe -m src.evaluate --live --provider nvidia --output reports/nvidia.json
```

Live evaluation may consume API quota or incur charges. Optional
`--input-price` and `--output-price` are USD per million tokens and produce
an estimated cost from reported token usage. Without both prices, cost is null.

Result accuracy compares the last successful SQL result with expected rows.
For unsupported questions it checks for no successful SQL result, which is a
proxy for abstention. SQL request success counts rejected requests as failures.
The report includes answer text for review, but does not score prose or charts.
The benchmark is a development fixture and is too small for a final claim.


## 100,000-row benchmark

Generate the synthetic CSV locally. It is ignored by Git to keep the repository small.

```powershell
.\.venv\Scripts\python.exe -m src.generate_sales
```

The default seed is 2027. The generator creates one product line per order, with
seasonality, changing segment mix, repeat customers and fixed product prices.
The committed benchmark records the CSV's SHA-256 hash. Changing the dataset
requires a new benchmark version. Use `--force` only when intentionally replacing
an existing generated file.

Check all reference queries without making API calls:

```powershell
.\.venv\Scripts\python.exe -m src.evaluate --dataset data/generated/sales_100k.csv --benchmark benchmarks/sales_100k_v1.json --split all --output reports/large_reference.json
```

Start a small live development run:

```powershell
.\.venv\Scripts\python.exe -m src.evaluate --dataset data/generated/sales_100k.csv --benchmark benchmarks/sales_100k_v1.json --split dev --live --provider nvidia --limit 3 --output reports/large_nvidia_smoke.json
```

Remove `--limit 3` to run all 35 development questions. Use `--split heldout`
for the 15 held-out questions after tuning. These questions are public in the
repository, so the split relies on disciplined evaluation practice. Live calls
consume quota and may incur costs.

The 50 reference questions and SQL are defined in `src/build_large_benchmark.py`.
The committed JSON contains their expected results. The builder computes them
using trusted SQL independently of the model. To intentionally rebuild the same
file, use `python -m src.build_large_benchmark --force`.

The offline reference check validates benchmark wiring. Live result accuracy
measures the last successful SQL result. Unsupported cases require review of the
answer text. SQL activity is reported as a diagnostic only.


## Reviewing unsupported answers

A model may run a query and then correctly explain why the requested information
is unavailable. Conversely, a model can give an unsupported answer without running
SQL. Scoring version `evidence-v2` reports SQL result accuracy for answerable
questions and flags unsupported responses for human review. The no-successful-SQL
rate is diagnostic, not an abstention accuracy score.

Re-score an older saved report without making API calls:

```powershell
.\.venv\Scripts\python.exe -m src.audit_report reports/large_nvidia_smoke.json --benchmark benchmarks/sales_100k_v1.json --output reports/large_nvidia_rescored.json
```

The original report remains unchanged. Review each flagged answer for a clear
statement of missing information and no unsupported claim.
