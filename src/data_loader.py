"""Load sales data from a CSV file."""

from pathlib import Path

import pandas as pd


def load_sales_data(csv_path: str | Path) -> pd.DataFrame:
    """Read a sales CSV and return it as a DataFrame."""
    return pd.read_csv(csv_path)
