"""Calculate the sales summaries supported by the available data."""
from dataclasses import dataclass

import pandas as pd

from src.data_validator import prepare_columns


@dataclass
class AnalysisReport:
    results: dict[str, float | pd.DataFrame]
    skipped: dict[str, str]


# Each summary has its own requirements so incomplete files remain useful.
REQUIREMENTS = {
    "total_revenue": ("quantity", "unit_price"),
    "profit_by_product": ("product", "quantity", "unit_price", "unit_cost"),
    "monthly_revenue": ("date", "quantity", "unit_price"),
    "revenue_by_segment": ("segment", "quantity", "unit_price"),
}

def analyze_sales(data: pd.DataFrame) -> AnalysisReport:
    results = {}
    skipped = {}
    for name, required in REQUIREMENTS.items():
        subset, reason = prepare_columns(data, required)
        if reason:
            skipped[name] = reason
            continue

        revenue = subset["quantity"] * subset["unit_price"]
        if name == "total_revenue":
            results[name] = float(revenue.sum())
        elif name == "profit_by_product":
            profit = subset["quantity"] * (subset["unit_price"] - subset["unit_cost"])
            table = subset.assign(profit=profit).groupby("product", as_index=False)["profit"].sum()
            results[name] = table.sort_values(
                ["profit", "product"], ascending=[False, True], ignore_index=True
            )
        elif name == "monthly_revenue":
            month = subset["date"].dt.to_period("M").astype(str)
            results[name] = subset.assign(month=month, revenue=revenue).groupby(
                "month", as_index=False
            )["revenue"].sum()
        elif name == "revenue_by_segment":
            results[name] = subset.assign(revenue=revenue).groupby(
                "segment", as_index=False
            )["revenue"].sum()
    return AnalysisReport(results, skipped)
