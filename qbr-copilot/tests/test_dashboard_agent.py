"""
test_dashboard_agent.py — Standalone test for the DashboardAgent.

Simulates the ADK state exactly as it would appear after the ValidatorAgent
finishes, and runs the pure-python dashboard_agent to generate the HTML.

Usage:
    cd qbr-copilot
    python -m tests.test_dashboard_agent
"""

import sys
import os
from pathlib import Path

# Ensure paths resolve correctly
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agents.dashboard_agent import dashboard_agent

def run_dashboard_test():
    print(f"\n{'='*70}")
    print(f"  DASHBOARD AGENT STANDALONE TEST")
    print(f"{'='*70}\n")
    
    # Simulated State Data
    simulated_significance_results = {
        "status": "success",
        "ranked_findings": [
            {
                "rank": 1,
                "dimension_value": "Apac",
                "current_value": 423000.0,
                "prior_value": 277001.0,
                "delta": 145999.0,
                "pct_change": 52.71,
                "is_material": True,
            },
            {
                "rank": 2,
                "dimension_value": "Emea",
                "current_value": 400000.0,
                "prior_value": 450000.0,
                "delta": -50000.0,
                "pct_change": -11.11,
                "is_material": True,
            },
            {
                "rank": 3,
                "dimension_value": "North America",
                "current_value": 557000.0,
                "prior_value": 522000.0,
                "delta": 35000.0,
                "pct_change": 6.7,
                "is_material": False,
            }
        ]
    }
    
    simulated_final_report = {
        "validation_passed": True,
        "corrections_made": [],
        "final_report_markdown": (
            "# Quarterly Business Review Summary\n\n"
            "**Executive Overview**\n"
            "Total revenue grew substantially this quarter. The explosive volume-driven "
            "growth in the APAC region completely offset the sluggish contraction we saw in EMEA.\n\n"
            "## Key Material Findings\n"
            "### 1. Apac (Value)\n"
            "- **Recommended Action**: Capitalize on APAC momentum by allocating additional Q4 marketing spend.\n"
            "### 2. Emea (Value)\n"
            "- **Recommended Action**: Review EMEA distribution pipeline for potential pricing friction."
        )
    }

    # Run the function directly (as ADK would)
    result = dashboard_agent(
        final_validated_report=simulated_final_report,
        significance_results=simulated_significance_results
    )
    
    print(f"Status: {result.get('status')}")
    if "dashboard_path" in result:
        print(f"Dashboard successfully generated at:\n{result['dashboard_path']}")
    elif "error" in result:
        print(f"Error: {result['error']}")

    print(f"\n{'='*70}\n")


if __name__ == "__main__":
    run_dashboard_test()
