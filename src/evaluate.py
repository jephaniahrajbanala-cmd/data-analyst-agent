"""Evaluate SQL evidence against a small, versioned sales benchmark."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import time

from src.agent import run_agent
from src.chart_spec import suggest_chart, chart_matches
from src.data_loader import load_sales_data
from src.providers import ChatClient, PROVIDERS, ProviderError
from src.sql_executor import execute_readonly_query

ROOT = Path(__file__).resolve().parent.parent
DATASET = ROOT / "data" / "sales.csv"
BENCHMARK = ROOT / "benchmarks" / "sales_v1.json"


def values_match(actual, expected) -> bool:
    if isinstance(actual, (int, float)) and isinstance(expected, (int, float)):
        return math.isclose(actual, expected, rel_tol=1e-6, abs_tol=1e-6)
    return actual == expected


def rows_match(actual, expected, *, unordered=False) -> bool:
    def same_row(left, right):
        return len(left) == len(right) and all(values_match(a, b) for a, b in zip(left, right))

    if len(actual) != len(expected):
        return False
    if not unordered:
        return all(same_row(a, b) for a, b in zip(actual, expected))
    remaining = list(expected)
    for row in actual:
        for index, target in enumerate(remaining):
            if same_row(row, target):
                remaining.pop(index)
                break
        else:
            return False
    return True


def evaluate_case(data, case, *, client=None, input_price=None, output_price=None, table_name="sales", descriptions=None, context=None):
    start = time.monotonic()
    expected = case["expected_rows"]
    record = {
        "id": case["id"], "question": case["question"], "category": case.get("category", "general"),
        "split": case.get("split", "dev"), "answerable": expected is not None,
        "result_correct": False if expected is not None else None,
        "review_required": client is not None and expected is None,
        "no_successful_sql": None,
        "sql_attempts": 0, "sql_failures": 0, "usage": {}, "usage_complete": False, "estimated_cost_usd": None,
        "sql": None, "rows": None, "answer": None, "error": None,
        "chart_correct": False if case.get("expected_chart") else None,
    }
    try:
        if client is None:
            if expected is None:
                rows, truncated = None, False
            else:
                result = execute_readonly_query(data, case["reference_sql"], table_name=table_name)
                rows, truncated = result.rows, result.truncated
                columns = result.columns
                record["sql"] = case["reference_sql"]
                record["sql_attempts"] = 1
        else:
            result = run_agent(data, case["question"], client, table_name=table_name, descriptions=descriptions, context=context)
            record["answer"] = result.answer
            record["numeric_verification"] = getattr(result, "verification", None)
            record["usage"] = result.usage
            record["usage_complete"] = result.usage_complete
            record["sql_attempts"] = result.sql_attempts
            record["sql_failures"] = result.sql_failures
            last = result.evidence[-1] if result.evidence else None
            rows = last["rows"] if last else None
            columns = last["columns"] if last else []
            truncated = last["truncated"] if last else False
            if last:
                record["sql"] = last["sql"]
            if input_price is not None and output_price is not None and result.usage_complete:
                record["estimated_cost_usd"] = (
                    result.usage.get("prompt_tokens", 0) * input_price
                    + result.usage.get("completion_tokens", 0) * output_price
                ) / 1_000_000
        record["rows"] = rows
        if case.get("expected_chart") and rows is not None and not truncated:
            record["chart_correct"] = chart_matches(suggest_chart(columns, rows), case["expected_chart"])
        if expected is None:
            # SQL activity alone cannot determine whether an unsupported answer is correct.
            record["no_successful_sql"] = rows is None
        elif rows is not None and not truncated:
            record["result_correct"] = rows_match(rows, expected, unordered=case.get("unordered", False))
    except (ValueError, ProviderError) as exc:
        record["error"] = str(exc)
    record["latency_ms"] = round((time.monotonic() - start) * 1000, 2)
    return record


def run_evaluation(data, benchmark, *, client=None, input_price=None, output_price=None, table_name="sales", descriptions=None, context=None):
    if (input_price is None) != (output_price is None):
        raise ValueError("Provide both input and output prices, or neither")
    if input_price is not None and (not math.isfinite(input_price) or not math.isfinite(output_price) or input_price < 0 or output_price < 0):
        raise ValueError("Token prices must be nonnegative")
    records = [
        evaluate_case(data, case, client=client, input_price=input_price, output_price=output_price, table_name=table_name, descriptions=descriptions, context=context)
        for case in benchmark["cases"]
    ]
    return summarize_records(records, benchmark["version"], "live" if client is not None else "reference_check")


def summarize_records(records, benchmark_version, mode):
    attempts = sum(r["sql_attempts"] for r in records)
    failures = sum(r["sql_failures"] for r in records)
    answerable = [r for r in records if r["answerable"]]
    unsupported = [r for r in records if not r["answerable"]]
    categories = {}
    for record in records:
        group = categories.setdefault(record["category"], [])
        if record["result_correct"] is not None:
            group.append(record["result_correct"])
    charts = [r["chart_correct"] for r in records if r.get("chart_correct") is not None]
    costs = [r["estimated_cost_usd"] for r in records]
    observed = [r for r in unsupported if r.get("no_successful_sql") is not None and not r.get("error")]
    return {
        "chart_cases": len(charts), "chart_accuracy": sum(charts) / len(charts) if charts else None,
        "scoring_version": "evidence-v2",
        "mode": mode, "benchmark": benchmark_version, "cases": len(records),
        "answerable_cases": len(answerable), "unsupported_cases": len(unsupported),
        "unsupported_review_required": sum(bool(r.get("review_required")) for r in unsupported),
        "unsupported_no_successful_sql_rate": (
            sum(r["no_successful_sql"] for r in observed) / len(observed) if observed else None
        ),
        "result_accuracy": (
            sum(r["result_correct"] is True for r in answerable) / len(answerable) if answerable else None
        ),
        "sql_request_success_rate": (attempts - failures) / attempts if attempts else None,
        "mean_latency_ms": round(sum(r["latency_ms"] for r in records) / len(records), 2) if records else None,
        "category_accuracy": {name: sum(values) / len(values) if values else None
                              for name, values in categories.items()},
        "estimated_total_cost_usd": sum(costs) if costs and all(c is not None for c in costs) else None,
        "records": records,
    }


def select_benchmark(benchmark, split="dev", limit=None):
    if split not in ("dev", "heldout", "all"):
        raise ValueError("Unknown split")
    if limit is not None and limit < 1:
        raise ValueError("Limit must be positive")
    cases = [case for case in benchmark["cases"]
             if split == "all" or case.get("split", "dev") == split]
    if not cases:
        raise ValueError(f"No cases in split {split}")
    return {**benchmark, "cases": cases[:limit] if limit else cases}


def dataset_hash(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Use the hosted API; may incur charges")
    parser.add_argument("--dataset", type=Path, default=DATASET)
    parser.add_argument("--benchmark", type=Path, default=BENCHMARK)
    parser.add_argument("--split", choices=("dev", "heldout", "all"), default="dev")
    parser.add_argument("--limit", type=int, help="Run only the first N selected cases")
    parser.add_argument("--provider", choices=PROVIDERS, default="nvidia")
    parser.add_argument("--model")
    parser.add_argument("--input-price", type=float, help="USD per million input tokens")
    parser.add_argument("--output-price", type=float, help="USD per million output tokens")
    parser.add_argument("--output", type=Path, help="Optional local JSON report path")
    args = parser.parse_args()
    try:
        benchmark = json.loads(args.benchmark.read_text(encoding="utf-8"))
        digest = dataset_hash(args.dataset)
        if benchmark.get("dataset_sha256") and benchmark["dataset_sha256"] != digest:
            raise ValueError("Dataset hash does not match the benchmark")
        benchmark = select_benchmark(benchmark, args.split, args.limit)
        client = ChatClient(args.provider, args.model) if args.live else None
        report = run_evaluation(
            load_sales_data(args.dataset), benchmark, client=client,
            input_price=args.input_price, output_price=args.output_price,
        )
        report["dataset_sha256"] = digest
        report["split"] = args.split
        report["provider"] = args.provider if args.live else None
        report["model"] = client.model if client else None
        text = json.dumps(report, indent=2, ensure_ascii=False, default=str)
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(text + "\n", encoding="utf-8")
            print(json.dumps({k: v for k, v in report.items() if k != "records"}, indent=2))
            print(f"Report saved to {args.output}")
        else:
            print(text)
    except (OSError, ValueError, ProviderError) as exc:
        parser.exit(1, f"Evaluation error: {exc}\n")


if __name__ == "__main__":
    main()
