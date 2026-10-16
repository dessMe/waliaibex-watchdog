# Entry point. Builds the agent and runs one goal from the command line.

import asyncio, sys                                   # Runtime and argv.
from agentcore.config import get_settings             # Config loader.
from agentcore.logging_setup import setup_logging     # JSON logs.
from agentcore.planner import Planner                 # LLM binding.
from agentcore.tools import ToolRegistry              # Tool dispatch.
from agentcore.tools_http import HttpTool, HTTP_SCHEMA  # HTTP tool.
from agentcore.memory import Memory                   # Vector memory.
from agentcore.observer import Observer               # Step observer.
from agentcore.agent import Agent                     # The loop.
from agentcore.checkpoint import CheckpointStore      # Persistence.


async def build_agent():
    # Load config once and configure logging.
    s = get_settings()
    setup_logging(s.log_path)

    # Build the components. Each is independently replaceable.
    planner = Planner(s)
    memory = Memory(s.db_path)
    observer = Observer(planner)

    # Tools: HTTP is the only one registered here for the minimum set.
    # Add browser, fs, and others in later passes.
    tools = ToolRegistry(allow_hosts=s.allow_hosts_list)
    http = HttpTool(rps=s.http_rps)
    tools.register("http_request", http.request, HTTP_SCHEMA)

    # The agent itself.
    agent = Agent(s, planner, tools, memory, observer,
                  CheckpointStore(s.checkpoint_dir))
    return agent, planner, http


async def main():
    # Goal comes from the command line, or a default smoke test.
    goal = " ".join(sys.argv[1:]) or \
        "GET http://localhost:9090/status and report the HTTP status code and body."

    # Build, run, print, clean up.
    agent, planner, http = await build_agent()
    try:
        task = await agent.run(goal)
        print("FINAL" if task.done else "INCOMPLETE")
        if task.final:
            print("ANSWER:", task.final)
        for s in task.steps:
            line = f"- {s.tool or 'think'} :: "
            line += (str(s.result)[:120] if s.result is not None else (s.error or s.thought[:120]))
            print(line)
    finally:
        # Always release network resources.
        await http.aclose()
        await planner.aclose()


if __name__ == "__main__":
    asyncio.run(main())
