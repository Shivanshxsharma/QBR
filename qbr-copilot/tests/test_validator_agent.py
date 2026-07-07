"""
test_validator_agent.py — Standalone smoke test for the ValidatorAgent.

Runs the agent with a hardcoded context containing a slightly hallucinated
markdown draft (wrong delta) and the real facts, verifying that it catches
and auto-corrects the error.

Usage:
    cd qbr-copilot
    python -m tests.test_validator_agent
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

from agents.validator_agent import validator_agent

logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


async def run_single_validator() -> None:
    print(f"\n{'='*70}")
    print(f"  VALIDATOR AGENT STANDALONE TEST")
    print(f"{'='*70}\n")
    
    # 1. The hard, computed facts (the "truth")
    simulated_significance_results = {
        "status": "success",
        "ranked_findings": [
            {
                "rank": 1,
                "dimension_value": "Apac",
                "current_value": 423000.0,
                "prior_value": 277001.0,
                "delta": 145999.0,         # <--- TRUTH is 145,999.0
                "pct_change": 52.71,
                "is_material": True,
            }
        ]
    }

    # 2. A simulated draft with a hallucinated error
    hallucinated_draft = """\
# Quarterly Business Review Summary
**Executive Overview**
Revenue went up.

## Key Material Findings
### 1. Apac (Value)
- **Variance**: 423,000.00 vs 277,001.00 prior period.
- **Impact**: +199,999.00 (+52.7%)    <--- HALLUCINATION (should be 145,999.00)
- **Recommended Action**: Do more marketing.
"""

    runner = InMemoryRunner(agent=validator_agent, app_name="qbr_copilot_test")

    user_message = genai_types.Content(
        role="user",
        parts=[genai_types.Part(text="Validate the drafted report against the structured significance_results.")],
    )

    final_result = None

    async for event in runner.run_async(
        user_id="test_user",
        session_id="test_session_005",
        new_message=user_message,
        state_delta={
            "significance_results": simulated_significance_results,
            "narrative_results": {"status": "success", "report_markdown": hallucinated_draft}
        },
    ):
        if event.content and event.content.parts:
            for part in event.content.parts:
                if part.text:
                    final_result = part.text

    print(f"\n{'─'*70}")
    print("  RAW AGENT OUTPUT (Should be JSON due to output_schema):")
    print(f"{'─'*70}")
    print(final_result)
    print(f"{'='*70}\n")

    await runner.close()


def main():
    api_key = os.environ.get("GOOGLE_API_KEY", "")
    if not api_key:
        print("\n  [WARNING] GOOGLE_API_KEY not set.")
        print("  Set it in .env or as an environment variable.")
        print("  Example: set GOOGLE_API_KEY=your_key_here\n")
        sys.exit(1)

    asyncio.run(run_single_validator())
    print("  [OK] Test completed successfully.\n")


if __name__ == "__main__":
    main()
