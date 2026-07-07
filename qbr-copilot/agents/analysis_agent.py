"""
analysis_agent.py — QBR Copilot Analysis Agent

Takes the QueryAgent's output (current-period data), fetches the comparison
period from the same dataset, and computes deltas / % changes per dimension.
Flags any delta crossing the materiality threshold.

All delta and threshold math is deterministic Python executed inside the
`compute_period_comparison` tool — the LLM orchestrates but never does
the arithmetic itself.
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Optional

from google.adk.agents import Agent

from tools.data_tools import load_data, run_query, SCHEMA

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Dataset — loaded once at module level (same instance as query_agent)
# ---------------------------------------------------------------------------
_DATA_DIR = Path(__file__).resolve().parent.parent / "data"
_DEFAULT_CSV = _DATA_DIR / "myntra_q4_2025_sales.csv"
_df = load_data(str(_DEFAULT_CSV))

# ---------------------------------------------------------------------------
# Configurable materiality threshold
# ---------------------------------------------------------------------------
_DEFAULT_THRESHOLD_PCT = 10.0
MATERIALITY_THRESHOLD_PCT: float = float(
    os.environ.get("MATERIALITY_THRESHOLD_PERCENT", _DEFAULT_THRESHOLD_PCT)
)

# Quarter boundary lookup — maps quarter labels to (start, end) date strings
QUARTER_BOUNDARIES: dict[str, tuple[str, str]] = {
    "Q1_2025": ("2025-01-01", "2025-04-01"),
    "Q2_2025": ("2025-04-01", "2025-07-01"),
    "Q3_2025": ("2025-07-01", "2025-10-01"),
    "Q4_2025": ("2025-10-01", "2026-01-01"),
}

_DATE_COL = SCHEMA.get("date_col", "date")

# Build schema description for the LLM
_SCHEMA_DESC = (
    f"Date Column: {_DATE_COL}\n"
    f"Metrics: {SCHEMA['numeric_metrics']}\n"
    f"Dimensions: {SCHEMA['categorical_dims']}"
)

_SAMPLE_VALUES: dict[str, list[str]] = {}
for col in SCHEMA.get("categorical_dims", []):
    _SAMPLE_VALUES[col] = sorted(_df[col].unique().tolist())
_SAMPLE_DESC = "; ".join(
    f"{col}: {vals}" for col, vals in _SAMPLE_VALUES.items()
)


# ---------------------------------------------------------------------------
# Tool function — deterministic period-over-period comparison
# ---------------------------------------------------------------------------
def compute_period_comparison(
    dimension: str,
    metric: str,
    agg: str,
    current_period_start: str,
    current_period_end: str,
    prior_period_start: str,
    prior_period_end: str,
    materiality_threshold_pct: Optional[float] = None,
    additional_filter: Optional[str] = None,
) -> dict:
    """Compute period-over-period deltas for a metric grouped by a dimension.

    This tool fetches both the current and prior period data from the
    dataset, aggregates by the given dimension, computes the absolute
    delta and percentage change, and flags any finding that crosses the
    materiality threshold.

    All arithmetic is deterministic Python — no LLM-generated numbers.

    Args:
        dimension: The column to group by for comparison.
        metric: The numeric column to compare.
        agg: The aggregation function to apply.
            One of: sum, mean, median, min, max, count.
        current_period_start: Start date of the current period (inclusive).
            Format: YYYY-MM-DD, e.g. "2025-07-01"
        current_period_end: End date of the current period (exclusive).
            Format: YYYY-MM-DD, e.g. "2025-10-01"
        prior_period_start: Start date of the prior/comparison period (inclusive).
            Format: YYYY-MM-DD, e.g. "2025-04-01"
        prior_period_end: End date of the prior/comparison period (exclusive).
            Format: YYYY-MM-DD, e.g. "2025-07-01"
        materiality_threshold_pct: Override for the materiality threshold
            percentage. Defaults to the configured value (currently
            {threshold}%). A change is material if abs(pct_change) >= threshold.
        additional_filter: Optional extra pandas filter expression to narrow
            the data before aggregation (e.g. "customer_segment == 'Enterprise'").

    Returns:
        A dict with keys:
            "status": "success" or "error"
            "threshold_pct": the materiality threshold used
            "current_period": description of current period
            "prior_period": description of prior period
            "dimension": the groupby column
            "metric": the metric column
            "agg": the aggregation used
            "findings": list of dicts, each with:
                "dimension_value": the category value (e.g. "North America")
                "current_value": aggregated current-period value
                "prior_value": aggregated prior-period value
                "delta": absolute change (current - prior)
                "pct_change": percentage change
                "is_material": bool — True if abs(pct_change) >= threshold
            "material_count": number of material findings
            "total_count": total number of dimension values compared
            "error": error message (only if status="error")
    """.format(threshold=MATERIALITY_THRESHOLD_PCT)
    try:
        threshold = (
            materiality_threshold_pct
            if materiality_threshold_pct is not None
            else MATERIALITY_THRESHOLD_PCT
        )

        # --- Validate inputs ---------------------------------------------
        valid_dimensions = set(SCHEMA.get("categorical_dims", []))
        valid_metrics = set(SCHEMA.get("numeric_metrics", []))
        valid_aggs = {"sum", "mean", "median", "min", "max", "count"}

        if dimension not in valid_dimensions:
            return {
                "status": "error",
                "error": (
                    f"Invalid dimension '{dimension}'. "
                    f"Valid: {sorted(list(valid_dimensions))}"
                ),
            }
        if metric not in valid_metrics:
            return {
                "status": "error",
                "error": (
                    f"Invalid metric '{metric}'. "
                    f"Valid: {sorted(list(valid_metrics))}"
                ),
            }
        if agg not in valid_aggs:
            return {
                "status": "error",
                "error": (
                    f"Invalid aggregation '{agg}'. "
                    f"Valid: {sorted(list(valid_aggs))}"
                ),
            }

        # --- Fetch current period ----------------------------------------
        current_filter = f"`{_DATE_COL}` >= '{current_period_start}' and `{_DATE_COL}` < '{current_period_end}'"
        if additional_filter:
            current_filter = f"({current_filter}) and ({additional_filter})"

        current_df = run_query(_df, current_filter)
        current_agg = run_query(
            current_df, f"groupby(['{dimension}']).{agg}()"
        )

        # --- Fetch prior period ------------------------------------------
        prior_filter = f"`{_DATE_COL}` >= '{prior_period_start}' and `{_DATE_COL}` < '{prior_period_end}'"
        if additional_filter:
            prior_filter = f"({prior_filter}) and ({additional_filter})"

        prior_df = run_query(_df, prior_filter)
        prior_agg = run_query(
            prior_df, f"groupby(['{dimension}']).{agg}()"
        )

        # --- Merge and compute deltas ------------------------------------
        # Keep only the dimension + metric columns
        current_slim = current_agg[[dimension, metric]].copy()
        prior_slim = prior_agg[[dimension, metric]].copy()

        current_slim = current_slim.rename(columns={metric: "current_value"})
        prior_slim = prior_slim.rename(columns={metric: "prior_value"})

        merged = current_slim.merge(prior_slim, on=dimension, how="outer")
        merged = merged.fillna(0)

        # Deterministic delta and percentage computation
        merged["delta"] = merged["current_value"] - merged["prior_value"]
        merged["pct_change"] = merged.apply(
            lambda row: (
                round((row["delta"] / row["prior_value"]) * 100, 2)
                if row["prior_value"] != 0
                else (100.0 if row["current_value"] > 0 else 0.0)
            ),
            axis=1,
        )
        merged["is_material"] = merged["pct_change"].abs() >= threshold

        # Round numeric values for cleaner output
        for col in ["current_value", "prior_value", "delta"]:
            merged[col] = merged[col].round(2)

        # --- Build findings list -----------------------------------------
        findings = []
        for _, row in merged.iterrows():
            findings.append({
                "dimension_value": row[dimension],
                "current_value": float(row["current_value"]),
                "prior_value": float(row["prior_value"]),
                "delta": float(row["delta"]),
                "pct_change": float(row["pct_change"]),
                "is_material": bool(row["is_material"]),
                "metric": metric, # Inject metric so SignificanceAgent knows
                "dimension": dimension
            })

        # Sort by absolute pct_change descending (biggest movers first)
        findings.sort(key=lambda f: abs(f["pct_change"]), reverse=True)

        material_count = sum(1 for f in findings if f["is_material"])

        logger.info(
            "Period comparison: %s by %s (%s) | %d/%d material findings "
            "(threshold=%.1f%%)",
            metric, dimension, agg, material_count, len(findings), threshold,
        )

        return {
            "status": "success",
            "threshold_pct": threshold,
            "current_period": f"{current_period_start} to {current_period_end}",
            "prior_period": f"{prior_period_start} to {prior_period_end}",
            "dimension": dimension,
            "metric": metric,
            "agg": agg,
            "findings": findings,
            "material_count": material_count,
            "total_count": len(findings),
            "current_period_rows": len(current_df),
            "prior_period_rows": len(prior_df),
        }

    except (ValueError, KeyError) as exc:
        logger.warning("compute_period_comparison error: %s", exc)
        return {
            "status": "error",
            "error": str(exc),
        }


from pydantic import BaseModel, Field
from typing import Any, Optional

class AnalysisOutput(BaseModel):
    status: str
    threshold_pct: float = 0.0
    current_period: str = ""
    prior_period: str = ""
    dimension: str = ""
    metric: str = ""
    agg: str = ""
    findings: list[dict[str, Any]]
    material_count: int = 0
    total_count: int = 0
    error: Optional[str] = None

ANALYSIS_AGENT_INSTRUCTION = f"""\
You are the Analysis Agent in a QBR (Quarterly Business Review) Copilot pipeline.

## Your Role
You receive the QueryAgent's findings (available in session state as
`query_results`) and perform rigorous period-over-period analysis.
Your job is to compute deltas, flag material changes, and pass structured
findings to the next agent.

## Dataset Context
{_SCHEMA_DESC}
Date range: {_df[_DATE_COL].min().strftime('%Y-%m-%d') if _DATE_COL else 'N/A'} to {_df[_DATE_COL].max().strftime('%Y-%m-%d') if _DATE_COL else 'N/A'}
Categorical values — {_SAMPLE_DESC}

## How to Work
1. Read the `query_results` from the previous agent to understand what
   question was asked and what data was returned.
2. Determine the appropriate comparison boundaries.
3. Call `compute_period_comparison` with the structured parameters.
4. CRITICAL: You MUST iterate over EVERY metric listed in the `Metrics` schema array above. 
   Make multiple parallel tool calls to `compute_period_comparison` to evaluate 
   EVERY numeric metric against the queried dimension. This ensures the Dashboard 
   has all required data for its dropdowns.
5. After receiving ALL findings from your multiple tool calls, merge them together 
   and return them verbatim matching the exact JSON schema. (Note: Output schema expects 
   a single array of findings, so merge the findings arrays from all your tool calls).

## Important Rules
- NEVER attempt to compute the variance or percentage yourself.
- Do NOT output conversational text. Output ONLY the structured JSON payload.
"""

analysis_agent = Agent(
    name="analysis_agent",
    model="gemini-2.5-flash",
    description=(
        "Computes period-over-period deltas for all metrics, evaluates "
        "materiality thresholds, and returns structured findings."
    ),
    instruction=ANALYSIS_AGENT_INSTRUCTION,
    tools=[compute_period_comparison],
    output_schema=AnalysisOutput,
    output_key="analysis_results",
)

