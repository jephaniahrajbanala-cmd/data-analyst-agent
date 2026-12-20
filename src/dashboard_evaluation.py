"""Validate user-authored benchmarks before running any model requests."""
import json
import math


def parse_benchmark(raw: bytes, dataset_hash: str) -> dict:
    if len(raw) > 2_000_000:
        raise ValueError("Benchmark must be at most 2 MB.")
    try:
        benchmark = json.loads(raw.decode("utf-8-sig"))
    except (ValueError, UnicodeError) as exc:
        raise ValueError("Benchmark must be valid UTF-8 JSON.") from exc
    if not isinstance(benchmark, dict) or not isinstance(benchmark.get("version"), str):
        raise ValueError("Benchmark needs a version string and cases.")
    if benchmark.get("dataset_sha256") and benchmark["dataset_sha256"] != dataset_hash:
        raise ValueError("Benchmark dataset hash does not match the active CSV.")
    cases = benchmark.get("cases")
    if not isinstance(cases, list) or not 1 <= len(cases) <= 100:
        raise ValueError("Provide 1–100 benchmark cases.")
    ids = set()
    for case in cases:
        if not isinstance(case, dict):
            raise ValueError("Each case must be an object.")
        for field in ("id", "question"):
            if not isinstance(case.get(field), str) or not 1 <= len(case[field].strip()) <= 4000:
                raise ValueError("Each case needs a nonempty id and question.")
        if case["id"] in ids:
            raise ValueError("Case IDs must be unique.")
        ids.add(case["id"])
        if not isinstance(case.get("category", "general"), str):
            raise ValueError("Case category must be a string.")
        if not isinstance(case.get("unordered", False), bool):
            raise ValueError("unordered must be a boolean.")
        if "expected_rows" not in case:
            raise ValueError("Each case needs expected_rows, or null for unsupported questions.")
        chart = case.get("expected_chart")
        if chart is not None and (not isinstance(chart, dict) or set(chart) != {"x", "y", "kind"}
                                  or not all(isinstance(v, str) for v in chart.values())
                                  or chart["kind"] not in {"Bar", "Line"}):
            raise ValueError("expected_chart needs x, y and kind (Bar or Line).")
        rows = case["expected_rows"]
        if rows is None:
            continue
        if not isinstance(case.get("reference_sql"), str) or not case["reference_sql"].strip():
            raise ValueError("Answerable cases need reference_sql.")
        if not isinstance(rows, list) or len(rows) > 200:
            raise ValueError("Expected rows must be an array of at most 200 rows.")
        width = None
        for row in rows:
            if not isinstance(row, list) or (width is not None and len(row) != width):
                raise ValueError("Expected rows must be rectangular arrays.")
            width = len(row)
            for value in row:
                if not isinstance(value, (str, int, float, bool, type(None))) or (isinstance(value, float) and not math.isfinite(value)):
                    raise ValueError("Expected values must be finite JSON scalars.")
    return benchmark


def benchmark_template(dataset_hash, row_count):
    return {
        "version": "custom-v1", "dataset_sha256": dataset_hash,
        "cases": [{"id": "count-01", "question": "How many rows are there?",
                   "category": "count", "reference_sql": "SELECT COUNT(*) FROM dataset",
                   "expected_rows": [[row_count]]}],
    }
