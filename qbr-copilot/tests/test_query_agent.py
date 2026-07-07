"""
test_query_agent.py — Standalone smoke test for the QueryAgent.

Runs the agent with one hardcoded question from test_questions.py using
ADK's InMemoryRunner to verify end-to-end: question -> tool call -> results.

Usage:
    cd qbr-copilot
    python -m tests.test_query_agent

Requires GOOGLE_API_KEY in .env or environment.
"""

from __future__ import annotations

import asyncio
import os
import sys
import logging
from pathlib import Path

# Ensure the project root is on sys.path so 'agents' and 'tools' resolve
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_PROJECT_ROOT))

from dotenv import load_dotenv

load_dotenv(_PROJECT_ROOT / ".env")

from google.adk.runners import InMemoryRunner
from google.genai import types as genai_types

from agents.query_agent import query_agent
from tests.test_questions import DEMO_QUESTIONS

logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


async def run_single_question(question: str) -> None:
    """Run the query agent with a single question and print results."""
    print(f"\n{'='*70}")
    print(f"  QUESTION: {question}")
    print(f"{'='*70}\n")

    runner = InMemoryRunner(agent=query_agent, app_name="qbr_copilot_test")

    user_message = genai_types.Content(
        role="user",
        parts=[genai_types.Part(text=question)],
    )

    final_text = ""
    tool_calls_made = []

    async for event in runner.run_async(
        user_id="test_user",
        session_id="test_session_001",
        new_message=user_message,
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
                    row_count = resp.get("row_count", "?") if isinstance(resp, dict) else "?"
                    print(f"  [TOOL RESPONSE] status={status}, rows={row_count}")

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
        print(f"    {i}. {tc['name']}(operation={tc['args'].get('operation', '?')})")
    print(f"{'='*70}\n")

    # Close the runner
    await runner.close()


def main():
    # Use the first demo question by default, or accept a CLI argument
    if len(sys.argv) > 1:
        question = " ".join(sys.argv[1:])
    else:
        # "Why did Q3 sales drop in the EMEA region?"
        question = DEMO_QUESTIONS[0]

    print("\n" + "="*70)
    print("  QBR Copilot — Query Agent Standalone Test")
    print("="*70)

    # Check for API key
    api_key = os.environ.get("GOOGLE_API_KEY", "")
    if not api_key:
        print("\n  [WARNING] GOOGLE_API_KEY not set.")
        print("  Set it in .env or as an environment variable.")
        print("  Example: set GOOGLE_API_KEY=your_key_here\n")
        sys.exit(1)

    asyncio.run(run_single_question(question))
    print("  [OK] Test completed successfully.\n")


if __name__ == "__main__":
    main()
