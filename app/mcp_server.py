"""MCP server exposing the read-only observability tools (Model Context Protocol, official Python SDK / FastMCP).

Run over stdio for an MCP client:  python -m app.mcp_server
The store is bound by the host. Each tool takes tenant_id, which the host verifies; the model does not invent it.
"""

from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP

from app import tools
from app.config import get_settings
from app.store import Store, build_store

mcp = FastMCP("agent-observability")
_store: Store | None = None


def bind_store(store: Store) -> None:
    global _store
    _store = store


def _s() -> Store:
    global _store
    if _store is None:
        bind_store(build_store(get_settings().database_url))
    assert _store is not None
    return _store


@mcp.tool(name="metrics.summary")
def metrics_summary(tenant_id: str, window: str = "24h") -> dict[str, Any]:
    """Run counts, success rate, latency p50/p95/p99, tokens, cost and policy denials for a window (1h, 24h, 7d)."""
    return tools.summary(_s(), tenant_id, window)


@mcp.tool(name="metrics.breakdown")
def metrics_breakdown(tenant_id: str, by: str = "agent", window: str = "24h") -> dict[str, Any]:
    """Metrics per agent (by=agent) or per model (by=model) for a window."""
    return tools.breakdown(_s(), tenant_id, window, by)


@mcp.tool(name="metrics.timeseries")
def metrics_timeseries(tenant_id: str, window: str = "24h") -> dict[str, Any]:
    """Hourly run and failure counts for a window, with empty hours as zeros."""
    return tools.timeseries(_s(), tenant_id, window)


@mcp.tool(name="trace.rebuild")
def trace_rebuild(tenant_id: str, run_id: str) -> dict[str, Any]:
    """One run's steps in stored sequence order. Personal data is masked and attributes are allowlisted."""
    return tools.trace(_s(), tenant_id, run_id)


if __name__ == "__main__":
    mcp.run()
