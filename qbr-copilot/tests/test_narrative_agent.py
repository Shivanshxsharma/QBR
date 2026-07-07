"""
test_narrative_agent.py — Standalone smoke test for the NarrativeAgent.

Runs the agent with a hardcoded context representing output from the
SignificanceAgent to verify end-to-end: context -> tool call -> results.

Usage:
    cd qbr-copilot
    python -m tests.test_narrative_agent
"""

from __future__ import annotations

import asyncio
import os
import sys
import logging
from pathlib import Path

# Ensure the project root is on sys.path
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_PROJECT_ROOT))

from dotenv import load_dotenv

load_dotenv(_PROJECT_ROOT / ".env")

from google.adk.runners import InMemoryRunner
from google.genai import types as genai_types

from agents.narrative_agent import narrative_agent

logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


async def run_single_narrative() -> None:
    """Run the narrative agent with simulated prior-agent context."""
    print(f"\n{'='*70}")
    print(f"  NARRATIVE AGENT STANDALONE TEST")
    print(f"{'='*70}\n")
    
    # Simulating the SignificanceAgent output in session state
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
                "impact_score": 296.56,
                "root_cause_hint": "Driven primarily by volume (+63.0% units sold) rather than average price (-6.3%)."
            },
            {
                "rank": 2,
                "dimension_value": "Emea",
                "current_value": 514001.25,
                "prior_value": 469000.75,
                "delta": 45000.5,
                "pct_change": 9.59,
                "is_material": False,
                "impact_score": 54.77,
                "root_cause_hint": None
            }
        ]
    }

    runner = InMemoryRunner(agent=narrative_agent, app_name="qbr_copilot_test")

    # Ask the agent to draft the report
    user_message = genai_types.Content(
        role="user",
        parts=[genai_types.Part(text="Draft the final executive summary based on the significance_results in context.")],
    )

    final_text = ""
    tool_calls_made = []

    async for event in runner.run_async(
        user_id="test_user",
        session_id="test_session_004",
        new_message=user_message,
        state_delta={"significance_results": simulated_significance_results},
    ):
        if event.content and event.content.parts:
            for part in event.content.parts:
                if part.function_call:
                    tool_calls_made.append({
                        "name": part.function_call.name,
                        "args": dict(part.function_call.args) if part.function_call.args else {},
                    })
                    print(f"  [TOOL CALL] {part.function_call.name}()")

                if part.function_response:
                    resp = part.function_response.response
                    status = resp.get("status", "unknown") if isinstance(resp, dict) else "?"
                    print(f"  [TOOL RESPONSE] status={status}")
                    if status == "success":
                        final_text = resp.get("report_markdown", "")

    # Print results
    print(f"\n{'─'*70}")
    print("  FINAL ASSEMBLED MARKDOWN:")
    print(f"{'─'*70}")
    print(final_text)
    print(f"{'='*70}\n")

    await runner.close()


def main():
    api_key = os.environ.get("GOOGLE_API_KEY", "")
    if not api_key:
        print("\n  [WARNING] GOOGLE_API_KEY not set.")
        print("  Set it in .env or as an environment variable.")
        print("  Example: set GOOGLE_API_KEY=your_key_here\n")
        sys.exit(1)

    asyncio.run(run_single_narrative())
    print("  [OK] Test completed successfully.\n")


if __name__ == "__main__":
    main()
