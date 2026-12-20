import json
import unittest
from unittest.mock import MagicMock

import pandas as pd

from src.evaluate import BENCHMARK, DATASET, evaluate_case, rows_match, run_evaluation
from src.data_loader import load_sales_data


class EvaluationTests(unittest.TestCase):
    def test_reference_benchmark(self):
        benchmark = json.loads(BENCHMARK.read_text(encoding="utf-8"))
        report = run_evaluation(load_sales_data(DATASET), benchmark)
        self.assertEqual(report["mode"], "reference_check")
        self.assertEqual(report["result_accuracy"], 1.0)
        self.assertEqual(report["cases"], 5)

    def test_comparison_tolerance_and_order(self):
        self.assertTrue(rows_match([(1.0000001,)], [[1]]))
        self.assertFalse(rows_match([("A",), ("B",)], [["B"], ["A"]]))
        self.assertTrue(rows_match([("A",), ("B",)], [["B"], ["A"]], unordered=True))
        self.assertFalse(rows_match([("A",), ("A",)], [["A"], ["B"]], unordered=True))

    def test_live_result_scoring_and_usage(self):
        client = MagicMock()
        client.complete.side_effect = [
            {"choices": [{"message": {"tool_calls": [{
                "id": "1", "function": {"name": "run_sql", "arguments": '{"sql":"SELECT SUM(quantity*unit_price) FROM sales"}'}
            }]}}], "usage": {"prompt_tokens": 10, "completion_tokens": 2}},
            {"choices": [{"message": {"content": "20"}}],
             "usage": {"prompt_tokens": 20, "completion_tokens": 3}},
        ]
        case = {"id": "total", "question": "Revenue?", "expected_rows": [[20]]}
        record = evaluate_case(pd.DataFrame({"quantity": [2], "unit_price": [10]}),
                               case, client=client, input_price=1, output_price=2)
        self.assertTrue(record["result_correct"])
        self.assertEqual(record["sql_attempts"], 1)
        self.assertEqual(record["sql_failures"], 0)
        self.assertAlmostEqual(record["estimated_cost_usd"], 0.00004)

    def test_unsupported_is_no_successful_query(self):
        client = MagicMock()
        client.complete.return_value = {"choices": [{"message": {"content": "No churn column."}}]}
        case = {"id": "churn", "question": "Churn?", "expected_rows": None}
        record = evaluate_case(pd.DataFrame({"quantity": [1]}), case, client=client)
        self.assertIsNone(record["result_correct"])
        self.assertTrue(record["review_required"])
        self.assertTrue(record["no_successful_sql"])
        self.assertIsNone(record["rows"])

    def test_missing_usage_does_not_estimate_cost(self):
        client = MagicMock()
        client.complete.return_value = {"choices": [{"message": {"content": "Unavailable."}}]}
        case = {"id": "missing", "question": "Churn?", "expected_rows": None}
        record = evaluate_case(pd.DataFrame({"quantity": [1]}), case,
                               client=client, input_price=1, output_price=2)
        self.assertFalse(record["usage_complete"])
        self.assertIsNone(record["estimated_cost_usd"])

    def test_prices_must_be_paired(self):
        with self.assertRaises(ValueError):
            run_evaluation(pd.DataFrame(), {"version": "test", "cases": []}, input_price=1)


if __name__ == "__main__":
    unittest.main()
