# Shared pytest configuration. Sets safe environment variables so tests
# never touch real config, real databases, or real log files.

import os, pytest, asyncio                            # Env, fixtures, event loop.

# Set safe defaults BEFORE any agentcore module is imported. Once
# get_settings() runs, its lru_cache freezes whatever it read first.
# Setting these here guarantees the test process uses a scratch state.
os.environ.setdefault("LLM_BASE", "http://localhost:8000/v1")
os.environ.setdefault("LLM_KEY", "sk-test")
os.environ.setdefault("LLM_MODEL", "test-model")
os.environ.setdefault("AGENT_DB", ":memory:")          # In-memory SQLite.
os.environ.setdefault("AGENT_CHECKPOINTS", "checkpoints_test")
os.environ.setdefault("AGENT_LOG", "logs/test.jsonl")
os.environ.setdefault("AGENT_ALLOW_HOSTS", "localhost")
os.environ.setdefault("AGENT_MAX_USD", "10.0")         # High so tests do not trip it.


@pytest.fixture(scope="session")
def event_loop():
    # A single event loop for the whole test session. Avoids the
    # "attached to a different loop" errors that appear when each test
    # creates and destroys its own loop.
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()
