"""
validator_agent.py — QBR Copilot Validator Agent

Acts as a security/reliability guardrail. It takes the draft from the
NarrativeAgent and the original structured findings, checking that every
numeric claim (deltas, percentages) matches the hard data.

If a mismatch is found, it automatically corrects the number in the final
output to save a retry loop, and flags the fact that a correction was needed.
"""

from __future__ import annotations

import logging
from typing import Any

from pydantic import BaseModel, Field

from google.adk.agents import Agent

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Structured Output Model
# ---------------------------------------------------------------------------
class ValidatorOutput(BaseModel):
    """The structured output required from the ValidatorAgent."""
    
    validation_passed: bool = Field(
        description=(
            "True if every number in the draft exactly matched the findings. "
            "False if any hallucination, rounding error, or mismatch was found."
        )
    )
    corrections_made: list[str] = Field(
        description=(
            "If validation_passed is False, list the specific corrections made "
            "(e.g., 'Corrected revenue delta from $5k to $6k'). Empty otherwise."
        )
    )
    final_report_markdown: str = Field(
        description=(
            "The final narrative report. If discrepancies were found, output "
            "the corrected version here. If none were found, output the "
            "original draft verbatim."
        )
    )


# ---------------------------------------------------------------------------
# Agent definition
# ---------------------------------------------------------------------------
VALIDATOR_AGENT_INSTRUCTION = """\
You are the Validator Agent, a rigorous fact-checking guardrail.

## Your Role
You will receive the drafted markdown report (from `narrative_results`) and
the original structured facts (from `significance_results`) in your session state.

Your job is to strictly verify that EVERY number, percentage, and metric mentioned
in the markdown exactly matches the source data in the findings array.

## Rules
1. Read the drafted markdown carefully.
2. Cross-reference every quantitative claim against the structured JSON facts.
3. If you find a mismatch (hallucination, incorrect rounding, or wrong dimension name):
   - Set `validation_passed` to False.
   - Note what you changed in `corrections_made`.
   - Auto-correct the number in the markdown and output the corrected version
     in `final_report_markdown`.
4. If everything is perfectly accurate:
   - Set `validation_passed` to True.
   - Leave `corrections_made` empty.
   - Output the exact original markdown in `final_report_markdown`.

You MUST output your result according to the requested JSON schema.
"""

validator_agent = Agent(
    name="validator_agent",
    model="gemini-2.5-flash",
    description="Fact-checks narrative drafts against original structured data.",
    instruction=VALIDATOR_AGENT_INSTRUCTION,
    output_schema=ValidatorOutput,
    output_key="final_validated_report",
)
