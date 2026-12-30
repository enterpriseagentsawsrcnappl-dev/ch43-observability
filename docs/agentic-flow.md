# Agentic flow: answering an operator question

The assistant is a plain loop, not a graph. The PRD has no workflow or approval gate. The model chooses one of four read-only tools and its arguments. The tenant is passed in by the caller and is never taken from the question. If a trace is requested without a run id, the loop stops with a 422 that asks for one.

```mermaid
stateDiagram-v2
  state "Route question to tool" as Route
  state "Run read-only tool" as Run
  state "Describe result" as Describe
  [*] --> Route : received question
  Route --> Run : tool and arguments chosen
  Route --> NeedRunId : trace without run id
  Run --> Describe : tool returned
  Run --> NotFound : run unknown for tenant
  Describe --> [*] : answer, tool, args and steps
  NeedRunId --> [*] : 422 run_id_required
  NotFound --> [*] : 404 not_found
```

Tools available to the loop:

| Tool | Arguments | Returns |
|---|---|---|
| `metrics.summary` | `window` | KPIs, latency percentiles, totals |
| `metrics.breakdown` | `window`, `by` (agent or model) | One row per label |
| `metrics.timeseries` | `window` | Hourly points, empty hours as zeros |
| `trace.rebuild` | `run_id` | Steps in stored sequence order |
