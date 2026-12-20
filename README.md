# Data Analyst Agent

A research workspace for asking questions about CSV datasets, inspecting the SQL behind answers and evaluating model results against known outputs. The Streamlit dashboard works with general tabular data and includes a synthetic sales demo. The original sales CLI and benchmarks remain available.

## Start the dashboard

Use Python 3.11 or newer. On Windows PowerShell, from the repository root

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-ui.txt
.\.venv\Scripts\python.exe -m streamlit run dashboard.py
```

Open the local URL printed by Streamlit. On macOS or Linux, use `.venv/bin/python` in place of the Windows executable.

## Explore the workspace

- **Dataset overview** loads the built-in demo or a UTF-8 CSV up to 50 MB, 200,000 rows and 200 columns. Inspect missing values, types, distributions and a preview. Add column descriptions and business definitions for the model.
- **Ask analyst** connects to a hosted model after you enable consent. The agent requests read-only SQL, receives actual results and presents its answer with SQL evidence. Follow-up questions include recent conversation context. Requested charts can be displayed from suitable query results.
- **SQL workbench** runs local SQLite queries against the table named `dataset`. Inspect and download results, and chart numeric columns.
- **Evaluation** downloads a benchmark template, checks reference SQL and optionally runs a live model benchmark. Results can be downloaded as JSON. Existing sales benchmarks use the `sales` table, which you can select in the evaluation tab.

Local profiling and SQL need no API key. The demo is synthetic. Uploaded data and session history stay in the running Streamlit session until you send a hosted request. Hosted requests send the question, schema, optional definitions, recent context and SQL results to the selected provider. Review data sensitivity and provider terms first.

## Connect a model

Select NVIDIA, OpenAI, Gemini or Anthropic in the sidebar. NVIDIA has a default model ID. Other providers require a model ID supporting tool calling through the provider's compatible endpoint. Availability and quotas depend on the account. Enter the key in the password field or set the corresponding environment variable before starting Streamlit

```powershell
$env:NVIDIA_API_KEY = "your-key"
.\.venv\Scripts\python.exe -m streamlit run dashboard.py
```

Other variables are `OPENAI_API_KEY`, `GEMINI_API_KEY` and `ANTHROPIC_API_KEY`. Keys entered in the UI are held in session state and are excluded from reports. Never commit keys. Hosted calls may incur charges or consume quota.

## Benchmark format

Download the template in Evaluation and edit the cases. Each answerable case needs an ID, question, reference SQL and expected rows in column order. Set `expected_rows` to null for unsupported questions that need human review. An optional `dataset_sha256` binds the benchmark to the CSV bytes. For example

```json
{
  "version": "custom-v1",
  "cases": [
    {
      "id": "count-01",
      "question": "How many rows are there?",
      "reference_sql": "SELECT COUNT(*) FROM dataset",
      "expected_rows": [[5000]]
    }
  ]
}
```

Use the actual expected count for your dataset. Set `unordered` to true when row order is irrelevant. Reference checks compare SQL results against expected rows. Live scoring compares the last successful SQL result against those rows and records SQL success, latency and optional token-cost estimates. An optional `expected_chart` object with `x`, `y` and `kind` (`Bar` or `Line`) scores the automatic chart suggestion against named result columns. Written interpretations and unsupported responses still require human review. Numeric literal checks flag potentially ungrounded numbers and cannot establish semantic correctness. A matching result alone does not establish the correctness of the business definition.

## Architecture and limits

`dashboard.py` connects the UI to dataset loading and profiling in `src/workspace.py`, the bounded agent loop in `src/agent.py`, provider adapters in `src/providers.py`, and the read-only SQLite executor in `src/sql_executor.py`. `src/evaluate.py` scores benchmarks and `src/dashboard_evaluation.py` validates uploaded cases.

The SQL executor uses a fresh in-memory database, an authorizer, an allowed function list, a time limit and a result-row limit. Model tool output is also size-limited. Arbitrary Python execution is unavailable. This is a local research prototype. A public multi-user deployment would need authentication, isolation, resource quotas and a production security review.

## Tests and CLI

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe app.py
.\.venv\Scripts\python.exe app.py --ask "What is total revenue?"
```

Tests use mocked provider responses. Dashboard tests run when UI dependencies are installed. For the original sales CLI, synthetic 100,000-row benchmark, held-out split and report audit commands, see [CLI and benchmark guide](docs/cli.md).
