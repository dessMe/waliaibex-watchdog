# Lightweight observer. Records anomalies for later inspection; does not
# make any LLM calls so it cannot itself fail.

from __future__ import annotations
from .logging_setup import get_logger                 # Structured logs.

log = get_logger()


class Observer:
    def __init__(self, planner=None):
        # Planner is accepted for API compatibility but not used.
        self.planner = planner

        # In-memory notes list. Persisted to disk by higher layers if needed.
        self.notes: list[dict] = []

    async def observe(self, task, step):
        # Any step error gets recorded and logged.
        if step.error:
            self.notes.append({"step": step.id, "error": step.error})
            log.info("observer_error", step=step.id, err=step.error)

        # Oversized results indicate a tool that should truncate more.
        if step.result is not None and len(str(step.result)) > 100_000:
            self.notes.append({"step": step.id, "note": "oversized result"})
            log.info("observer_oversize", step=step.id)
