"""
suggestion_engine.py — Schema-aware query suggestions based on context.
"""
from typing import List


ANALYTICS_PATTERNS = [
    ("GROUP BY", "Consider grouping by a categorical column to aggregate your data."),
    ("SUM(",     "You're using SUM — check if you need GROUP BY to split results."),
    ("ORDER BY", "ORDER BY with LIMIT gives you Top-N results efficiently."),
    ("JOIN",     "JOINs can be slow without indexes on join keys — see optimization tips."),
]


def generate_suggestions(query: str, schema_info: dict = None) -> List[str]:
    """
    Returns a list of suggested follow-up queries based on:
    - Current query content
    - Loaded schema column names
    """
    query_lower = query.lower()
    suggestions = []

    tables = list(schema_info.keys()) if schema_info else []
    first_table = tables[0] if tables else "dataset"

    def cols_of_type(tbl, type_filter):
        if not schema_info or tbl not in schema_info:
            return []
        return [col for col, tp in schema_info[tbl].items()
                if type_filter.lower() in tp.lower()]

    num_cols = cols_of_type(first_table, "INT") + cols_of_type(first_table, "REAL")
    txt_cols = cols_of_type(first_table, "TEXT")

    metric = num_cols[0] if num_cols else "amount"
    dim    = txt_cols[0] if txt_cols else "region"

    # Context-sensitive suggestions
    if "group by" not in query_lower and num_cols and txt_cols:
        suggestions.append(
            f"SELECT {dim}, SUM({metric}) FROM {first_table} GROUP BY {dim} ORDER BY SUM({metric}) DESC LIMIT 10;"
        )

    if "where" not in query_lower and num_cols:
        suggestions.append(
            f"SELECT * FROM {first_table} WHERE {metric} > 1000 LIMIT 20;"
        )

    if "forecast" not in query_lower and num_cols:
        suggestions.append(
            f"FORECAST SUM({metric}) FROM {first_table} BY month FOR NEXT 6 MONTHS;"
        )

    if "anomaly" not in query_lower and num_cols:
        suggestions.append(
            f"ANOMALY DETECT {metric} FROM {first_table};"
        )

    if len(tables) >= 2:
        t1, t2 = tables[0], tables[1]
        cols1 = list(schema_info.get(t1, {}).keys())
        cols2 = list(schema_info.get(t2, {}).keys())
        # Find possible join key (column with similar name)
        jkey1, jkey2 = "id", "id"
        for c1 in cols1:
            for c2 in cols2:
                if c1 == c2 or c1.endswith("_id") or c2.endswith("_id"):
                    jkey1, jkey2 = c1, c2
                    break
        metric2 = num_cols[0] if num_cols else "amount"
        suggestions.append(
            f"SELECT {t2}.{cols2[0] if cols2 else 'id'}, SUM({t1}.{metric2})\n"
            f"FROM {t1} JOIN {t2} ON {t1}.{jkey1} = {t2}.{jkey2}\n"
            f"GROUP BY {t2}.{cols2[0] if cols2 else 'id'}\n"
            f"ORDER BY SUM({t1}.{metric2}) DESC LIMIT 10;"
        )

    # Always add a simple explore
    suggestions.append(f"SELECT * FROM {first_table} LIMIT 50;")

    return suggestions[:6]  # max 6 suggestions
