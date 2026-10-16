# The agent loop. Planner → tool call → observe → repeat until final or
# budget exhausted.

from __future__ import annotations
import time, uuid                                     # IDs and timestamps.
from dataclasses import dataclass, field              # Step and Task.
from typing import Any                                # Type hints.

from .config import Settings                          # Runtime config.
from .planner import Planner                          # LLM binding.
from .tools import ToolRegistry                       # Tool dispatch.
from .errors import ParseError, FatalError, TransientError  # Exception types.
from .parser import parse_planner_output              # Robust JSON parse.
from .sanitize import safe_dict, safe_json            # Output coercion.
from .governor import Governor                        # Budget enforcement.
from .logging_setup import get_logger                 # Structured logs.
from .checkpoint import CheckpointStore               # Task persistence.

log = get_logger()


@dataclass
class Step:
    # One turn of the loop: what the planner thought, what it called,
    # what came back.
    id: str
    thought: str
    tool: str | None
    args: dict
    result: Any = None
    error: str | None = None
    ts: float = field(default_factory=time.time)


@dataclass
class Task:
    # A single goal and every step taken toward it.
    id: str
    goal: str
    steps: list[Step] = field(default_factory=list)
    done: bool = False
    final: str | None = None


class Agent:
    def __init__(self, settings: Settings, planner: Planner, tools: ToolRegistry,
                 memory, observer, checkpoints: CheckpointStore | None = None):
        # Store dependencies. Everything is injected for testability.
        self.s = settings
        self.planner = planner
        self.tools = tools
        self.memory = memory
        self.observer = observer
        self.checkpoints = checkpoints or CheckpointStore(settings.checkpoint_dir)
        self.governor = Governor(max_usd=settings.max_usd)

    async def run(self, goal: str, task_id: str | None = None) -> Task:
        # New task, new ID unless resuming.
        task_id = task_id or str(uuid.uuid4())
        task = Task(id=task_id, goal=goal)

        # Pull relevant past tasks to include in the planner context.
        memory_ctx = self.memory.recall(goal, k=6) if self.memory else []

        # Bounded loop. max_steps is the hard cap.
        for _ in range(self.s.max_steps):
            # Build the prompt from current task state + memory.
            prompt = self._build_prompt(task, memory_ctx)

            # Call the planner and parse. Both can fail transiently.
            try:
                raw = await self._planner_call(prompt)
                parsed = parse_planner_output(raw)
            except ParseError as e:
                # Record the failure as a step, continue the loop.
                log.warning("parse_error", err=str(e))
                task.steps.append(Step(
                    id=str(uuid.uuid4()),
                    thought="planner parse failure",
                    tool=None, args={}, error=str(e),
                ))
                self.checkpoints.save(task)
                continue
            except TransientError as e:
                # Planner unreachable. Log and try the next iteration.
                log.warning("planner_transient", err=str(e))
                continue

            # Extract the three fields we care about.
            thought = parsed.get("thought", "") or ""
            tool = parsed.get("tool")
            args = parsed.get("args") or {}
            is_final = bool(parsed.get("final"))

            step = Step(id=str(uuid.uuid4()), thought=thought, tool=tool, args=args)

            # Path 1: planner says we are done.
            if is_final:
                task.steps.append(step)
                task.done = True
                task.final = thought or "(no answer text)"
                self.checkpoints.save(task)
                break

            # Path 2: planner sends no tool. Either reasoning or a
            # heuristic "done" detected in the thought text.
            if tool is None:
                task.steps.append(step)
                if self._looks_final(thought):
                    task.done = True
                    task.final = thought
                    self.checkpoints.save(task)
                    break
                self.checkpoints.save(task)
                continue

            # Path 3: planner named a tool that is not registered.
            if not self.tools.has(tool):
                step.error = f"ToolNotFound: {tool}"
                task.steps.append(step)
                self.checkpoints.save(task)
                log.warning("tool_missing", tool=tool)
                continue

            # Path 4: execute the tool.
            try:
                step.result = safe_dict(await self.tools.call(tool, args))
            except FatalError as e:
                # Budget or policy. Stop the whole task.
                step.error = f"FatalError: {e}"
                task.steps.append(step)
                task.done = True
                task.final = step.error
                self.checkpoints.save(task)
                break
            except Exception as e:
                # Other exceptions are per-step. Record and continue.
                step.error = f"{type(e).__name__}: {e}"
                log.warning("tool_error", tool=tool, err=step.error)

            task.steps.append(step)
            self.checkpoints.save(task)

            # Let the observer see the step.
            if self.observer:
                await self.observer.observe(task, step)

        # Persist the task in long-term memory.
        if self.memory:
            self.memory.commit(task)

        # Completed tasks no longer need a checkpoint.
        if task.done:
            self.checkpoints.delete(task.id)
        return task

    async def _planner_call(self, prompt: str) -> str:
        # Estimate tokens for both sides of the call and charge the budget.
        prompt_tokens = Governor.rough_tokens(prompt)
        raw = await self.planner(prompt)
        completion_tokens = Governor.rough_tokens(raw)
        self.governor.charge(self.s.llm_model, prompt_tokens, completion_tokens)
        log.info("planner_call", usd=self.governor.used_usd, calls=self.governor.calls)
        return raw

    def _build_prompt(self, task: Task, memory_ctx: list[dict]) -> str:
        # Include the last 10 steps so context does not blow up on long tasks.
        recent = []
        for s in task.steps[-10:]:
            recent.append({
                "thought": s.thought,
                "tool": s.tool,
                "args": s.args,
                "result": safe_dict(s.result) if s.result is not None else None,
                "error": s.error,
            })

        # The full payload the planner receives. Order matters: goal first,
        # tools last so the schema is the freshest thing in context.
        payload = {
            "goal": task.goal,
            "memory": memory_ctx,
            "history": recent,
            "tools": self.tools.spec(),
            "format": {"thought": "string", "tool": "name or null",
                       "args": "object", "final": "bool"},
        }

        # safe_json enforces size caps on every nested value.
        return safe_json(payload)

    @staticmethod
    def _looks_final(text: str) -> bool:
        # Heuristic for planners that say "done" without setting final=true.
        t = (text or "").strip().lower()
        return t.startswith("done") or t.startswith("final") or t.startswith("answer:")
