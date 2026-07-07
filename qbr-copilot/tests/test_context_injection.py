import asyncio
import sys
from google.adk.agents import Agent
from google.adk.runners import InMemoryRunner
from google.adk.agents.context import Context

def my_tool(overview: str, ctx: Context = None) -> dict:
    if ctx:
        return {"status": "success", "has_context": True, "state": ctx.state}
    return {"status": "error", "has_context": False}

test_agent = Agent(
    name="test",
    model="gemini-2.5-flash",
    instruction="Call my_tool with overview='hello'",
    tools=[my_tool]
)

async def run():
    runner = InMemoryRunner(agent=test_agent)
    async for event in runner.run_async(
        user_id="u1", session_id="s1", 
        new_message={"role": "user", "parts": [{"text": "go"}]},
        state_delta={"some_key": "some_value"}
    ):
        if event.content and event.content.parts:
            for p in event.content.parts:
                if p.function_response:
                    print("Tool response:", p.function_response.response)

asyncio.run(run())
