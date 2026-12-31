// Code explainer. Excerpts are copied line for line from the files named in `file`;
// src/test/codeExplainer.test.ts checks that each excerpt line still exists in the source.
export interface FileEntry {
  file: string;
  role: string;
}

export interface Excerpt {
  file: string;
  title: string;
  lines: string[];
}

export const LAYOUT: FileEntry[] = [
  { file: 'app/config.py', role: 'Settings read from OBS_ environment variables (database URL, model provider, metrics sink, latency budget).' },
  { file: 'app/store.py', role: 'Store protocol with MemoryStore (tests) and PostgresStore (compose). Both keep records as kind, id and data.' },
  { file: 'app/tools.py', role: 'Plain-Python domain logic: masking, idempotent ingestion, percentiles, summary, breakdown, time series, trace and KPI metrics.' },
  { file: 'app/agent.py', role: 'Operator assistant: one loop that routes a question to one read-only tool and describes the result.' },
  { file: 'app/llm.py', role: 'Model adapter. OfflineModel is deterministic keyword routing (default). BedrockModel is used only when configured.' },
  { file: 'app/aws.py', role: 'MetricsSink interface: NullSink (default) and CloudWatchSink, which sends one Window dimension.' },
  { file: 'app/seed.py', role: 'Synthetic demo data: 24 runs for tenant-demo and one run for a second tenant.' },
  { file: 'app/main.py', role: 'FastAPI app. Every route has tags, a summary and typed models. Errors use the code and message envelope.' },
  { file: 'app/mcp_server.py', role: 'FastMCP server with the four tools. Calls the same tools.py functions as the REST routes.' },
  { file: 'tests/unit/', role: 'Offline pytest suite: tools, API, agent, MCP, store configuration and the PRD acceptance criteria.' },
  { file: 'ui/src/', role: 'This React UI: pages, the left menu, the API client and the content you are reading.' },
];

export const FLOW: string[] = [
  'The browser calls /v1/... on the UI origin (port 18043). Vite forwards /v1, /health, /openapi.json and /docs to the API.',
  'The request middleware starts a timer and sets the X-Request-Latency-Ms header on the response.',
  'The get_tenant dependency reads the X-Tenant-Id header. Without it the route answers 401.',
  'The route validates its body with a Pydantic model, then calls one function in app/tools.py.',
  'tools.py reads and writes through the Store protocol: MemoryStore in tests, PostgresStore in compose.',
  'The response model shapes the JSON. The UI renders KPI cards, percentile bars and the trace waterfall from it.',
];

export const EXCERPTS: Excerpt[] = [
  {
    file: 'app/tools.py',
    title: 'Percentiles: linear interpolation between closest ranks',
    lines: [
      'def percentile(values: list[float], pct: float) -> float | None:',
      '    ordered = sorted(values)',
      '    rank = (len(ordered) - 1) * pct / 100',
      '    lo, hi = math.floor(rank), math.ceil(rank)',
      '    return ordered[lo] + (ordered[hi] - ordered[lo]) * (rank - lo)',
    ],
  },
  {
    file: 'app/tools.py',
    title: 'Idempotent insert: an identical replay is not a conflict',
    lines: [
      '    existing = store.get(kind, record_id)',
      '    if existing is None:',
      '        if store.insert_if_absent(kind, record_id, record):',
      '            return {**record, "id": record_id}, True',
      '        existing = store.get(kind, record_id)',
      '    if existing is None or _comparable(existing) != _comparable(record):',
      '        raise ObservabilityError(409, "conflict", f"{kind} {record_id} already exists with different content")',
    ],
  },
  {
    file: 'app/tools.py',
    title: 'Trace: steps are ordered by the stored seq, not by arrival',
    lines: [
      'events = sorted((e for e in _events(store, tenant_id) if e["run_id"] == run_id), key=lambda e: e["seq"])',
    ],
  },
  {
    file: 'app/main.py',
    title: 'Tenant comes from the gateway header only',
    lines: [
      'def get_tenant(',
      '    x_tenant_id: Annotated[str | None, Header(alias="X-Tenant-Id", description="Tenant set by the gateway.")] = None,',
      ') -> str:',
      '    if not x_tenant_id:',
      '        raise HTTPException(status_code=401, detail={"code": "unauthenticated", "message": "X-Tenant-Id header is required"})',
      '    return x_tenant_id',
    ],
  },
  {
    file: 'app/aws.py',
    title: 'CloudWatch: one dimension, so no tenant, agent or model names are sent',
    lines: [
      '"Dimensions": [{"Name": "Window", "Value": m["window"]}],',
    ],
  },
  {
    file: 'app/llm.py',
    title: 'Offline routing: keyword rules choose one read-only tool',
    lines: [
      'if _RUN_ID.search(question) or "trace" in text:',
      'tool = "trace.rebuild"',
      'elif "model" in text or "agent" in text or "breakdown" in text:',
      'tool = "metrics.breakdown"',
    ],
  },
  {
    file: 'app/agent.py',
    title: 'The agent maps the chosen tool name to a handler',
    lines: [
      '"metrics.summary": lambda: tools.summary(store, tenant_id, args["window"], now),',
      'return handlers[route.tool]()',
    ],
  },
];
