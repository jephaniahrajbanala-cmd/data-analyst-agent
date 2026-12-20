"""Generate a reproducible synthetic sales CSV for benchmarking."""
import argparse
import calendar
import csv
from datetime import date
from pathlib import Path
import random

DEFAULT_ROWS = 100_000
DEFAULT_SEED = 2027
DEFAULT_OUTPUT = Path("data/generated/sales_100k.csv")
PRODUCTS = [
    ("Laptop", 50000, 40000), ("Phone", 20000, 15000),
    ("Tablet", 15000, 10000), ("Monitor", 18000, 12000),
    ("Keyboard", 2500, 1500), ("Mouse", 1200, 700),
    ("Headphones", 4500, 2800), ("Webcam", 3200, 2000),
    ("Printer", 14000, 10000), ("Router", 6000, 3800),
    ("Speaker", 3800, 2400), ("Dock", 8500, 5600),
]
SEGMENTS = ("Consumer", "Enterprise", "Small Business")
PRODUCT_WEIGHTS = (
    (8, 14, 12, 5, 12, 14, 10, 8, 2, 5, 7, 3),
    (18, 7, 4, 14, 8, 8, 5, 7, 12, 10, 3, 10),
    (12, 10, 7, 11, 10, 10, 6, 7, 10, 9, 4, 8),
)
COLUMNS = ("order_id", "date", "product", "quantity", "unit_price",
           "unit_cost", "customer_id", "segment")


def generate_sales(output: Path, rows: int = DEFAULT_ROWS, seed: int = DEFAULT_SEED, *, force: bool = False) -> None:
    if rows < 1:
        raise ValueError("rows must be positive")
    rng = random.Random(seed)
    months = [(year, month) for year in (2025, 2026) for month in range(1, 13)]
    # Later months and year-end months have more sales on average.
    month_weights = [(i + 12) * (1.5 if m in (11, 12) else 1)
                     for i, (_, m) in enumerate(months)]
    customer_ids = range(1, 2001)
    customer_weights = [1 / (i ** 0.6) for i in customer_ids]
    cumulative = []
    total = 0.0
    for weight in customer_weights:
        total += weight
        cumulative.append(total)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w" if force else "x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(COLUMNS)
        for order in range(1, rows + 1):
            month_index = rng.choices(range(24), weights=month_weights, k=1)[0]
            year, month = months[month_index]
            # Segment mix changes over time to create a trend to discover.
            segment_index = rng.choices(
                range(3), weights=(65 - month_index, 18 + month_index, 30), k=1
            )[0]
            product, price, cost = rng.choices(
                PRODUCTS, weights=PRODUCT_WEIGHTS[segment_index], k=1
            )[0]
            quantity = rng.choices((1, 2, 3, 4, 5, 8, 10), weights=(45, 25, 12, 7, 6, 3, 2), k=1)[0]
            customer = rng.choices(customer_ids, cum_weights=cumulative, k=1)[0]
            day = rng.randint(1, calendar.monthrange(year, month)[1])
            writer.writerow((order, date(year, month, day).isoformat(), product, quantity,
                             price, cost, f"C{segment_index * 2000 + customer:05d}",
                             SEGMENTS[segment_index]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rows", type=int, default=DEFAULT_ROWS)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--force", action="store_true", help="Replace an existing output file")
    args = parser.parse_args()
    try:
        generate_sales(args.output, args.rows, args.seed, force=args.force)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Generation failed: {exc}\n")
    print(f"Generated {args.rows:,} rows at {args.output} with seed {args.seed}")


if __name__ == "__main__":
    main()
