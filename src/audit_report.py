"""Re-score a saved report without invoking a model."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from src.evaluate import summarize_records


def rescore_report(report: dict, benchmark: dict) -> dict:
    if report["benchmark"] != benchmark["version"]:
        raise ValueError("Report and benchmark versions differ")
    expected_hash = benchmark.get("dataset_sha256")
    if expected_hash and report.get("dataset_sha256") != expected_hash:
        raise ValueError("Report and benchmark dataset hashes differ")
    cases = {case["id"]: case for case in benchmark["cases"]}
    seen = set()
    records = []
    for original in report["records"]:
        case_id = original["id"]
        if case_id not in cases or case_id in seen:
            raise ValueError(f"Unknown or duplicate case: {case_id}")
        seen.add(case_id)
        case = cases[case_id]
        record = dict(original)
        answerable = case["expected_rows"] is not None
        record["category"] = case.get("category", "general")
        record["split"] = case.get("split", "dev")
        record["answerable"] = answerable
        record["review_required"] = not answerable and report["mode"] == "live"
        record["no_successful_sql"] = (
            record["rows"] is None if not answerable and not record.get("error") else None
        )
        if not answerable:
            record["result_correct"] = None
        records.append(record)
    result = summarize_records(records, benchmark["version"], report["mode"])
    for key in ("dataset_sha256", "provider", "model", "split"):
        if key in report:
            result[key] = report[key]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--benchmark", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        raw = args.report.read_bytes()
        report = json.loads(raw)
        benchmark = json.loads(args.benchmark.read_text(encoding="utf-8"))
        result = rescore_report(report, benchmark)
        result["source_report_sha256"] = sha256(raw).hexdigest()
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            # Never overwrite an existing report, including the original.
            with args.output.open("x", encoding="utf-8") as stream:
                json.dump(result, stream, indent=2, ensure_ascii=False)
                stream.write("\n")
        print(json.dumps({k: v for k, v in result.items() if k != "records"}, indent=2))
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"Audit error: {exc}\n")


if __name__ == "__main__":
    main()
