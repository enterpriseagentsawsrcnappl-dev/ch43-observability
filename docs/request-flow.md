# Request flow: one summary request

This sequence follows `GET /v1/metrics/summary?window=24h`. The middleware adds the latency header, the tenant comes from the gateway header, and the summary is computed from stored runs and events. A slow summary is logged with its latency and budget, without tenant data.

```mermaid
sequenceDiagram
  participant C as Operator
  participant MW as app/main.py timing middleware
  participant API as app/main.py route
  participant T as app/tools.py summary
  participant S as app/store.py Store
  C->>MW: GET /v1/metrics/summary with X-Tenant-Id
  MW->>API: call route
  alt header missing
    API-->>C: 401 unauthenticated
  else tenant present
    API->>T: summary(store, tenant, window)
    T->>S: list run records
    T->>S: list event records
    T->>T: keep records inside the window
    T->>T: count statuses, success rate, tokens, cost
    T->>T: percentile p50 p95 p99 of run latency
    T-->>API: summary dict
    alt elapsed above OBS_SUMMARY_BUDGET_MS
      API->>API: log summary_over_budget
    end
    API-->>C: 200 SummaryOut
  end
  MW-->>C: X-Request-Latency-Ms header
```

## Write path: one event

```mermaid
sequenceDiagram
  participant G as Agent runtime
  participant API as app/main.py
  participant T as app/tools.py append_event
  participant S as app/store.py Store
  G->>API: POST /v1/runs/run-0001/events with seq
  API->>T: append_event(store, tenant, run, event)
  T->>S: get run and check tenant
  alt run missing or another tenant
    T-->>API: 404 not_found
  else owned run
    T->>T: mask payload
    T->>S: insert_if_absent run-0001:seq
    alt inserted now
      API-->>G: 201 created
    else same content already stored
      API-->>G: 200 replay
    else different content stored
      API-->>G: 409 conflict
    end
  end
```
