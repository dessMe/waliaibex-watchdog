# Sub-agent spawning. Lets one agent spawn child agents for parallel
# exploration of independent subtasks.

from __future__ import annotations
import asyncio                                        # Concurrency.
from dataclasses import dataclass                     # Result container.


@dataclass
class SubAgentResult:
    # What a sub-agent returns: its goal and the completed task.
    goal: str
    task: object


async def spawn(agent_factory, goal: str) -> SubAgentResult:
    # Build a fresh agent (agent_factory is a zero-arg callable), run it
    # to completion, return the result. Each sub-agent has its own state.
    agent = agent_factory()
    task = await agent.run(goal)
    return SubAgentResult(goal=goal, task=task)


async def spawn_many(agent_factory, goals: list[str], concurrency: int = 4):
    # Run multiple goals in parallel, capped by a semaphore.
    sem = asyncio.Semaphore(concurrency)

    async def _one(g):
        # Acquire a slot, run, release.
        async with sem:
            return await spawn(agent_factory, g)

    # Gather preserves order: results[i] corresponds to goals[i].
    return await asyncio.gather(*(_one(g) for g in goals))
