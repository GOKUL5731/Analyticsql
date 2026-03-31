import re
import sqlite3
from pathlib import Path

import pandas as pd


class DatasetLoader:
    def __init__(self, db_path: str = "analyticsql_agent/database/analytics.db") -> None:
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(db_path)

    @staticmethod
    def clean_columns(columns):
        cleaned = []
        for col in columns:
            col = col.strip().lower()
            col = re.sub(r"[^a-z0-9_]", "_", col)
            col = re.sub(r"_+", "_", col).strip("_")
            cleaned.append(col)
        return cleaned

    def _to_sqlite(self, df: pd.DataFrame, table_name: str) -> pd.DataFrame:
        df.columns = self.clean_columns(df.columns)
        df.to_sql(table_name, self.conn, if_exists="replace", index=False)
        return df

    def load_csv(self, file_path: str, table_name: str = "dataset") -> pd.DataFrame:
        return self._to_sqlite(pd.read_csv(file_path), table_name)

    def load_excel(self, file_path: str, table_name: str = "dataset") -> pd.DataFrame:
        return self._to_sqlite(pd.read_excel(file_path), table_name)

    def load_json(self, file_path: str, table_name: str = "dataset") -> pd.DataFrame:
        return self._to_sqlite(pd.read_json(file_path), table_name)
