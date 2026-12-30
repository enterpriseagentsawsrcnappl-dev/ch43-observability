from fastapi.testclient import TestClient

from app import main, tools
from tests.unit.conftest import TENANT

HEADERS = {"X-Tenant-Id": TENANT}


def _run_body(run_id: str = "run-api-1", **overrides) -> dict:
    body = {"run_id": run_id, "trace_id": f"trace-{run_id}", "agent_name": "support-triage",
            "model": "model-alpha", "status": "succeeded", "created_at": "2026-12-30T11:55:00Z",
            "latency_ms": 180.0, "prompt_tokens": 20, "completion_tokens": 9, "estimated_cost_usd": 0.0002}
    body.update(overrides)
    return body


def _event_body(seq: int = 1, event_type: str = "run.started", **overrides) -> dict:
    body = {"seq": seq, "event_type": event_type, "occurred_at": "2026-12-30T11:55:00Z", "data": {}}
    body.update(overrides)
    return body


class _FailingSink:
    name = "broken"

    def publish(self, metrics: list[dict]) -> int:
        raise ConnectionError("network down")


def test_health_endpoints_report_model_store_and_sink() -> None:
    with TestClient(main.app) as client:
        assert client.get("/health/live").json() == {"status": "ok"}
        ready = client.get("/health/ready").json()
        assert ready["store"] == "memory" and ready["metrics_sink"] == "none" and ready["model"] == "offline"


def test_openapi_documents_every_route_with_tags_and_summary() -> None:
    with TestClient(main.app) as client:
        assert client.get("/docs").status_code == 200
        spec = client.get("/openapi.json").json()
    operations = [op for methods in spec["paths"].values() for op in methods.values()]
    assert len(operations) == 11  # health (2), runs and events (4), metrics (4), agent (1)
    for op in operations:
        assert op["summary"] and op["tags"], op
    assert "/v1/metrics/summary" in spec["paths"] and "/v1/runs/{run_id}/trace" in spec["paths"]


def test_missing_tenant_header_is_unauthenticated_envelope() -> None:
    with TestClient(main.app) as client:
        response = client.get("/v1/metrics/summary")
    assert response.status_code == 401
    assert response.json()["code"] == "unauthenticated"


def test_invalid_window_uses_validation_envelope() -> None:
    with TestClient(main.app) as client:
        response = client.get("/v1/metrics/summary", params={"window": "30d"}, headers=HEADERS)
    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"
    assert "window" in response.json()["message"]


def test_create_run_is_created_then_replayed_then_conflicts() -> None:
    with TestClient(main.app) as client:
        first = client.post("/v1/runs", json=_run_body("run-api-2"), headers=HEADERS)
        replay = client.post("/v1/runs", json=_run_body("run-api-2"), headers=HEADERS)
        conflict = client.post("/v1/runs", json=_run_body("run-api-2", status="failed"), headers=HEADERS)
    assert first.status_code == 201
    assert replay.status_code == 200
    assert conflict.status_code == 409 and conflict.json()["code"] == "conflict"
    assert first.json()["run_id"] == "run-api-2"


def test_create_run_rejects_bad_body() -> None:
    with TestClient(main.app) as client:
        response = client.post("/v1/runs", json=_run_body("bad id", status="unknown"), headers=HEADERS)
    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"


def test_list_runs_returns_tenant_runs_newest_first() -> None:
    with TestClient(main.app) as client:
        client.post("/v1/runs", json=_run_body("run-api-3", created_at="2026-12-30T10:00:00Z"), headers=HEADERS)
        client.post("/v1/runs", json=_run_body("run-api-4", created_at="2026-12-30T11:00:00Z"), headers=HEADERS)
        runs = client.get("/v1/runs", headers=HEADERS).json()
    ids = [r["run_id"] for r in runs]
    assert ids.index("run-api-4") < ids.index("run-api-3")
    assert all(r["run_id"] != "run-9001" for r in runs)


def test_append_event_statuses_and_unknown_run() -> None:
    with TestClient(main.app) as client:
        client.post("/v1/runs", json=_run_body("run-api-5"), headers=HEADERS)
        created = client.post("/v1/runs/run-api-5/events", json=_event_body(1), headers=HEADERS)
        replay = client.post("/v1/runs/run-api-5/events", json=_event_body(1), headers=HEADERS)
        conflict = client.post("/v1/runs/run-api-5/events", json=_event_body(1, "run.failed"), headers=HEADERS)
        missing = client.post("/v1/runs/run-nope/events", json=_event_body(1), headers=HEADERS)
    assert created.status_code == 201 and replay.status_code == 200
    assert conflict.status_code == 409
    assert missing.status_code == 404 and missing.json()["code"] == "not_found"


def test_trace_endpoint_returns_steps_and_hides_other_tenants() -> None:
    with TestClient(main.app) as client:
        trace = client.get("/v1/runs/run-0001/trace", headers=HEADERS)
        foreign = client.get("/v1/runs/run-9001/trace", headers=HEADERS)
    assert trace.status_code == 200
    body = trace.json()
    assert [s["seq"] for s in body["steps"]] == sorted(s["seq"] for s in body["steps"])
    assert body["steps"][0]["name"] == "run.started"
    assert foreign.status_code == 404


def test_metric_endpoints_return_views() -> None:
    with TestClient(main.app) as client:
        summary = client.get("/v1/metrics/summary", params={"window": "7d"}, headers=HEADERS).json()
        by_agent = client.get("/v1/metrics/breakdown", headers=HEADERS).json()
        by_model = client.get("/v1/metrics/breakdown", params={"by": "model"}, headers=HEADERS).json()
        series = client.get("/v1/metrics/timeseries", params={"window": "1h"}, headers=HEADERS).json()
        bad_by = client.get("/v1/metrics/breakdown", params={"by": "region"}, headers=HEADERS)
    assert summary["runs_total"] == 24 and summary["window"] == "7d"
    assert summary["latency_ms"]["samples"] == 24
    assert by_agent["by"] == "agent" and by_model["by"] == "model"
    assert series["bucket"] == "1h" and series["points"]
    assert bad_by.status_code == 422


def test_publish_with_no_sink_reports_zero_published() -> None:
    with TestClient(main.app) as client:
        response = client.post("/v1/metrics/publish", params={"window": "24h"}, headers=HEADERS)
    assert response.status_code == 200
    assert response.json() == {"sink": "none", "window": "24h", "published": 0}


def test_publish_with_recording_sink_sends_kpis() -> None:
    class Recording:
        name = "recording"
        sent: list[dict] = []

        def publish(self, metrics: list[dict]) -> int:
            self.sent.extend(metrics)
            return len(metrics)

    sink = Recording()
    with TestClient(main.app) as client:
        main._state["sink"] = sink
        response = client.post("/v1/metrics/publish", headers=HEADERS)
    assert response.json()["published"] == len(sink.sent) > 0
    assert {m["name"] for m in sink.sent} >= {"RunsTotal", "LatencyP95"}


def test_publish_sink_failure_is_reported_not_success() -> None:
    with TestClient(main.app) as client:
        main._state["sink"] = _FailingSink()
        response = client.post("/v1/metrics/publish", headers=HEADERS)
    assert response.status_code == 502
    assert response.json() == {"code": "sink_error", "message": "metrics sink unavailable"}


def test_ask_endpoint_answers_and_rejects_a_trace_without_run_id() -> None:
    with TestClient(main.app) as client:
        ok = client.post("/v1/agent/ask", json={"question": "p95 latency today"}, headers=HEADERS)
        no_id = client.post("/v1/agent/ask", json={"question": "trace it"}, headers=HEADERS)
        empty = client.post("/v1/agent/ask", json={"question": ""}, headers=HEADERS)
    assert ok.status_code == 200 and ok.json()["tool"] == "metrics.summary"
    assert no_id.status_code == 422 and no_id.json()["code"] == "run_id_required"
    assert empty.status_code == 422


def test_responses_carry_a_request_latency_header_without_tenant_data() -> None:
    with TestClient(main.app) as client:
        response = client.get("/v1/metrics/summary", headers=HEADERS)
    assert float(response.headers["X-Request-Latency-Ms"]) >= 0
    assert TENANT not in str(response.headers)


def test_error_carries_status_code_and_envelope_fields() -> None:
    err = tools.ObservabilityError(404, "not_found", "run not found")
    assert (err.status_code, err.code, err.message) == (404, "not_found", "run not found")
