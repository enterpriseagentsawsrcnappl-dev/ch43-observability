// Terms from this project's domain. Each location names a file and symbol in the ch43 code.
export interface GlossaryTerm {
  term: string;
  definition: string;
  location: string;
}

export const GLOSSARY: GlossaryTerm[] = [
  {
    term: 'Run',
    definition: 'One execution of an agent for one request. A run has an id, an agent name, a model, a status, a start time and totals.',
    location: 'app/tools.py: upsert_run (stored under kind "run")',
  },
  {
    term: 'Event',
    definition: 'One step recorded for a run, such as run.started, policy.decision or tool.call.requested. Stored with the run id and a sequence number.',
    location: 'app/tools.py: append_event (stored under kind "event")',
  },
  {
    term: 'Sequence number (seq)',
    definition: 'The position of an event inside its run. It is unique per run and sets the order of the rebuilt trace, not the arrival order.',
    location: 'app/main.py: EventIn.seq; app/tools.py: trace (sorted by seq)',
  },
  {
    term: 'Idempotent write',
    definition: 'A write that can be replayed safely. An identical replay returns the stored record and stores nothing new.',
    location: 'app/tools.py: _insert_once (returns created=False on replay)',
  },
  {
    term: 'Conflict (409)',
    definition: 'The response when the same run id or run id and seq arrives with different content. The stored record is never overwritten.',
    location: 'app/tools.py: _insert_once raises ObservabilityError(409, "conflict")',
  },
  {
    term: 'Latency percentile (p50, p95, p99)',
    definition: 'The latency value below which 50, 95 or 99 percent of runs fall. p95 shows the slow tail that an average hides.',
    location: 'app/tools.py: percentile; summary()["latency_ms"]',
  },
  {
    term: 'Linear interpolation (PERCENTILE.INC)',
    definition: 'The percentile method used: it interpolates between the two closest ranks, the same as PostgreSQL percentile_cont, so the result can be checked in SQL.',
    location: 'app/tools.py: percentile (rank = (n - 1) * pct / 100)',
  },
  {
    term: 'Success rate',
    definition: 'Succeeded runs divided by finished runs. Running and waiting runs are excluded. It is None when no run has finished.',
    location: 'app/tools.py: summary (success_rate)',
  },
  {
    term: 'Finished status',
    definition: 'A terminal run status: succeeded, failed or cancelled. Cancelled counts in the denominator but not as a success.',
    location: 'app/tools.py: FINISHED_STATUSES',
  },
  {
    term: 'Window',
    definition: 'The time range a metric covers: 1h, 24h or 7d. Any other value is rejected with 422 invalid_window.',
    location: 'app/tools.py: WINDOWS and _window; app/main.py: Window',
  },
  {
    term: 'Time series',
    definition: 'Counts per hour across a window. Hours with no runs are returned as zeros so a chart has no gaps.',
    location: 'app/tools.py: timeseries',
  },
  {
    term: 'Breakdown and metric label',
    definition: 'Metrics grouped by agent or by model. The group name is the metric label and is masked before it is used.',
    location: 'app/tools.py: breakdown; app/main.py: BreakdownRow.label',
  },
  {
    term: 'Masking',
    definition: 'Replacing e-mail addresses, card-like numbers and phone-like numbers with placeholders before storage and before a reply.',
    location: 'app/tools.py: mask, mask_value',
  },
  {
    term: 'Attribute allowlist',
    definition: 'The only event fields that may appear in a trace step. Anything not listed, including prompts and outputs, is dropped. It fails closed.',
    location: 'app/tools.py: ATTRIBUTE_ALLOWLIST',
  },
  {
    term: 'Tenant scope',
    definition: 'The rule that every read and write is limited to one tenant. The tenant comes from the X-Tenant-Id header, never from a request body.',
    location: 'app/main.py: get_tenant; app/tools.py: _owned_run',
  },
  {
    term: 'Trace',
    definition: 'The ordered list of steps of one run, each with a start offset and a duration, rebuilt from the stored events.',
    location: 'app/tools.py: trace; app/main.py: TraceOut and StepOut',
  },
  {
    term: 'Metrics sink',
    definition: 'The destination that receives KPI values. This project has a none sink by default and a CloudWatch sink behind an interface.',
    location: 'app/aws.py: MetricsSink, NullSink, CloudWatchSink, build_sink',
  },
  {
    term: 'Store protocol',
    definition: 'The small interface that the in-memory store and the PostgreSQL store both implement: put, insert_if_absent, get and list.',
    location: 'app/store.py: Store, MemoryStore, PostgresStore',
  },
  {
    term: 'Operator assistant',
    definition: 'The endpoint that answers a plain-language question by choosing one read-only tool. The model only picks the tool and its arguments.',
    location: 'app/agent.py: ObservabilityAgent.ask; app/llm.py: OfflineModel.route',
  },
  {
    term: 'MCP tool',
    definition: 'A tool exposed over the Model Context Protocol. The four MCP tools call the same functions as the REST routes.',
    location: 'app/mcp_server.py: metrics_summary, metrics_breakdown, metrics_timeseries, trace_rebuild',
  },
];
