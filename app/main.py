"""HTTP API for agent run metrics and traces. Swagger UI is served at /docs, OpenAPI at /openapi.json.

The tenant comes from the X-Tenant-Id header set by the gateway. It is never read from a request body.
"""

import json
import logging
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Annotated, Any, Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Path, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app import mcp_server, tools
from app.agent import ObservabilityAgent
from app.aws import MetricsSink, build_sink
from app.config import Settings, get_settings
from app.llm import build_model
from app.seed import seed
from app.store import Store, build_store
from app.tools import ObservabilityError

logger = logging.getLogger("obs.api")

RunStatus = Literal["running", "waiting_approval", "succeeded", "failed", "cancelled"]
Window = Literal["1h", "24h", "7d"]
RUN_ID_PATTERN = r"^run-[A-Za-z0-9-]{1,60}$"

_state: dict[str, Any] = {}


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    settings: Settings = get_settings()
    store = build_store(settings.database_url)
    seed(store)
    _state.update(store=store, agent=ObservabilityAgent(store, build_model(settings)),
                  sink=build_sink(settings), settings=settings)
    mcp_server.bind_store(store)
    yield
    _state.clear()


app = FastAPI(
    title="Agent Run Metrics and Trace Viewer (ch43)",
    version="0.1.0",
    description="Records agent runs and their events, reports KPIs, latency percentiles, breakdowns by agent and "
                "model, hourly time series, and one run's trace in step order. Personal data is masked before storage.",
    lifespan=lifespan,
)


class ErrorOut(BaseModel):
    code: str
    message: str


ERRORS = {401: {"model": ErrorOut}, 404: {"model": ErrorOut}, 409: {"model": ErrorOut},
          422: {"model": ErrorOut}, 502: {"model": ErrorOut}}


class RunIn(BaseModel):
    run_id: str = Field(pattern=RUN_ID_PATTERN, description="Unique run id, for example run-0001.", examples=["run-0001"])
    trace_id: str = Field(min_length=1, max_length=80)
    agent_name: str = Field(min_length=1, max_length=80, examples=["support-triage"])
    model: str = Field(min_length=1, max_length=80, examples=["model-alpha"])
    status: RunStatus
    created_at: datetime
    latency_ms: float | None = Field(default=None, ge=0)
    prompt_tokens: int = Field(default=0, ge=0)
    completion_tokens: int = Field(default=0, ge=0)
    estimated_cost_usd: float = Field(default=0.0, ge=0)


class RunOut(BaseModel):
    run_id: str
    trace_id: str
    agent_name: str
    model: str
    status: str
    created_at: datetime
    latency_ms: float | None


class EventIn(BaseModel):
    seq: int = Field(ge=1, description="Position of the event in the run. Unique per run.")
    event_type: str = Field(min_length=1, max_length=80, examples=["tool.call.requested"])
    occurred_at: datetime
    data: dict[str, Any] = Field(default_factory=dict, description="Event payload. Personal data is masked on storage.")


class EventOut(BaseModel):
    id: str
    run_id: str
    seq: int
    event_type: str
    occurred_at: datetime


class LatencyOut(BaseModel):
    p50: float | None
    p95: float | None
    p99: float | None
    samples: int


class SummaryOut(BaseModel):
    window: str
    runs_total: int
    runs_by_status: dict[str, int]
    success_rate: float | None = Field(description="Succeeded divided by finished runs (succeeded, failed, cancelled).")
    latency_ms: LatencyOut
    prompt_tokens: int
    completion_tokens: int
    estimated_cost_usd: float
    tool_calls: int
    policy_denials: int
    waiting_approval: int


class BreakdownRow(BaseModel):
    label: str = Field(description="Masked agent or model name. This is the metric label.")
    runs: int | None = None
    calls: int | None = None
    success_rate: float | None = None
    tokens: int | None = None
    latency_ms_p95: float | None = None
    estimated_cost_usd: float = 0.0


class BreakdownOut(BaseModel):
    window: str
    by: str
    rows: list[BreakdownRow]


class PointOut(BaseModel):
    hour: str
    runs: int
    failures: int


class TimeseriesOut(BaseModel):
    window: str
    bucket: str
    points: list[PointOut]


class StepOut(BaseModel):
    seq: int
    name: str
    kind: str
    event_type: str
    start_ms: float
    duration_ms: float
    status: str
    attributes: dict[str, Any] = Field(description="Allowlisted, masked attributes only.")


class TraceOut(BaseModel):
    run_id: str
    trace_id: str
    steps: list[StepOut]


class PublishOut(BaseModel):
    sink: str
    window: str
    published: int


class AskIn(BaseModel):
    question: str = Field(min_length=1, max_length=500, examples=["Show the p95 latency for the last 24 hours"])


class AskOut(BaseModel):
    answer: str
    tool: str
    args: dict[str, Any]
    steps: list[str]


# ---------- dependencies ----------

def get_store() -> Store:
    return _state["store"]


def get_agent() -> ObservabilityAgent:
    return _state["agent"]


def get_sink() -> MetricsSink:
    return _state["sink"]


def get_tenant(
    x_tenant_id: Annotated[str | None, Header(alias="X-Tenant-Id", description="Tenant set by the gateway.")] = None,
) -> str:
    if not x_tenant_id:
        raise HTTPException(status_code=401, detail={"code": "unauthenticated", "message": "X-Tenant-Id header is required"})
    return x_tenant_id


Tenant = Annotated[str, Depends(get_tenant)]
WindowQuery = Annotated[Window, Query(description="Time window: 1h, 24h or 7d.")]


# ---------- middleware and error envelope ----------

@app.middleware("http")
async def request_timing(request: Request, call_next: Any) -> Response:
    started = time.perf_counter()
    response = await call_next(request)
    elapsed = (time.perf_counter() - started) * 1000
    response.headers["X-Request-Latency-Ms"] = f"{elapsed:.2f}"
    # Logs the method, path, status and latency only: no tenant id, no query string, no body.
    logger.info(json.dumps({"method": request.method, "path": request.url.path,
                            "status": response.status_code, "latency_ms": round(elapsed, 2)}))
    return response


@app.exception_handler(ObservabilityError)
async def observability_error(_request: Request, exc: ObservabilityError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"code": exc.code, "message": exc.message})


@app.exception_handler(HTTPException)
async def http_error(_request: Request, exc: HTTPException) -> JSONResponse:
    detail = exc.detail if isinstance(exc.detail, dict) else {"code": "http_error", "message": str(exc.detail)}
    return JSONResponse(status_code=exc.status_code, content=detail)


@app.exception_handler(RequestValidationError)
async def validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
    message = "; ".join(f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in exc.errors())
    return JSONResponse(status_code=422, content={"code": "validation_error", "message": message})


# ---------- health ----------

@app.get("/health/live", tags=["health"], summary="Liveness probe")
def live() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/health/ready", tags=["health"], summary="Readiness probe")
def ready() -> dict[str, Any]:
    settings: Settings = _state["settings"]
    return {"status": "ok", "model": settings.model_provider, "store": "postgres" if settings.database_url else "memory",
            "metrics_sink": _state["sink"].name}


# ---------- runs and events (writes) ----------

@app.post("/v1/runs", response_model=RunOut, status_code=201, tags=["runs"],
          summary="Record an agent run (idempotent on run_id)", responses={**ERRORS,
          200: {"model": RunOut, "description": "Identical run already recorded"}})
def create_run(body: RunIn, response: Response, tenant: Tenant, store: Store = Depends(get_store)) -> RunOut:
    record, created = tools.upsert_run(store, tenant, body.model_dump(mode="json"))
    response.status_code = 201 if created else 200
    return RunOut(run_id=body.run_id, trace_id=record["trace_id"], agent_name=record["agent_name"],
                  model=record["model"], status=record["status"], created_at=record["created_at"],
                  latency_ms=record["latency_ms"])


@app.get("/v1/runs", response_model=list[RunOut], tags=["runs"], summary="List recorded runs for the tenant",
         responses=ERRORS)
def list_runs(tenant: Tenant, store: Store = Depends(get_store)) -> list[RunOut]:
    runs = sorted((r for r in store.list("run") if r["tenant_id"] == tenant), key=lambda r: r["created_at"],
                  reverse=True)
    return [RunOut(run_id=r["id"], trace_id=r["trace_id"], agent_name=r["agent_name"], model=r["model"],
                   status=r["status"], created_at=r["created_at"], latency_ms=r["latency_ms"]) for r in runs]


@app.post("/v1/runs/{run_id}/events", response_model=EventOut, status_code=201, tags=["runs"],
          summary="Append one event to a run (idempotent on run_id and seq)",
          responses={**ERRORS, 200: {"model": EventOut, "description": "Identical event already recorded"}})
def append_event(run_id: Annotated[str, Path(pattern=RUN_ID_PATTERN)], body: EventIn, response: Response,
                 tenant: Tenant, store: Store = Depends(get_store)) -> EventOut:
    record, created = tools.append_event(store, tenant, run_id, body.model_dump(mode="json"))
    response.status_code = 201 if created else 200
    return EventOut(id=record["id"], run_id=run_id, seq=body.seq, event_type=body.event_type,
                    occurred_at=body.occurred_at)


@app.get("/v1/runs/{run_id}/trace", response_model=TraceOut, tags=["runs"],
         summary="Rebuild one run's trace in step order", responses=ERRORS)
def run_trace(run_id: Annotated[str, Path(pattern=RUN_ID_PATTERN)], tenant: Tenant,
              store: Store = Depends(get_store)) -> dict[str, Any]:
    return tools.trace(store, tenant, run_id)


# ---------- metrics (reads and one publish) ----------

@app.get("/v1/metrics/summary", response_model=SummaryOut, tags=["metrics"],
         summary="KPIs, latency percentiles and token and cost totals for a window", responses=ERRORS)
def metrics_summary(tenant: Tenant, window: WindowQuery = "24h", store: Store = Depends(get_store)) -> dict[str, Any]:
    started = time.perf_counter()
    view = tools.summary(store, tenant, window)
    elapsed = (time.perf_counter() - started) * 1000
    budget = _state["settings"].summary_budget_ms
    if elapsed > budget:
        logger.warning(json.dumps({"event": "summary_over_budget", "latency_ms": round(elapsed, 2), "budget_ms": budget}))
    return view


@app.get("/v1/metrics/breakdown", response_model=BreakdownOut, tags=["metrics"],
         summary="Metrics per agent or per model", responses=ERRORS)
def metrics_breakdown(tenant: Tenant, by: Annotated[Literal["agent", "model"], Query()] = "agent",
                      window: WindowQuery = "24h", store: Store = Depends(get_store)) -> dict[str, Any]:
    return tools.breakdown(store, tenant, window, by)


@app.get("/v1/metrics/timeseries", response_model=TimeseriesOut, tags=["metrics"],
         summary="Hourly run and failure counts for a window", responses=ERRORS)
def metrics_timeseries(tenant: Tenant, window: WindowQuery = "24h", store: Store = Depends(get_store)) -> dict[str, Any]:
    return tools.timeseries(store, tenant, window)


@app.post("/v1/metrics/publish", response_model=PublishOut, tags=["metrics"],
          summary="Publish KPI values to the configured metrics sink", responses=ERRORS)
def metrics_publish(tenant: Tenant, window: WindowQuery = "24h", store: Store = Depends(get_store),
                    sink: MetricsSink = Depends(get_sink)) -> dict[str, Any]:
    view = tools.summary(store, tenant, window)
    try:
        published = sink.publish(tools.kpi_metrics(view))
    except Exception as exc:  # a sink failure is reported to the caller, never treated as success
        raise ObservabilityError(502, "sink_error", "metrics sink unavailable") from exc
    return {"sink": sink.name, "window": window, "published": published}


# ---------- agent ----------

@app.post("/v1/agent/ask", response_model=AskOut, tags=["agent"],
          summary="Ask an operator question; the agent picks one read-only tool", responses=ERRORS)
def ask(body: AskIn, tenant: Tenant, agent: ObservabilityAgent = Depends(get_agent)) -> dict[str, Any]:
    return agent.ask(tenant, body.question)
