"""Quick validation for the evaluate_significance tool."""
import sys
import json
sys.path.insert(0, ".")
from agents.significance_agent import evaluate_significance

findings = [
    {
        "dimension_value": "Apac",
        "current_value": 423000.0,
        "prior_value": 277001.0,
        "delta": 145999.0,
        "pct_change": 52.71,
        "is_material": True
    },
    {
        "dimension_value": "North America",
        "current_value": 557000.0,
        "prior_value": 522000.0,
        "delta": 35000.0,
        "pct_change": 6.7,
        "is_material": False
    },
    {
        "dimension_value": "Emea",
        "current_value": 514001.25,
        "prior_value": 469000.75,
        "delta": 45000.5,
        "pct_change": 9.59,
        "is_material": False
    }
]

print("=== Testing evaluate_significance with Revenue ===")
r = evaluate_significance(
    findings=findings,
    metric="revenue",
    dimension="region",
    current_period_start="2025-07-01",
    current_period_end="2025-10-01",
    prior_period_start="2025-04-01",
    prior_period_end="2025-07-01",
    top_n=2
)

print(f"status={r['status']}")
if r['status'] == 'success':
    print("Ranked findings:")
    for f in r['ranked_findings']:
        print(f"  Rank {f['rank']}: {f['dimension_value']} - Score {f['impact_score']} (Hint: {f.get('root_cause_hint')})")

print("\n[OK] Validation complete.")
