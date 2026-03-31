import re
import sqlite3
from dataclasses import dataclass

from data.loader import DatasetLoader
from data.schema_detector import SchemaDetector

INTENT_MAP = {
    "average": ["average", "avg", "mean"],
    "top": ["top", "highest", "best", "max"],
    "bottom": ["bottom", "lowest", "worst", "min"],
    "count": ["count", "how many"],
    "trend": ["trend", "over time", "monthly"],
}

COLUMN_SYNONYMS = {
    "sales": ["sales", "revenue", "amount", "order_value"],
    "profit": ["profit", "margin"],
    "country": ["country", "region"],
    "date": ["date", "month", "year", "time"],
}


@dataclass
class QueryPlan:
    intent: str
    metric: str
    group_by: str | None = None
    limit: int = 10


class QueryCompiler:
    def __init__(self, table_name: str = "dataset"):
        self.table_name = table_name

    def detect_intent(self, query: str) -> str:
        q = query.lower()
        for intent, keywords in INTENT_MAP.items():
            if any(k in q for k in keywords):
                return intent
        return "count"

    def match_column(self, query: str, schema: dict, kind: str) -> str:
        q = query.lower()
        if kind == "metric":
            candidates = schema["numeric"] or [c["name"] for c in schema["columns"]]
        else:
            candidates = schema["categorical"] or [c["name"] for c in schema["columns"]]

        for canonical, syns in COLUMN_SYNONYMS.items():
            if any(s in q for s in syns):
                for col in candidates:
                    if canonical in col or any(s in col for s in syns):
                        return col
        return candidates[0]

    def parse_limit(self, query: str, default: int = 10) -> int:
        m = re.search(r"(?:top|bottom)\s+(\d+)", query.lower())
        return int(m.group(1)) if m else default

    def plan(self, query: str, schema: dict) -> QueryPlan:
        intent = self.detect_intent(query)
        metric = self.match_column(query, schema, "metric")
        group_by = self.match_column(query, schema, "group") if intent != "count" else None
        return QueryPlan(intent, metric, group_by, self.parse_limit(query))

    def generate_sql(self, plan: QueryPlan) -> str:
        group = plan.group_by or "1"
        if plan.intent == "average":
            return f"SELECT {group}, AVG({plan.metric}) AS value FROM {self.table_name} GROUP BY {group};"
        if plan.intent == "top":
            return f"SELECT {group}, SUM({plan.metric}) AS value FROM {self.table_name} GROUP BY {group} ORDER BY value DESC LIMIT {plan.limit};"
        if plan.intent == "bottom":
            return f"SELECT {group}, SUM({plan.metric}) AS value FROM {self.table_name} GROUP BY {group} ORDER BY value ASC LIMIT {plan.limit};"
        if plan.intent == "trend":
            return f"SELECT {group}, SUM({plan.metric}) AS value FROM {self.table_name} GROUP BY {group} ORDER BY {group};"
        return f"SELECT COUNT(*) AS value FROM {self.table_name};"


class AnalyticsOrchestrator:
    def __init__(self, db_path: str = "analyticsql_agent/database/analytics.db"):
        self.loader = DatasetLoader(db_path=db_path)
        self.compiler = QueryCompiler()
        self.conn = sqlite3.connect(db_path)
        self.schema_detector = SchemaDetector()
        self.schema = None

    def load_dataset(self, path: str, table_name: str = "dataset"):
        if path.lower().endswith(".csv"):
            df = self.loader.load_csv(path, table_name)
        elif path.lower().endswith((".xlsx", ".xls")):
            df = self.loader.load_excel(path, table_name)
        elif path.lower().endswith(".json"):
            df = self.loader.load_json(path, table_name)
        else:
            raise ValueError("Unsupported file type")
        self.schema = self.schema_detector.detect(df)
        self.compiler.table_name = table_name
        return df

    def run_query(self, query: str):
        if not self.schema:
            raise RuntimeError("Load a dataset before running a query")
        plan = self.compiler.plan(query, self.schema)
        sql = self.compiler.generate_sql(plan)
        return sql
