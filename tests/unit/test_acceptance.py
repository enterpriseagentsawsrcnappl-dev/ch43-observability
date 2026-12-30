"""One test per PRD acceptance criterion that can run offline (PRD-CH43-OBSERVABILITY section 8)."""

import re
import statistics
import time
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app import main, tools
from app.config import get_settings
from app.store import MemoryStore
from tests.unit.conftest import ANCHOR, TENANT

# Fixed test dataset: 20 run latencies in milliseconds.
REFERENCE_LATENCIES = [120.0, 95.0, 310.0, 180.0, 240.0, 75.0, 410.0, 130.0, 260.0, 150.0,
                       205.0, 99.0, 333.0, 180.0, 226.0, 142.0, 88.0, 500.0, 197.0, 271.0]
# Reference values from statistics.quantiles(method="inclusive"), which interpolates like percentile_cont.
EXPECTED_P50 = 188.5
EXPECTED_P95 = 414.5


def _run(i: int, latency: float, status: str = "succeeded", agent: str = "support-triage",
         model: str = "model-alpha") -> dict:
    return {"run_id": f"run-r{i:04d}", "trace_id": f"trace-r{i:04d}", "agent_name": agent, "model": model,
            "status": status, "created_at": ANCHOR - timedelta(minutes=1), "latency_ms": latency}


def test_latency_percentiles_match_reference_calculation() -> None:
    store = MemoryStore()  # empty store: the seeded demo runs must not join the reference dataset
    for i, latency in enumerate(REFERENCE_LATENCIES):
        tools.upsert_run(store, TENANT, _run(i, latency))
    view = tools.summary(store, TENANT, "24h", now=ANCHOR)

    reference = statistics.quantiles(REFERENCE_LATENCIES, n=100, method="inclusive")
    assert view["latency_ms"]["p50"] == pytest.approx(reference[49]) == pytest.approx(EXPECTED_P50)
    assert view["latency_ms"]["p95"] == pytest.approx(reference[94]) == pytest.approx(EXPECTED_P95)
    assert view["latency_ms"]["p99"] == pytest.approx(reference[98], abs=0.01)
    assert view["latency_ms"]["samples"] == len(REFERENCE_LATENCIES)


def test_percentile_hand_checked_small_case() -> None:
    # Ranks: p50 sits halfway between 20 and 30; p95 is 85 percent of the way from 30 to 40.
    assert tools.percentile([10.0, 20.0, 30.0, 40.0], 50) == pytest.approx(25.0)
    assert tools.percentile([10.0, 20.0, 30.0, 40.0], 95) == pytest.approx(38.5)


def test_rebuilt_trace_reproduces_stored_step_order(store: MemoryStore) -> None:
    run_id = "run-order"
    tools.upsert_run(store, TENANT, _run(900, 100.0) | {"run_id": run_id})
    names = ["run.started", "agent.step", "policy.decision", "tool.call.requested", "tool.call.completed",
             "model.call.completed", "run.succeeded"]
    events = [
        {"seq": seq, "event_type": name, "occurred_at": ANCHOR + timedelta(milliseconds=seq * 10), "data": {}}
        for seq, name in enumerate(names, start=1)
    ]
    # Write the events in reverse, as a backfill might, so the store order is not the step order.
    for event in reversed(events):
        tools.append_event(store, TENANT, run_id, event)

    steps = tools.trace(store, TENANT, run_id)["steps"]
    assert [s["seq"] for s in steps] == [1, 2, 3, 4, 5, 6, 7]
    assert [s["event_type"] for s in steps] == names


def test_no_personal_data_in_metric_labels(store: MemoryStore) -> None:
    personal_agent = "Jane Doe <jane.doe@example.com>"
    personal_model = "model-gamma call +1 415 555 0199"
    tools.upsert_run(store, TENANT, _run(1, 150.0, agent=personal_agent, model=personal_model))
    tools.append_event(store, TENANT, "run-r0001", {
        "seq": 1, "event_type": "model.call.completed", "occurred_at": ANCHOR,
        "data": {"model": personal_model, "latency_ms": 90.0, "prompt_tokens": 1, "completion_tokens": 1,
                 "estimated_cost_usd": 0.0, "output": "Card 4111 1111 1111 1111 for jane.doe@example.com"},
    })

    pattern = re.compile(r"@|\+?\d{9,}|\d{4}[ -]?\d{4}")
    by_agent = tools.breakdown(store, TENANT, "24h", "agent", now=ANCHOR)["rows"]
    by_model = tools.breakdown(store, TENANT, "24h", "model", now=ANCHOR)["rows"]
    assert by_agent and by_model
    for row in by_agent + by_model:
        assert not pattern.search(row["label"]), row["label"]
    assert "[email]" in by_agent[0]["label"]

    # KPI dimensions for CloudWatch are the window only.
    kpis = tools.kpi_metrics(tools.summary(store, TENANT, "24h", now=ANCHOR))
    assert {k["window"] for k in kpis} == {"24h"}

    # Trace attributes drop the raw output and mask what remains.
    trace_steps = tools.trace(store, TENANT, "run-r0001")["steps"]
    attributes = trace_steps[0]["attributes"]
    assert "output" not in attributes
    assert not pattern.search(str(attributes))


def test_summary_endpoint_within_latency_budget() -> None:
    # 2,000 runs with six events each, in their own tenant: the test dataset for the budget check.
    budget_tenant = "tenant-budget"
    with TestClient(main.app) as client:
        store = main._state["store"]
        now = tools.utc_now()
        for i in range(2000):
            run = _run(i, 100.0 + (i * 37) % 400)
            run["created_at"] = now - timedelta(seconds=i * 30)
            tools.upsert_run(store, budget_tenant, run)
            for seq in range(1, 7):
                tools.append_event(store, budget_tenant, run["run_id"], {
                    "seq": seq, "event_type": "tool.call.requested" if seq % 2 else "run.started",
                    "occurred_at": run["created_at"], "data": {"tool": "search"}})
        headers = {"X-Tenant-Id": budget_tenant}
        started = time.perf_counter()
        response = client.get("/v1/metrics/summary", params={"window": "24h"}, headers=headers)
        elapsed_ms = (time.perf_counter() - started) * 1000
    assert response.status_code == 200
    assert response.json()["runs_total"] == 2000
    assert elapsed_ms < get_settings().summary_budget_ms
