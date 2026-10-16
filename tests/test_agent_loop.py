# Tests for the agent loop. Uses fake planner, fake tools, fake memory.
# No network, no LLM, no database. Verifies the loop's control flow.

import pytest, json                                   # Framework and serialization.
from agentcore.agent import Agent                     # The loop.
from agentcore.config import Settings                 # Config.
from agentcore.tools import ToolRegistry              # Tool dispatch.
from agentcore.checkpoint import CheckpointStore      # Persistence.


class FakePlanner:
    # Returns pre-scripted responses. When the script runs out, returns
    # a "final" response so the loop always terminates.
    def __init__(self, script):
        self.script = list(script)

    async def __call__(self, prompt):
        if not self.script:
            return json.dumps({"thought": "done", "tool": None, "args": {}, "final": True})
        return self.script.pop(0)

    async def aclose(self):
        pass


class NoMemory:
    # Memory stub. Never returns context, never persists.
    def recall(self, q, k=6): return []
    def commit(self, task): pass


class NoObserver:
    # Observer stub. Does nothing.
    async def observe(self, task, step): return None


async def fake_tool(**kwargs):
    # A tool that returns whatever it was called with.
    return {"ok": True, "args": kwargs}


@pytest.mark.asyncio
async def test_happy_path(tmp_path):
    # A single tool call, then final. The loop must record both steps.
    s = Settings(
        AGENT_CHECKPOINTS=str(tmp_path),
        AGENT_DB=":memory:",
        AGENT_LOG=str(tmp_path / "l.jsonl"),
    )
    tools = ToolRegistry()
    tools.register(
        "noop", fake_tool,
        {"type": "object", "properties": {"x": {"type": "string"}}},
    )
    planner = FakePlanner([
        json.dumps({"thought": "call noop", "tool": "noop",
                    "args": {"x": "1"}, "final": False}),
        json.dumps({"thought": "done", "tool": None, "args": {}, "final": True}),
    ])
    agent = Agent(s, planner, tools, NoMemory(), NoObserver(),
                  CheckpointStore(str(tmp_path)))
    task = await agent.run("test goal")
    assert task.done is True
    assert any(st.tool == "noop" for st in task.steps)


@pytest.mark.asyncio
async def test_unknown_tool_recovers(tmp_path):
    # Planner names a tool that does not exist. Loop must record the
    # error and continue, not crash.
    s = Settings(
        AGENT_CHECKPOINTS=str(tmp_path),
        AGENT_DB=":memory:",
        AGENT_LOG=str(tmp_path / "l.jsonl"),
    )
    tools = ToolRegistry()
    planner = FakePlanner([
        json.dumps({"thought": "bad", "tool": "ghost", "args": {}, "final": False}),
        json.dumps({"thought": "done", "tool": None, "args": {}, "final": True}),
    ])
    agent = Agent(s, planner, tools, NoMemory(), NoObserver(),
                  CheckpointStore(str(tmp_path)))
    task = await agent.run("g")
    assert task.done is True
    assert task.steps[0].error is not None
    assert "ToolNotFound" in task.steps[0].error


@pytest.mark.asyncio
async def test_parse_error_recovers(tmp_path):
    # Planner returns garbage. Loop must record a parse failure and
    # continue to the next iteration.
    s = Settings(
        AGENT_CHECKPOINTS=str(tmp_path),
        AGENT_DB=":memory:",
        AGENT_LOG=str(tmp_path / "l.jsonl"),
    )
    tools = ToolRegistry()
    planner = FakePlanner([
        "not-json",
        json.dumps({"thought": "done", "tool": None, "args": {}, "final": True}),
    ])
    agent = Agent(s, planner, tools, NoMemory(), NoObserver(),
                  CheckpointStore(str(tmp_path)))
    task = await agent.run("g")
    assert task.done is True


@pytest.mark.asyncio
async def test_final_flag_wins_over_tool(tmp_path):
    # Planner sends final=true WITH a tool name. Final must win; the
    # tool is not called.
    s = Settings(
        AGENT_CHECKPOINTS=str(tmp_path),
        AGENT_DB=":memory:",
        AGENT_LOG=str(tmp_path / "l.jsonl"),
    )
    tools = ToolRegistry()
    tools.register("noop", fake_tool, {"type": "object", "properties": {}})
    planner = FakePlanner([
        json.dumps({"thought": "the answer is 42", "tool": "noop",
                    "args": {}, "final": True}),
    ])
    agent = Agent(s, planner, tools, NoMemory(), NoObserver(),
                  CheckpointStore(str(tmp_path)))
    task = await agent.run("g")
    assert task.done is True
    assert "42" in (task.final or "")
    # The tool should NOT have been called.
    assert not any(st.tool == "noop" for st in task.steps)
