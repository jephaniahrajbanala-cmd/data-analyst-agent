import unittest

import pandas as pd

from src.sql_executor import SQLExecutionError, execute_readonly_query


class SQLExecutorTests(unittest.TestCase):
    def setUp(self):
        self.data = pd.DataFrame({
            "product": ["Laptop", "Phone", "Laptop"],
            "quantity": [2, 3, 1],
            "unit_price": [10, 5, 10],
        })

    def test_grouped_query(self):
        result = execute_readonly_query(
            self.data, "SELECT product, SUM(quantity * unit_price) AS revenue "
                       "FROM sales GROUP BY product ORDER BY product"
        )
        self.assertEqual(result.columns, ["product", "revenue"])
        self.assertEqual(result.rows, [("Laptop", 30), ("Phone", 15)])
        self.assertFalse(result.truncated)

    def test_count_and_readonly_cte(self):
        result = execute_readonly_query(
            self.data, "WITH counts AS (SELECT quantity FROM sales) SELECT SUM(quantity) FROM counts"
        )
        self.assertEqual(result.rows, [(6,)])
        self.assertEqual(execute_readonly_query(self.data, "SELECT COUNT(*) FROM sales").rows, [(3,)])

    def test_rejects_writes_and_external_access(self):
        queries = [
            "DELETE FROM sales", "UPDATE sales SET quantity=0", "DROP TABLE sales",
            "CREATE TABLE other (x)", "PRAGMA table_info(sales)",
            "ATTACH DATABASE ':memory:' AS other", "SELECT * FROM sqlite_master",
            "SELECT load_extension('example')", "SELECT 1; DELETE FROM sales",
        ]
        for sql in queries:
            with self.subTest(sql=sql), self.assertRaises(SQLExecutionError):
                execute_readonly_query(self.data, sql)

    def test_result_limit(self):
        result = execute_readonly_query(self.data, "SELECT product FROM sales", max_rows=2)
        self.assertEqual(len(result.rows), 2)
        self.assertTrue(result.truncated)

    def test_timeout(self):
        data = pd.DataFrame({"quantity": range(200)})
        sql = "SELECT SUM(a.quantity * b.quantity) FROM sales a CROSS JOIN sales b CROSS JOIN sales c"
        with self.assertRaisesRegex(SQLExecutionError, "timed out"):
            execute_readonly_query(data, sql, timeout=0.001)

    def test_invalid_query_and_limits(self):
        for sql in ("", "SELECT missing FROM sales"):
            with self.subTest(sql=sql), self.assertRaises(SQLExecutionError):
                execute_readonly_query(self.data, sql)
        with self.assertRaises(SQLExecutionError):
            execute_readonly_query(self.data, "SELECT 1", max_rows=0)


if __name__ == "__main__":
    unittest.main()
