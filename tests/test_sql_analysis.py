import unittest

import pandas as pd

from src.data_loader import load_sales_data
from src.sql_analysis import REVENUE_SQL, verify_total_revenue


class SQLAnalysisTests(unittest.TestCase):
    def test_sample_matches(self):
        data = load_sales_data("data/sales.csv")
        check = verify_total_revenue(data, 325000.0)
        self.assertEqual(check.sql_total, 325000.0)
        self.assertTrue(check.matches)
        self.assertEqual(check.sql, REVENUE_SQL)

    def test_partial_data_works(self):
        data = pd.DataFrame({"quantity": ["2", "3"], "unit_price": ["10", "5"]})
        self.assertEqual(verify_total_revenue(data, 35.0).sql_total, 35.0)

    def test_mismatch_is_reported(self):
        data = pd.DataFrame({"quantity": [2], "unit_price": [10]})
        self.assertFalse(verify_total_revenue(data, 25.0).matches)

    def test_invalid_input_is_rejected(self):
        data = pd.DataFrame({"quantity": [2], "unit_price": ["bad"]})
        with self.assertRaisesRegex(ValueError, "unit_price"):
            verify_total_revenue(data, 0.0)


if __name__ == "__main__":
    unittest.main()
