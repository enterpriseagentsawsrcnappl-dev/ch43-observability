from datetime import datetime, timedelta, timezone

import pytest

from app import tools
from app.store import MemoryStore
from tests.unit.conftest import ANCHOR, TENANT


def _run(run_id: str = "run-a", **overrides) -> dict:
    run = {"run_id": run_id, "trace_id": f"trace-{run_id}", "agent_name": "support-triage", "model": "model-alpha",
           "status": "succeeded", "created_at": ANCHOR - timedelta(minutes=5), "latency_ms": 100.0,
           "prompt_tokens": 10, "completion_tokens": 5, "estimated_cost_usd": 0.001}
    run.update(overrides)
    return run


def _event(seq: int, event_type: str, offset_ms: float = 0.0, data: dict | None = None) -> dict:
    return {"seq": seq, "event_type": event_type, "occurred_at": ANCHOR + timedelta(milliseconds=offset_ms),
            "data": data or {}}


# ---------- masking and percentiles ----------

def test_mask_replaces_email_card_and_phone() -> None:
    text = "mail jane.doe@example.com card 4111 1111 1111 1111 phone +1 415 555 0199 on 2026-12-30"
    masked = tools.mask(text)
    assert "[email]" in masked and "[card]" in masked and "[phone]" in masked
    assert "jane.doe" not in masked and "4111" not in masked and "0199" not in masked
    assert "2026-12-30" in masked  # a date is not a phone number


def test_mask_value_walks_nested_structures_and_keeps_other_types() -> None:
    value = {"a": ["x@example.com", 3, None], "b": {"c": "+1 415 555 0199"}, 9: True}
    assert tools.mask_value(value) == {"a": ["[email]", 3, None], "b": {"c": "[phone]"}, "9": True}


def test_percentile_edge_cases() -> None:
    assert tools.percentile([], 50) is None
    assert tools.percentile([7.0], 95) == 7.0
    assert tools.percentile([1.0, 2.0], 100) == 2.0
    with pytest.raises(ValueError):
        tools.percentile([1.0], 101)


# ---------- ingestion ----------

def test_upsert_run_is_idempotent_and_rejects_different_content(store: MemoryStore) -> None:
    _, created = tools.upsert_run(store, TENANT, _run("run-x"))
    again, created_again = tools.upsert_run(store, TENANT, _run("run-x"))
    assert created is True and created_again is False
    assert again["agent_name"] == "support-triage"
    with pytest.raises(tools.ObservabilityError) as exc:
        tools.upsert_run(store, TENANT, _run("run-x", status="failed"))
    assert exc.value.status_code == 409


def test_upsert_run_stores_naive_timestamps_as_utc(store: MemoryStore) -> None:
    naive = datetime(2026, 12, 30, 11, 0)
    record, _ = tools.upsert_run(store, TENANT, _run("run-naive", created_at=naive))
    assert record["created_at"] == "2026-12-30T11:00:00+00:00"


def test_append_event_requires_owned_run_and_is_idempotent(store: MemoryStore) -> None:
    tools.upsert_run(store, TENANT, _run("run-e"))
    with pytest.raises(tools.ObservabilityError) as missing:
        tools.append_event(store, TENANT, "run-missing", _event(1, "run.started"))
    assert missing.value.status_code == 404
    with pytest.raises(tools.ObservabilityError) as other_tenant:
        tools.append_event(store, "tenant-else", "run-e", _event(1, "run.started"))
    assert other_tenant.value.status_code == 404

    _, created = tools.append_event(store, TENANT, "run-e", _event(1, "run.started"))
    _, replayed = tools.append_event(store, TENANT, "run-e", _event(1, "run.started"))
    assert created is True and replayed is False
    with pytest.raises(tools.ObservabilityError) as conflict:
        tools.append_event(store, TENANT, "run-e", _event(1, "run.failed"))
    assert conflict.value.status_code == 409


def test_append_event_masks_payload_before_storage(store: MemoryStore) -> None:
    tools.upsert_run(store, TENANT, _run("run-m"))
    record, _ = tools.append_event(store, TENANT, "run-m", _event(1, "approval.requested",
                                                                  data={"reason": "ask jane.doe@example.com"}))
    assert record["data"] == {"reason": "ask [email]"}


# ---------- summary ----------

def test_summary_counts_statuses_success_rate_and_totals(store: MemoryStore) -> None:
    view = tools.summary(store, TENANT, "24h", now=ANCHOR)
    assert view["runs_total"] == 24
    assert view["runs_by_status"]["waiting_approval"] >= 1
    finished = sum(view["runs_by_status"].get(s, 0) for s in ("succeeded", "failed", "cancelled"))
    assert view["success_rate"] == pytest.approx(view["runs_by_status"]["succeeded"] / finished, abs=1e-4)
    assert view["tool_calls"] == 24
    assert view["policy_denials"] == 3  # indexes 7, 15, 23 are denied in the seed
    assert view["waiting_approval"] == view["runs_by_status"]["waiting_approval"]
    assert view["prompt_tokens"] > 0 and view["estimated_cost_usd"] > 0


def test_summary_window_excludes_older_runs(store: MemoryStore) -> None:
    tools.upsert_run(store, TENANT, _run("run-old", created_at=ANCHOR - timedelta(days=2)))
    day = tools.summary(store, TENANT, "24h", now=ANCHOR)
    week = tools.summary(store, TENANT, "7d", now=ANCHOR)
    assert week["runs_total"] == day["runs_total"] + 1


def test_summary_without_finished_runs_has_no_success_rate(store: MemoryStore) -> None:
    empty = tools.summary(MemoryStore(), TENANT, "1h", now=ANCHOR)
    assert empty["runs_total"] == 0
    assert empty["success_rate"] is None
    assert empty["latency_ms"] == {"p50": None, "p95": None, "p99": None, "samples": 0}


def test_summary_rejects_unknown_window(store: MemoryStore) -> None:
    with pytest.raises(tools.ObservabilityError) as exc:
        tools.summary(store, TENANT, "30d", now=ANCHOR)
    assert exc.value.status_code == 422 and exc.value.code == "invalid_window"


def test_kpi_metrics_skip_missing_values_and_use_window_dimension() -> None:
    view = {"window": "1h", "runs_total": 0, "runs_by_status": {}, "success_rate": None,
            "latency_ms": {"p50": None, "p95": 12.5, "p99": None, "samples": 1}, "estimated_cost_usd": 0.0}
    kpis = tools.kpi_metrics(view)
    assert [k["name"] for k in kpis] == ["RunsTotal", "RunsFailed", "LatencyP95", "EstimatedCostUsd"]
    assert all(k["window"] == "1h" for k in kpis)


# ---------- breakdowns ----------

def test_breakdown_by_agent_has_rows_per_label(store: MemoryStore) -> None:
    out = tools.breakdown(store, TENANT, "24h", "agent", now=ANCHOR)
    labels = [row["label"] for row in out["rows"]]
    assert labels == sorted(labels)
    assert {"support-triage", "claims-intake", "ops-planner"} <= set(labels)
    assert sum(row["runs"] for row in out["rows"]) == 24


def test_breakdown_by_model_counts_completed_model_calls(store: MemoryStore) -> None:
    out = tools.breakdown(store, TENANT, "24h", "model", now=ANCHOR)
    assert {row["label"] for row in out["rows"]} == {"model-alpha", "model-beta"}
    assert sum(row["calls"] for row in out["rows"]) == 24
    assert all(row["tokens"] > 0 and row["latency_ms_p95"] is not None for row in out["rows"])


def test_breakdown_rejects_unknown_dimension(store: MemoryStore) -> None:
    with pytest.raises(tools.ObservabilityError) as exc:
        tools.breakdown(store, TENANT, "24h", "region", now=ANCHOR)
    assert exc.value.status_code == 422


def test_breakdown_agent_without_finished_runs_has_no_success_rate() -> None:
    store = MemoryStore()
    tools.upsert_run(store, TENANT, _run("run-r", status="running"))
    row = tools.breakdown(store, TENANT, "24h", "agent", now=ANCHOR)["rows"][0]
    assert row["success_rate"] is None and row["runs"] == 1


def test_breakdown_empty_model_label_becomes_unknown() -> None:
    store = MemoryStore()
    tools.upsert_run(store, TENANT, _run("run-u"))
    tools.append_event(store, TENANT, "run-u", _event(1, "model.call.completed", data={"latency_ms": 5.0}))
    row = tools.breakdown(store, TENANT, "24h", "model", now=ANCHOR)["rows"][0]
    assert row["label"] == "unknown"


# ---------- time series ----------

def test_timeseries_keeps_empty_hours_as_zero_points(store: MemoryStore) -> None:
    out = tools.timeseries(store, TENANT, "7d", now=ANCHOR)
    assert out["bucket"] == "1h"
    assert len(out["points"]) == 169  # 168 hours plus the boundary hour
    assert sum(p["runs"] for p in out["points"]) == 24
    failed = tools.summary(store, TENANT, "7d", now=ANCHOR)["runs_by_status"]["failed"]
    assert sum(p["failures"] for p in out["points"]) == failed


def test_timeseries_for_one_hour_window_has_buckets_in_order(store: MemoryStore) -> None:
    points = tools.timeseries(store, TENANT, "1h", now=ANCHOR)["points"]
    hours = [p["hour"] for p in points]
    assert hours == sorted(hours)
    assert all(p["hour"].endswith(":00:00+00:00") for p in points)


# ---------- trace ----------

def test_trace_unknown_or_foreign_run_is_not_found(store: MemoryStore) -> None:
    with pytest.raises(tools.ObservabilityError) as exc:
        tools.trace(store, TENANT, "run-nope")
    assert exc.value.status_code == 404
    with pytest.raises(tools.ObservabilityError):
        tools.trace(store, "tenant-else", "run-0001")


def test_trace_without_events_returns_no_steps() -> None:
    store = MemoryStore()
    tools.upsert_run(store, TENANT, _run("run-empty"))
    assert tools.trace(store, TENANT, "run-empty") == {"run_id": "run-empty", "trace_id": "trace-run-empty",
                                                       "steps": []}


def test_trace_pairs_tool_request_and_completion() -> None:
    store = MemoryStore()
    tools.upsert_run(store, TENANT, _run("run-t"))
    events = [
        _event(1, "run.started", 0),
        _event(2, "tool.call.requested", 40, {"tool": "search", "risk": "low"}),
        _event(3, "tool.call.completed", 100, {"tool": "search", "status": "succeeded", "duration_ms": 30.0}),
        _event(4, "tool.call.completed", 120, {"tool": "lookup", "status": "timeout"}),
    ]
    for event in events:
        tools.append_event(store, TENANT, "run-t", event)
    steps = tools.trace(store, TENANT, "run-t")["steps"]
    assert steps[1]["name"] == "tool:search" and steps[1]["start_ms"] == 40.0
    assert steps[2]["duration_ms"] == 60.0 and steps[2]["status"] == "ok"
    # No matching request for "lookup": the reported duration is used, and an unknown status is an error.
    assert steps[3]["duration_ms"] == 0.0 and steps[3]["status"] == "error"


@pytest.mark.parametrize(("event_type", "data", "expected"), [
    ("run.failed", {}, "error"),
    ("tool.call.completed", {"tool": "t", "status": "denied"}, "denied"),
    ("tool.call.completed", {"tool": "t", "status": "approval_required"}, "denied"),
    ("policy.decision", {"decision": "deny"}, "denied"),
    ("policy.decision", {"decision": "allow"}, "ok"),
])
def test_trace_status_mapping(event_type: str, data: dict, expected: str) -> None:
    store = MemoryStore()
    tools.upsert_run(store, TENANT, _run("run-s"))
    tools.append_event(store, TENANT, "run-s", _event(1, event_type, data=data))
    assert tools.trace(store, TENANT, "run-s")["steps"][0]["status"] == expected


def test_trace_attributes_are_allowlisted_and_masked() -> None:
    store = MemoryStore()
    tools.upsert_run(store, TENANT, _run("run-a2"))
    tools.append_event(store, TENANT, "run-a2", _event(1, "model.call.completed", data={
        "model": "model-alpha", "latency_ms": 12.0, "output": "secret text", "customer_email": "a@example.com",
        "reason": "call +1 415 555 0199"}))
    step = tools.trace(store, TENANT, "run-a2")["steps"][0]
    assert step["name"] == "model:model-alpha" and step["duration_ms"] == 12.0
    assert step["attributes"] == {"model": "model-alpha", "latency_ms": 12.0, "reason": "call [phone]"}
    assert step["kind"] == "model"


def test_trace_step_names_for_unlabelled_events() -> None:
    store = MemoryStore()
    tools.upsert_run(store, TENANT, _run("run-n"))
    tools.append_event(store, TENANT, "run-n", _event(1, "agent.step"))
    tools.append_event(store, TENANT, "run-n", _event(2, "model.call.completed"))
    tools.append_event(store, TENANT, "run-n", _event(3, "tool.call.requested"))
    names = [s["name"] for s in tools.trace(store, TENANT, "run-n")["steps"]]
    assert names == ["step:?", "model:?", "tool:unknown"]
