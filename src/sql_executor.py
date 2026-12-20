"""Execute bounded, read-only SQLite queries over a DataFrame."""
from contextlib import closing
from dataclasses import dataclass
import sqlite3
import time

import pandas as pd


ALLOWED_FUNCTIONS = frozenset({
    "abs", "avg", "coalesce", "count", "date", "datetime", "dense_rank",
    "ifnull", "julianday", "lag", "lead", "length", "like", "lower",
    "max", "min", "nullif", "rank", "round", "row_number", "strftime",
    "substr", "sum", "total", "trim", "upper",
})


class SQLExecutionError(ValueError):
    """The query was rejected, exceeded a limit, or could not run."""


@dataclass
class QueryResult:
    columns: list[str]
    rows: list[tuple]
    truncated: bool
    elapsed_ms: float
    reads_dataset: bool = False


def _authorize(action, arg1, arg2, database, trigger, *, table_name="sales"):
    if action == sqlite3.SQLITE_SELECT:
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_READ and arg1 == table_name and database in ("main", None):
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_FUNCTION and (arg2 or "").lower() in ALLOWED_FUNCTIONS:
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def execute_readonly_query(
    data: pd.DataFrame, sql: str, *, max_rows: int = 200, timeout: float = 2.0, table_name: str = "sales"
) -> QueryResult:
    """Run one query. Timing limits apply to SQL execution, not DataFrame loading."""
    if table_name not in {"sales", "dataset"}:
        raise SQLExecutionError("Unsupported table name")
    if not isinstance(sql, str) or not sql.strip() or len(sql) > 20_000:
        raise SQLExecutionError("SQL must contain 1 to 20,000 characters")
    if not 1 <= max_rows <= 1000 or not 0 < timeout <= 10:
        raise SQLExecutionError("max_rows must be 1–1000 and timeout must be 0–10 seconds")

    with closing(sqlite3.connect(":memory:")) as connection:
        connection.execute("PRAGMA temp_store = MEMORY")
        # Populate the table before restricting SQL operations.
        data.to_sql(table_name, connection, index=False, if_exists="fail")
        connection.execute("PRAGMA query_only = ON")
        connection.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH, 20_000)
        connection.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 1_000_000)
        connection.setlimit(sqlite3.SQLITE_LIMIT_EXPR_DEPTH, 100)
        connection.setlimit(sqlite3.SQLITE_LIMIT_COMPOUND_SELECT, 20)
        reads_dataset = False

        def authorize(*args):
            nonlocal reads_dataset
            decision = _authorize(*args, table_name=table_name)
            if decision == sqlite3.SQLITE_OK and args[0] == sqlite3.SQLITE_READ and args[1] == table_name:
                reads_dataset = True
            return decision

        connection.set_authorizer(authorize)

        start = time.monotonic()
        deadline = start + timeout
        connection.set_progress_handler(lambda: int(time.monotonic() >= deadline), 1000)
        try:
            cursor = connection.execute(sql)
            if cursor.description is None:
                raise SQLExecutionError("Only queries returning rows are supported")
            columns = [column[0] for column in cursor.description]
            rows = cursor.fetchmany(max_rows + 1)
            elapsed = time.monotonic() - start
            if elapsed >= timeout:
                raise SQLExecutionError("Query timed out")
            return QueryResult(columns, rows[:max_rows], len(rows) > max_rows, round(elapsed * 1000, 2), reads_dataset)
        except sqlite3.Error as exc:
            if time.monotonic() >= deadline:
                raise SQLExecutionError("Query timed out") from exc
            raise SQLExecutionError(f"Query rejected or failed: {exc}") from exc
