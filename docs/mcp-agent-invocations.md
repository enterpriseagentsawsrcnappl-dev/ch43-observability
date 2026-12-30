# MCP and agent invocations

The same four read-only tools are exposed over MCP through `app/mcp_server.py` (FastMCP, `mcp==1.30.0`) and called by the HTTP routes and the agent. Every MCP tool takes `tenant_id`. The host verifies it. The model does not invent it, and the tool refuses to read another tenant's runs.

```mermaid
sequenceDiagram
  participant H as MCP host
  participant M as app/mcp_server.py
  participant T as app/tools.py
  participant S as app/store.py Store
  H->>M: call_tool trace.rebuild with tenant_id and run_id
  M->>T: trace(store, tenant_id, run_id)
  T->>S: get run and check tenant
  T->>S: list event records for the run
  T->>T: sort by seq, mask, allowlist attributes
  T-->>M: run_id, trace_id, steps
  M-->>H: tool result
```

Tool names and their arguments:

- `metrics.summary(tenant_id, window="24h")`
- `metrics.breakdown(tenant_id, by="agent", window="24h")`
- `metrics.timeseries(tenant_id, window="24h")`
- `trace.rebuild(tenant_id, run_id)`

Run the server over stdio with `python -m app.mcp_server`.
