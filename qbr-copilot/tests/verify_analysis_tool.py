"""Quick validation for the compute_period_comparison tool."""
import sys
import json
sys.path.insert(0, ".")
from agents.analysis_agent import compute_period_comparison

print("=== 1. Valid comparison: Revenue by Region Q3 vs Q2 ===")
r = compute_period_comparison(
    dimension="region",
    metric="revenue",
    agg="sum",
    current_period_start="2025-07-01",
    current_period_end="2025-10-01",
    prior_period_start="2025-04-01",
    prior_period_end="2025-07-01",
)
print(f"  status={r['status']}, material={r.get('material_count')}/{r.get('total_count')}")
if r['status'] == 'success':
    print(f"  findings:\n{json.dumps(r['findings'], indent=4)}")

print("\n=== 2. Error case: Invalid metric ===")
r = compute_period_comparison(
    dimension="region",
    metric="invalid_metric",
    agg="sum",
    current_period_start="2025-07-01",
    current_period_end="2025-10-01",
    prior_period_start="2025-04-01",
    prior_period_end="2025-07-01",
)
print(f"  status={r['status']}, error={r.get('error')}")

print("\n[OK] Tool validation complete.")
