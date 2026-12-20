"""Cross-check revenue using SQLite on the same validated input."""
from dataclasses import dataclass
import math

import pandas as pd

from src.data_validator import prepare_columns
from src.sql_executor import execute_readonly_query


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

    result = execute_readonly_query(subset, REVENUE_SQL)
    sql_total = float(result.rows[0][0])

    matches = math.isclose(pandas_total, sql_total, rel_tol=1e-9, abs_tol=1e-6)
    return RevenueCheck(pandas_total, sql_total, matches)
