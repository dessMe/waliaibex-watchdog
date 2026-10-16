# Structured JSON logging. Every step the agent takes is one JSON line.
# When something breaks at 3 AM, this is the file you read.

import os                                            # Directory creation.
import structlog                                     # Structured logging library.


def setup_logging(log_path: str):
    # Ensure the log directory exists before opening the file for append.
    os.makedirs(os.path.dirname(log_path) or ".", exist_ok=True)

    # Line-buffered so entries are visible immediately, not on process exit.
    f = open(log_path, "a", buffering=1)

    # structlog pipeline: add level, add ISO timestamp, render as JSON.
    structlog.configure(
        processors=[
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.JSONRenderer(),
        ],
        logger_factory=structlog.PrintLoggerFactory(f),
        cache_logger_on_first_use=True,
    )
    return structlog.get_logger()


def get_logger():
    # Every module calls this. Cheap because the config is cached.
    return structlog.get_logger()
