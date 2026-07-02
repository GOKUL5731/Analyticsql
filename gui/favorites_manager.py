"""
favorites_manager.py — Save and load favorite queries as .qry files.
"""
import os
from typing import List, Dict

FAVORITES_DIR = "favorites"


def _ensure_dir():
    os.makedirs(FAVORITES_DIR, exist_ok=True)


def save_favorite(name: str, query: str):
    _ensure_dir()
    safe_name = "".join(c if c.isalnum() or c in " _-" else "_" for c in name).strip()
    if not safe_name:
        safe_name = "query"
    path = os.path.join(FAVORITES_DIR, f"{safe_name}.qry")
    with open(path, "w", encoding="utf-8") as f:
        f.write(query)


def load_favorite(name: str) -> str:
    path = os.path.join(FAVORITES_DIR, f"{name}.qry")
    if not os.path.exists(path):
        return ""
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def list_favorites() -> List[Dict]:
    _ensure_dir()
    result = []
    for fname in sorted(os.listdir(FAVORITES_DIR)):
        if fname.endswith(".qry"):
            name = fname[:-4]
            path = os.path.join(FAVORITES_DIR, fname)
            with open(path, "r", encoding="utf-8") as f:
                preview = f.read(80).replace("\n", " ")
            result.append({"name": name, "preview": preview, "path": path})
    return result


def delete_favorite(name: str):
    path = os.path.join(FAVORITES_DIR, f"{name}.qry")
    if os.path.exists(path):
        os.remove(path)
