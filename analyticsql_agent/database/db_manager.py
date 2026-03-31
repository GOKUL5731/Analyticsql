import sqlite3

import pandas as pd


class DBManager:
    def __init__(self, db_path: str = "analyticsql_agent/database/analytics.db"):
        self.conn = sqlite3.connect(db_path)

    def execute(self, sql: str) -> pd.DataFrame:
        return pd.read_sql_query(sql, self.conn)
