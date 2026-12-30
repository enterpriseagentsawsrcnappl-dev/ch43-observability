"""AWS adapters behind small interfaces. Used only when OBS_METRICS_SINK=cloudwatch; tests use a fake client.

CloudWatch receives KPI values with one dimension, Window. Tenant, agent and model names never become dimensions.
Timeouts and retries are bounded in the botocore config. The DynamoDB event store and X-Ray are not implemented
here; the event store is the PostgreSQL records table in this project.
"""

from __future__ import annotations

from typing import Any, Protocol

from app.config import Settings


class MetricsSink(Protocol):
    name: str

    def publish(self, metrics: list[dict[str, Any]]) -> int: ...


class NullSink:
    name = "none"

    def publish(self, metrics: list[dict[str, Any]]) -> int:
        return 0


class CloudWatchSink:
    name = "cloudwatch"

    def __init__(self, namespace: str, region: str, client: Any | None = None) -> None:
        if client is None:
            import boto3
            from botocore.config import Config

            client = boto3.client(
                "cloudwatch", region_name=region,
                config=Config(connect_timeout=2, read_timeout=5, retries={"max_attempts": 3, "mode": "standard"}),
            )
        self._client = client
        self._namespace = namespace

    def publish(self, metrics: list[dict[str, Any]]) -> int:
        data = [
            {
                "MetricName": m["name"],
                "Dimensions": [{"Name": "Window", "Value": m["window"]}],
                "Value": float(m["value"]),
                "Unit": m["unit"],
            }
            for m in metrics
        ]
        if data:
            self._client.put_metric_data(Namespace=self._namespace, MetricData=data)
        return len(data)


def build_sink(settings: Settings) -> MetricsSink:
    if settings.metrics_sink == "cloudwatch":
        return CloudWatchSink(settings.cloudwatch_namespace, settings.aws_region)
    return NullSink()
