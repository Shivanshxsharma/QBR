# A fixed set of 8-10 demo business questions for the QBR Copilot.

DEMO_QUESTIONS = [
    # 1. Existing / fixed to match dataset columns
    "Why did Q3 revenue drop in the EMEA region?",
    "Which product category had the highest revenue growth in the last quarter?",
    
    # 2. Trend-over-time
    "How has revenue trended across Q1 to Q4 for the Enterprise customer segment?",
    "Show me the quarter-over-quarter growth for units sold in North America.",
    
    # 3. Cross-dimension comparison
    "Compare the Q3 performance of Hardware versus Software product categories.",
    "Which region performed better in Q4: APAC or EMEA?",
    
    # 4. Outlier / anomaly framing
    "Are there any significant anomalies or massive spikes in units sold for the SMB customer segment this year?",
    "Did any region experience a revenue drop greater than 20% compared to their previous quarter?",
    
    # 5. Root-cause style
    "What drove the revenue variance for the Software category in Q3? Was it price or volume?",
    "Explain the root cause of the APAC region's growth in Q4 based on volume and average price changes."
]

def test_questions_format():
    assert len(DEMO_QUESTIONS) >= 4
