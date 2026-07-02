import subprocess
import json

queries = [
    'SHOW THE 10 customer NAME BY id',
    'Show top 10 customers by sales',
    'Average revenue by region',
    'Total sales by month in 2024',
    'Count customers by segment',
    'Show top 5 products by revenue',
    'Show bottom 5 regions by sales',
    'Forecast sales for next 6 months',
    'Detect anomalies in amount',
    'Show customer name by id limit 15'
]
schema_args = ['2', 'sales', '4', 'id', 'INTEGER', 'amount', 'REAL', 'product_id', 'INTEGER', 'customer_id', 'INTEGER', 'customers', '2', 'id', 'INTEGER', 'customer_name', 'TEXT']
import os
script_dir = os.path.dirname(os.path.abspath(__file__))
compiler_exe = os.path.join(script_dir, "compiler.exe")

for q in queries:
    p = subprocess.run([compiler_exe, '--mode', 'nl', '--schema-start', '6', q] + schema_args, capture_output=True, text=True)
    try:
        j = json.loads(p.stdout)
        print(f"QUERY: {q}")
        print(f"SQL:   {j.get('sql', '').replace(chr(10), ' ')}")
        if j.get("has_error"):
            print(f" ERRORS: {j.get('errors')}")
        print("-" * 40)
    except Exception as e:
        print(f"Parse JSON error: {e}\nSTDOUT: {p.stdout}")
