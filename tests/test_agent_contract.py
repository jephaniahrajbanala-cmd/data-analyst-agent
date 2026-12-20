import unittest

import pandas as pd

from src.agent_contract import SQL_TOOL, build_agent_messages, describe_dataset, run_sql_tool
from src.sql_executor import SQLExecutionError


class AgentContractTests(unittest.TestCase):
    def setUp(self):
        self.data = pd.DataFrame({
            "product": ["Private product"],
            "quantity": [2],
            "unit_price": [10],
        })

    def test_schema_contains_structure_without_rows(self):
        schema = describe_dataset(self.data)
        self.assertEqual(schema["table"], "sales")
        self.assertEqual(schema["row_count"], 1)
        self.assertEqual([c["name"] for c in schema["columns"]], list(self.data.columns))
        self.assertNotIn("Private product", str(schema))

    def test_messages_and_question_validation(self):
        messages = build_agent_messages(self.data, "  What is revenue?  ")
        self.assertEqual(messages[0]["role"], "system")
        self.assertEqual(messages[1]["content"], "What is revenue?")
        self.assertIn("unit_price", messages[0]["content"])
        self.assertNotIn("Private product", messages[0]["content"])
        for question in ("", "  ", "x" * 4001):
            with self.subTest(question=question), self.assertRaises(ValueError):
                build_agent_messages(self.data, question)

    def test_dispatches_sql_and_returns_evidence(self):
        result = run_sql_tool(
            self.data, SQL_TOOL["name"], '{"sql": "SELECT SUM(quantity * unit_price) AS revenue FROM sales"}'
        )
        self.assertEqual(result["columns"], ["revenue"])
        self.assertEqual(result["rows"], [(20,)])
        self.assertFalse(result["truncated"])

    def test_rejects_invalid_tool_requests(self):
        for name, args in [
            ("other", {"sql": "SELECT 1"}),
            ("run_sql", "{bad json"),
            ("run_sql", {"sql": "SELECT 1", "extra": True}),
            ("run_sql", {"sql": ""}),
            ("run_sql", {"sql": 1}),
        ]:
            with self.subTest(name=name, args=args), self.assertRaises(ValueError):
                run_sql_tool(self.data, name, args)

    def test_tool_cannot_write(self):
        with self.assertRaises(SQLExecutionError):
            run_sql_tool(self.data, "run_sql", {"sql": "DELETE FROM sales"})


if __name__ == "__main__":
    unittest.main()
