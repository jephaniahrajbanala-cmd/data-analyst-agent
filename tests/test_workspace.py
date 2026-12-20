"""General dataset and dashboard engine tests, without hosted API calls."""
import json
import unittest

import pandas as pd

from src.agent import run_agent
from src.agent_contract import build_agent_messages, run_sql_tool
from src.dashboard_evaluation import benchmark_template, parse_benchmark
from src.evaluate import run_evaluation
from src.sql_executor import SQLExecutionError, execute_readonly_query
from src.workspace import dataset_id, demo_data, load_csv_bytes, profile


class DatasetTests(unittest.TestCase):
    def test_upload_and_profile(self):
        raw = b"city,temperature\nPune,30\nDelhi,32\nMumbai,\n"
        data = load_csv_bytes(raw)
        self.assertEqual(len(data), 3)
        self.assertEqual(profile(data).set_index("Column").loc["temperature", "Missing"], 1)
        self.assertEqual(dataset_id(raw), dataset_id(raw))

    def test_invalid_uploads(self):
        for raw in (b"", b"col\n", b"A,a\n1,2\n", b"\xff\xfe\x00"):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                load_csv_bytes(raw)

    def test_demo_is_reproducible(self):
        pd.testing.assert_frame_equal(demo_data(), demo_data())

    def test_generic_sql_and_restrictions(self):
        data = load_csv_bytes(b"city,temperature\nPune,30\nDelhi,32\n")
        result = execute_readonly_query(data, "SELECT AVG(temperature) FROM dataset", table_name="dataset")
        self.assertEqual(result.rows, [(31.0,)])
        for sql in ("DELETE FROM dataset", "SELECT * FROM sqlite_master", "SELECT * FROM sales"):
            with self.subTest(sql=sql), self.assertRaises(SQLExecutionError):
                execute_readonly_query(data, sql, table_name="dataset")
        with self.assertRaises(SQLExecutionError):
            execute_readonly_query(data, "SELECT 1", table_name="other")

    def test_generic_agent_uses_actual_result(self):
        data = pd.DataFrame({"city": ["Pune", "Delhi"], "temperature": [30, 32]})
        class Client:
            def __init__(self):
                self.calls = 0
            def complete(self, messages, tools=None):
                self.calls += 1
                if self.calls == 1:
                    return {"choices": [{"message": {"tool_calls": [{"id": "1", "function": {
                        "name": "run_sql", "arguments": '{"sql":"SELECT AVG(temperature) FROM dataset"}'
                    }}]}}]}
                self.tool_result = json.loads(messages[-1]["content"])
                return {"choices": [{"message": {"content": "The average is 31."}}]}
        client = Client()
        result = run_agent(data, "What is the average?", client, table_name="dataset",
                           descriptions={"temperature": "Degrees Celsius"})
        self.assertEqual(client.tool_result["rows"], [[31.0]])
        self.assertEqual(result.sql_attempts, 1)
        self.assertEqual(result.evidence[0]["rows"], [(31.0,)])
        messages = build_agent_messages(data, "Average?", table_name="dataset",
                                        descriptions={"temperature": "Degrees Celsius"})
        self.assertIn("Degrees Celsius", messages[0]["content"])
        self.assertNotIn("Pune", messages[0]["content"])

    def test_tool_payload_is_bounded(self):
        data = pd.DataFrame({"text": ["x" * 30_000]})
        result = run_sql_tool(data, "run_sql", {"sql": "SELECT text FROM dataset"}, table_name="dataset")
        self.assertTrue(result["truncated"])
        self.assertEqual(result["rows"], [])

    def test_benchmark_hash_and_reference(self):
        data = pd.DataFrame({"x": [1, 2, 3]})
        template = benchmark_template("abc", len(data))
        raw = json.dumps(template).encode()
        parsed = parse_benchmark(raw, "abc")
        report = run_evaluation(data, parsed, table_name="dataset")
        self.assertEqual(report["result_accuracy"], 1.0)
        with self.assertRaises(ValueError):
            parse_benchmark(raw, "wrong")

    def test_benchmark_rejects_malformed_cases(self):
        for cases in ([], [{"id": "a", "question": "Q", "expected_rows": [[1]]}],
                      [{"id": "a", "question": "Q", "expected_rows": None}] * 2):
            with self.subTest(cases=cases), self.assertRaises(ValueError):
                parse_benchmark(json.dumps({"version": "v1", "cases": cases}).encode(), "abc")


if __name__ == "__main__":
    unittest.main()
