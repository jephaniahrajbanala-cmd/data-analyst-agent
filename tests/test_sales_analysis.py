import unittest

import pandas as pd

from src.data_loader import load_sales_data
from src.sales_analysis import analyze_sales


class SalesAnalysisTests(unittest.TestCase):
    def test_sample_totals(self):
        data = load_sales_data("data/sales.csv")
        report = analyze_sales(data)
        self.assertEqual(report.skipped, {})
        self.assertEqual(report.results["total_revenue"], 325000)
        products = report.results["profit_by_product"].set_index("product")["profit"]
        self.assertEqual(products["Laptop"], 30000)
        months = report.results["monthly_revenue"].set_index("month")["revenue"]
        self.assertEqual(months.to_dict(), {"2026-01": 160000, "2026-02": 65000, "2026-03": 100000})

    def test_partial_data_still_has_revenue(self):
        data = pd.DataFrame({"quantity": [2, 3], "unit_price": [10, 5]})
        report = analyze_sales(data)
        self.assertEqual(report.results["total_revenue"], 35)
        self.assertIn("profit_by_product", report.skipped)
        self.assertIn("unit_cost", report.skipped["profit_by_product"])

    def test_invalid_cost_only_skips_profit(self):
        data = pd.DataFrame({
            "product": ["Phone"], "quantity": [2], "unit_price": [10], "unit_cost": ["bad"]
        })
        report = analyze_sales(data)
        self.assertEqual(report.results["total_revenue"], 20)
        self.assertIn("profit_by_product", report.skipped)

    def test_invalid_date_only_skips_monthly(self):
        data = pd.DataFrame({"date": ["not-a-date"], "quantity": [1], "unit_price": [5]})
        report = analyze_sales(data)
        self.assertEqual(report.results["total_revenue"], 5)
        self.assertIn("monthly_revenue", report.skipped)

    def test_does_not_mutate_input(self):
        data = pd.DataFrame({"quantity": ["2"], "unit_price": ["10"]})
        original = data.copy(deep=True)
        analyze_sales(data)
        pd.testing.assert_frame_equal(data, original)

    def test_empty_data_is_skipped(self):
        report = analyze_sales(pd.DataFrame(columns=["quantity", "unit_price"]))
        self.assertEqual(report.results, {})
        self.assertIn("total_revenue", report.skipped)


if __name__ == "__main__":
    unittest.main()
