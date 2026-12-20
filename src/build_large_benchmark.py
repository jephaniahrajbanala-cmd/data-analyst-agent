"""Build the versioned benchmark from trusted reference SQL and the generated CSV."""
import argparse
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3

from src.data_loader import load_sales_data
from src.generate_sales import DEFAULT_OUTPUT

REVENUE = "quantity * unit_price"
PROFIT = "quantity * (unit_price - unit_cost)"
COST = "quantity * unit_cost"
MONTH = "substr(date, 1, 7)"
YEAR = "substr(date, 1, 4)"
QUARTER = "substr(date, 1, 4) || '-Q' || ((CAST(substr(date, 6, 2) AS INTEGER) - 1) / 3 + 1)"


def definitions():
    """Questions and SQL written independently of the agent."""
    groups = {
        "revenue_profit": [
            ("revenue", "What is total revenue? Return one total.", f"SELECT SUM({REVENUE}) FROM sales"),
            ("profit", "What is total profit? Return one total.", f"SELECT SUM({PROFIT}) FROM sales"),
            ("units", "How many units were sold? Return one total.", "SELECT SUM(quantity) FROM sales"),
            ("orders", "How many orders are there? Return one count.", "SELECT COUNT(*) FROM sales"),
            ("avg_order", "What is average revenue per order? Return one value.", f"SELECT AVG({REVENUE}) FROM sales"),
            ("avg_price", "What is the unweighted average unit price across rows?", "SELECT AVG(unit_price) FROM sales"),
            ("max_order", "What was the maximum order revenue? Return one value.", f"SELECT MAX({REVENUE}) FROM sales"),
            ("min_order", "What was the minimum order revenue? Return one value.", f"SELECT MIN({REVENUE}) FROM sales"),
            ("cost", "What was total cost of goods sold? Return one value.", f"SELECT SUM({COST}) FROM sales"),
            ("consumer_profit", "What was total profit for Consumer? Return one value.", f"SELECT SUM({PROFIT}) FROM sales WHERE segment='Consumer'"),
        ],
        "products": [
            ("top_revenue_product", "Which product had the highest revenue? Return product and revenue.", f"SELECT product, SUM({REVENUE}) AS v FROM sales GROUP BY product ORDER BY v DESC, product LIMIT 1"),
            ("top_profit_product", "Which product had the highest profit? Return product and profit.", f"SELECT product, SUM({PROFIT}) AS v FROM sales GROUP BY product ORDER BY v DESC, product LIMIT 1"),
            ("top_units_product", "Which product sold the most units? Return product and units.", "SELECT product, SUM(quantity) AS v FROM sales GROUP BY product ORDER BY v DESC, product LIMIT 1"),
            ("bottom_revenue_product", "Which product had the lowest revenue? Return product and revenue.", f"SELECT product, SUM({REVENUE}) AS v FROM sales GROUP BY product ORDER BY v, product LIMIT 1"),
            ("top3_profit", "Return the top 3 products by profit, with product then profit, descending by profit.", f"SELECT product, SUM({PROFIT}) AS v FROM sales GROUP BY product ORDER BY v DESC, product LIMIT 3"),
            ("top3_units", "Return the top 3 products by units, with product then units, descending by units.", "SELECT product, SUM(quantity) AS v FROM sales GROUP BY product ORDER BY v DESC, product LIMIT 3"),
            ("phone_revenue", "What was total Phone revenue? Return one value.", f"SELECT SUM({REVENUE}) FROM sales WHERE product='Phone'"),
            ("laptop_orders", "How many orders contained Laptop? Return one count.", "SELECT COUNT(*) FROM sales WHERE product='Laptop'"),
        ],
        "time": [
            ("best_month", "Which month had the highest revenue? Return YYYY-MM and revenue.", f"SELECT {MONTH}, SUM({REVENUE}) AS v FROM sales GROUP BY 1 ORDER BY v DESC, 1 LIMIT 1"),
            ("worst_month", "Which month had the lowest revenue? Return YYYY-MM and revenue.", f"SELECT {MONTH}, SUM({REVENUE}) AS v FROM sales GROUP BY 1 ORDER BY v, 1 LIMIT 1"),
            ("monthly_revenue_2025", "Return month YYYY-MM and revenue for 2025, ordered by month.", f"SELECT {MONTH}, SUM({REVENUE}) FROM sales WHERE {YEAR}='2025' GROUP BY 1 ORDER BY 1"),
            ("monthly_profit_2026", "Return month YYYY-MM and profit for 2026, ordered by month.", f"SELECT {MONTH}, SUM({PROFIT}) FROM sales WHERE {YEAR}='2026' GROUP BY 1 ORDER BY 1"),
            ("annual_revenue", "Return year and revenue for each year, ordered by year.", f"SELECT {YEAR}, SUM({REVENUE}) FROM sales GROUP BY 1 ORDER BY 1"),
            ("annual_profit", "Return year and profit for each year, ordered by year.", f"SELECT {YEAR}, SUM({PROFIT}) FROM sales GROUP BY 1 ORDER BY 1"),
            ("q4_2025", "What was revenue in October through December 2025? Return one value.", f"SELECT SUM({REVENUE}) FROM sales WHERE date BETWEEN '2025-10-01' AND '2025-12-31'"),
            ("quarter_revenue", "Return quarter like 2025-Q1 and revenue for all quarters, ordered by quarter.", f"SELECT {QUARTER}, SUM({REVENUE}) FROM sales GROUP BY 1 ORDER BY 1"),
            ("best_day", "Which date had the highest revenue? Return date and revenue.", f"SELECT date, SUM({REVENUE}) AS v FROM sales GROUP BY date ORDER BY v DESC, date LIMIT 1"),
            ("january_units", "How many units were sold in January 2026? Return one total.", "SELECT SUM(quantity) FROM sales WHERE date BETWEEN '2026-01-01' AND '2026-01-31'"),
        ],
        "segments": [
            ("segment_revenue", "Return segment and revenue for every segment, ordered by segment.", f"SELECT segment, SUM({REVENUE}) FROM sales GROUP BY segment ORDER BY segment"),
            ("segment_profit", "Return segment and profit for every segment, ordered by segment.", f"SELECT segment, SUM({PROFIT}) FROM sales GROUP BY segment ORDER BY segment"),
            ("segment_units", "Return segment and units for every segment, ordered by segment.", "SELECT segment, SUM(quantity) FROM sales GROUP BY segment ORDER BY segment"),
            ("top_segment", "Which segment had the highest revenue? Return segment and revenue.", f"SELECT segment, SUM({REVENUE}) AS v FROM sales GROUP BY segment ORDER BY v DESC, segment LIMIT 1"),
            ("small_orders", "How many Small Business orders are there? Return one count.", "SELECT COUNT(*) FROM sales WHERE segment='Small Business'"),
            ("segment_avg_order", "Return segment and average order revenue, ordered by segment.", f"SELECT segment, AVG({REVENUE}) FROM sales GROUP BY segment ORDER BY segment"),
            ("segment_customers", "Return segment and distinct customer count, ordered by segment.", "SELECT segment, COUNT(DISTINCT customer_id) FROM sales GROUP BY segment ORDER BY segment"),
        ],
        "complex": [
            ("repeat_customers", "How many customers placed more than one order? Return one count.", "SELECT COUNT(*) FROM (SELECT customer_id FROM sales GROUP BY customer_id HAVING COUNT(*) > 1)"),
            ("high_value_orders", "How many orders had revenue above 100000? Return one count.", f"SELECT COUNT(*) FROM sales WHERE {REVENUE} > 100000"),
            ("product_segment_top5", "Return the top 5 product and segment combinations by revenue as product, segment, revenue.", f"SELECT product, segment, SUM({REVENUE}) AS v FROM sales GROUP BY product, segment ORDER BY v DESC, product, segment LIMIT 5"),
            ("monthly_aov", "Return month YYYY-MM and average order revenue, ordered by month.", f"SELECT {MONTH}, AVG({REVENUE}) FROM sales GROUP BY 1 ORDER BY 1"),
            ("above_avg_product", "Which products have total revenue above the mean product revenue? Return product and revenue, ordered by product.", f"SELECT product, SUM({REVENUE}) AS v FROM sales GROUP BY product HAVING v > (SELECT AVG(x) FROM (SELECT SUM({REVENUE}) AS x FROM sales GROUP BY product)) ORDER BY product"),
            ("multi_product_customers", "How many customers bought more than one distinct product? Return one count.", "SELECT COUNT(*) FROM (SELECT customer_id FROM sales GROUP BY customer_id HAVING COUNT(DISTINCT product)>1)"),
            ("enterprise_2026_profit", "What was Enterprise profit during 2026? Return one value.", f"SELECT SUM({PROFIT}) FROM sales WHERE segment='Enterprise' AND {YEAR}='2026'"),
            ("monthly_enterprise", "Return month YYYY-MM and Enterprise revenue for 2026, ordered by month.", f"SELECT {MONTH}, SUM({REVENUE}) FROM sales WHERE segment='Enterprise' AND {YEAR}='2026' GROUP BY 1 ORDER BY 1"),
        ],
        "unsupported": [
            ("churn", "What is the customer churn rate?", None),
            ("ad_cause", "Which advertising campaign caused revenue to rise?", None),
            ("inventory", "How many units are currently in stock?", None),
            ("returns", "What percentage of orders were returned?", None),
            ("overhead", "What was net profit after overhead and taxes?", None),
            ("region", "Which geographic region had the most revenue?", None),
            ("future_actual", "What was the actual revenue in 2027?", None),
        ],
    }
    heldout_counts = {"revenue_profit": 3, "products": 2, "time": 3,
                      "segments": 2, "complex": 3, "unsupported": 2}
    cases = []
    for category, entries in groups.items():
        for index, (case_id, question, sql) in enumerate(entries):
            cases.append({
                "id": case_id, "category": category,
                "split": "heldout" if index >= len(entries) - heldout_counts[category] else "dev",
                "question": question, "reference_sql": sql,
            })
    assert len(cases) == 50 and len({c["id"] for c in cases}) == 50
    return cases


def build(dataset: Path) -> dict:
    data = load_sales_data(dataset)
    cases = definitions()
    with closing(sqlite3.connect(":memory:")) as conn:
        conn.execute("PRAGMA temp_store = MEMORY")
        data.to_sql("sales", conn, index=False)
        for case in cases:
            sql = case["reference_sql"]
            # Only the trusted SQL definitions above run in this builder.
            rows = conn.execute(sql).fetchall() if sql else None
            if rows is not None and len(rows) > 200:
                raise ValueError(f"Too many reference rows for {case['id']}")
            case["expected_rows"] = rows
    return {
        "version": "sales-100k-v1", "dataset_sha256": sha256(dataset.read_bytes()).hexdigest(),
        "description": "Synthetic sales benchmark. Held-out questions are for final evaluation.",
        "cases": cases,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--output", type=Path, default=Path("benchmarks/sales_100k_v1.json"))
    parser.add_argument("--force", action="store_true", help="Replace an existing benchmark")
    args = parser.parse_args()
    if args.output.exists() and not args.force:
        parser.exit(1, "Output exists; use --force to replace it.\n")
    report = build(args.dataset)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {len(report['cases'])} cases to {args.output}")


if __name__ == "__main__":
    main()
