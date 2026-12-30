from datetime import datetime, timezone

from app.aws import CloudWatchSink, NullSink, build_sink
from app.config import Settings, get_settings
from app.seed import OTHER_TENANT_ID, TENANT_ID, seed
from app.store import MemoryStore, build_store
from tests.unit.conftest import ANCHOR


def test_memory_store_put_get_list_and_insert_if_absent() -> None:
    store = MemoryStore()
    stored = store.put("run", {"id": "a", "value": 1})
    assert stored == {"id": "a", "value": 1}
    assert store.get("run", "a") == {"id": "a", "value": 1}
    assert store.get("run", "missing") is None
    assert store.insert_if_absent("run", "b", {"value": 2}) is True
    assert store.insert_if_absent("run", "b", {"value": 3}) is False
    assert store.get("run", "b") == {"value": 2, "id": "b"}
    assert {r["id"] for r in store.list("run")} == {"a", "b"}
    assert store.list("event") == []


def test_put_generates_an_id_when_missing() -> None:
    store = MemoryStore()
    record = store.put("run", {"value": 1})
    assert record["id"] and store.get("run", record["id"]) == record


def test_build_store_without_url_is_memory() -> None:
    assert isinstance(build_store(None), MemoryStore)


def test_seed_is_idempotent_and_isolates_tenants() -> None:
    store = MemoryStore()
    assert seed(store, anchor=ANCHOR) == 24
    assert seed(store, anchor=ANCHOR) == 0
    tenants = {r["tenant_id"] for r in store.list("run")}
    assert tenants == {TENANT_ID, OTHER_TENANT_ID}
    assert len([r for r in store.list("run") if r["tenant_id"] == TENANT_ID]) == 24


def test_seed_runs_use_synthetic_names_only() -> None:
    store = MemoryStore()
    seed(store, anchor=datetime(2026, 12, 30, tzinfo=timezone.utc))
    texts = " ".join(str(r) for r in store.list("run") + store.list("event"))
    assert "[email]" in texts  # the fake address in the approval reason is masked on storage
    assert "jane.doe@example.com" not in texts


def test_null_sink_publishes_nothing() -> None:
    assert NullSink().publish([{"name": "RunsTotal", "value": 1, "unit": "Count", "window": "24h"}]) == 0


class _FakeCloudWatch:
    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.calls: list[dict] = []

    def put_metric_data(self, **kwargs) -> None:
        if self.fail:
            raise RuntimeError("throttled")
        self.calls.append(kwargs)


def test_cloudwatch_sink_sends_only_the_window_dimension() -> None:
    client = _FakeCloudWatch()
    sink = CloudWatchSink("AgentRuns", "us-east-1", client=client)
    metrics = [{"name": "LatencyP95", "value": 120, "unit": "Milliseconds", "window": "24h"},
               {"name": "RunsTotal", "value": 3, "unit": "Count", "window": "24h"}]
    assert sink.publish(metrics) == 2
    sent = client.calls[0]
    assert sent["Namespace"] == "AgentRuns"
    assert all(d == [{"Name": "Window", "Value": "24h"}] for d in (m["Dimensions"] for m in sent["MetricData"]))
    assert sent["MetricData"][0]["Value"] == 120.0


def test_cloudwatch_sink_with_nothing_to_send_makes_no_call() -> None:
    client = _FakeCloudWatch()
    assert CloudWatchSink("AgentRuns", "us-east-1", client=client).publish([]) == 0
    assert client.calls == []


def test_cloudwatch_sink_propagates_failures() -> None:
    sink = CloudWatchSink("AgentRuns", "us-east-1", client=_FakeCloudWatch(fail=True))
    try:
        sink.publish([{"name": "RunsTotal", "value": 1, "unit": "Count", "window": "1h"}])
    except RuntimeError as exc:
        assert str(exc) == "throttled"
    else:
        raise AssertionError("a sink failure must not be reported as success")


def test_build_sink_defaults_to_null_and_selects_cloudwatch() -> None:
    assert build_sink(Settings()).name == "none"
    assert build_sink(Settings(metrics_sink="cloudwatch", aws_region="us-east-1")).name == "cloudwatch"


def test_settings_read_the_obs_prefix(monkeypatch) -> None:
    monkeypatch.setenv("OBS_METRICS_SINK", "cloudwatch")
    assert Settings().metrics_sink == "cloudwatch"
    assert get_settings() is get_settings()
