"""Run with: python -m streamlit run dashboard.py"""
from dataclasses import asdict
from html import escape
import json
import os
import re

import pandas as pd
import streamlit as st
from pandas.api.types import is_numeric_dtype

from src.agent import run_agent
from src.chart_spec import suggest_chart
from src.dashboard_charts import profile_chart, result_chart
from src.dashboard_evaluation import benchmark_template, parse_benchmark
from src.dashboard_style import CSS
from src.evaluate import run_evaluation
from src.providers import ChatClient, PROVIDERS, ProviderError
from src.sql_executor import execute_readonly_query
from src.workspace import dataset_id, demo_data, load_csv_bytes, profile

st.set_page_config(page_title="Analyst Station", page_icon="◈", layout="wide", initial_sidebar_state="auto")
st.markdown(CSS, unsafe_allow_html=True)

with st.sidebar:
    st.markdown('<div class="station-brand"><span class="mark">◈</span><div><strong>ANALYST / STATION</strong><small>CONTROL PANEL</small></div></div>', unsafe_allow_html=True)
    st.markdown('<div class="station-kicker">01 / DATA SOURCE</div>', unsafe_allow_html=True)
    st.divider()
    source = st.radio("Data source", ["Demo sales data", "Upload CSV"])
    upload = st.file_uploader("CSV · UTF-8, up to 50 MB", type=["csv"]) if source == "Upload CSV" else None
    st.divider()
    st.markdown('<div class="station-kicker">02 / MODEL CONNECTION</div>', unsafe_allow_html=True)
    provider = st.selectbox("Provider", list(PROVIDERS), format_func=str.title)
    config = PROVIDERS[provider]
    model = st.text_input("Model ID", value=config.default_model or "", key="model_" + provider,
                          placeholder="Enter provider model ID")
    key = st.text_input("API key", type="password", key="key_" + provider,
                        help="Optional if the provider environment variable is set. Kept in this session.")
    if os.environ.get(config.api_key_env):
        st.caption("Environment key available.")
    st.caption("Keys are never saved in reports.")
    st.divider()
    st.caption("Local SQL and data profiling work without an API key.")

if source == "Upload CSV" and upload is None:
    st.info("Upload a CSV in the sidebar to open the workspace.")
    st.stop()

try:
    raw = upload.getvalue() if upload is not None else None
    identity = dataset_id(raw) if raw is not None else "demo-v1"
    if st.session_state.get("workspace_id") != identity:
        data = load_csv_bytes(raw) if raw is not None else demo_data()
        st.session_state.workspace_data = data
        st.session_state.workspace_id = identity
        st.session_state.dataset_hash = dataset_id(raw if raw is not None else data.to_csv(index=False).encode("utf-8"))
        st.session_state.history = []
        st.session_state.pop("sql_result", None)
        st.session_state.pop("evaluation_report", None)
    data = st.session_state.workspace_data
    digest = st.session_state.dataset_hash
except ValueError as exc:
    st.error(str(exc))
    st.stop()

name = upload.name if upload is not None else "Synthetic sales demo"
stats = profile(data)
numeric = [str(c) for c in data.columns if is_numeric_dtype(data[c]) and not pd.api.types.is_bool_dtype(data[c])]
missing = int(data.isna().sum().sum())
completeness = 100 * (1 - missing / data.size)

st.markdown(
    '<div class="station-mast"><div class="station-brand"><span class="mark">◈</span>'
    '<div><strong>ANALYST / STATION</strong><small>DATA ANALYST AGENT</small></div></div>'
    '<span class="station-status">LOCAL ENGINE</span></div>',
    unsafe_allow_html=True,
)
st.markdown(
    '<div class="station-hero"><div class="station-hero-copy">'
    '<div class="station-eyebrow">[ ANALYSIS MODULE ]</div>'
    '<h1>Find the signal<span>.</span></h1>'
    '<p>Explore your data, interrogate the evidence, and turn raw tables into defensible insights.</p>'
    '</div><div class="station-art" aria-label="Decorative ASCII signal projection">'
    '<div class="station-art-caption"><span>FIG. 01 / SIGNAL ARRAY</span><span>◈</span></div>'
    '<div class="station-signal"></div>'
    '<div class="station-art-caption"><span>SPATIAL PROJECTION</span><span>AS / 01</span></div>'
    '</div></div>', unsafe_allow_html=True,
)


def stat(label, value, detail):
    return (f'<div class="station-stat"><div class="station-label">{escape(label)}</div>'
            f'<div class="station-value">{escape(str(value))}</div>'
            f'<div class="station-detail">{escape(detail)}</div></div>')


st.markdown(
    '<div class="station-section"><div><span class="station-eyebrow">01 /</span>'
    '<strong>Dataset telemetry</strong></div><span class="station-dataset">'
    + escape(name) + ' · ' + escape(digest[:8].upper()) + '</span></div>',
    unsafe_allow_html=True,
)
st.markdown('<div class="station-stats">' + "".join([
    stat("Records", f"{len(data):,}", "Row count"),
    stat("Fields", len(data.columns), "Schema width"),
    stat("Numeric", len(numeric), "Numeric fields"),
    stat("Completeness", f"{completeness:.1f}%", "Nonmissing cells"),
]) + "</div>", unsafe_allow_html=True)

overview, ask, sql_tab, evaluation = st.tabs(["Dataset overview", "Ask analyst", "SQL workbench", "Evaluation"])

with overview:
    st.markdown('<div class="station-kicker">02 / DATA INSPECTOR</div>', unsafe_allow_html=True)
    st.subheader("Dataset overview")
    st.markdown('<p class="section-note">Review the schema and distributions before asking questions.</p>', unsafe_allow_html=True)
    left, right = st.columns([1.05, 1])
    with left:
        st.markdown("#### Column profile")
        st.dataframe(stats, hide_index=True, width="stretch", height=330)
    with right:
        st.markdown("#### Distribution")
        fields = list(data.columns)
        preferred = "product" if source == "Demo sales data" else next(
            (c for c in fields if not is_numeric_dtype(data[c])), fields[0]
        )
        column = st.selectbox("Explore column", fields, index=fields.index(preferred), key="profile_" + identity)
        st.plotly_chart(profile_chart(data, column), width="stretch")
    with st.expander("Data preview", expanded=True):
        st.dataframe(data.head(200), hide_index=True, width="stretch")
        st.caption("Showing up to 200 rows.")
    with st.expander("Column definitions and business context"):
        definitions = pd.DataFrame({"Column": list(data.columns), "Description": [""] * len(data.columns)})
        edited = st.data_editor(definitions, disabled=["Column"], hide_index=True, width="stretch",
                                key="definitions_" + identity)
        descriptions = dict(zip(edited["Column"], edited["Description"].fillna("")))
        context = st.text_area("Business definitions, units or assumptions", key="context_" + identity, max_chars=4000,
                               placeholder="For example, revenue = quantity × unit_price, in INR.")
        st.caption("Descriptions help the model interpret your fields. They are sent with hosted requests.")

def make_client():
    return ChatClient(provider, model.strip() or None, key.strip() or None)


def show_result_table(columns, rows, widget_id, auto_chart=False):
    if not columns:
        return
    names = list(columns)
    if len(set(names)) != len(names):
        names = [f"{i + 1} · {name}" for i, name in enumerate(names)]
    frame = pd.DataFrame(rows, columns=names)
    st.dataframe(frame, hide_index=True, width="stretch")
    numbers = [c for c in frame if is_numeric_dtype(frame[c]) and not pd.api.types.is_bool_dtype(frame[c])]
    if numbers and len(frame) > 1 and len(frame.columns) > 1:
        if st.checkbox("Visualize result", value=auto_chart, key="chart_" + widget_id):
            a, b, c = st.columns(3)
            axis_names = [n for n in names if n not in numbers] + numbers
            x = a.selectbox("X axis", axis_names, key="x_" + widget_id)
            y = b.selectbox("Y axis", numbers, key="y_" + widget_id)
            suggestion = suggest_chart(names, rows)
            kinds = ["Bar", "Line", "Scatter"]
            default_kind = kinds.index(suggestion["kind"]) if suggestion else 0
            kind = c.selectbox("Chart type", kinds, index=default_kind, key="kind_" + widget_id)
            st.plotly_chart(result_chart(frame, x, y, kind), width="stretch")


with ask:
    st.subheader("Ask the analyst")
    st.caption("The model can request read-only SQL. Inspect the returned evidence alongside its answer.")
    consent = st.checkbox(
        f"Allow sending questions, schema and SQL results to {provider.title()}",
        key="consent_" + provider + "_" + digest,
        help="Results and recent conversation context may contain sensitive information. API charges or limits may apply.",
    )
    examples = ["How many rows are in this dataset?", "Which values are most common?"]
    if source == "Demo sales data":
        examples = ["What is total revenue?", "Which products have the highest profit?",
                    "Show monthly revenue.", "How does revenue vary by segment?"]
    starter = st.selectbox("Example question", ["Write my own"] + examples)
    with st.form("ask_form"):
        question = st.text_area("Your question", value="" if starter == "Write my own" else starter,
                                key="question_" + str(starter == "Write my own") + "_" + str(examples.index(starter) if starter in examples else -1),
                                max_chars=4000, placeholder="Ask a question about your dataset.")
        submitted = st.form_submit_button("Run analysis", type="primary")
    if submitted:
        if not consent:
            st.warning("Enable hosted-model consent before running analysis.")
        elif not question.strip():
            st.warning("Enter a question first.")
        else:
            try:
                previous = [
                    {"question": h["question"], "answer": h["answer"][:1500],
                     "sql": [e["sql"] for e in h["evidence"]][-3:]}
                    for h in st.session_state.history[-3:]
                ]
                agent_context = {"business_context": context[:4000], "recent_conversation": previous}
                if source == "Demo sales data" and not context:
                    agent_context["business_context"] = ("Revenue = quantity * unit_price; "
                                                         "profit = quantity * (unit_price - unit_cost).")
                with st.spinner("Running analysis and checking SQL…"):
                    result = run_agent(data, question, make_client(), table_name="dataset",
                                       descriptions=descriptions, context=agent_context)
                st.session_state.history.append({"question": question, **asdict(result)})
            except (ProviderError, ValueError) as exc:
                st.error(str(exc))
    if st.session_state.history:
        a, b = st.columns([3, 1])
        a.markdown("#### Analysis history")
        if b.button("Clear history"):
            st.session_state.history = []
            st.rerun()
        st.download_button("Download analysis log", json.dumps(st.session_state.history, indent=2, default=str),
                           file_name="analysis-log.json", mime="application/json")
        for index in reversed(range(len(st.session_state.history))):
            item = st.session_state.history[index]
            with st.container(border=True):
                st.markdown("**Question**")
                st.write(item["question"])
                st.markdown(item["answer"])
                st.caption(f'{item["elapsed_ms"] / 1000:.2f}s · {item["sql_attempts"]} SQL attempts · '
                           f'{item["sql_failures"]} failed · {sum(item["usage"].values()):,} reported tokens')
                check = item.get("verification") or {}
                if check.get("status") == "review":
                    st.warning("Numbers requiring review: " + ", ".join(check["unmatched"]))
                elif check.get("status") == "matched":
                    st.caption("Numeric literals match values in SQL evidence. Interpretation still requires review.")
                if item.get("scope_status") == "out_of_scope":
                    st.caption("Request outside the analyst's scope.")
                elif not item["evidence"]:
                    st.info("No dataset evidence was available for this answer.")
                for j, evidence in enumerate(item["evidence"]):
                    with st.expander(f"SQL evidence {j + 1}"):
                        st.code(evidence["sql"], language="sql")
                        if evidence["truncated"]:
                            st.warning("Result truncated to the first 200 rows.")
                        show_result_table(evidence["columns"], evidence["rows"], f"history_{index}_{j}",
                                          auto_chart=bool(re.search(r"visualiz|chart|plot|graph", item["question"], re.I)))
    st.caption("SQL results are inspectable. The model's written interpretation still requires review.")

with sql_tab:
    st.subheader("SQL workbench")
    st.caption("Run a read-only SQLite query locally against the table named dataset.")
    with st.form("sql_form"):
        query = st.text_area("SQLite query", value="SELECT * FROM dataset LIMIT 20", height=140)
        run = st.form_submit_button("Execute SQL", type="primary")
    if run:
        try:
            with st.spinner("Executing query…"):
                result = execute_readonly_query(data, query, table_name="dataset")
            st.session_state.sql_result = {"sql": query, **asdict(result)}
        except ValueError as exc:
            st.session_state.pop("sql_result", None)
            st.error(str(exc))
    if "sql_result" in st.session_state:
        result = st.session_state.sql_result
        st.caption(f'{len(result["rows"]):,} rows · {result["elapsed_ms"]:.2f} ms')
        st.code(result["sql"], language="sql")
        if result["truncated"]:
            st.warning("Result truncated to the first 200 rows. Aggregate or filter for a smaller result.")
        show_result_table(result["columns"], result["rows"], "workbench")
        st.download_button("Download result JSON", json.dumps(result, indent=2, default=str),
                           file_name="sql-result.json", mime="application/json")

with evaluation:
    st.subheader("Evaluation lab")
    st.caption("Compare the final SQL result with known rows. Reference checks run locally.")
    template = benchmark_template(digest, len(data))
    st.download_button("Download benchmark template", json.dumps(template, indent=2),
                       file_name="benchmark-template.json", mime="application/json")
    bench_file = st.file_uploader("Upload benchmark JSON", type=["json"], key="benchmark_file")
    if bench_file is not None:
        try:
            benchmark = parse_benchmark(bench_file.getvalue(), digest)
        except ValueError as exc:
            st.error(str(exc))
            benchmark = None
        if benchmark:
            st.caption(f'{len(benchmark["cases"])} cases · {benchmark["version"]}')
            if not benchmark.get("dataset_sha256"):
                st.warning("This benchmark has no dataset hash. Confirm it matches the active data.")
            table = st.selectbox("Benchmark SQL table", ["dataset", "sales"],
                                 help="Existing sales benchmarks use the sales table.")
            split = "all"
            if any("split" in case for case in benchmark["cases"]):
                split = st.selectbox("Benchmark split", ["dev", "heldout", "all"])
            cases = [case for case in benchmark["cases"] if split == "all" or case.get("split", "dev") == split]
            if not cases:
                st.warning("No cases in the selected split.")
                st.stop()
            count = st.number_input("Cases to run", min_value=1, max_value=len(cases),
                                    value=min(5, len(cases)), step=1)
            mode = st.radio("Run mode", ["Reference check", "Live model"], horizontal=True)
            allow_live = False
            input_price = output_price = None
            if mode == "Live model":
                allow_live = st.checkbox(f"Allow up to {count} hosted analyses with {provider.title()}",
                                         key="eval_consent_" + provider + "_" + digest)
                priced = st.checkbox("Estimate cost using token prices")
                if priced:
                    a, b = st.columns(2)
                    input_price = a.number_input("Input USD / million tokens", min_value=0.0, value=0.0)
                    output_price = b.number_input("Output USD / million tokens", min_value=0.0, value=0.0)
            if st.button("Run benchmark", type="primary", disabled=(mode == "Live model" and not allow_live)):
                selected = {**benchmark, "cases": cases[:int(count)]}
                try:
                    with st.spinner("Checking reference queries…"):
                        reference = run_evaluation(data, selected, table_name=table)
                    bad = [r["id"] for r in reference["records"]
                           if r["error"] or (r["answerable"] and not r["result_correct"]) or r.get("chart_correct") is False]
                    if bad:
                        st.error("Reference SQL does not match expected rows for: " + ", ".join(bad[:10]))
                        st.session_state.evaluation_report = reference
                    elif mode == "Reference check":
                        st.session_state.evaluation_report = reference
                    else:
                        client = make_client()
                        with st.spinner("Running live benchmark. Each case may use multiple API calls…"):
                            report = run_evaluation(data, selected, client=client, table_name=table,
                                                    descriptions=descriptions, context=context,
                                                    input_price=input_price, output_price=output_price)
                        report["provider"] = provider
                        report["model"] = client.model
                        st.session_state.evaluation_report = report
                    if "evaluation_report" in st.session_state:
                        st.session_state.evaluation_report["dataset_sha256"] = digest
                except (ValueError, ProviderError) as exc:
                    st.error(str(exc))
    if "evaluation_report" in st.session_state:
        report = st.session_state.evaluation_report
        st.markdown("#### Latest report")
        st.caption(f'{report["mode"]} · {report["benchmark"]} · {report["cases"]} cases')
        def percent(value):
            return "—" if value is None else f"{value:.1%}"
        a, b, c, d = st.columns(4)
        a.metric("Result accuracy", percent(report["result_accuracy"]))
        b.metric("SQL success", percent(report["sql_request_success_rate"]))
        c.metric("Mean latency", f'{report["mean_latency_ms"] / 1000:.2f}s')
        d.metric("Chart suggestion accuracy", percent(report.get("chart_accuracy")))
        if report["mode"] == "reference_check":
            st.info("Reference checks validate the benchmark. Live model accuracy requires a live run.")
        if report["unsupported_review_required"]:
            st.warning("Unsupported answers need human review; SQL activity alone cannot establish correctness.")
        if report["estimated_total_cost_usd"] is not None:
            st.caption(f'Estimated total cost · ${report["estimated_total_cost_usd"]:.4f}')
        st.dataframe(pd.DataFrame(report["records"]), hide_index=True, width="stretch")
        st.download_button("Download evaluation report", json.dumps(report, indent=2, default=str),
                           file_name="evaluation-report.json", mime="application/json")
