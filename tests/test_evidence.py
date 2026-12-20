import unittest

from src.chart_spec import chart_matches, suggest_chart
from src.evaluate import run_evaluation
from src.verification import verify_numeric_claims


class EvidenceTests(unittest.TestCase):
    def test_numeric_check_flags_unmatched_values(self):
        evidence = [{"rows": [("North", 1200), ("South", 0.25)]}]
        self.assertEqual(verify_numeric_claims("Revenue is 1,200 and share is 25%.", evidence)["status"], "matched")
        result = verify_numeric_claims("Revenue is 9,000.", evidence)
        self.assertEqual(result["unmatched"], ["9,000"])
        self.assertEqual(verify_numeric_claims("Revenue is 5.", [])["status"], "no_evidence")

    def test_chart_suggestion_and_reference_score(self):
        expected = {"x": "month", "y": "total", "kind": "Line"}
        actual = suggest_chart(["month", "total"], [("Jan", 10), ("Feb", 20)])
        self.assertTrue(chart_matches(actual, expected))
        self.assertIsNone(suggest_chart(["total"], [(10,), (20,)]))
        import pandas as pd
        data = pd.DataFrame({"month": ["Jan", "Feb"], "amount": [10, 20]})
        benchmark = {"version": "v1", "cases": [{"id": "a", "question": "Plot totals",
                     "reference_sql": "SELECT month, amount AS total FROM dataset ORDER BY month DESC",
                     "expected_rows": [["Jan", 10], ["Feb", 20]], "expected_chart": expected}]}
        report = run_evaluation(data, benchmark, table_name="dataset")
        self.assertEqual(report["result_accuracy"], 1)
        self.assertEqual(report["chart_accuracy"], 1)


if __name__ == "__main__":
    unittest.main()
