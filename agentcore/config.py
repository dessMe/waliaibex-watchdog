# Central configuration. Reads from environment or .env file once and
# caches the result. Everything else imports get_settings() and reads
# attributes off of it.

from __future__ import annotations               # Enables `X | None` syntax on older runtimes.
from functools import lru_cache                  # Cache the Settings instance.
from pydantic import Field                       # Declarative field definitions.
from pydantic_settings import BaseSettings, SettingsConfigDict  # Env-aware settings base.


class Settings(BaseSettings):
    # populate_by_name lets tests pass field names as kwargs even when an
    # alias is defined. Without it, Settings(AGENT_DB="...") fails.
    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
        populate_by_name=True,
    )

    # LLM endpoint. Any OpenAI-compatible server works.
    llm_base: str = Field("http://localhost:8000/v1", alias="LLM_BASE")
    llm_key: str = Field("sk-local", alias="LLM_KEY")
    llm_model: str = Field("gpt-4o-mini", alias="LLM_MODEL")

    # Runtime state locations.
    db_path: str = Field("agent_memory.db", alias="AGENT_DB")
    checkpoint_dir: str = Field("checkpoints", alias="AGENT_CHECKPOINTS")
    log_path: str = Field("logs/agent.jsonl", alias="AGENT_LOG")

    # Budget and rate knobs. These are the safety rails.
    max_steps: int = Field(40, alias="AGENT_MAX_STEPS")
    max_usd: float = Field(2.00, alias="AGENT_MAX_USD")
    http_rps: float = Field(5.0, alias="AGENT_HTTP_RPS")

    # Comma-separated host allowlist. Empty means no restriction (use
    # scope.json instead for real work).
    allow_hosts: str = Field("", alias="AGENT_ALLOW_HOSTS")

    # Path to the JSON vault of API keys and cookies.
    vault_path: str = Field("vault.json", alias="AGENT_VAULT")

    @property
    def allow_hosts_list(self) -> list[str]:
        # Parse the comma-separated allowlist into a clean list.
        return [h.strip() for h in self.allow_hosts.split(",") if h.strip()]


@lru_cache
def get_settings() -> Settings:
    # lru_cache with no args means the first call builds and every later
    # call returns the same object. Change env → restart process.
    return Settings()
