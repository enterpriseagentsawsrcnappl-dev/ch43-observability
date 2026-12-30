import asyncio

from app import mcp_server
from app.seed import TENANT_ID
from app.store import MemoryStore


def _tool_names() -> set[str]:
    return {t.name for t in asyncio.run(mcp_server.mcp.list_tools())}


def test_mcp_server_exposes_the_four_read_tools() -> None:
    assert _tool_names() == {"metrics.summary", "metrics.breakdown", "metrics.timeseries", "trace.rebuild"}


def test_mcp_summary_and_trace_use_the_bound_store() -> None:
    from app.seed import seed

    store = MemoryStore()
    seed(store)  # real clock, see the breakdown test below
    mcp_server.bind_store(store)
    summary = asyncio.run(mcp_server.mcp.call_tool("metrics.summary", {"tenant_id": TENANT_ID, "window": "7d"}))
    assert "runs_total" in str(summary) and '"runs_total": 24' in str(summary)
    trace = asyncio.run(mcp_server.mcp.call_tool("trace.rebuild", {"tenant_id": TENANT_ID, "run_id": "run-0002"}))
    assert "run.started" in str(trace)


def test_mcp_breakdown_and_timeseries_are_callable() -> None:
    from app.seed import seed

    store = MemoryStore()
    seed(store)  # anchored to the real clock, because the MCP tools read the real clock
    mcp_server.bind_store(store)
    by_model = asyncio.run(mcp_server.mcp.call_tool(
        "metrics.breakdown", {"tenant_id": TENANT_ID, "by": "model", "window": "24h"}))
    series = asyncio.run(mcp_server.mcp.call_tool(
        "metrics.timeseries", {"tenant_id": TENANT_ID, "window": "1h"}))
    assert "model-alpha" in str(by_model)
    assert "points" in str(series)


def test_mcp_store_falls_back_to_build_store_when_unbound() -> None:
    mcp_server._store = None
    store = mcp_server._s()
    assert isinstance(store, MemoryStore)
    mcp_server.bind_store(store)
