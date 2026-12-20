import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import pandas as pd

from src.build_large_benchmark import definitions
from src.evaluate import dataset_hash, select_benchmark
from src.generate_sales import COLUMNS, generate_sales
from src.sql_executor import execute_readonly_query

BENCHMARK = Path(__file__).resolve().parent.parent / "benchmarks" / "sales_100k_v1.json"


class LargeBenchmarkTests(unittest.TestCase):
    def test_generation_is_reproducible(self):
        with TemporaryDirectory() as folder:
            first = Path(folder) / "first.csv"
            second = Path(folder) / "second.csv"
            generate_sales(first, rows=80, seed=42)
            generate_sales(second, rows=80, seed=42)
            self.assertEqual(dataset_hash(first), dataset_hash(second))
            data = pd.read_csv(first)
            self.assertEqual(list(data.columns), list(COLUMNS))
            self.assertEqual(len(data), 80)
            self.assertTrue(data["order_id"].is_unique)
            self.assertTrue((data["unit_price"] >= data["unit_cost"]).all())
            self.assertTrue((data.groupby("customer_id")["segment"].nunique() == 1).all())

    def test_benchmark_splits_and_ids(self):
        benchmark = json.loads(BENCHMARK.read_text(encoding="utf-8"))
        self.assertEqual(len(benchmark["cases"]), 50)
        self.assertEqual(len(select_benchmark(benchmark, "dev")["cases"]), 35)
        self.assertEqual(len(select_benchmark(benchmark, "heldout")["cases"]), 15)
        self.assertEqual(len(select_benchmark(benchmark, "all", 2)["cases"]), 2)
        self.assertEqual(len({case["id"] for case in benchmark["cases"]}), 50)
        self.assertEqual(len(definitions()), 50)
        with self.assertRaises(ValueError):
            select_benchmark(benchmark, "dev", 0)

    def test_reference_queries_execute_on_generated_schema(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "sample.csv"
            generate_sales(path, rows=80, seed=42)
            data = pd.read_csv(path)
            for case in definitions():
                if case["reference_sql"]:
                    with self.subTest(case=case["id"]):
                        result = execute_readonly_query(data, case["reference_sql"])
                        self.assertFalse(result.truncated)


if __name__ == "__main__":
    unittest.main()
