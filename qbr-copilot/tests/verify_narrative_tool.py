"""Quick validation for the draft_final_report tool."""
import sys
sys.path.insert(0, ".")
from agents.narrative_agent import draft_final_report

findings = [
    {
        "rank": 1,
        "dimension_value": "Apac",
        "current_value": 423000.0,
        "prior_value": 277001.0,
        "delta": 145999.0,
        "pct_change": 52.71,
        "root_cause_hint": "Driven primarily by volume (+63.0% units sold) rather than average price (-6.3%)."
    }
]

overview = "Overall Q3 revenue saw robust growth, primarily anchored by an explosive expansion in the APAC region. While other regions remained relatively flat, this localized volume surge drove total global revenue up."

recommendations = [
    "Capitalize on the APAC volume surge by increasing Q4 marketing spend and securing inventory allocation for the region."
]

r = draft_final_report(
    overview=overview,
    recommendations=recommendations,
    findings_passthrough=findings
)

print(f"status={r['status']}")
if r['status'] == 'success':
    print("\n--- REPORT OUTPUT ---\n")
    print(r['report_markdown'])
    print("---------------------\n")
