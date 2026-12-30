"""Plain-Python tools: masking, run and event ingestion, metric views and run traces.

Every function takes the store and a tenant id, so all reads and writes are tenant-scoped. The API takes the
tenant from the X-Tenant-Id gateway header; the MCP server takes it as a verified argument. Neither comes from
free text. Percentiles use linear interpolation between closest ranks, the same definition as PostgreSQL
percentile_cont, so the numbers can be checked with SQL as well as with the reference test.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Any

from app.store import Store


class ObservabilityError(Exception):
    """An error with an HTTP-style status and the {code, message} envelope used by the API."""

    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


WINDOWS: dict[str, timedelta] = {"1h": timedelta(hours=1), "24h": timedelta(hours=24), "7d": timedelta(days=7)}
FINISHED_STATUSES = ("succeeded", "failed", "cancelled")
# Only these keys may appear in trace attributes. Prompts, outputs and free-form payloads are dropped.
ATTRIBUTE_ALLOWLIST = frozenset({
    "tool", "risk", "tool_status", "status", "decision", "model", "step", "reason",
    "latency_ms", "duration_ms", "prompt_tokens", "completion_tokens",
})
KIND_BY_EVENT = {
    "run.started": "run", "agent.step": "run", "memory.recalled": "memory", "memory.write": "memory",
    "knowledge.retrieved": "knowledge", "model.call.completed": "model", "policy.decision": "policy",
    "tool.call.requested": "tool", "tool.call.completed": "tool", "approval.requested": "approval",
    "approval.decided": "approval", "run.waiting_approval": "approval",
    "run.succeeded": "run", "run.failed": "run", "run.cancelled": "run",
}

_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_CARD = re.compile(r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)")
_PHONE = re.compile(r"(?<![\w+])\+?\d(?:[\s().-]?\d){9,}(?!\w)")


# ---------- masking and statistics ----------

def mask(text: str) -> str:
    """Replace e-mail addresses, card-like and phone-like numbers with placeholders."""
    text = _EMAIL.sub("[email]", text)
    text = _CARD.sub("[card]", text)
    return _PHONE.sub("[phone]", text)


def mask_value(value: Any) -> Any:
    if isinstance(value, str):
        return mask(value)
    if isinstance(value, dict):
        return {str(k): mask_value(v) for k, v in value.items()}
    if isinstance(value, list):
        return [mask_value(v) for v in value]
    return value


def percentile(values: list[float], pct: float) -> float | None:
    """Percentile by linear interpolation between closest ranks (PERCENTILE.INC, percentile_cont)."""
    if not 0 <= pct <= 100:
        raise ValueError("pct must be between 0 and 100")
    if not values:
        return None
    ordered = sorted(values)
    rank = (len(ordered) - 1) * pct / 100
    lo, hi = math.floor(rank), math.ceil(rank)
    return ordered[lo] + (ordered[hi] - ordered[lo]) * (rank - lo)


def _r(value: float | None, places: int = 2) -> float | None:
    return None if value is None else round(value, places)


# ---------- time and scope helpers ----------

def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _ts(value: datetime | str) -> datetime:
    ts = value if isinstance(value, datetime) else datetime.fromisoformat(value)
    return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)


def _iso(value: datetime | str) -> str:
    return _ts(value).isoformat()


def _window(window: str, now: datetime) -> tuple[datetime, datetime]:
    if window not in WINDOWS:
        raise ObservabilityError(422, "invalid_window", "window must be one of 1h, 24h, 7d")
    return now - WINDOWS[window], now


def _in_window(stamp: str, start: datetime, end: datetime) -> bool:
    return start < _ts(stamp) <= end


def _runs(store: Store, tenant_id: str) -> list[dict[str, Any]]:
    return [r for r in store.list("run") if r["tenant_id"] == tenant_id]


def _events(store: Store, tenant_id: str) -> list[dict[str, Any]]:
    return [e for e in store.list("event") if e["tenant_id"] == tenant_id]


def _owned_run(store: Store, tenant_id: str, run_id: str) -> dict[str, Any]:
    run = store.get("run", run_id)
    if run is None or run["tenant_id"] != tenant_id:
        raise ObservabilityError(404, "not_found", "run not found")
    return run


# ---------- ingestion (idempotent writes) ----------

def _comparable(record: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in record.items() if k != "id"}


def _insert_once(store: Store, kind: str, record_id: str, record: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    """Insert a record. An identical replay returns the stored record; different content is a conflict."""
    existing = store.get(kind, record_id)
    if existing is None:
        if store.insert_if_absent(kind, record_id, record):
            return {**record, "id": record_id}, True
        existing = store.get(kind, record_id)
    if existing is None or _comparable(existing) != _comparable(record):
        raise ObservabilityError(409, "conflict", f"{kind} {record_id} already exists with different content")
    return existing, False


def upsert_run(store: Store, tenant_id: str, run: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    record = {
        "tenant_id": tenant_id,
        "trace_id": run["trace_id"],
        "agent_name": mask(run["agent_name"]),
        "model": mask(run["model"]),
        "status": run["status"],
        "created_at": _iso(run["created_at"]),
        "latency_ms": run.get("latency_ms"),
        "prompt_tokens": run.get("prompt_tokens", 0),
        "completion_tokens": run.get("completion_tokens", 0),
        "estimated_cost_usd": run.get("estimated_cost_usd", 0.0),
    }
    return _insert_once(store, "run", run["run_id"], record)


def append_event(store: Store, tenant_id: str, run_id: str, event: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    _owned_run(store, tenant_id, run_id)
    record_id = f"{run_id}:{event['seq']}"
    record = {
        "tenant_id": tenant_id,
        "run_id": run_id,
        "seq": event["seq"],
        "event_type": event["event_type"],
        "occurred_at": _iso(event["occurred_at"]),
        "data": mask_value(event.get("data") or {}),
    }
    return _insert_once(store, "event", record_id, record)


# ---------- metric views ----------

def summary(store: Store, tenant_id: str, window: str, now: datetime | None = None) -> dict[str, Any]:
    now = now or utc_now()
    start, end = _window(window, now)
    runs = [r for r in _runs(store, tenant_id) if _in_window(r["created_at"], start, end)]
    events = [e for e in _events(store, tenant_id) if _in_window(e["occurred_at"], start, end)]
    statuses = Counter(r["status"] for r in runs)
    finished = sum(statuses[s] for s in FINISHED_STATUSES)
    latencies = [float(r["latency_ms"]) for r in runs if r.get("latency_ms") is not None]
    return {
        "window": window,
        "runs_total": len(runs),
        "runs_by_status": {s: statuses[s] for s in sorted(statuses)},
        "success_rate": round(statuses["succeeded"] / finished, 4) if finished else None,
        "latency_ms": {
            "p50": _r(percentile(latencies, 50)),
            "p95": _r(percentile(latencies, 95)),
            "p99": _r(percentile(latencies, 99)),
            "samples": len(latencies),
        },
        "prompt_tokens": sum(int(r.get("prompt_tokens", 0)) for r in runs),
        "completion_tokens": sum(int(r.get("completion_tokens", 0)) for r in runs),
        "estimated_cost_usd": round(sum(float(r.get("estimated_cost_usd", 0.0)) for r in runs), 6),
        "tool_calls": sum(1 for e in events if e["event_type"] == "tool.call.requested"),
        "policy_denials": sum(
            1 for e in events if e["event_type"] == "policy.decision" and e["data"].get("decision") == "deny"
        ),
        "waiting_approval": statuses["waiting_approval"],
    }


def _label(value: Any) -> str:
    return mask(str(value)) if value not in (None, "") else "unknown"


def breakdown(store: Store, tenant_id: str, window: str, by: str, now: datetime | None = None) -> dict[str, Any]:
    if by not in ("agent", "model"):
        raise ObservabilityError(422, "invalid_breakdown", "by must be agent or model")
    now = now or utc_now()
    start, end = _window(window, now)
    rows: list[dict[str, Any]] = []
    if by == "agent":
        groups: dict[str, list[dict[str, Any]]] = {}
        for run in _runs(store, tenant_id):
            if _in_window(run["created_at"], start, end):
                groups.setdefault(_label(run["agent_name"]), []).append(run)
        for label in sorted(groups):
            runs = groups[label]
            finished = [r["status"] for r in runs if r["status"] in FINISHED_STATUSES]
            succeeded = sum(1 for s in finished if s == "succeeded")
            latencies = [float(r["latency_ms"]) for r in runs if r.get("latency_ms") is not None]
            rows.append({
                "label": label,
                "runs": len(runs),
                "success_rate": round(succeeded / len(finished), 4) if finished else None,
                "latency_ms_p95": _r(percentile(latencies, 95)),
                "estimated_cost_usd": round(sum(float(r.get("estimated_cost_usd", 0.0)) for r in runs), 6),
            })
    else:
        calls: dict[str, list[dict[str, Any]]] = {}
        for event in _events(store, tenant_id):
            if event["event_type"] == "model.call.completed" and _in_window(event["occurred_at"], start, end):
                calls.setdefault(_label(event["data"].get("model")), []).append(event)
        for label in sorted(calls):
            group = calls[label]
            latencies = [float(e["data"].get("latency_ms", 0.0)) for e in group]
            rows.append({
                "label": label,
                "calls": len(group),
                "tokens": sum(int(e["data"].get("prompt_tokens", 0)) + int(e["data"].get("completion_tokens", 0))
                              for e in group),
                "latency_ms_p95": _r(percentile(latencies, 95)),
                "estimated_cost_usd": round(sum(float(e["data"].get("estimated_cost_usd", 0.0)) for e in group), 6),
            })
    return {"window": window, "by": by, "rows": rows}


def timeseries(store: Store, tenant_id: str, window: str, now: datetime | None = None) -> dict[str, Any]:
    """Hourly run and failure counts across the window. Empty hours are kept as zeros for charts."""
    now = now or utc_now()
    start, end = _window(window, now)

    def hour(ts: datetime) -> datetime:
        return ts.replace(minute=0, second=0, microsecond=0)

    points: dict[datetime, dict[str, Any]] = {}
    cursor = hour(start)
    while cursor <= end:
        points[cursor] = {"hour": cursor.isoformat(), "runs": 0, "failures": 0}
        cursor += timedelta(hours=1)
    for run in _runs(store, tenant_id):
        ts = _ts(run["created_at"])
        if start < ts <= end and hour(ts) in points:
            point = points[hour(ts)]
            point["runs"] += 1
            point["failures"] += 1 if run["status"] == "failed" else 0
    return {"window": window, "bucket": "1h", "points": list(points.values())}


def kpi_metrics(view: dict[str, Any]) -> list[dict[str, Any]]:
    """KPI values for a metrics sink. The only dimension is the window: no tenant, agent or model names."""
    candidates = [
        ("RunsTotal", view["runs_total"], "Count"),
        ("RunsFailed", view["runs_by_status"].get("failed", 0), "Count"),
        ("SuccessRate", view["success_rate"], "None"),
        ("LatencyP50", view["latency_ms"]["p50"], "Milliseconds"),
        ("LatencyP95", view["latency_ms"]["p95"], "Milliseconds"),
        ("EstimatedCostUsd", view["estimated_cost_usd"], "None"),
    ]
    return [
        {"name": name, "value": value, "unit": unit, "window": view["window"]}
        for name, value, unit in candidates if value is not None
    ]


# ---------- run trace ----------

def _step_name(event_type: str, data: dict[str, Any]) -> str:
    if event_type == "agent.step":
        return f"step:{data.get('step', '?')}"
    if event_type == "model.call.completed":
        return f"model:{data.get('model', '?')}"
    if event_type.startswith("tool.call."):
        return f"tool:{data.get('tool', 'unknown')}"
    return event_type


def _status(event_type: str, data: dict[str, Any]) -> str:
    if event_type == "run.failed":
        return "error"
    if event_type == "tool.call.completed":
        return {"succeeded": "ok", "denied": "denied", "approval_required": "denied"}.get(data.get("status"), "error")
    if event_type == "policy.decision" and data.get("decision") == "deny":
        return "denied"
    return "ok"


def trace(store: Store, tenant_id: str, run_id: str) -> dict[str, Any]:
    """Rebuild one run's steps in stored sequence order, with offsets from the first event."""
    run = _owned_run(store, tenant_id, run_id)
    events = sorted((e for e in _events(store, tenant_id) if e["run_id"] == run_id), key=lambda e: e["seq"])
    if not events:
        return {"run_id": run_id, "trace_id": run["trace_id"], "steps": []}
    origin = _ts(events[0]["occurred_at"])
    steps: list[dict[str, Any]] = []
    requested: dict[str, float] = {}
    for ev in events:
        etype, data = ev["event_type"], ev["data"]
        offset = (_ts(ev["occurred_at"]) - origin).total_seconds() * 1000
        duration = float(data.get("latency_ms", 0.0)) if etype == "model.call.completed" else 0.0
        if etype == "tool.call.requested":
            requested[data.get("tool", "unknown")] = offset
        if etype == "tool.call.completed":
            began = requested.pop(data.get("tool", "unknown"), None)
            duration = offset - began if began is not None else float(data.get("duration_ms", 0.0))
        steps.append({
            "seq": ev["seq"],
            "name": _step_name(etype, data),
            "kind": KIND_BY_EVENT.get(etype, "run"),
            "event_type": etype,
            "start_ms": _r(offset),
            "duration_ms": _r(duration),
            "status": _status(etype, data),
            "attributes": {k: mask_value(v) for k, v in data.items() if k in ATTRIBUTE_ALLOWLIST},
        })
    return {"run_id": run_id, "trace_id": run["trace_id"], "steps": steps}
