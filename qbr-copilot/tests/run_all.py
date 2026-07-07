"""
run_all.py — Batch runner for QBR Copilot demo questions.

Loops through all DEMO_QUESTIONS and pipes the output to a log file
so you can easily review failures or weak LLM outputs.
"""

import asyncio
import os
import sys
from pathlib import Path

# Ensure paths resolve correctly
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from main import run_copilot
from tests.test_questions import DEMO_QUESTIONS

async def batch_run():
    log_file = Path("demo_questions_trace.log")
    
    # Save standard output to file so it's easily reviewable
    original_stdout = sys.stdout
    
    print(f"Starting batch run of {len(DEMO_QUESTIONS)} questions...")
    print(f"Full traces will be saved to: {log_file.resolve()}\n")

    with open(log_file, "w") as f:
        sys.stdout = f
        
        for i, question in enumerate(DEMO_QUESTIONS, 1):
            print(f"\n{'#'*80}")
            print(f"### QUESTION {i}/{len(DEMO_QUESTIONS)}")
            print(f"{'#'*80}")
            
            try:
                await run_copilot(question)
            except Exception as e:
                print(f"\n[ERROR] Pipeline failed on question '{question}': {e}")
                
    # Restore stdout
    sys.stdout = original_stdout
    print(f"Batch run complete. Please review {log_file.name} to see which questions produce weak outputs.")

if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()
    
    if not os.environ.get("GOOGLE_API_KEY"):
        print("\n  [WARNING] GOOGLE_API_KEY not set in .env")
        print("  You must set your Gemini API key before running the batch job.")
        sys.exit(1)
        
    asyncio.run(batch_run())
