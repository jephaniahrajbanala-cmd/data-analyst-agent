"""Local web interface for the Data Analyst Agent."""
from dataclasses import asdict, dataclass, field
import json
import math
from pathlib import Path
import secrets
import threading
import time
from urllib.parse import unquote, urlsplit

import pandas as pd
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from src.agent import run_agent
from src.dashboard_evaluation import benchmark_template, parse_benchmark
from src.evaluate import run_evaluation
from src.providers import ChatClient, PROVIDERS, ProviderError
from src.sql_executor import execute_readonly_query
from src.workspace import MAX_BYTES, dataset_id, demo_data, load_csv_bytes, profile

ROOT = Path(__file__).resolve().parent
STATIC = ROOT / "web"
app = FastAPI(title="Data Analyst Station", docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/assets", StaticFiles(directory=STATIC), name="assets")


def clean(value):
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {str(k): clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(v) for v in value]
    return value


def frame_rows(frame):
    return json.loads(frame.to_json(orient="split", date_format="iso"))


def default_chart(data, demo=False):
    if demo:
        month = data["date"].astype(str).str[:7]
        revenue = (data["quantity"] * data["unit_price"]).groupby(month).sum().sort_index()
        return {"title": "Revenue over time", "subtitle": "Monthly revenue · synthetic sales",
                "kind": "line", "labels": list(revenue.index), "values": [int(v) for v in revenue]}
    column = next((c for c in data.columns if not pd.api.types.is_numeric_dtype(data[c])), data.columns[0])
    return distribution(data, column)


def distribution(data, column):
    if column not in data.columns:
        raise ValueError("Unknown column.")
    series = data[column].dropna()
    if pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series):
        series = pd.to_numeric(series, errors="coerce").dropna()
        series = series[series.map(math.isfinite)]
        if len(series):
            counts, edges = __import__("numpy").histogram(series, bins=min(12, max(1, series.nunique())))
            labels = [f"{edges[i]:,.2f}" for i in range(len(counts))]
            values = [int(v) for v in counts]
        else:
            labels, values = [], []
    else:
        counts = series.astype(str).value_counts().head(12)
        labels, values = list(counts.index), [int(v) for v in counts]
    return {"title": "Distribution · " + str(column), "subtitle": "Rows by value · nonmissing",
            "kind": "bar", "labels": labels, "values": values}


@dataclass
class Workspace:
    data: pd.DataFrame
    name: str
    digest: str
    demo: bool = False
    history: list = field(default_factory=list)
    touched: float = field(default_factory=time.monotonic)
    lock: threading.RLock = field(default_factory=threading.RLock)


_sessions = {}
_sessions_lock = threading.Lock()


def new_demo():
    data = demo_data()
    return Workspace(data, "Synthetic sales demo", dataset_id(data.to_csv(index=False).encode()), True)


@app.middleware("http")
async def local_session(request: Request, call_next):
    if request.url.hostname not in {"localhost", "127.0.0.1", "::1"}:
        return JSONResponse({"detail": "Local access only."}, status_code=403)
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        origin = request.headers.get("origin")
        if request.headers.get("sec-fetch-site") == "cross-site" or (
            origin and urlsplit(origin).netloc != request.url.netloc
        ):
            return JSONResponse({"detail": "Cross-origin requests are blocked."}, status_code=403)
        limit = MAX_BYTES if request.url.path == "/api/upload" else 3_000_000
        try:
            if int(request.headers.get("content-length", "0")) > limit:
                return JSONResponse({"detail": "Request too large."}, status_code=413)
        except ValueError:
            return JSONResponse({"detail": "Invalid content length."}, status_code=400)
    token = None
    if request.url.path.startswith("/api/"):
        token = request.cookies.get("analyst_session")
        with _sessions_lock:
            now = time.monotonic()
            for old in [k for k, v in _sessions.items() if now - v.touched > 3600]:
                del _sessions[old]
            if token not in _sessions:
                if len(_sessions) >= 16:
                    del _sessions[min(_sessions, key=lambda k: _sessions[k].touched)]
                token = secrets.token_urlsafe(32)
                _sessions[token] = new_demo()
            request.state.workspace = _sessions[token]
            request.state.workspace.touched = now
    response = await call_next(request)
    if token:
        response.set_cookie("analyst_session", token, httponly=True, samesite="strict", max_age=3600)
        response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    return response


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


def describe(ws):
    with ws.lock:
        data = ws.data
        return {"name": ws.name, "digest": ws.digest, "demo": ws.demo,
                "rows": len(data), "columns": len(data.columns), "missing": int(data.isna().sum().sum()),
                "profile": profile(data).to_dict(orient="records"),
                "preview": frame_rows(data.head(50)), "chart": default_chart(data, ws.demo),
                "history": ws.history, "providers": {
                    name: {"model": cfg.default_model or "", "env": cfg.api_key_env}
                    for name, cfg in PROVIDERS.items()
                }, "benchmark": benchmark_template(ws.digest, len(data))}


@app.get("/api/workspace")
def workspace(request: Request):
    return clean(describe(request.state.workspace))


@app.post("/api/upload")
async def upload(request: Request):
    chunks = bytearray()
    async for chunk in request.stream():
        chunks.extend(chunk)
        if len(chunks) > MAX_BYTES:
            raise HTTPException(413, "CSV exceeds 50 MB.")
    raw = bytes(chunks)
    try:
        data = await run_in_threadpool(load_csv_bytes, raw)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    ws = request.state.workspace
    with ws.lock:
        ws.data, ws.digest, ws.demo = data, dataset_id(raw), False
        ws.name = unquote(request.headers.get("x-filename", "Uploaded CSV"))[:128]
        ws.history = []
    return clean(await run_in_threadpool(describe, ws))


@app.post("/api/demo")
def reset_demo(request: Request):
    ws = request.state.workspace
    fresh = new_demo()
    with ws.lock:
        ws.data, ws.name, ws.digest, ws.demo = fresh.data, fresh.name, fresh.digest, True
        ws.history = []
    return clean(describe(ws))


@app.get("/api/distribution")
def get_distribution(request: Request, column: str):
    try:
        return clean(distribution(request.state.workspace.data, column))
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


class SQLRequest(BaseModel):
    sql: str = Field(min_length=1, max_length=20000)


@app.post("/api/sql")
def sql(body: SQLRequest, request: Request):
    try:
        result = execute_readonly_query(request.state.workspace.data, body.sql, table_name="dataset")
        return clean({"sql": body.sql, **asdict(result)})
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


class ModelSettings(BaseModel):
    provider: str = "nvidia"
    model: str = Field(default="", max_length=200)
    key: str = Field(default="", max_length=1000)
    context: str = Field(default="", max_length=4000)


class AskRequest(ModelSettings):
    question: str = Field(min_length=1, max_length=4000)
    consent: bool = False


def client_for(body):
    return ChatClient(body.provider, body.model.strip() or None, body.key.strip() or None)


@app.post("/api/ask")
def ask(body: AskRequest, request: Request):
    if not body.consent:
        raise HTTPException(400, "Consent is required for hosted requests.")
    ws = request.state.workspace
    try:
        with ws.lock:
            previous = [{"question": h["question"], "answer": h["answer"][:1500],
                         "sql": [e["sql"] for e in h["evidence"]][-3:]} for h in ws.history[-3:]]
            context = {"business_context": body.context, "recent_conversation": previous}
            if ws.demo and not body.context:
                context["business_context"] = "Revenue = quantity * unit_price; profit = quantity * (unit_price - unit_cost)."
            result = run_agent(ws.data, body.question, client_for(body), table_name="dataset", context=context)
            record = {"question": body.question, **asdict(result)}
            ws.history = (ws.history + [record])[-30:]
            return clean(record)
    except (ValueError, ProviderError) as exc:
        raise HTTPException(400, str(exc)) from exc


@app.post("/api/history/clear")
def clear_history(request: Request):
    ws = request.state.workspace
    with ws.lock:
        ws.history = []
    return {"ok": True}

class EvaluationRequest(ModelSettings):
    benchmark: dict
    live: bool = False
    consent: bool = False
    table: str = "dataset"
    split: str = "all"
    count: int = Field(default=5, ge=1, le=100)
    input_price: float | None = Field(default=None, ge=0)
    output_price: float | None = Field(default=None, ge=0)


@app.post("/api/evaluate")
def evaluate(body: EvaluationRequest, request: Request):
    ws = request.state.workspace
    if body.live and not body.consent:
        raise HTTPException(400, "Consent is required for hosted requests.")
    if body.table not in {"dataset", "sales"} or body.split not in {"all", "dev", "heldout"}:
        raise HTTPException(400, "Invalid table or split.")
    try:
        benchmark = parse_benchmark(json.dumps(body.benchmark).encode(), ws.digest)
        cases = [c for c in benchmark["cases"] if body.split == "all" or c.get("split", "dev") == body.split]
        if not cases:
            raise ValueError("No cases in this split.")
        benchmark["cases"] = cases[:body.count]
        with ws.lock:
            reference = run_evaluation(ws.data, benchmark, table_name=body.table)
            bad = [r["id"] for r in reference["records"] if r["error"] or
                   (r["answerable"] and not r["result_correct"]) or r.get("chart_correct") is False]
            if bad:
                raise ValueError("Reference mismatch: " + ", ".join(bad[:10]))
            if body.live:
                client = client_for(body)
                report = run_evaluation(ws.data, benchmark, client=client, table_name=body.table,
                                        context=(body.context or ("Revenue = quantity * unit_price; profit = quantity * (unit_price - unit_cost)." if ws.demo else "")), input_price=body.input_price,
                                        output_price=body.output_price)
                report.update(provider=body.provider, model=client.model)
            else:
                report = reference
            report["dataset_sha256"] = ws.digest
            return clean(report)
    except (ValueError, ProviderError) as exc:
        raise HTTPException(400, str(exc)) from exc

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("web_app:app", host="127.0.0.1", port=8000)
