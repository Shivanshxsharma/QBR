"""
main.py — Programmatic entrypoint for QBR Copilot.

Runs the workflow end-to-end on a business question and prints the
resulting state trace (what each agent produced) for sanity checking.
"""

import asyncio
import json
import logging
import os
import sys

from dotenv import load_dotenv

from google.adk.runners import InMemoryRunner
from google.genai import types as genai_types

# Ensure paths resolve correctly
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from workflow import workflow
from tests.test_questions import DEMO_QUESTIONS

# Setup basic logging to see workflow progress but not overwhelm stdout
logging.basicConfig(level=logging.WARNING, format="%(levelname)s | %(name)s | %(message)s")


async def run_copilot(question: str):
    print("\n" + "=" * 80)
    print(f"  QBR COPILOT: END-TO-END RUN")
    print(f"  Question: {question}")
    print("=" * 80)

    # Use InMemoryRunner to execute the workflow
    runner = InMemoryRunner(agent=workflow, app_name="qbr_copilot")

    user_message = genai_types.Content(
        role="user",
        parts=[genai_types.Part(text=question)],
    )

    final_state = {}

    print("\n[Running Pipeline...]")
    
    # Create the session explicitly before running
    await runner.session_service.create_session(
        app_name="qbr_copilot",
        user_id="user_1",
        session_id="session_e2e_001"
    )

    # Run the workflow
    async for event in runner.run_async(
        user_id="user_1",
        session_id="session_e2e_001",
        new_message=user_message,
    ):
        # Throttle to prevent 429 ResourceExhausted on free tier (5 requests/min)
        print("[Rate Limit Protection] Pausing 13 seconds...")
        import asyncio
        await asyncio.sleep(13)
        pass# We don't need to print every token; we just want the final state
        pass

    # The InMemoryRunner maintains session state. We can fetch it.
    session_service = runner.session_service
    # Let's retrieve the latest state for our session
    session_data = await session_service.get_session(app_name="qbr_copilot", user_id="user_1", session_id="session_e2e_001")
    if session_data and session_data.state:
        final_state = session_data.state

    # Let's print out the state trace explicitly
    print("\n" + "=" * 80)
    print("  STATE TRACE: WHAT EACH AGENT PRODUCED")
    print("=" * 80)

    keys = [
        "query_results",
        "analysis_results",
        "significance_results",
        "narrative_results",
        "final_validated_report"
    ]

    for key in keys:
        print(f"\n--- {key.upper()} ---")
        if key in final_state and final_state[key]:
            # Print as formatted JSON for readability
            print(json.dumps(final_state[key], indent=2))
        else:
            print("[No data produced or key missing]")

    print("\n" + "=" * 80)
    print("  RUN COMPLETE")
    print("=" * 80 + "\n")

    await runner.close()


def main():
    load_dotenv()
    
    api_key = os.environ.get("GOOGLE_API_KEY", "")
    if not api_key:
        print("\n  [WARNING] GOOGLE_API_KEY not set in .env")
        sys.exit(1)

    # Accept a question from CLI args, or fallback to the first demo question
    if len(sys.argv) > 1:
        question = " ".join(sys.argv[1:])
    else:
        question = DEMO_QUESTIONS[0]

    asyncio.run(run_copilot(question))


if __name__ == "__main__":
    main()
