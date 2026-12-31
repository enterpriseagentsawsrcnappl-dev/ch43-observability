# ch43-observability: agent run metrics and trace viewer

Chapter 43, *Distributed Tracing and Observability for Multi-Agent Systems*. This project records agent runs and their events, then reports how agents perform: run counts, success rate, latency percentiles (p50, p95, p99), breakdowns by agent and by model, hourly time series, and one run's trace rebuilt in step order. An operator assistant answers the same questions in plain language.

PRD: [PRD-CH43-OBSERVABILITY](../../../PRDs/PRD-CH43-OBSERVABILITY.md)

Ports: API `19043`, PostgreSQL (pgvector) `25043`.

Synthetic data only. Agent names, models, tenants and e-mail addresses are invented. The compose database password is local-only.

## Run it

Unit tests (no Docker, no network, no AWS credentials):

```bash
pip install -e ".[test]"
pytest -q tests/unit --cov=app --cov-report=term
```

Full stack (API, PostgreSQL with pgvector, and the React UI):

```bash
docker compose up --build
# UI:          http://localhost:18043
# Swagger UI:  http://localhost:19043/docs    OpenAPI: http://localhost:19043/openapi.json
```

The API seeds 24 demo runs for tenant `tenant-demo` on first start. Every call except the health checks needs an `X-Tenant-Id: tenant-demo` header.

Example calls:

```bash
curl -s -H "X-Tenant-Id: tenant-demo" "http://localhost:19043/v1/metrics/summary?window=24h"
curl -s -H "X-Tenant-Id: tenant-demo" "http://localhost:19043/v1/runs/run-0001/trace"
curl -s -X POST -H "X-Tenant-Id: tenant-demo" -H "Content-Type: application/json" \
  -d '{"question":"Break down cost by model for the last 7 days"}' "http://localhost:19043/v1/agent/ask"
```

## UI

A React and TypeScript console on port `18043`, built on the same shell as the ch30 studio (Vite, React 18, React Router, vitest). In compose the `ui` service serves the production build with `vite preview` and proxies `/v1`, `/health`, `/openapi.json` and `/docs` to the `api` service. For local development:

```bash
cd ui
npm ci
npm run dev          # http://localhost:18043, proxies to http://localhost:19043
npm test             # vitest, offline, no backend needed
npm run build        # typecheck and production build
```

Left menu, in order:

- **Overview**: KPI cards, latency percentiles (p50, p95, p99), a success ring, an animated flow diagram and a run trace read from `GET /v1/runs/{run_id}/trace`. The time window switch calls `GET /v1/metrics/summary`.
- **API reference**: every operation in `/openapi.json` with method, path, summary, tags, request and response models, a filter, and links to Swagger UI.
- **Knowledge Base**: **Term glossary** (20 terms with the code location of each), **About this Project** (purpose, what is and is not implemented, the README's "Not exercised" list, PRD acceptance criteria with status), **Tools & Frameworks** (versions from `pyproject.toml`, `ui/package.json` and the compose file), and **Code explainer** (file-by-file layout, request flow, excerpts from the real files). Each page shows the same four tabs.
- **Check My Understanding** (bottom of the menu): 9 multiple-choice questions with explanations.

Animations respect `prefers-reduced-motion`. The UI uses no external images, fonts or CDNs.

## Endpoints

| Method and path | Purpose |
|---|---|
| `GET /health/live`, `GET /health/ready` | Liveness and readiness (model, store, metrics sink) |
| `POST /v1/runs` | Record a run. Idempotent: identical replay returns 200, different content returns 409 |
| `GET /v1/runs` | List the tenant's runs, newest first |
| `POST /v1/runs/{run_id}/events` | Append one event. Idempotent on `run_id` and `seq` |
| `GET /v1/runs/{run_id}/trace` | Steps in stored sequence order, with offsets and durations |
| `GET /v1/metrics/summary?window=1h\|24h\|7d` | Run counts, success rate, latency p50/p95/p99, tokens, cost, denials |
| `GET /v1/metrics/breakdown?by=agent\|model&window=` | One row per agent or model |
| `GET /v1/metrics/timeseries?window=` | Hourly runs and failures, empty hours as zeros |
| `POST /v1/metrics/publish?window=` | Publish KPI values to the configured metrics sink (CloudWatch or none) |
| `POST /v1/agent/ask` | Ask a question; the assistant picks one read-only tool |

Every route has a summary, tags and typed models in `/docs`. Errors use `{"code", "message"}`. Every response carries an `X-Request-Latency-Ms` header.

## MCP tools

Served by `app/mcp_server.py` (FastMCP). Run over stdio with `python -m app.mcp_server`.

- `metrics.summary(tenant_id, window)`
- `metrics.breakdown(tenant_id, by, window)`
- `metrics.timeseries(tenant_id, window)`
- `trace.rebuild(tenant_id, run_id)`

## Design notes

- **Percentiles** use linear interpolation between closest ranks, the same definition as PostgreSQL `percentile_cont`. The acceptance test checks them against `statistics.quantiles(method="inclusive")` on a fixed 20-value dataset: p50 = 188.5 ms and p95 = 414.5 ms.
- **Privacy:** e-mail addresses, card-like and phone-like numbers are masked on ingestion. Metric labels are the masked agent and model names. Trace attributes are an allowlist, and raw outputs are dropped.
- **Tenant scope** comes from the `X-Tenant-Id` header or the verified MCP argument. It is never read from a body or from model output.
- **Latency budget:** the summary endpoint logs a warning when it exceeds `OBS_SUMMARY_BUDGET_MS` (default 200 ms).

Docs: [architecture](docs/architecture.md), [request flow](docs/request-flow.md), [agentic flow](docs/agentic-flow.md), [MCP and agent invocations](docs/mcp-agent-invocations.md).

## Tests and coverage

- **77 unit tests**, all passing (`tests/unit/`). **29 UI tests** (`ui/`, vitest): glossary and quiz content, code excerpts checked against the source files, the OpenAPI rendering from a copy of the real `/openapi.json`, the quiz, and the routing for every menu item.
- **Line coverage of `app/`: 97%.** The uncovered lines are the PostgreSQL store (exercised only by the compose stack) and two lines that build default boto3 clients.
- Acceptance criteria covered by named tests in `tests/unit/test_acceptance.py`:
  - Latency percentiles match a reference calculation on a fixed dataset: `test_latency_percentiles_match_reference_calculation`.
  - A rebuilt trace reproduces the stored step order: `test_rebuilt_trace_reproduces_stored_step_order`.
  - No personal data in metric labels: `test_no_personal_data_in_metric_labels`.
  - The summary endpoint responds within the budget on 2,000 runs: `test_summary_endpoint_within_latency_budget`. Measured locally at 6 to 8 ms.
- Functional requirements 1 to 5 are covered by tests in `test_tools.py`, `test_api.py` and `test_agent_llm.py`.

## Not exercised

- AWS adapters: the CloudWatch sink (`app/aws.py`) and the Bedrock router (`app/llm.py`) are tested only with fake clients. No real AWS call is made.
- Live compose stack: Docker was not running when this project was built. `docker compose config` validates, but the containers were not started, and the PostgreSQL store path has not run.
- Live AWS acceptance tests (PRD week 3), CloudWatch dashboards, and the runbook.
- Load test at production volume. The budget check uses 2,000 synthetic runs only.

## Changes from the PRD

- **Event store:** the PRD names DynamoDB. This project uses the PostgreSQL records table behind the same `Store` interface, so it runs in compose without AWS. A DynamoDB adapter is not implemented.
- **Tracing:** the PRD names AWS X-Ray or an OpenTelemetry collector. This project has no exporter. Its trace is rebuilt from stored events, and each response carries a latency header.
- **Dashboards and alerts:** out of scope, as the PRD states.
- **Azure:** not used. The PRD names AWS services only.

## Check My Understanding

1. **Why does the summary use linear interpolation for percentiles, and what does that buy us?**
   It matches PostgreSQL `percentile_cont` and Excel `PERCENTILE.INC`. Any reviewer can recompute the numbers in SQL or a spreadsheet and get the same values, which is what the acceptance criterion requires.

2. **Why is `success_rate` `None` when there are no finished runs?**
   A success rate needs a denominator. Running or waiting runs are not finished, so dividing by zero would invent a value. `None` tells the caller there is no evidence yet.

3. **Why does `cancelled` count as finished but not as success?**
   A cancelled run ended, so it belongs in the denominator. It did not succeed, so it is not in the numerator. `tools.summary` counts `succeeded`, `failed` and `cancelled` as finished.

4. **Why is the tenant read from a header and not from the request body?**
   The gateway verifies the caller and sets the header. A body is controlled by the caller, so a body field would let one tenant read another tenant's runs.

5. **What happens when the same event is posted twice, and when two different payloads use the same `seq`?**
   An identical replay returns `200` and stores nothing new. A different payload for the same `run_id` and `seq` returns `409`. Writes are idempotent, and conflicting data is never overwritten silently.

6. **Why is the trace built from events and not from the run row?**
   The run row holds totals only. The events hold the order and the timing of each step. Rebuilding from events lets an incident responder see the sequence, and the sequence is the stored `seq`, not the order of arrival.

7. **Why are trace attributes an allowlist and not a denylist?**
   A denylist misses the field nobody thought to block, such as a new free-text reason. An allowlist fails closed: a new field is dropped until someone decides it is safe to show.

8. **Why is the agent a plain loop and not a LangGraph graph?**
   The PRD has no workflow, branch or approval gate. The loop routes one question to one read-only tool, so a graph would add machinery without adding control.

9. **Why does the CloudWatch sink use only the `Window` dimension?**
   CloudWatch charges and indexes by dimension combinations. Tenant, agent or model names as dimensions would multiply the metrics and could carry personal data into the metric store.

## Screenshots

UI pages, captured with headless Chrome from the running compose stack (`ui` on port 18043):

| Page | Screenshot |
|---|---|
| Overview: KPI cards, latency percentiles, run trace | ![Overview](docs/screenshots/ui-overview.png) |
| API reference: every operation from `/openapi.json` | ![API reference](docs/screenshots/ui-api-reference.png) |
| Knowledge Base: term glossary | ![Term glossary](docs/screenshots/ui-knowledge-glossary.png) |
| Knowledge Base: About this Project | ![About this Project](docs/screenshots/ui-knowledge-about.png) |
| Knowledge Base: Tools & Frameworks | ![Tools and frameworks](docs/screenshots/ui-knowledge-tools.png) |
| Knowledge Base: Code explainer | ![Code explainer](docs/screenshots/ui-knowledge-code.png) |
| Check My Understanding | ![Check My Understanding](docs/screenshots/ui-check-my-understanding.png) |

API (Swagger UI at `/docs`):


**Compose verification (31 Dec 2026):** `docker compose up --build` started the API and PostgreSQL containers, and `GET http://localhost:19043/health/live` returned HTTP 200. Statements elsewhere in this README that say the stack was not run describe the original build pass; this check ran afterwards.

![Swagger UI](docs/screenshots/swagger.png)

Swagger UI (`/docs`), captured from the running docker compose stack.
