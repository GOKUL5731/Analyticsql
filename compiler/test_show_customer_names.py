import subprocess
import json

q = "show customer names"
schema_args = ['2', 'sales', '4', 'id', 'INTEGER', 'amount', 'REAL', 'product_id', 'INTEGER', 'customer_id', 'INTEGER', 'customers', '2', 'id', 'INTEGER', 'customer_name', 'TEXT']

print("TESTING:", q)
p = subprocess.run(['C:\\Users\\gokul\\Downloads\\analyticsql_agent_full\\compiler\\compiler.exe', '--mode', 'nl', '--schema-start', '6', q] + schema_args, capture_output=True, text=True)

try:
    j = json.loads(p.stdout)
    print("SQL:", j.get('sql'))
    if j.get("has_error"):
        print("ERRORS:", j.get('errors'))
except Exception as e:
    print("Error parsing JSON:", e)
    print("STDOUT:", p.stdout)
    print("STDERR:", p.stderr)
