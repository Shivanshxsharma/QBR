"""
query_agent.py — QBR Copilot Query Agent

Takes a natural-language business question, uses Gemini to translate it
into a structured query spec, and executes it via the `query_dataset`
tool (which delegates to data_tools.run_query).

The LLM never generates raw pandas code. Instead it calls a registered
tool with typed parameters that are validated and executed safely.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Optional

from google.adk.agents import Agent

from tools.data_tools import load_data, run_query, SCHEMA

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Dataset — loaded once at module level
# ---------------------------------------------------------------------------
_DATA_DIR = Path(__file__).resolve().parent.parent / "data"
_DEFAULT_CSV = _DATA_DIR / "myntra_q4_2025_sales.csv"
_df = load_data(str(_DEFAULT_CSV))

# Build schema description for the LLM instruction
_SCHEMA_DESC = (
    f"Date Column: {SCHEMA['date_col']}\n"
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
# Tool function — registered with the Agent via tools=[...]
# ---------------------------------------------------------------------------
def query_dataset(
    operation: str,
    group_by: Optional[list[str]] = None,
    metric: Optional[str] = None,
    agg: Optional[str] = None,
    filter_expr: Optional[str] = None,
    select_columns: Optional[list[str]] = None,
) -> dict:
    """Execute a structured query against the QBR sales dataset.

    This tool runs a safe, controlled pandas operation and returns the
    results as JSON-serializable records. The LLM should call this tool
    with a structured spec — never with raw code.

    Args:
        operation: The type of operation. One of:
            "filter"  — filter rows using a boolean expression.
            "groupby" — group by columns and aggregate a metric.
            "select"  — select specific columns from the dataset.
        group_by: Column name(s) to group by (required when operation="groupby").
        metric: The numeric column to aggregate (required when operation="groupby").
        agg: The aggregation function (required when operation="groupby").
            One of: sum, mean, median, min, max, count, std, var, nunique, size.
        filter_expr: A pandas-style boolean filter expression
            (required when operation="filter").
            Example: "region == 'North America' and revenue > 100000"
        select_columns: Column names to select (required when operation="select").

    Returns:
        A dict with keys:
            "status": "success" or "error"
            "row_count": number of rows in result
            "columns": list of column names
            "records": list of row dicts (up to 200 rows)
            "query_used": the pandas query string that was executed
            "error": error message (only if status="error")
    """
    try:
        if operation == "groupby":
            if not group_by or not agg:
                return {
                    "status": "error",
                    "error": "groupby requires 'group_by' and 'agg' parameters.",
                }
            # Build the query string for run_query
            cols_str = repr(group_by) if len(group_by) > 1 else repr(group_by)
            query_str = f"groupby({cols_str}).{agg}()"

            # If there's a filter, apply it first
            source_df = _df
            if filter_expr:
                source_df = run_query(_df, filter_expr)

            result_df = run_query(source_df, query_str)

            # If a specific metric was requested, keep only group cols + metric
            if metric and metric in result_df.columns:
                keep_cols = group_by + [metric]
                result_df = result_df[[c for c in keep_cols if c in result_df.columns]]

        elif operation == "filter":
            if not filter_expr:
                return {
                    "status": "error",
                    "error": "filter requires a 'filter_expr' parameter.",
                }
            result_df = run_query(_df, filter_expr)

        elif operation == "select":
            if not select_columns:
                return {
                    "status": "error",
                    "error": "select requires a 'select_columns' parameter.",
                }
            cols_str = repr(select_columns)
            result_df = run_query(_df, cols_str)

        else:
            return {
                "status": "error",
                "error": (
                    f"Unknown operation '{operation}'. "
                    "Use 'filter', 'groupby', or 'select'."
                ),
            }

        # Convert to JSON-serializable records
        # Limit to 200 rows to stay within LLM context limits
        records = json.loads(
            result_df.head(200).to_json(orient="records", date_format="iso")
        )

        return {
            "status": "success",
            "row_count": len(result_df),
            "columns": list(result_df.columns),
            "records": records,
            "query_used": query_str if operation == "groupby" else (filter_expr or str(select_columns)),
        }

    except (ValueError, KeyError) as exc:
        logger.warning("query_dataset error: %s", exc)
        return {
            "status": "error",
            "error": str(exc),
        }


from pydantic import BaseModel, Field
from typing import Any

class QueryOutput(BaseModel):
    status: str
    row_count: int
    columns: list[str]
    records: list[dict[str, Any]]
    query_used: str

_DATE_COL = SCHEMA.get("date_col", "date")

QUERY_AGENT_INSTRUCTION = f"""\
You are the Query Agent in a QBR (Quarterly Business Review) Copilot pipeline.

## Your Role
You take a natural-language business question and translate it into a
structured query against the sales dataset, then return the raw results.

## Dataset Schema
{_SCHEMA_DESC}
Date range: {_df[_DATE_COL].min().strftime('%Y-%m-%d') if _DATE_COL else 'N/A'} to {_df[_DATE_COL].max().strftime('%Y-%m-%d') if _DATE_COL else 'N/A'}
Total rows: {len(_df)}

Categorical values — {_SAMPLE_DESC}

## How to Work
1. Analyze the user's business question.
2. Decide the appropriate operation type:
   - "groupby" for aggregation questions (e.g., "revenue by region")
   - "filter" for filtering questions (e.g., "sales above 100K")
   - "select" for column selection questions
3. Call the `query_dataset` tool with the structured parameters.
4. If the question requires multiple steps (e.g., filter then aggregate),
   use the filter_expr parameter inside the groupby operation.
5. After receiving tool results, you MUST return them verbatim matching the exact JSON schema.

## Important Rules
- ALWAYS use the `query_dataset` tool. Never try to compute results yourself.
- Use exact column names from the schema.
- Use exact categorical values (title-case): {_SAMPLE_DESC}
- For quarter-based questions, use date filters like:
  Q1: {_DATE_COL} >= '2025-01-01' and {_DATE_COL} < '2025-04-01'
  Q2: {_DATE_COL} >= '2025-04-01' and {_DATE_COL} < '2025-07-01'
  Q3: {_DATE_COL} >= '2025-07-01' and {_DATE_COL} < '2025-10-01'
  Q4: {_DATE_COL} >= '2025-10-01' and {_DATE_COL} < '2026-01-01'
- For "last quarter" assume the most recent complete quarter in the data.
- Do NOT output conversational text. Output ONLY the structured JSON payload matching the tool response.
"""

query_agent = Agent(
    name="query_agent",
    model="gemini-2.5-flash",
    description=(
        "Translates natural-language business questions into structured "
        "dataset queries and returns raw results."
    ),
    instruction=QUERY_AGENT_INSTRUCTION,
    tools=[query_dataset],
    output_schema=QueryOutput,
    output_key="query_results",
)

