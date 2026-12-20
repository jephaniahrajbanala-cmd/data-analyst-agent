"""Dataset ingestion and profiling shared by the dashboard and tests."""
import csv
from hashlib import sha256
from io import BytesIO, StringIO
import random

import pandas as pd

from src.generate_sales import COLUMNS, PRODUCTS, SEGMENTS

MAX_BYTES = 50 * 1024 * 1024
MAX_ROWS = 200_000
MAX_COLUMNS = 200


def load_csv_bytes(raw: bytes) -> pd.DataFrame:
    if not raw or len(raw) > MAX_BYTES:
        raise ValueError("Upload a nonempty CSV of at most 50 MB.")
    try:
        header = next(csv.reader(StringIO(raw.decode("utf-8-sig"))), [])
        if not header or any(not name.strip() or len(name) > 128 or chr(0) in name for name in header):
            raise ValueError("Column names must be nonempty and at most 128 characters.")
        if len({name.casefold() for name in header}) != len(header):
            raise ValueError("Column names must be unique, ignoring case.")
        data = pd.read_csv(BytesIO(raw), nrows=MAX_ROWS + 1, encoding="utf-8-sig")
        if not isinstance(data.index, pd.RangeIndex):
            raise ValueError("CSV rows contain more fields than the header.")
    except (ValueError, UnicodeError, csv.Error, pd.errors.ParserError, pd.errors.EmptyDataError) as exc:
        raise ValueError("Could not read the CSV. Use a UTF-8 file with a header row.") from exc
    if data.empty or len(data) > MAX_ROWS or not 1 <= len(data.columns) <= MAX_COLUMNS:
        raise ValueError("Use 1–200,000 rows and 1–200 columns.")
    names = [str(c) for c in data.columns]
    if any(not c.strip() or len(c) > 128 or chr(0) in c for c in names):
        raise ValueError("Column names must be nonempty and at most 128 characters.")
    if len({c.casefold() for c in names}) != len(names):
        raise ValueError("Column names must be unique, ignoring case.")
    data.columns = names
    return data


def dataset_id(raw: bytes) -> str:
    return sha256(raw).hexdigest()


def profile(data: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame({
        "Column": data.columns,
        "Type": [str(t) for t in data.dtypes],
        "Missing": data.isna().sum().values,
        "Missing %": (data.isna().mean().values * 100).round(2),
        "Distinct": data.nunique(dropna=True).values,
    })


def demo_data() -> pd.DataFrame:
    """A deterministic synthetic dataset available without a download."""
    rng = random.Random(2027)
    records = []
    for order in range(1, 5001):
        month_index = rng.choices(range(24), weights=range(12, 36))[0]
        year, month = 2025 + month_index // 12, month_index % 12 + 1
        product, price, cost = rng.choice(PRODUCTS)
        segment = rng.choices(SEGMENTS, weights=(65 - month_index, 18 + month_index, 30))[0]
        records.append((order, f"{year}-{month:02d}-{rng.randint(1, 28):02d}",
                        product, rng.randint(1, 5), price, cost,
                        f"C{rng.randint(1, 1500):05d}", segment))
    return pd.DataFrame.from_records(records, columns=COLUMNS)
