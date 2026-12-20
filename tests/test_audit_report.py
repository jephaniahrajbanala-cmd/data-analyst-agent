import unittest

from src.audit_report import rescore_report


class AuditReportTests(unittest.TestCase):
    def test_unsupported_with_sql_requires_review(self):
        benchmark = {"version": "v1", "dataset_sha256": "abc", "cases": [
            {"id": "total", "expected_rows": [[20]]},
            {"id": "churn", "expected_rows": None},
        ]}
        report = {"benchmark": "v1", "dataset_sha256": "abc", "mode": "live", "records": [
            {"id": "total", "result_correct": True, "rows": [[20]], "sql_attempts": 1,
             "sql_failures": 0, "latency_ms": 10, "estimated_cost_usd": None},
            {"id": "churn", "result_correct": False, "rows": [[20]], "sql_attempts": 1,
             "sql_failures": 0, "latency_ms": 20, "estimated_cost_usd": None},
        ]}
        result = rescore_report(report, benchmark)
        self.assertEqual(result["result_accuracy"], 1.0)
        self.assertEqual(result["answerable_cases"], 1)
        self.assertEqual(result["unsupported_review_required"], 1)
        self.assertIsNone(result["records"][1]["result_correct"])
        self.assertFalse(result["records"][1]["no_successful_sql"])
        self.assertFalse(report["records"][1]["result_correct"])

    def test_hash_mismatch_rejected(self):
        with self.assertRaisesRegex(ValueError, "hash"):
            rescore_report({"benchmark": "v1", "dataset_sha256": "wrong"},
                           {"version": "v1", "dataset_sha256": "right"})


if __name__ == "__main__":
    unittest.main()
