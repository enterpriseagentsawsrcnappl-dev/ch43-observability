"""Model adapter. The model only routes an operator question to one read-only tool and its arguments.

OfflineModel is deterministic (keyword rules) and is the default, so tests run offline.
BedrockModel asks a Bedrock model to name the tool through the Converse API when OBS_MODEL_PROVIDER=bedrock.
It needs AWS credentials and is not exercised in tests.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Protocol

from app.config import Settings

TOOLS = ("metrics.summary", "metrics.breakdown", "metrics.timeseries", "trace.rebuild")
_RUN_ID = re.compile(r"\brun-[A-Za-z0-9-]+\b")


@dataclass(frozen=True)
class Route:
    tool: str
    args: dict[str, Any] = field(default_factory=dict)


class ChatModel(Protocol):
    name: str

    def route(self, question: str) -> Route: ...


def window_from(text: str) -> str:
    lowered = text.lower()
    if "1h" in lowered or "1 hour" in lowered or "last hour" in lowered:
        return "1h"
    if "7d" in lowered or "7 day" in lowered or "week" in lowered:
        return "7d"
    return "24h"


def arguments_for(tool: str, question: str) -> dict[str, Any]:
    if tool == "trace.rebuild":
        match = _RUN_ID.search(question)
        return {"run_id": match.group(0) if match else ""}
    if tool == "metrics.breakdown":
        return {"window": window_from(question), "by": "model" if "model" in question.lower() else "agent"}
    return {"window": window_from(question)}


class OfflineModel:
    name = "offline-rules-v1"

    def route(self, question: str) -> Route:
        text = question.lower()
        if _RUN_ID.search(question) or "trace" in text:
            tool = "trace.rebuild"
        elif "model" in text or "agent" in text or "breakdown" in text:
            tool = "metrics.breakdown"
        elif "series" in text or "trend" in text or "over time" in text:
            tool = "metrics.timeseries"
        else:
            tool = "metrics.summary"
        return Route(tool, arguments_for(tool, question))


class BedrockModel:
    """Chooses the tool with a Bedrock model. Timeouts and retries are bounded. Not used in tests."""

    name = "bedrock"

    def __init__(self, settings: Settings, client: Any | None = None) -> None:
        if client is None:
            import boto3
            from botocore.config import Config

            client = boto3.client(
                "bedrock-runtime", region_name=settings.aws_region,
                config=Config(connect_timeout=2, read_timeout=10, retries={"max_attempts": 2}),
            )
        self._client = client
        self._model_id = settings.bedrock_model_id

    def route(self, question: str) -> Route:
        prompt = (f"Pick one tool for this operator question from: {', '.join(TOOLS)}. "
                  f"Reply with the tool name only.\n\n{question}")
        resp = self._client.converse(
            modelId=self._model_id,
            messages=[{"role": "user", "content": [{"text": prompt}]}],
            inferenceConfig={"maxTokens": 30, "temperature": 0},
        )
        answer = resp["output"]["message"]["content"][0]["text"].strip().lower()
        tool = next((t for t in TOOLS if t in answer), "metrics.summary")
        return Route(tool, arguments_for(tool, question))


def build_model(settings: Settings) -> ChatModel:
    if settings.model_provider == "bedrock":
        return BedrockModel(settings)
    return OfflineModel()
