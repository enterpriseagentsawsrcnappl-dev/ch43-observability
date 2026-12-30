"""Synthetic demo data only. Agent names, model names, tenants and e-mail addresses are invented."""

from __future__ import annotations

from datetime import datetime, timedelta

from app import tools
from app.store import Store

TENANT_ID = "tenant-demo"
OTHER_TENANT_ID = "tenant-other"
AGENTS = ("support-triage", "claims-intake", "ops-planner")
MODELS = ("model-alpha", "model-beta")
RUN_COUNT = 24


def _status(index: int) -> str:
    if index % 11 == 10:
        return "waiting_approval"
    if index % 6 == 5:
        return "failed"
    if index % 9 == 8:
        return "cancelled"
    return "succeeded"


def _events_for(index: int, model: str, status: str, latency: float) -> list[tuple[str, dict]]:
    denied = index % 8 == 7
    terminal = {
        "succeeded": ("run.succeeded", {}),
        "failed": ("run.failed", {"reason": "upstream timeout"}),
        "cancelled": ("run.cancelled", {}),
        "waiting_approval": ("run.waiting_approval", {"reason": "Confirm with jane.doe@example.com"}),
    }[status]
    steps: list[tuple[str, dict]] = [
        ("run.started", {}),
        ("agent.step", {"step": 1}),
        ("policy.decision", {"decision": "deny" if denied else "allow", "reason": "policy-check"}),
        ("tool.call.requested", {"tool": "knowledge.search", "risk": "low"}),
        ("tool.call.completed", {"tool": "knowledge.search", "status": "denied" if denied else "succeeded",
                                 "duration_ms": 35.0}),
        ("model.call.completed", {"model": model, "latency_ms": round(latency * 0.8, 2),
                                  "prompt_tokens": 200 + 11 * index, "completion_tokens": 80 + 5 * index,
                                  "estimated_cost_usd": round((280 + 16 * index) * 0.000002, 6)}),
        terminal,
    ]
    return steps


def _seed_run(store: Store, tenant_id: str, run_id: str, agent: str, model: str, status: str,
              started: datetime, latency: float, index: int) -> None:
    run = {
        "run_id": run_id,
        "trace_id": f"trace-{run_id}",
        "agent_name": agent,
        "model": model,
        "status": status,
        "created_at": started,
        "latency_ms": latency,
        "prompt_tokens": 200 + 11 * index,
        "completion_tokens": 80 + 5 * index,
        "estimated_cost_usd": round((280 + 16 * index) * 0.000002, 6),
    }
    tools.upsert_run(store, tenant_id, run)
    clock = started
    for seq, (event_type, data) in enumerate(_events_for(index, model, status, latency), start=1):
        tools.append_event(store, tenant_id, run_id, {"seq": seq, "event_type": event_type,
                                                      "occurred_at": clock, "data": data})
        clock += timedelta(milliseconds=latency * 0.8 if event_type == "model.call.completed" else 25)


def seed(store: Store, anchor: datetime | None = None) -> int:
    """Load the demo tenant (24 runs, spread over the last few hours) and one run for a second tenant.

    Does nothing when the store already holds runs, so restarts against PostgreSQL do not duplicate data.
    """
    if store.list("run"):
        return 0
    anchor = anchor or tools.utc_now()
    for index in range(RUN_COUNT):
        run_id = f"run-{index + 1:04d}"
        started = anchor - timedelta(minutes=7 * index + 3)
        latency = float(120 + (index * 37) % 300 + (index % 4) * 15)
        _seed_run(store, TENANT_ID, run_id, AGENTS[index % len(AGENTS)], MODELS[index % len(MODELS)],
                  _status(index), started, latency, index)
    _seed_run(store, OTHER_TENANT_ID, "run-9001", "other-agent", MODELS[0], "succeeded",
              anchor - timedelta(minutes=5), 150.0, 0)
    return RUN_COUNT
