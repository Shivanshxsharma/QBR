"""
narrative_agent.py — QBR Copilot Narrative Agent

Takes ranked findings and drafts a plain-language business summary in the voice
of an analyst reporting to a manager.

Uses a specialized tool (`draft_final_report`) to stitch the LLM's high-level 
overview and recommended actions with the hard deterministic numbers from 
previous steps, ensuring zero hallucination of financial figures.
"""

from __future__ import annotations

import logging
from typing import Any, Optional
from pydantic import BaseModel

from google.adk.agents import Agent

from agents.prompts import (
    NARRATIVE_REPORT_TEMPLATE,
    FINDING_TEMPLATE
)

logger = logging.getLogger(__name__)

class NarrativeOutput(BaseModel):
    status: str
    report_markdown: str
    error: Optional[str] = None

NARRATIVE_AGENT_INSTRUCTION = """\
You are the Narrative Agent in a QBR (Quarterly Business Review) Copilot pipeline.

## Your Role
You receive the ranked findings and root causes from the SignificanceAgent
(available in session state as `significance_results`). Your job is to draft
a polished, manager-facing markdown summary of the quarter's performance.

## How to Work
1. Read `significance_results` to understand the top findings.
2. Call the `draft_qbr_narrative` tool, passing the findings exactly as they are.
3. The tool relies on a deterministic template builder. Do NOT generate the numbers yourself.
4. After receiving the tool's response, you MUST return them verbatim matching the exact JSON schema.

## Rules
- You must NOT calculate or change any numbers. Use exactly what the tool outputs.
- Do NOT output conversational text. Output ONLY the structured JSON payload.
"""


# ---------------------------------------------------------------------------
# Tool function — deterministic report assembly
# ---------------------------------------------------------------------------
def draft_final_report(
    overview: str,
    recommendations: list[str],
    findings_passthrough: list[dict[str, Any]],
) -> dict:
    """Assembles the final markdown report using hard data to prevent hallucinations.

    Args:
        overview: The 2-3 sentence executive overview written by the LLM.
        recommendations: A list of recommended actions (one per finding).
        findings_passthrough: The exact ranked findings array passed through
            verbatim from the LLM's context state.

    Returns:
        A dict containing the final rendered markdown report.
    """
    try:
        if not findings_passthrough:
            final_md = (
                "# Quarterly Business Review Summary\n\n"
                f"**Executive Overview**\n{overview}\n\n"
                "*No material findings were flagged for this period.*"
            )
            return {"status": "success", "report_markdown": final_md}

        # Ensure we have a recommendation for every finding (fallback if LLM misses one)
        while len(recommendations) < len(findings_passthrough):
            recommendations.append("Investigate further.")

        findings_md_blocks = []
        for i, finding in enumerate(findings_passthrough):
            # Fallbacks for missing keys just in case the passthrough is malformed
            rank = finding.get("rank", i + 1)
            dim_val = finding.get("dimension_value", "Unknown")
            metric = finding.get("metric", "metric")  # Default if not in dict
            
            # Note: finding might not have 'metric' if it wasn't added by significance_agent, 
            # but we can just use "Revenue/Volume" as a fallback.
            
            curr_val = finding.get("current_value", 0.0)
            prior_val = finding.get("prior_value", 0.0)
            delta = finding.get("delta", 0.0)
            pct = finding.get("pct_change", 0.0)
            hint = finding.get("root_cause_hint", "No root cause hint available.")
            rec = recommendations[i]

            block = FINDING_TEMPLATE.format(
                rank=rank,
                dimension_value=dim_val,
                metric="Value", # Generic fallback, could be enhanced
                current_value=curr_val,
                prior_value=prior_val,
                delta=delta,
                pct_change=pct,
                root_cause_hint=hint,
                recommendation=rec
            )
            findings_md_blocks.append(block)

        final_md = NARRATIVE_REPORT_TEMPLATE.format(
            overview=overview,
            findings_markdown="\n".join(findings_md_blocks)
        )

        logger.info("Successfully drafted final narrative report (length: %d chars)", len(final_md))

        return {
            "status": "success",
            "report_markdown": final_md
        }

    except Exception as exc:
        logger.error("Error drafting final report: %s", exc)
        return {
            "status": "error",
            "error": str(exc)
        }


# ---------------------------------------------------------------------------
# Agent definition
# ---------------------------------------------------------------------------
narrative_agent = Agent(
    name="narrative_agent",
    model="gemini-2.5-flash",
    description=(
        "Drafts a manager-facing business summary. Synthesizes an overview "
        "and recommendations, using a deterministic tool to inject hard numbers."
    ),
    instruction=NARRATIVE_AGENT_INSTRUCTION,
    tools=[draft_final_report],
    output_schema=NarrativeOutput,
    output_key="narrative_results",
)
