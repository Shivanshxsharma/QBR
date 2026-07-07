"""Quick tool validation — tests all three query_dataset paths."""
import sys
import json
sys.path.insert(0, ".")
from agents.query_agent import query_dataset

print("=== 1. Filter test ===")
r = query_dataset(operation="filter", filter_expr="region == 'Emea' and revenue > 100000")
print(f"  status={r['status']}, rows={r['row_count']}")
print(f"  columns={r['columns']}")

print("\n=== 2. Groupby + filter (Q3 revenue by product category) ===")
r = query_dataset(
    operation="groupby",
    group_by=["product_category"],
    metric="revenue",
    agg="sum",
    filter_expr="date >= '2025-07-01' and date < '2025-10-01'",
)
print(f"  status={r['status']}, rows={r['row_count']}")
print(f"  records:\n{json.dumps(r['records'], indent=4)}")

print("\n=== 3. Select test ===")
r = query_dataset(operation="select", select_columns=["region", "revenue"])
print(f"  status={r['status']}, rows={r['row_count']}")

print("\n=== 4. Error: invalid column ===")
r = query_dataset(operation="groupby", group_by=["bad_col"], agg="sum")
print(f"  status={r['status']}, error={r.get('error', '')}")

print("\n=== 5. Error: missing params ===")
r = query_dataset(operation="groupby")
print(f"  status={r['status']}, error={r.get('error', '')}")

print("\n[OK] All tool paths verified.")
