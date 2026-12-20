"""Cross-check revenue using SQLite on the same validated input."""
from contextlib import closing
from dataclasses import dataclass
import math
import sqlite3

import pandas as pd

from src.data_validator import prepare_columns


REVENUE_SQL = "SELECT SUM(quantity * unit_price) FROM sales"


@dataclass
class RevenueCheck:
    pandas_total: float
    sql_total: float
    matches: bool
    sql: str = REVENUE_SQL


def verify_total_revenue(data: pd.DataFrame, pandas_total: float) -> RevenueCheck:
    """Calculate revenue in SQLite and compare it with the Pandas result."""
    subset, reason = prepare_columns(data, ("quantity", "unit_price"))
    if reason:
        raise ValueError(reason)

    # The database exists only for this check and closes even if a query fails.
    with closing(sqlite3.connect(":memory:")) as connection:
        subset.to_sql("sales", connection, index=False, if_exists="fail")
        sql_total = float(connection.execute(REVENUE_SQL).fetchone()[0])

    matches = math.isclose(pandas_total, sql_total, rel_tol=1e-9, abs_tol=1e-6)
    return RevenueCheck(pandas_total, sql_total, matches)
