"""
database_loader.py — Multi-table dataset loader.
Supports: CSV, Excel (.xlsx), JSON, SQLite (.db).
Stores all tables in the analytics.db SQLite database.
"""
import pandas as pd
from contextlib import closing
from pathlib import Path
import sqlite3
import json
import os
import re
from typing import Tuple, List, Dict

DB_PATH = os.path.join("database", "analytics.db")


def _clean_col(name: str) -> str:
    name = name.lower().strip()
    name = re.sub(r"[^a-z0-9]+", "_", name)
    name = name.strip("_")
    return name or "col"


def _conn() -> sqlite3.Connection:
    os.makedirs("database", exist_ok=True)
    return sqlite3.connect(DB_PATH)


def load_dataset(file_path: str, table_name: str = None) -> Tuple[str, List[str], Dict[str, str]]:
    """
    Load a dataset file into SQLite.
    Returns (table_name, column_names, {col: type}).
    """
    if table_name is None:
        table_name = os.path.splitext(os.path.basename(file_path))[0]
    table_name = _clean_col(table_name) or "dataset"

    ext = os.path.splitext(file_path)[1].lower()
    if ext == ".csv":
        df = pd.read_csv(file_path, encoding="utf-8", on_bad_lines="skip")
    elif ext in (".xlsx", ".xls"):
        df = pd.read_excel(file_path)
    elif ext == ".json":
        with open(file_path, "r", encoding="utf-8") as f:
            raw = json.load(f)
        if isinstance(raw, list):
            df = pd.json_normalize(raw)
        elif isinstance(raw, dict):
            df = pd.json_normalize([raw])
        else:
            raise ValueError("Unsupported JSON structure")
    elif ext == ".db":
        uri = Path(file_path).resolve().as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as src_conn:
            first = src_conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name LIMIT 1"
            ).fetchone()
            if first is None:
                raise ValueError("Database contains no user tables")
            identifier = first[0].replace('"', '""')
            df = pd.read_sql(f'SELECT * FROM "{identifier}"', src_conn)
    else:
        raise ValueError(f"Unsupported file type: {ext}")

    names = []
    seen = set()
    for column in df.columns:
        base = _clean_col(str(column))
        name = base
        suffix = 2
        while name in seen:
            name = f"{base}_{suffix}"
            suffix += 1
        seen.add(name)
        names.append(name)
    df.columns = names

    with closing(_conn()) as conn:
        df.to_sql(table_name, conn, if_exists="replace", index=False)

    schema = _infer_types(df)
    return table_name, df.columns.tolist(), schema


def _infer_types(df: pd.DataFrame) -> Dict[str, str]:
    """Map column names to SQL type strings."""
    types = {}
    for col in df.columns:
        if pd.api.types.is_integer_dtype(df[col]):
            types[col] = "INTEGER"
        elif pd.api.types.is_float_dtype(df[col]):
            types[col] = "REAL"
        else:
            types[col] = "TEXT"
    return types


def get_all_tables() -> Dict[str, List[Tuple[str, str]]]:
    """
    Returns all tables in the DB with their columns.
    Dict: {table_name: [(col_name, col_type), ...]}
    """
    conn = _conn()
    cur  = conn.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
    tables = [r[0] for r in cur.fetchall()]
    result = {}
    for tbl in tables:
        cur.execute(f"PRAGMA table_info({tbl})")
        result[tbl] = [(row[1], row[2]) for row in cur.fetchall()]
    conn.close()
    return result


def get_table_preview(table_name: str, limit: int = 20) -> pd.DataFrame:
    conn = _conn()
    df   = pd.read_sql(f"SELECT * FROM [{table_name}] LIMIT {limit}", conn)
    conn.close()
    return df


def execute_sql(sql: str) -> pd.DataFrame:
    conn = sqlite3.connect(Path(DB_PATH).resolve().as_uri() + "?mode=ro", uri=True)
    try:
        conn.execute("PRAGMA query_only = ON")
        df = pd.read_sql_query(sql, conn)
    finally:
        conn.close()
    return df


def drop_table(table_name: str):
    conn = _conn()
    conn.execute(f"DROP TABLE IF EXISTS [{table_name}]")
    conn.commit()
    conn.close()


def preload_sample_datasets():
    """Load sample CSVs if they exist and aren't already loaded."""
    samples = [
        ("datasets/sales.csv",     "sales"),
        ("datasets/customers.csv", "customers"),
        ("datasets/products.csv",  "products"),
    ]
    loaded = []
    for path, tbl in samples:
        if os.path.exists(path):
            try:
                existing = get_all_tables()
                if tbl not in existing:
                    load_dataset(path, tbl)
                    loaded.append(tbl)
            except Exception as e:
                print(f"Warning: could not load {path}: {e}")
    return loaded
