import sys
import os
from pathlib import Path

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from agents.dashboard_agent import dashboard_agent
import tools.data_tools

def test_qbr():
    print("Testing with qbr_sales_data.csv...")
    tools.data_tools._DEFAULT_CSV = Path(__file__).parent / "data" / "qbr_sales_data.csv"
    
    # Run dashboard agent
    res = dashboard_agent(
        final_validated_report={"final_report_markdown": "**Executive Overview**\nTest overview.\n## Recommendations\n- **Recommended Action**: Do something."},
        significance_results={"ranked_findings": [
            {"metric": "revenue", "dimension": "region", "dimension_value": "EMEA", "pct_change": -5.2, "delta": -12500, "is_material": True},
            {"metric": "units_sold", "dimension": "region", "dimension_value": "Apac", "pct_change": 8.1, "delta": 400, "is_material": True}
        ]}
    )
    print("QBR Result:", res)

def test_mock():
    print("\nTesting with Myntra Q4 dataset...")
    tools.data_tools._DEFAULT_CSV = Path(__file__).parent / "data" / "myntra_q4_2025_sales.csv"
    
    # Run dashboard agent
    res = dashboard_agent(
        final_validated_report={"final_report_markdown": "**Executive Overview**\nMyntra Q4 overview.\n## Recommendations\n- **Recommended Action**: Do mock action."},
        significance_results={"ranked_findings": [
            {"metric": "revenue", "dimension": "product_category", "dimension_value": "Footwear", "pct_change": 25.4, "delta": 150000, "is_material": True},
            {"metric": "discount_pct", "dimension": "customer_segment", "dimension_value": "Premium", "pct_change": -5.2, "delta": -2.0, "is_material": True}
        ]}
    )
    print("Mock Result:", res)

if __name__ == "__main__":
    test_qbr()
    test_mock()
