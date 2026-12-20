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
