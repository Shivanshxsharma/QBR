"""
workflow.py — QBR Copilot ADK Workflow

Wires the 5 analytical agents into a sequential pipeline.
State passing is made strictly explicit by defining a Pydantic `state_schema`.
Each agent reads from specific keys in this state and writes to specific keys
via their `output_key` configurations.
"""

from typing import Any, Optional
from pydantic import BaseModel, Field

from google.adk import Workflow
from agents.query_agent import query_agent
from agents.analysis_agent import analysis_agent
from agents.significance_agent import significance_agent
from agents.narrative_agent import narrative_agent
from agents.validator_agent import validator_agent
from agents.dashboard_agent import dashboard_agent

# ---------------------------------------------------------------------------
# Explicit State Schema
# ---------------------------------------------------------------------------
# This defines exactly what data is passed between agents, serving as both
# a strict contract and living documentation for debuggability.
class CopilotState(BaseModel):
    # 1. Query Agent
    # Reads: The natural language user query (from initial message/context)
    # Writes: query_results
    query_results: Any = Field(
        default=None,
        description="Raw pandas execution results (records, row_count, columns)."
    )

    # 2. Analysis Agent
    # Reads: query_results
    # Writes: analysis_results
    analysis_results: Any = Field(
        default=None,
        description="Period-over-period deltas, pct changes, and materiality flags."
    )

    # 3. Significance Agent
    # Reads: analysis_results
    # Writes: significance_results
    significance_results: Any = Field(
        default=None,
        description="Ranked findings enriched with root_cause_hints (volume vs price)."
    )

    # 4. Narrative Agent
    # Reads: significance_results
    # Writes: narrative_results
    narrative_results: Any = Field(
        default=None,
        description="Drafted markdown report synthesized from the findings."
    )

    # 5. Validator Agent
    # Reads: narrative_results AND significance_results
    # Writes: final_validated_report
    final_validated_report: Any = Field(
        default=None,
        description="Final auto-corrected markdown report and validation_passed boolean."
    )

    # 6. Dashboard Agent (Pure Python Node)
    # Reads: final_validated_report, significance_results
    # Writes: dashboard_results
    dashboard_results: Any = Field(
        default=None,
        description="Path to the generated HTML dashboard."
    )


# ---------------------------------------------------------------------------
# Workflow Pipeline Definition
# ---------------------------------------------------------------------------
workflow = Workflow(
    name="qbr_copilot_workflow",
    state_schema=CopilotState,
    description="End-to-end QBR analysis and report generation pipeline.",
    edges=[
        ("START", query_agent),
        (query_agent, analysis_agent),
        (analysis_agent, significance_agent),
        (significance_agent, narrative_agent),
        (narrative_agent, validator_agent),
        (validator_agent, dashboard_agent)
    ]
)
