"""Check the public CLI and the desktop GUI schema formats against each other."""
import json
import subprocess
import sys


def compile_query(*args):
    result = subprocess.run([sys.argv[1], *args], capture_output=True, check=True, timeout=10)
    parsed = json.loads(result.stdout)
    if parsed["has_error"]:
        raise ValueError(parsed["errors"])
    return parsed["sql"]


if __name__ == "__main__":
    query = "show customer names"
    columns = ["id", "INTEGER", "customer_name", "TEXT"]
    schema = ["1", "customers", "2", *columns]
    direct = compile_query("--mode", "nl", query, *schema)
    explicit = compile_query("--mode", "nl", "--schema-start", "6", query, *schema)
    legacy = compile_query("--mode", "nl", query, "2", *columns)
    if direct != explicit or "customers" not in direct.lower() or "dataset" not in legacy.lower():
        raise ValueError((direct, explicit, legacy))
    print("All three schema formats passed")
