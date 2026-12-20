"""Deterministic chart suggestions, shared by the UI and evaluation."""
import pandas as pd
from pandas.api.types import is_bool_dtype, is_numeric_dtype


def suggest_chart(columns, rows):
    if len(rows) < 2 or len(columns) < 2 or len(set(columns)) != len(columns):
        return None
    frame = pd.DataFrame(rows, columns=columns)
    numbers = [c for c in columns if is_numeric_dtype(frame[c]) and not is_bool_dtype(frame[c])]
    labels = [c for c in columns if c not in numbers]
    if not numbers or not labels:
        return None
    x, y = labels[0], numbers[0]
    if frame[x].isna().any() or frame[y].isna().any():
        return None
    kind = "Line" if any(word in x.lower() for word in ("date", "month", "year", "time")) else "Bar"
    return {"x": x, "y": y, "kind": kind}


def chart_matches(actual, expected):
    if actual is None:
        return False
    return all(str(actual[k]).casefold() == str(expected[k]).casefold() for k in ("x", "y", "kind"))
