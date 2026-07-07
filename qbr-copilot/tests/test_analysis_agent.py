"""
test_analysis_agent.py — Standalone smoke test for the AnalysisAgent.

Runs the agent with a hardcoded context representing output from the
QueryAgent to verify end-to-end: context -> tool call -> results.

Usage:
    cd qbr-copilot
    python -m tests.test_analysis_agent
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

from agents.analysis_agent import analysis_agent

logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


async def run_single_analysis() -> None:
    """Run the analysis agent with simulated prior-agent context."""
    print(f"\n{'='*70}")
    print(f"  ANALYSIS AGENT STANDALONE TEST")
    print(f"{'='*70}\n")
    
    # We are simulating that the QueryAgent just finished and put its
    # findings in the session state under "query_results".
    # We pass this in state_delta.
    simulated_query_results = {
        "status": "success",
        "query": "Q3 revenue by region",
        "row_count": 3,
        "records": [
            {"region": "North America", "revenue": 1000000},
            {"region": "EMEA", "revenue": 800000},
            {"region": "APAC", "revenue": 600000},
        ]
    }

    runner = InMemoryRunner(agent=analysis_agent, app_name="qbr_copilot_test")

    # Ask the agent to analyze the data (in a real ADK workflow, this prompt 
    # might be passed automatically by the pipeline, or it acts on state).
    user_message = genai_types.Content(
        role="user",
        parts=[genai_types.Part(text="Analyze the query_results in context. Compare Q3 2025 revenue by region vs Q2 2025.")],
    )

    final_text = ""
    tool_calls_made = []

    async for event in runner.run_async(
        user_id="test_user",
        session_id="test_session_002",
        new_message=user_message,
        state_delta={"query_results": simulated_query_results},
    ):
        # Collect tool call events for debugging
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
                    material_count = resp.get("material_count", "?") if isinstance(resp, dict) else "?"
                    print(f"  [TOOL RESPONSE] status={status}, material_findings={material_count}")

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
        print(f"    {i}. {tc['name']}(dimension={tc['args'].get('dimension', '?')})")
    print(f"{'='*70}\n")

    await runner.close()


def main():
    # Check for API key
    api_key = os.environ.get("GOOGLE_API_KEY", "")
    if not api_key:
        print("\n  [WARNING] GOOGLE_API_KEY not set.")
        print("  Set it in .env or as an environment variable.")
        print("  Example: set GOOGLE_API_KEY=your_key_here\n")
        sys.exit(1)

    asyncio.run(run_single_analysis())
    print("  [OK] Test completed successfully.\n")


if __name__ == "__main__":
    main()
