"""Calculate the sales summaries supported by the available data."""
from dataclasses import dataclass

import pandas as pd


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

NUMERIC_COLUMNS = {"quantity", "unit_price", "unit_cost"}


def _prepare(data: pd.DataFrame, required: tuple[str, ...]):
    missing = [column for column in required if column not in data.columns]
    if missing:
        return None, "Missing columns: " + ", ".join(missing)
    if data.empty:
        return None, "Dataset has no rows"

    # Work on a copy so analysis never changes the caller's DataFrame.
    subset = data.loc[:, list(required)].copy()
    for column in required:
        if column in NUMERIC_COLUMNS:
            values = pd.to_numeric(subset[column], errors="coerce").astype("float64")
            if values.isna().any() or values.isin([float("inf"), float("-inf")]).any():
                return None, f"{column} contains missing or invalid numbers"
            subset[column] = values
        elif column == "date":
            dates = pd.to_datetime(subset[column], format="%Y-%m-%d", errors="coerce")
            if dates.isna().any():
                return None, "date must contain valid YYYY-MM-DD values"
            subset[column] = dates
        else:
            labels = subset[column].astype("string").str.strip()
            if labels.isna().any() or labels.eq("").any():
                return None, f"{column} contains missing or blank values"
            subset[column] = labels
    return subset, None


def analyze_sales(data: pd.DataFrame) -> AnalysisReport:
    results = {}
    skipped = {}
    for name, required in REQUIREMENTS.items():
        subset, reason = _prepare(data, required)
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
