import pytest

from app import tools
from app.agent import ObservabilityAgent
from app.config import Settings
from app.llm import BedrockModel, OfflineModel, Route, arguments_for, build_model, window_from
from app.store import MemoryStore
from tests.unit.conftest import ANCHOR, TENANT


@pytest.fixture
def agent(store: MemoryStore) -> ObservabilityAgent:
    return ObservabilityAgent(store, OfflineModel())


def test_offline_model_routes_questions_to_tools() -> None:
    model = OfflineModel()
    assert model.route("What is the p95 latency?").tool == "metrics.summary"
    assert model.route("Break down cost by model").tool == "metrics.breakdown"
    assert model.route("Which agent failed most?").tool == "metrics.breakdown"
    assert model.route("Show the failures over time").tool == "metrics.timeseries"
    assert model.route("Trace run-0003 for me").tool == "trace.rebuild"
    assert model.route("trace the last run").tool == "trace.rebuild"


def test_window_and_arguments_extraction() -> None:
    assert window_from("last hour") == "1h"
    assert window_from("past 1 hour") == "1h"
    assert window_from("this week") == "7d"
    assert window_from("7 day trend") == "7d"
    assert window_from("today") == "24h"
    assert arguments_for("trace.rebuild", "trace run-0007") == {"run_id": "run-0007"}
    assert arguments_for("trace.rebuild", "trace it") == {"run_id": ""}
    assert arguments_for("metrics.breakdown", "by model last 7d") == {"window": "7d", "by": "model"}
    assert arguments_for("metrics.summary", "today") == {"window": "24h"}


class _FakeBedrock:
    def __init__(self, text: str) -> None:
        self.text = text
        self.calls: list[dict] = []

    def converse(self, **kwargs):
        self.calls.append(kwargs)
        return {"output": {"message": {"content": [{"text": self.text}]}}}


def test_bedrock_model_picks_the_tool_and_extracts_arguments() -> None:
    client = _FakeBedrock("trace.rebuild")
    model = BedrockModel(Settings(), client=client)
    assert model.route("show run-0002").tool == "trace.rebuild"
    assert model.route("show run-0002").args == {"run_id": "run-0002"}
    assert client.calls[0]["inferenceConfig"]["maxTokens"] == 30


def test_bedrock_model_falls_back_to_summary_for_unknown_answers() -> None:
    model = BedrockModel(Settings(), client=_FakeBedrock("I am not sure"))
    assert model.route("anything").tool == "metrics.summary"


def test_build_model_selects_offline_by_default() -> None:
    assert isinstance(build_model(Settings()), OfflineModel)


def test_agent_answers_summary_with_steps(agent: ObservabilityAgent, store: MemoryStore) -> None:
    out = agent.ask(TENANT, "What is the success rate today?", now=ANCHOR)
    assert out["tool"] == "metrics.summary"
    assert out["args"] == {"window": "24h"}
    assert out["steps"] == ["received question", "routed to metrics.summary", "metrics.summary returned"]
    assert out["answer"].startswith("24 runs in the last 24h.")


def test_agent_answers_breakdown_and_timeseries(agent: ObservabilityAgent) -> None:
    by_model = agent.ask(TENANT, "breakdown by model for the last hour", now=ANCHOR)
    assert by_model["args"] == {"window": "1h", "by": "model"}
    assert by_model["answer"].startswith("Breakdown by model over 1h:")
    series = agent.ask(TENANT, "runs over time for 7d", now=ANCHOR)
    assert series["tool"] == "metrics.timeseries"
    assert series["answer"].endswith("in 7d.")
    empty = ObservabilityAgent(MemoryStore(), OfflineModel()).ask(TENANT, "breakdown by agent", now=ANCHOR)
    assert empty["answer"].endswith("no data.")


def test_agent_rebuilds_a_trace_in_step_order(agent: ObservabilityAgent) -> None:
    out = agent.ask(TENANT, "trace run-0001", now=ANCHOR)
    assert out["tool"] == "trace.rebuild"
    assert out["answer"].startswith("Run run-0001 has 7 steps in order: run.started -> step:1 ->")


def test_agent_asks_for_a_run_id_when_missing(agent: ObservabilityAgent) -> None:
    with pytest.raises(tools.ObservabilityError) as exc:
        agent.ask(TENANT, "trace it")
    assert exc.value.status_code == 422 and exc.value.code == "run_id_required"


def test_agent_reports_unknown_run_as_not_found(agent: ObservabilityAgent) -> None:
    with pytest.raises(tools.ObservabilityError) as exc:
        agent.ask(TENANT, "trace run-9999")
    assert exc.value.status_code == 404


def test_agent_describes_empty_trace() -> None:
    store = MemoryStore()
    tools.upsert_run(store, TENANT, {"run_id": "run-z", "trace_id": "t", "agent_name": "a", "model": "m",
                                     "status": "running", "created_at": ANCHOR})
    out = ObservabilityAgent(store, OfflineModel()).ask(TENANT, "trace run-z")
    assert out["answer"].endswith("no events recorded.")


def test_agent_uses_the_model_route_it_is_given() -> None:
    class Fixed:
        name = "fixed"

        def route(self, question: str) -> Route:
            return Route("metrics.timeseries", {"window": "1h"})

    out = ObservabilityAgent(MemoryStore(), Fixed()).ask(TENANT, "anything", now=ANCHOR)
    assert out["tool"] == "metrics.timeseries"
    assert out["args"] == {"window": "1h"}
