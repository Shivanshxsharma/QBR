"""
significance_agent.py — QBR Copilot Significance Agent

Takes the flagged findings from the AnalysisAgent, ranks them by
business impact using a deterministic formula, and performs a root-cause
decomposition check (e.g. volume vs price) for the top findings.

All ranking and decomposition math is deterministic Python executed inside
the `evaluate_significance` tool.
"""

from __future__ import annotations

import logging
import math
from pathlib import Path
from typing import Optional, Any

from google.adk.agents import Agent

from tools.data_tools import load_data, run_query, SCHEMA

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Dataset — loaded once at module level
# ---------------------------------------------------------------------------
_DATA_DIR = Path(__file__).resolve().parent.parent / "data"
_DEFAULT_CSV = _DATA_DIR / "myntra_q4_2025_sales.csv"
_df = load_data(str(_DEFAULT_CSV))

_DATE_COL = SCHEMA.get("date_col", "date")

# ---------------------------------------------------------------------------
# Tool function — deterministic ranking and decomposition
# ---------------------------------------------------------------------------
def evaluate_significance(
    findings: list[dict[str, Any]],
    current_period_start: str,
    current_period_end: str,
    prior_period_start: str,
    prior_period_end: str,
    top_n: int = 5,
) -> dict:
    """Rank findings by business impact and compute root-cause hints.

    Business impact score is computed as:
        impact_score = abs(pct_change) * log10(abs(current_value) + 1)

    For the top `top_n` material findings, this tool runs a deterministic
    decomposition check to determine if the change was driven more by
    volume (units_sold) or price (revenue / units_sold).

    Args:
        findings: The list of finding dicts from the AnalysisAgent.
            (Expected to have 'metric' and 'dimension' inside each finding).
        current_period_start: Start date of the current period.
        current_period_end: End date of the current period.
        prior_period_start: Start date of the prior period.
        prior_period_end: End date of the prior period.
        top_n: Number of top material findings to return and perform checks on.

    Returns:
        A dict with keys:
            "status": "success" or "error"
            "ranked_findings": list of finding dicts, enriched with
                "impact_score", "rank", and (for top material findings)
                a "root_cause_hint", capped to top_n.
    """
    try:
        if not findings:
            return {"status": "success", "ranked_findings": []}

        ranked = []
        for f in findings:
            finding = dict(f)
            # Compute impact score: abs(pct_change) * log10(abs(current_value) + 1)
            pct = finding.get("pct_change", 0.0)
            val = finding.get("current_value", 0.0)
            
            # Avoid math domain error by taking absolute value and adding 1
            score = abs(pct) * math.log10(abs(val) + 1)
            finding["impact_score"] = round(score, 2)
            ranked.append(finding)

        # Sort descending by impact_score
        ranked.sort(key=lambda x: x["impact_score"], reverse=True)

        # Cap to top_n
        ranked = ranked[:top_n]

        # Add rank
        for i, finding in enumerate(ranked, 1):
            finding["rank"] = i
            finding["root_cause_hint"] = None

        # Determine root causes for the top N material findings
        for finding in ranked:
            if not finding.get("is_material"):
                continue

            metric = finding.get("metric")
            dimension = finding.get("dimension")
            dim_val = finding.get("dimension_value")
            
            # If the CSV has revenue and units_sold, we can do price/volume. 
            # Otherwise we use a generic hint.
            if metric == "revenue" and "units_sold" in SCHEMA.get("numeric_metrics", []):
                dim_filter = f"`{dimension}` == '{dim_val}'"
                
                curr_filter = f"`{_DATE_COL}` >= '{current_period_start}' and `{_DATE_COL}` < '{current_period_end}' and {dim_filter}"
                curr_df = run_query(_df, curr_filter)
                curr_rev = curr_df["revenue"].sum() if not curr_df.empty else 0.0
                curr_vol = curr_df["units_sold"].sum() if not curr_df.empty else 0.0
                curr_price = (curr_rev / curr_vol) if curr_vol > 0 else 0.0

                prior_filter = f"`{_DATE_COL}` >= '{prior_period_start}' and `{_DATE_COL}` < '{prior_period_end}' and {dim_filter}"
                prior_df = run_query(_df, prior_filter)
                prior_rev = prior_df["revenue"].sum() if not prior_df.empty else 0.0
                prior_vol = prior_df["units_sold"].sum() if not prior_df.empty else 0.0
                prior_price = (prior_rev / prior_vol) if prior_vol > 0 else 0.0

                if prior_rev > 0 and prior_vol > 0 and prior_price > 0:
                    vol_change_pct = ((curr_vol - prior_vol) / prior_vol) * 100
                    price_change_pct = ((curr_price - prior_price) / prior_price) * 100
                    
                    if abs(vol_change_pct) > abs(price_change_pct):
                        hint = (
                            f"Driven primarily by volume ({vol_change_pct:+.1f}% units) "
                            f"rather than average price ({price_change_pct:+.1f}%)."
                        )
                    else:
                        hint = (
                            f"Driven primarily by average price changes ({price_change_pct:+.1f}%) "
                            f"rather than volume ({vol_change_pct:+.1f}% units)."
                        )
                else:
                    hint = "Insufficient prior data to decompose volume vs price."
                    
                finding["root_cause_hint"] = hint
            
            else:
                finding["root_cause_hint"] = f"Significant change detected in {metric} for {dim_val}."

        logger.info(
            "Ranked %d findings. Top finding: %s (Score: %.2f)",
            len(ranked),
            ranked[0].get("dimension_value", "Unknown") if ranked else "N/A",
            ranked[0]["impact_score"] if ranked else 0.0
        )

        return {
            "status": "success",
            "ranked_findings": ranked,
        }

    except Exception as exc:
        logger.warning("evaluate_significance error: %s", exc)
        return {
            "status": "error",
            "error": str(exc),
        }


# ---------------------------------------------------------------------------
# Agent definition
# ---------------------------------------------------------------------------
from pydantic import BaseModel
from typing import Any, Optional

class SignificanceOutput(BaseModel):
    status: str
    ranked_findings: list[dict[str, Any]]
    error: Optional[str] = None

SIGNIFICANCE_AGENT_INSTRUCTION = """\
You are the Significance Agent in a QBR (Quarterly Business Review) Copilot pipeline.

## Your Role
You receive structured analysis findings (available in session state as
`analysis_results`) from the AnalysisAgent. Your job is to rank these
findings by true business impact and enrich the top material findings
with root-cause hints.

## How to Work
1. Read the `analysis_results` from session state. This contains a list of
   findings across ALL analyzed metrics.
2. Call the `evaluate_significance` tool, passing the findings array and context.
   This tool will deterministically calculate impact scores, rank the list across 
   all metrics, and cap the list to the top 5 most critical movers.
3. NEVER attempt to calculate impact scores or guess root causes yourself.
4. After receiving the tool's response, you MUST return them verbatim matching the exact JSON schema.

## Presentation Rules
- Do NOT output conversational text. Output ONLY the structured JSON payload.
"""

significance_agent = Agent(
    name="significance_agent",
    model="gemini-2.5-flash",
    description=(
        "Ranks material findings by business impact and performs deterministic "
        "root-cause decomposition (e.g. price vs volume)."
    ),
    instruction=SIGNIFICANCE_AGENT_INSTRUCTION,
    tools=[evaluate_significance],
    output_schema=SignificanceOutput,
    output_key="significance_results",
)

