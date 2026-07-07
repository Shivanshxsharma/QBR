import asyncio
from google.adk import Agent, Workflow
from pydantic import BaseModel

class State(BaseModel):
    val: int = 0

a1 = Agent(name="a1", model="gemini-2.5-flash", instruction="output val as 5")

def my_func(val: int) -> dict:
    return {"val": 100}

wf = Workflow(name="wf", state_schema=State, edges=[("START", a1), (a1, my_func)])

print("Workflow nodes:", [n.name for n in wf.graph.nodes])
