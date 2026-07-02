"""
history_manager.py — JSON-backed query history with search, re-run, delete.
"""
import json
import os
from datetime import datetime
from typing import List, Dict

HISTORY_DIR  = "history"
HISTORY_FILE = os.path.join(HISTORY_DIR, "query_history.json")
MAX_HISTORY  = 500


def _load() -> List[Dict]:
    os.makedirs(HISTORY_DIR, exist_ok=True)
    if not os.path.exists(HISTORY_FILE):
        return []
    try:
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def _save(entries: List[Dict]):
    os.makedirs(HISTORY_DIR, exist_ok=True)
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(entries[-MAX_HISTORY:], f, indent=2, ensure_ascii=False)


def add_entry(query: str, sql: str, row_count: int = 0, exec_ms: float = 0.0):
    """Append a new history entry."""
    entries = _load()
    entries.append({
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "query":     query,
        "sql":       sql,
        "row_count": row_count,
        "exec_ms":   round(exec_ms, 1),
    })
    _save(entries)


def get_all() -> List[Dict]:
    return list(reversed(_load()))  # newest first


def search(term: str) -> List[Dict]:
    term_lower = term.lower()
    return [e for e in get_all()
            if term_lower in e["query"].lower() or term_lower in e["sql"].lower()]


def delete_entry(timestamp: str):
    entries = _load()
    entries = [e for e in entries if e["timestamp"] != timestamp]
    _save(entries)


def clear_all():
    _save([])
