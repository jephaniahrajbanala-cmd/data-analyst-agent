"""Run the sales analysis from the command line."""
import argparse
import sqlite3
from pathlib import Path

import pandas as pd

from src.agent import run_agent
from src.providers import ChatClient, PROVIDERS, ProviderError
from src.data_loader import load_sales_data
from src.data_validator import missing_sales_columns
from src.sales_analysis import analyze_sales
from src.sql_analysis import verify_total_revenue


def main() -> int:
    parser = argparse.ArgumentParser(description="Summarize a sales CSV")
    parser.add_argument("--csv", type=Path, default=Path(__file__).parent / "data" / "sales.csv")
    parser.add_argument("--ask", help="Send a question and query results to a hosted model")
    parser.add_argument("--provider", choices=PROVIDERS, default="nvidia")
    parser.add_argument("--model", help="Provider model ID; required except for NVIDIA")
    args = parser.parse_args()

    try:
        data = load_sales_data(args.csv)
    except (OSError, UnicodeError, pd.errors.ParserError, pd.errors.EmptyDataError) as exc:
        print(f"Could not read CSV: {exc}")
        return 1

    if args.ask is not None:
        try:
            client = ChatClient(args.provider, args.model)
            result = run_agent(data, args.ask, client)
        except (ProviderError, ValueError) as exc:
            print(f"Agent error: {exc}")
            return 2
        print(result.answer)
        if not result.evidence:
            print("Warning: no SQL result was obtained.")
        for item in result.evidence:
            print(f"\nSQL: {item['sql']}")
            print(f"Columns: {item['columns']}")
            print(f"Rows: {item['rows']}")
            if item["truncated"]:
                print("Result truncated.")
        print(f"Usage: {result.usage} | Time: {result.elapsed_ms} ms")
        return 0

    print(f"Loaded {len(data)} rows from {args.csv}")
    missing = missing_sales_columns(data)
    if missing:
        print("Warning: columns missing from the full sales schema: " + ", ".join(missing))
        print("Continuing with the summaries supported by this file.")

    report = analyze_sales(data)
    for name, value in report.results.items():
        print(f"\n{name.replace('_', ' ').title()}")
        if isinstance(value, pd.DataFrame):
            print(value.to_string(index=False, float_format=lambda x: f"{x:,.2f}"))
        else:
            print(f"{value:,.2f}")

    for name, reason in report.skipped.items():
        print(f"\nSkipped {name}: {reason}")
    if "total_revenue" in report.results:
        try:
            check = verify_total_revenue(data, report.results["total_revenue"])
        except (ValueError, sqlite3.Error) as exc:
            print(f"\nSQL verification failed: {exc}")
            return 2
        print(f"\nSQL verification\n{check.sql}")
        print(f"Pandas: {check.pandas_total:,.2f} | SQLite: {check.sql_total:,.2f}")
        print("Match" if check.matches else "Mismatch")
        if not check.matches:
            return 2

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
