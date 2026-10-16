# Central exception hierarchy. Every module raises from here so the agent
# loop can distinguish retryable failures from fatal ones by type alone.

class AgentError(Exception):
    # Base class. Anything raised by agent code inherits from this so a
    # single `except AgentError` at the top level catches everything.
    retryable = False


class TransientError(AgentError):
    # Network blips, 5xx, timeouts. The retry wrapper treats these as
    # "try again with backoff." Anything else is not retried automatically.
    retryable = True


class FatalError(AgentError):
    # Unrecoverable: budget exhausted, policy violation, bad config.
    # The agent loop stops immediately when it sees one of these.
    retryable = False


class ToolNotFound(FatalError):
    # Planner named a tool that is not registered. Fatal per-step, but the
    # agent loop can still continue and let the planner try again.
    pass


class PolicyViolation(FatalError):
    # Scope or allowlist rejection. Never retried. Never bypassed.
    pass


class ParseError(TransientError):
    # Planner returned something that was not valid JSON. Retried because
    # a fresh sample usually fixes it.
    pass
