"""
test_significance_agent.py — Standalone smoke test for the SignificanceAgent.

Runs the agent with a hardcoded context representing output from the
AnalysisAgent to verify end-to-end: context -> tool call -> results.

Usage:
    cd qbr-copilot
    python -m tests.test_significance_agent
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

from agents.significance_agent import significance_agent

logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


async def run_single_significance() -> None:
    """Run the significance agent with simulated prior-agent context."""
    print(f"\n{'='*70}")
    print(f"  SIGNIFICANCE AGENT STANDALONE TEST")
    print(f"{'='*70}\n")
    
    # We are simulating that the AnalysisAgent just finished and put its
    # findings in the session state under "analysis_results".
    simulated_analysis_results = {
        "status": "success",
        "threshold_pct": 10.0,
        "current_period": "2025-07-01 to 2025-10-01",
        "prior_period": "2025-04-01 to 2025-07-01",
        "dimension": "region",
        "metric": "revenue",
        "agg": "sum",
        "findings": [
            {
                "dimension_value": "Apac",
                "current_value": 423000.0,
                "prior_value": 277001.0,
                "delta": 145999.0,
                "pct_change": 52.71,
                "is_material": True
            },
            {
                "dimension_value": "North America",
                "current_value": 557000.0,
                "prior_value": 522000.0,
                "delta": 35000.0,
                "pct_change": 6.7,
                "is_material": False
            }
        ]
    }

    runner = InMemoryRunner(agent=significance_agent, app_name="qbr_copilot_test")

    # Ask the agent to evaluate significance.
    user_message = genai_types.Content(
        role="user",
        parts=[genai_types.Part(text="Evaluate the significance of the findings in analysis_results and provide a summary.")],
    )

    final_text = ""
    tool_calls_made = []

    async for event in runner.run_async(
        user_id="test_user",
        session_id="test_session_003",
        new_message=user_message,
        state_delta={"analysis_results": simulated_analysis_results},
    ):
        if event.content and event.content.parts:
            for part in event.content.parts:
                if part.function_call:
                    tool_calls_made.append({
                        "name": part.function_call.name,
                        "args": dict(part.function_call.args) if part.function_call.args else {},
                    })
                    print(f"  [TOOL CALL] {part.function_call.name}")
                    print(f"    args: {dict(part.function_call.args) if part.function_call.args else {}}")

                if part.function_response:
                    resp = part.function_response.response
                    status = resp.get("status", "unknown") if isinstance(resp, dict) else "?"
                    print(f"  [TOOL RESPONSE] status={status}")

                if part.text:
                    final_text = part.text

    # Print results
    print(f"\n{'─'*70}")
    print("  AGENT RESPONSE:")
    print(f"{'─'*70}")
    print(final_text)

    print(f"\n{'─'*70}")
    print(f"  SUMMARY: {len(tool_calls_made)} tool call(s) made")
    for i, tc in enumerate(tool_calls_made, 1):
        print(f"    {i}. {tc['name']}()")
    print(f"{'='*70}\n")

    await runner.close()


def main():
    api_key = os.environ.get("GOOGLE_API_KEY", "")
    if not api_key:
        print("\n  [WARNING] GOOGLE_API_KEY not set.")
        print("  Set it in .env or as an environment variable.")
        print("  Example: set GOOGLE_API_KEY=your_key_here\n")
        sys.exit(1)

    asyncio.run(run_single_significance())
    print("  [OK] Test completed successfully.\n")


if __name__ == "__main__":
    main()
