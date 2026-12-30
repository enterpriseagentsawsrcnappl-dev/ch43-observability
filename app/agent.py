"""Operator assistant: a plain function-calling loop over read-only observability tools.

The PRD has no workflow or approval gate, so this is a plain loop and not a LangGraph graph. The model only picks
the tool and its arguments. The tenant is passed in by the caller and is never taken from the question.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Callable

from app import tools
from app.llm import ChatModel, Route
from app.store import Store


class ObservabilityAgent:
    def __init__(self, store: Store, model: ChatModel) -> None:
        self._store = store
        self._model = model

    def ask(self, tenant_id: str, question: str, now: datetime | None = None) -> dict[str, Any]:
        steps = ["received question"]
        route = self._model.route(question)
        steps.append(f"routed to {route.tool}")
        result = self._dispatch(tenant_id, route, now)
        steps.append(f"{route.tool} returned")
        return {"answer": _describe(route, result), "tool": route.tool, "args": route.args, "steps": steps}

    def _dispatch(self, tenant_id: str, route: Route, now: datetime | None) -> dict[str, Any]:
        store, args = self._store, route.args
        handlers: dict[str, Callable[[], dict[str, Any]]] = {
            "metrics.summary": lambda: tools.summary(store, tenant_id, args["window"], now),
            "metrics.breakdown": lambda: tools.breakdown(store, tenant_id, args["window"], args["by"], now),
            "metrics.timeseries": lambda: tools.timeseries(store, tenant_id, args["window"], now),
            "trace.rebuild": lambda: tools.trace(store, tenant_id, args["run_id"]) if args.get("run_id") else _need_run_id(),
        }
        return handlers[route.tool]()


def _need_run_id() -> dict[str, Any]:
    raise tools.ObservabilityError(422, "run_id_required", "Name a run id such as run-0001 to rebuild its trace")


def _describe(route: Route, result: dict[str, Any]) -> str:
    if route.tool == "metrics.summary":
        p95 = result["latency_ms"]["p95"]
        return (f"{result['runs_total']} runs in the last {result['window']}. "
                f"Success rate {result['success_rate']}. Latency p95 {p95} ms. "
                f"Estimated cost ${result['estimated_cost_usd']}.")
    if route.tool == "metrics.breakdown":
        parts = [f"{row['label']} {row.get('runs', row.get('calls'))}" for row in result["rows"]]
        return f"Breakdown by {result['by']} over {result['window']}: " + ("; ".join(parts) or "no data") + "."
    if route.tool == "metrics.timeseries":
        total = sum(p["runs"] for p in result["points"])
        return f"{total} runs across {len(result['points'])} hourly points in {result['window']}."
    names = " -> ".join(step["name"] for step in result["steps"])
    return f"Run {result['run_id']} has {len(result['steps'])} steps in order: {names or 'no events recorded'}."
