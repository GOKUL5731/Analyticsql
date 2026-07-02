"""
query_engine.py — Orchestrates the full compiler pipeline.
Calls the C compiler.exe, executes SQL, runs ML/forecast if tagged,
returns a structured result dict.
"""
import os
import json
import time
import re
import glob
import subprocess
import tempfile
import shutil
import pandas as pd
import numpy as np

from gui.database_loader import get_all_tables, execute_sql
from analytics.chart_engine import create_chart, forecast_chart
from analytics.insight_engine import generate_insights, generate_kpis
from analytics.suggestion_engine import generate_suggestions
from analytics.forecast_engine import run_forecast
from analytics.ml_engine import run_anomaly

import sys

def get_base_dir():
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

BASE_DIR      = get_base_dir()

COMPILER_DIR = os.path.join(BASE_DIR, "compiler")
RUNTIME_COMPILER_PATH = os.path.join(COMPILER_DIR, "compiler_runtime.exe")
DEV_COMPILER_PATH = os.path.join(COMPILER_DIR, "compiler.exe")
PROD_COMPILER_PATH = os.path.join(BASE_DIR, "compiler.exe")
_COMPILER_BUILD_ATTEMPTED = False
_DOT_EXE_CACHE = None
_DOT_LOOKUP_DONE = False

AST_DOT_PATH  = os.path.join(BASE_DIR, "exports", "ast.dot")
AST_PNG_PATH  = os.path.join(BASE_DIR, "exports", "ast.png")
CHART_PATH    = os.path.join(BASE_DIR, "exports", "chart.png")


def _compiler_candidates() -> list[str]:
    seen = set()
    candidates = []
    for path in (RUNTIME_COMPILER_PATH, DEV_COMPILER_PATH, PROD_COMPILER_PATH):
        if path and path not in seen:
            candidates.append(path)
            seen.add(path)
    return candidates


def _startupinfo():
    if os.name != "nt":
        return None
    startupinfo = subprocess.STARTUPINFO()
    startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startupinfo.wShowWindow = subprocess.SW_HIDE
    return startupinfo


def _is_blocked_binary_error(err: Exception) -> bool:
    msg = str(err).lower()
    return (
        "winerror 4551" in msg
        or "application control policy" in msg
        or "device guard" in msg
        or "blocked this file" in msg
    )


def _find_gcc() -> str | None:
    for candidate in (
        shutil.which("gcc"),
        r"C:\msys64\ucrt64\bin\gcc.exe",
        r"C:\msys64\mingw64\bin\gcc.exe",
    ):
        if candidate and os.path.exists(candidate):
            return candidate
    return None


def _try_build_runtime_compiler() -> bool:
    global _COMPILER_BUILD_ATTEMPTED

    if _COMPILER_BUILD_ATTEMPTED:
        return os.path.exists(RUNTIME_COMPILER_PATH)

    _COMPILER_BUILD_ATTEMPTED = True

    if not os.path.isdir(COMPILER_DIR):
        return False

    gcc = _find_gcc()
    if not gcc:
        return False

    sources = [
        "main.c",
        "lexer.c",
        "ast.c",
        "parser.c",
        "semantic.c",
        "sql_generator.c",
        "optimizer.c",
        "natural_language.c",
        "levenshtein.c",
    ]

    try:
        result = subprocess.run(
            [gcc, "-Wall", "-Wextra", "-std=c11", "-O2", *sources, "-o", "compiler_runtime.exe"],
            cwd=COMPILER_DIR,
            capture_output=True,
            text=True,
            timeout=60,
            encoding="utf-8",
            errors="replace",
            startupinfo=_startupinfo(),
        )
        return result.returncode == 0 and os.path.exists(RUNTIME_COMPILER_PATH)
    except Exception:
        return False


def _looks_like_sql(query: str) -> bool:
    first = query.strip().split(None, 1)[0].upper() if query.strip() else ""
    return first in {"SELECT", "WITH", "PRAGMA"}


def _normalize_sql(sql: str) -> str:
    sql = (sql or "").strip()
    if sql and not sql.endswith(";"):
        sql += ";"
    return sql


def _is_native_windows_dot(path: str) -> bool:
    low = os.path.normpath(path).lower()
    blocked_markers = (
        "\\msys",
        "\\mingw",
        "\\cygwin",
        "\\git\\usr\\bin",
        "\\git\\mingw",
    )
    return not any(marker in low for marker in blocked_markers)


def _candidate_dot_paths() -> list[str]:
    candidates = []
    seen = set()

    def add(path: str | None, trust: bool = False):
        if not path:
            return
        norm = os.path.normpath(path)
        if norm in seen or not os.path.exists(norm):
            return
        if trust or _is_native_windows_dot(norm):
            seen.add(norm)
            candidates.append(norm)

    add(os.environ.get("GRAPHVIZ_DOT"), trust=True)
    add(os.path.join(BASE_DIR, "graphviz", "bin", "dot.exe"), trust=True)

    for root in filter(None, [os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)")]):
        for path in glob.glob(os.path.join(root, "Graphviz*", "bin", "dot.exe")):
            add(path, trust=True)

    try:
        where_result = subprocess.run(
            ["where.exe", "dot"],
            capture_output=True,
            text=True,
            timeout=5,
            encoding="utf-8",
            errors="replace",
            startupinfo=_startupinfo(),
        )
        for line in where_result.stdout.splitlines():
            add(line.strip())
    except Exception:
        pass

    add(shutil.which("dot"))
    return candidates


def _find_dot_executable() -> str | None:
    global _DOT_EXE_CACHE, _DOT_LOOKUP_DONE

    if _DOT_LOOKUP_DONE:
        return _DOT_EXE_CACHE

    _DOT_LOOKUP_DONE = True
    for candidate in _candidate_dot_paths():
        _DOT_EXE_CACHE = candidate
        break
    return _DOT_EXE_CACHE


def _contains_word(text: str, word: str) -> bool:
    return re.search(rf"\b{re.escape(word)}s?\b", text, flags=re.IGNORECASE) is not None


def _contains_phrase(text: str, phrase: str) -> bool:
    pattern = r"\b" + re.escape(phrase).replace("_", r"[ _]") + r"\b"
    return re.search(pattern, text, flags=re.IGNORECASE) is not None


def _table_aliases(table_name: str) -> list[str]:
    aliases = {table_name.lower(), table_name.lower().replace("_", " ")}
    if table_name.endswith("s") and len(table_name) > 3:
        singular = table_name[:-1]
        aliases.add(singular.lower())
        aliases.add(singular.lower().replace("_", " "))
    return sorted(aliases, key=len, reverse=True)


def _find_mentioned_table(text: str, tables: dict) -> str | None:
    lowered = text.lower()
    for table_name in sorted(tables.keys(), key=len, reverse=True):
        for alias in _table_aliases(table_name):
            if _contains_phrase(lowered, alias):
                return table_name
    return None


def _extract_number_after_keyword(text: str, keyword: str, allow_the: bool = False) -> int:
    pattern = rf"\b{re.escape(keyword)}\b\s+"
    if allow_the:
        pattern += r"(?:the\s+)?"
    pattern += r"(\d{1,3})\b"
    match = re.search(pattern, text, flags=re.IGNORECASE)
    if not match:
        return 0
    value = int(match.group(1))
    return value if 0 < value <= 500 else 0


def _extract_limit(text: str) -> int:
    for keyword, allow_the in (
        ("top", False),
        ("first", False),
        ("last", False),
        ("bottom", False),
        ("next", False),
        ("show", True),
        ("list", True),
        ("display", True),
        ("give", True),
        ("get", True),
    ):
        value = _extract_number_after_keyword(text, keyword, allow_the=allow_the)
        if value > 0:
            return value

    match = re.search(r"\blimit\s+(\d{1,3})\b", text, flags=re.IGNORECASE)
    if not match:
        return 0
    value = int(match.group(1))
    return value if 0 < value <= 500 else 0


def _extract_year_filter(text: str) -> int:
    match = re.search(r"\bin\s+(19\d{2}|20\d{2})\b", text, flags=re.IGNORECASE)
    return int(match.group(1)) if match else 0


def _extract_token_after_by(text: str) -> str:
    match = re.search(r"\bby\s+([a-zA-Z_][a-zA-Z0-9_]*)", text, flags=re.IGNORECASE)
    return match.group(1).lower() if match else ""


def _table_has_column(tables: dict, table_name: str, column_name: str) -> bool:
    return any(col_name == column_name for col_name, _ in tables.get(table_name, []))


def _find_column_table(column_name: str | None, tables: dict) -> str | None:
    if not column_name:
        return None
    for table_name, columns in tables.items():
        for col_name, _ in columns:
            if col_name.lower() == column_name.lower():
                return table_name
    return None


def _resolve_synonym(text: str, tables: dict) -> str | None:
    synonyms = {
        "sales": "amount",
        "revenue": "amount",
        "total": "amount",
        "orders": "amount",
        "profit": "amount",
        "spending": "amount",
        "income": "amount",
        "customer": "customer_name",
        "client": "customer_name",
        "buyer": "customer_name",
        "region": "region",
        "area": "region",
        "zone": "region",
        "product": "product_name",
        "item": "product_name",
        "category": "category",
        "month": "month",
        "monthly": "month",
        "year": "year",
        "annual": "year",
        "country": "country",
        "city": "city",
        "segment": "segment",
    }

    lowered = text.lower()
    for word, column_name in synonyms.items():
        if _contains_word(lowered, word):
            for columns in tables.values():
                for actual_name, _ in columns:
                    if actual_name.lower() == column_name:
                        return actual_name
            return column_name

    for columns in tables.values():
        for actual_name, _ in columns:
            col_lower = actual_name.lower()
            if col_lower in lowered or lowered in col_lower:
                return actual_name
    return None


def _dataset_request_sql(query: str, tables: dict) -> str | None:
    q = query.lower().strip()

    table_name = _find_mentioned_table(q, tables)
    if not table_name and len(tables) == 1:
        if any(_contains_word(q, word) for word in ("dataset", "table", "data", "rows", "records")):
            table_name = next(iter(tables))

    if not table_name:
        return None

    has_dataset_hint = any(
        _contains_word(q, word)
        for word in ("dataset", "table", "data", "rows", "records", "full", "complete", "entire", "all")
    )
    if not has_dataset_hint:
        return None

    if (
        " by " in q
        or any(token in q for token in ("forecast", "predict", "anomal", "outlier", "trend", "kpi", "join"))
        or any(
            _contains_word(q, word)
            for word in ("average", "avg", "count", "sum", "max", "min", "highest", "lowest", "top", "bottom", "total")
        )
    ):
        return None

    year = _extract_year_filter(q)
    where_clause = ""
    if year > 0 and _table_has_column(tables, table_name, "year"):
        where_clause = f"\nWHERE year = {year}"

    limit = _extract_limit(q)
    limit_clause = f"\nLIMIT {limit}" if limit > 0 else ""
    return f"SELECT *\nFROM {table_name}{where_clause}{limit_clause};"


def _fallback_nl_to_sql(query: str, tables: dict) -> tuple[str, str, str] | None:
    if not tables:
        return None

    q = query.lower().strip()
    table_names = list(tables.keys())
    default_table = table_names[0]

    if "forecast" in q or "predict" in q:
        metric = _resolve_synonym(q, tables) or "amount"
        table_name = _find_column_table(metric, tables) or default_table
        periods = _extract_limit(q) or 6
        sql = (
            f"-- __FORECAST__ metric={metric} table={table_name} periods={periods}\n"
            f"SELECT * FROM {table_name} LIMIT 100;"
        )
        return sql, "forecast", "Executed a built-in natural language forecast fallback."

    if "anomal" in q or "outlier" in q:
        metric = _resolve_synonym(q, tables) or "amount"
        table_name = _find_column_table(metric, tables) or default_table
        sql = (
            f"-- __ANOMALY__ column={metric} table={table_name}\n"
            f"SELECT * FROM {table_name} LIMIT 500;"
        )
        return sql, "anomaly", "Executed a built-in natural language anomaly fallback."

    dataset_sql = _dataset_request_sql(q, tables)
    if dataset_sql:
        return dataset_sql, "table", "Executed a built-in natural language dataset fallback."

    agg_fn = "SUM"
    is_agg = False
    if "average" in q or "avg" in q:
        agg_fn, is_agg = "AVG", True
    elif "count" in q:
        agg_fn, is_agg = "COUNT", True
    elif "max" in q or "highest" in q:
        agg_fn, is_agg = "MAX", True
    elif "min" in q or "lowest" in q:
        agg_fn, is_agg = "MIN", True

    by_token = _extract_token_after_by(q)
    dim = _resolve_synonym(by_token, tables) if by_token else None
    for word in ("product", "customer", "region", "category", "month", "year", "city", "country", "name", "email", "status", "segment"):
        if dim:
            break
        if _contains_word(q, word):
            dim = _resolve_synonym(word, tables)
            if dim:
                break

    if not dim:
        for columns in tables.values():
            for column_name, _ in columns:
                if _contains_word(q, column_name):
                    dim = column_name
                    break
            if dim:
                break

    metric = None
    for word in ("sales", "revenue", "amount", "profit", "price", "income", "quantity", "cost"):
        if _contains_word(q, word):
            metric = _resolve_synonym(word, tables)
            if metric:
                is_agg = True
                break

    if not metric and is_agg:
        if agg_fn == "COUNT":
            metric = "*"
        else:
            metric = "customer_name" if any(w in q for w in ("customer", "client", "user")) else "amount"

    year = _extract_year_filter(q)
    where_clause = f"\nWHERE year = {year}" if year > 0 else ""

    dim_table = _find_column_table(dim, tables)
    metric_table = _find_column_table(metric, tables)
    main_table = metric_table or dim_table or default_table

    join_clause = ""
    if dim_table and metric_table and dim_table != metric_table and metric_table == "sales":
        if dim_table == "products":
            join_clause = "\nJOIN products ON sales.product_id = products.id"
        elif dim_table == "customers":
            join_clause = "\nJOIN customers ON sales.customer_id = customers.id"

    order_col = _resolve_synonym(by_token, tables) if by_token else None

    limit = _extract_limit(q)
    if limit == 0 and "top" in q:
        limit = 10

    prefer_desc = any(token in q for token in ("desc", "descending", "top", "highest"))
    prefer_asc = any(token in q for token in ("asc", "ascending", "lowest", "bottom"))
    order_dir = "DESC" if prefer_desc and not prefer_asc else "ASC"

    if dim and metric:
        metric_expr = "*" if agg_fn == "COUNT" else metric
        limit_clause = f"\nLIMIT {limit}" if limit > 0 else ""
        sql = (
            f"SELECT {dim}, {agg_fn}({metric_expr}) AS result\n"
            f"FROM {main_table}{join_clause}{where_clause}\n"
            f"GROUP BY {dim}\n"
            f"ORDER BY result {order_dir}{limit_clause};"
        )
        return sql, "bar", "Executed a built-in natural language SQL fallback."

    if dim:
        order_target = None
        if order_col and order_col != dim:
            order_target = order_col
        elif "name" in dim.lower() and _table_has_column(tables, dim_table or main_table, "id"):
            order_target = "id"
        elif _table_has_column(tables, dim_table or main_table, dim):
            order_target = dim

        if limit <= 0:
            limit = 50

        order_clause = f"\nORDER BY {order_target} {order_dir}" if order_target else ""
        sql = (
            f"SELECT {dim}\n"
            f"FROM {dim_table or main_table}{where_clause}{order_clause}\n"
            f"LIMIT {limit};"
        )
        return sql, "table", "Executed a built-in natural language SQL fallback."

    if metric:
        metric_expr = "*" if agg_fn == "COUNT" else metric
        sql = f"SELECT {agg_fn}({metric_expr}) AS total\nFROM {main_table}{join_clause}{where_clause};"
        return sql, "table", "Executed a built-in natural language SQL fallback."

    sql = f"SELECT * FROM {main_table} LIMIT 50;"
    return sql, "table", "Executed a built-in natural language SQL fallback."


def _build_schema_args(tables: dict) -> list:
    """
    Build CLI schema args for the C compiler.
    Format: <table_count> <tbl1> <col_count> <col1_name> <col1_type> ...
    """
    args = [str(len(tables))]
    for tbl, cols in tables.items():
        args.append(tbl)
        args.append(str(len(cols)))
        for col_name, col_type in cols:
            args.append(col_name)
            args.append(col_type)
    return args


def _call_compiler(query: str, mode: str = "query") -> dict:
    """Run the C compiler and return parsed JSON result."""
    tables = get_all_tables()
    schema_args = _build_schema_args(tables)
    build_attempted = False
    last_error = None

    while True:
        for compiler_path in _compiler_candidates():
            if not os.path.exists(compiler_path):
                continue

            cmd = [compiler_path, "--mode", mode, "--schema-start", "6", query] + schema_args

            try:
                result = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    timeout=10,
                    encoding="utf-8",
                    errors="replace",
                    startupinfo=_startupinfo(),
                )
                raw = result.stdout.strip()
                if not raw:
                    raise ValueError(f"Compiler produced no output. stderr: {result.stderr[:200]}")
                parsed = json.loads(raw)
                parsed["compiler_path"] = compiler_path
                return parsed
            except OSError as e:
                last_error = e
                if _is_blocked_binary_error(e) and not build_attempted and _try_build_runtime_compiler():
                    build_attempted = True
                    break
            except json.JSONDecodeError as e:
                last_error = e
                return {
                    "sql": "",
                    "ast_dot": "",
                    "ast_text": "",
                    "explanation": "",
                    "chart_type": "table",
                    "has_error": True,
                    "errors": [f"Compiler JSON parse error: {e}"],
                    "corrections": [],
                    "opt_tips": [],
                    "compiler_unavailable": True,
                }
            except Exception as e:
                last_error = e
        else:
            break

    if not last_error:
        last_error = FileNotFoundError(
            f"Compiler binary not found. Expected one of: {', '.join(_compiler_candidates())}"
        )

    err_msg = str(last_error)
    if _is_blocked_binary_error(last_error):
        err_msg += " Try running build.bat or Unblock-File on the compiler binary."

    return {
        "sql": "",
        "ast_dot": "",
        "ast_text": "",
        "explanation": "",
        "chart_type": "table",
        "has_error": True,
        "errors": [err_msg],
        "corrections": [],
        "opt_tips": [],
        "compiler_unavailable": True,
    }


def _render_ast_png(dot_source: str) -> bool:
    """Write DOT file and call Graphviz to render PNG. Returns True on success."""
    if not dot_source or not dot_source.strip():
        return False
    try:
        dot_exe = _find_dot_executable()
        if not dot_exe:
            return False

        os.makedirs("exports", exist_ok=True)
        with open(AST_DOT_PATH, "w", encoding="utf-8") as f:
            f.write(dot_source)
        startupinfo = None
        if os.name == 'nt':
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startupinfo.wShowWindow = subprocess.SW_HIDE

        result  = subprocess.run(
            [dot_exe, "-Tpng", AST_DOT_PATH, "-o", AST_PNG_PATH],
            capture_output=True, timeout=10, startupinfo=startupinfo
        )
        return result.returncode == 0 and os.path.exists(AST_PNG_PATH)

    except Exception:
        return False


def _render_ast_text_png(ast_text: str) -> bool:
    """Render a simple AST diagram PNG directly from the text tree."""
    if not ast_text or not ast_text.strip():
        return False

    try:
        from PIL import Image, ImageDraw, ImageFont
    except Exception:
        return False

    try:
        lines = [line.rstrip() for line in ast_text.splitlines() if line.strip()]
        if not lines:
            return False

        nodes = []
        stack = []
        next_id = 0

        for raw in lines:
            indent = len(raw) - len(raw.lstrip(" "))
            depth = max(indent // 2, 0)
            label = raw.strip()
            if label.startswith("[") and label.endswith("]"):
                label = label[1:-1]

            node = {
                "id": next_id,
                "label": label,
                "depth": depth,
                "children": [],
                "parent": None,
                "x": 0.0,
                "y": 0.0,
            }
            next_id += 1

            while stack and stack[-1]["depth"] >= depth:
                stack.pop()

            if stack:
                parent = stack[-1]
                node["parent"] = parent["id"]
                parent["children"].append(node["id"])

            nodes.append(node)
            stack.append(node)

        if not nodes:
            return False

        node_by_id = {node["id"]: node for node in nodes}
        roots = [node for node in nodes if node["parent"] is None]
        if not roots:
            roots = [nodes[0]]

        try:
            font = ImageFont.truetype("consola.ttf", 14)
        except Exception:
            try:
                font = ImageFont.truetype("arial.ttf", 14)
            except Exception:
                font = ImageFont.load_default()

        probe = Image.new("RGB", (32, 32), "white")
        draw_probe = ImageDraw.Draw(probe)

        def text_size(text: str) -> tuple[int, int]:
            bbox = draw_probe.textbbox((0, 0), text, font=font)
            return bbox[2] - bbox[0], bbox[3] - bbox[1]

        for node in nodes:
            tw, th = text_size(node["label"])
            node["box_w"] = max(tw + 24, 120)
            node["box_h"] = max(th + 14, 34)

        leaf_slot_width = max(max(node["box_w"] for node in nodes) + 30, 170)
        level_gap = 90
        margin_x = 30
        margin_y = 24
        next_leaf = 0

        def assign_layout(node_id: int):
            nonlocal next_leaf
            node = node_by_id[node_id]
            child_ids = node["children"]

            if not child_ids:
                node["x"] = float(next_leaf)
                next_leaf += 1
            else:
                for child_id in child_ids:
                    assign_layout(child_id)
                node["x"] = sum(node_by_id[cid]["x"] for cid in child_ids) / len(child_ids)

            node["y"] = float(node["depth"])

        for root in roots:
            assign_layout(root["id"])
            next_leaf += 1

        max_depth = max(node["depth"] for node in nodes)
        max_x = max(node["x"] for node in nodes)
        width = int((max_x + 1) * leaf_slot_width + margin_x * 2)
        height = int((max_depth + 1) * level_gap + margin_y * 2 + 40)

        image = Image.new("RGB", (max(width, 260), max(height, 160)), "#161A22")
        draw = ImageDraw.Draw(image)

        for node in nodes:
            node["px"] = margin_x + node["x"] * leaf_slot_width
            node["py"] = margin_y + node["y"] * level_gap

        line_color = "#8B949E"
        box_fill = "#1F6FEB"
        box_outline = "#8EC5FF"
        text_color = "#F0F6FC"

        for node in nodes:
            for child_id in node["children"]:
                child = node_by_id[child_id]
                x1 = node["px"]
                y1 = node["py"] + node["box_h"] / 2
                x2 = child["px"]
                y2 = child["py"] - child["box_h"] / 2
                mid_y = (y1 + y2) / 2
                draw.line((x1, y1, x1, mid_y), fill=line_color, width=2)
                draw.line((x1, mid_y, x2, mid_y), fill=line_color, width=2)
                draw.line((x2, mid_y, x2, y2), fill=line_color, width=2)

        for node in nodes:
            left = node["px"] - node["box_w"] / 2
            top = node["py"] - node["box_h"] / 2
            right = node["px"] + node["box_w"] / 2
            bottom = node["py"] + node["box_h"] / 2
            draw.rounded_rectangle(
                (left, top, right, bottom),
                radius=12,
                fill=box_fill,
                outline=box_outline,
                width=2,
            )

            tw, th = text_size(node["label"])
            draw.text(
                (node["px"] - tw / 2, node["py"] - th / 2 - 1),
                node["label"],
                fill=text_color,
                font=font,
            )

        os.makedirs("exports", exist_ok=True)
        image.save(AST_PNG_PATH)
        return True
    except Exception:
        return False


def _handle_forecast_tag(sql: str) -> dict | None:
    """Parse FORECAST tag from SQL comment and run forecast engine."""
    if "__FORECAST__" not in sql:
        return None
    try:
        import re
        m_metric  = re.search(r"metric=(\S+)",  sql)
        m_table   = re.search(r"table=(\S+)",   sql)
        m_periods = re.search(r"periods=(\d+)", sql)
        metric  = m_metric.group(1)  if m_metric  else "amount"
        table   = m_table.group(1)   if m_table   else "dataset"
        periods = int(m_periods.group(1)) if m_periods else 6

        # Get actual SQL (after the comment line)
        actual_sql = "\n".join(l for l in sql.split("\n") if not l.startswith("--"))
        df = execute_sql(actual_sql.strip() or f"SELECT * FROM {table} LIMIT 200")

        # Find a numeric column
        num_cols = [c for c in df.columns
                    if pd.to_numeric(df[c], errors="coerce").notna().sum() > 0]
        series_col = metric if metric in df.columns else (num_cols[0] if num_cols else None)

        if series_col is None:
            return None

        series = pd.to_numeric(df[series_col], errors="coerce").dropna().tolist()
        fc     = run_forecast(series, n_ahead=periods, method="linear")

        # Generate forecast chart
        os.makedirs("exports", exist_ok=True)
        chart_path = forecast_chart(
            historical=fc["historical"], forecast=fc["forecast"],
            lower=fc["lower"], upper=fc["upper"],
            title=f"Forecast: {series_col.replace('_',' ').title()}",
            output=CHART_PATH
        )
        return {"forecast": fc, "chart": chart_path, "df": df}
    except Exception as e:
        return {"error": str(e)}


def _handle_anomaly_tag(sql: str) -> dict | None:
    """Parse ANOMALY tag and run anomaly detection."""
    if "__ANOMALY__" not in sql:
        return None
    try:
        import re
        m_col   = re.search(r"column=(\S+)", sql)
        m_table = re.search(r"table=(\S+)",  sql)
        column = m_col.group(1)   if m_col   else "amount"
        table  = m_table.group(1) if m_table else "dataset"

        actual_sql = "\n".join(l for l in sql.split("\n") if not l.startswith("--"))
        df = execute_sql(actual_sql.strip() or f"SELECT * FROM {table} LIMIT 500")

        if column not in df.columns:
            num_cols = [c for c in df.columns
                        if pd.to_numeric(df[c], errors="coerce").notna().sum() > 0]
            column = num_cols[0] if num_cols else df.columns[0]

        return run_anomaly(df, column)
    except Exception as e:
        return {"error": str(e)}


def execute_query(query: str, mode: str = "query") -> dict:
    """
    Full pipeline: compiler → SQL → execute → chart → insights → suggestions.
    Returns result dict consumed by the GUI.
    """
    t0 = time.time()

    # Call compiler
    tables = get_all_tables()
    compiled = _call_compiler(query, mode)
    sql = _normalize_sql(compiled.get("sql", ""))

    if compiled.get("compiler_unavailable") and mode == "query" and _looks_like_sql(query):
        sql = _normalize_sql(query)
        compiled = {
            "sql": sql,
            "ast_dot": "",
            "ast_text": "",
            "explanation": "Executed the SQL directly because the compiler binary was unavailable.",
            "chart_type": "table",
            "has_error": False,
            "errors": [],
            "corrections": [],
            "opt_tips": [],
            "compiler_unavailable": True,
        }
    elif compiled.get("compiler_unavailable") and mode == "nl":
        fallback = _fallback_nl_to_sql(query, tables)
        if fallback:
            fallback_sql, chart_type, explanation = fallback
            sql = _normalize_sql(fallback_sql)
            compiled = {
                "sql": sql,
                "ast_dot": "",
                "ast_text": "",
                "explanation": explanation,
                "chart_type": chart_type,
                "has_error": False,
                "errors": [],
                "corrections": [],
                "opt_tips": [],
                "compiler_unavailable": True,
            }

    # Check for special ML tags
    forecast_result = _handle_forecast_tag(sql) if sql else None
    anomaly_result  = _handle_anomaly_tag(sql) if sql else None

    # Execute SQL only when we have a valid SQL string from the compiler
    # or from one of the local fallback paths.
    df = pd.DataFrame()
    exec_error = None
    clean_sql  = "\n".join(l for l in sql.split("\n") if not l.strip().startswith("--")).strip()
    can_execute_sql = bool(clean_sql) and not compiled.get("has_error", False)
    if can_execute_sql:
        try:
            df = execute_sql(clean_sql)
        except Exception as e:
            exec_error = str(e)

    # Use anomaly result df if applicable
    if anomaly_result and "dataframe" in anomaly_result:
        df = anomaly_result["dataframe"]

    # Chart
    chart_path = None
    if forecast_result and "chart" in forecast_result:
        chart_path = forecast_result["chart"]
    else:
        recommended = compiled.get("chart_type", "auto")
        os.makedirs("exports", exist_ok=True)
        chart_path = create_chart(df, chart_type=recommended, output_file=CHART_PATH)

    # AST PNG
    ast_png = None
    dot_src = compiled.get("ast_dot", "")
    ast_text = compiled.get("ast_text", "")
    if dot_src and _render_ast_png(dot_src):
        ast_png = AST_PNG_PATH
    elif ast_text and _render_ast_text_png(ast_text):
        ast_png = AST_PNG_PATH

    # Schema for suggestions
    schema_info = {tbl: {col: tp for col, tp in cols} for tbl, cols in tables.items()}

    exec_ms = (time.time() - t0) * 1000

    return {
        "query":        query,
        "sql":          sql,
        "df":           df,
        "chart":        chart_path,
        "ast_png":      ast_png,
        "ast_text":     ast_text,
        "explanation":  compiled.get("explanation", ""),
        "errors":       compiled.get("errors", []) + ([exec_error] if exec_error else []),
        "corrections":  compiled.get("corrections", []),
        "opt_tips":     compiled.get("opt_tips", []),
        "chart_type":   compiled.get("chart_type", "table"),
        "insights":     generate_insights(df),
        "kpis":         generate_kpis(df),
        "suggestions":  generate_suggestions(query, schema_info),
        "forecast":     forecast_result,
        "anomaly":      anomaly_result,
        "exec_ms":      exec_ms,
        "has_error":    compiled.get("has_error", False) or exec_error is not None,
    }


def nl_to_query_only(natural_text: str) -> str:
    """Convert NL text to analytics query string without executing."""
    result = _call_compiler(natural_text, mode="nl")
    
    if result.get("errors") and not result.get("sql"):
        fallback = _fallback_nl_to_sql(natural_text, get_all_tables())
        if fallback:
            return fallback[0]

        # If there's an error and no SQL was generated, raise it so the UI shows it
        err_msg = "; ".join(result["errors"])
        if "Device Guard" in err_msg or "blocked" in err_msg.lower():
            err_msg += "\n\nTIP: Run 'Unblock-File .\\compiler\\compiler.exe' in PowerShell to fix access issues."
        raise Exception(f"Compiler Error: {err_msg}")
        
    return result.get("sql", "")
