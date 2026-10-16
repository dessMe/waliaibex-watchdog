# Tests for the checkpoint store. Verifies round-trip and deletion.

from agentcore.checkpoint import CheckpointStore      # The store.
from agentcore.agent import Task, Step                # Data classes.


def test_roundtrip(tmp_path):
    # Save a task, load it back, verify fields survived.
    store = CheckpointStore(str(tmp_path))
    t = Task(id="t1", goal="g")
    t.steps.append(Step(id="s1", thought="x", tool=None, args={}))
    store.save(t)
    loaded = store.load("t1")
    assert loaded["goal"] == "g"
    assert loaded["steps"][0]["thought"] == "x"


def test_load_missing(tmp_path):
    # Loading a task that was never saved returns None.
    store = CheckpointStore(str(tmp_path))
    assert store.load("nonexistent") is None


def test_delete(tmp_path):
    # Save, confirm it exists, delete, confirm it is gone.
    store = CheckpointStore(str(tmp_path))
    t = Task(id="t2", goal="g2")
    store.save(t)
    assert store.load("t2") is not None
    store.delete("t2")
    assert store.load("t2") is None


def test_save_overwrites(tmp_path):
    # Saving the same task ID twice replaces the file cleanly.
    store = CheckpointStore(str(tmp_path))
    t = Task(id="t3", goal="first")
    store.save(t)
    t.goal = "second"
    store.save(t)
    loaded = store.load("t3")
    assert loaded["goal"] == "second"
