"""Runtime settings, read from OBS_-prefixed environment variables (12-factor)."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="OBS_", extra="ignore")

    database_url: str | None = None          # None: in-memory store (tests, local demo)
    model_provider: str = "offline"          # "offline" or "bedrock" (question routing only)
    bedrock_model_id: str = "anthropic.claude-3-5-haiku-20241022-v1:0"
    aws_region: str = "us-east-1"
    metrics_sink: str = "none"               # "none" or "cloudwatch"
    cloudwatch_namespace: str = "AgentRuns"
    summary_budget_ms: float = 200.0         # the summary endpoint logs a warning above this


@lru_cache
def get_settings() -> Settings:
    return Settings()
