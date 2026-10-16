# Task persistence. Every step writes a JSON file so a crashed run can be
# inspected or resumed.

from __future__ import annotations
import json, os, tempfile                             # Atomic writes.
from dataclasses import asdict                        # Step -> dict.
from pathlib import Path                              # Path operations.


class CheckpointStore:
    def __init__(self, directory: str):
        # Ensure the checkpoint directory exists.
        self.dir = Path(directory)
        self.dir.mkdir(parents=True, exist_ok=True)

    def path(self, task_id: str) -> Path:
        # One file per task, named by task ID.
        return self.dir / f"{task_id}.json"

    def save(self, task):
        # Serialize the whole task including every step.
        data = {
            "id": task.id, "goal": task.goal, "done": task.done,
            "steps": [asdict(s) for s in task.steps],
        }

        # Atomic write: temp file in the same directory, then rename.
        # Prevents half-written files if the process dies mid-save.
        fd, tmp = tempfile.mkstemp(dir=self.dir, suffix=".tmp")
        with os.fdopen(fd, "w") as f:
            json.dump(data, f, default=str)
        os.replace(tmp, self.path(task.id))

    def load(self, task_id: str) -> dict | None:
        # Return None if the file does not exist.
        p = self.path(task_id)
        if not p.exists():
            return None
        return json.loads(p.read_text())

    def delete(self, task_id: str):
        # Called when a task completes successfully.
        p = self.path(task_id)
        if p.exists():
            p.unlink()
