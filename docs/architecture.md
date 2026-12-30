# Architecture: run metrics and trace viewer

The API records agent runs and their events, then answers read-only questions over them: KPIs, latency percentiles, breakdowns by agent and model, hourly time series, and one run's trace in step order. All reads and writes are scoped to a tenant. Personal data is masked before storage and again in every label and trace attribute.

```mermaid
flowchart LR
  Operator["Operator or dashboard"] --> API["app/main.py FastAPI"]
  Responder["Incident responder"] --> API
  MCPClient["MCP client"] --> MCP["app/mcp_server.py FastMCP"]
  API --> Agent["app/agent.py ObservabilityAgent"]
  Agent --> LLM["app/llm.py route to one tool"]
  API --> Tools["app/tools.py metrics and trace"]
  Agent --> Tools
  MCP --> Tools
  Tools --> Store["app/store.py Store"]
  Store --> Mem["MemoryStore tests and demo"]
  Store --> PG["PostgresStore pgvector container records table"]
  API --> Sink["app/aws.py MetricsSink"]
  Sink --> CW["Amazon CloudWatch PutMetricData"]
```

## Components

| Path | Role |
|---|---|
| `app/config.py` | Settings with the `OBS_` prefix: database URL, model provider, metrics sink, summary latency budget. |
| `app/store.py` | Record store with insert-if-absent. `MemoryStore` for tests, `PostgresStore` for compose. |
| `app/tools.py` | Masking, idempotent ingestion, summary, breakdown, time series, trace, percentile. The only place domain logic lives. |
| `app/llm.py` | Routes a question to one of four read-only tools. Offline keyword rules by default; Bedrock optional. |
| `app/agent.py` | Plain function-calling loop. No workflow or approval gate, so no LangGraph. |
| `app/aws.py` | CloudWatch sink behind a small interface. Dimension is the window only. |
| `app/mcp_server.py` | The same four read tools over MCP (FastMCP). |
| `app/seed.py` | Synthetic demo runs for one demo tenant and one other tenant. |
| `app/main.py` | HTTP routes with tags, summaries and typed models; error envelope; request timing header. |

## Data model

- `run` records: run id, trace id, agent name, model, status, created time, latency, tokens, cost.
- `event` records: keyed by `run_id:seq`, with type, time and a masked payload. Writes are idempotent on that key.

## Privacy and scope

- The tenant comes from the `X-Tenant-Id` header. It is never read from a body.
- E-mail addresses, card-like and phone-like numbers are masked on ingestion, so stored text is already masked.
- Trace attributes are an allowlist. Prompts, outputs and free-form fields are dropped.
- CloudWatch dimensions are limited to `Window`. Agent and model names and tenant ids are never dimensions.
