"""Validate the column names expected in a sales dataset."""

import pandas as pd


REQUIRED_COLUMNS = (
    "order_id",
    "date",
    "product",
    "quantity",
    "unit_price",
    "unit_cost",
    "customer_id",
    "segment",
)


def missing_sales_columns(data: pd.DataFrame) -> list[str]:
    """Return required sales columns that are absent from the DataFrame."""
    return [column for column in REQUIRED_COLUMNS if column not in data.columns]


NUMERIC_COLUMNS = {"quantity", "unit_price", "unit_cost"}


def prepare_columns(data: pd.DataFrame, required: tuple[str, ...]):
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
