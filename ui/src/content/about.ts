// Content of the "About this Project" page. Statements are checked against README.md and the code.
export const PRD_PATH = '../../../PRDs/PRD-CH43-OBSERVABILITY.md';
export const PRD_ID = 'PRD-CH43-OBSERVABILITY';

export const PURPOSE =
  'Show how agents perform across runs. The API records agent runs and their events, then reports run counts, ' +
  'success rate, latency percentiles (p50, p95, p99), breakdowns by agent and by model, hourly time series, and one ' +
  'run trace rebuilt in step order. An operator assistant answers the same questions in plain language.';

export const IMPLEMENTED: string[] = [
  'Record runs (POST /v1/runs) and events (POST /v1/runs/{run_id}/events) with idempotent writes and 409 on conflicting content',
  'Summary with run counts, success rate, latency p50/p95/p99, tokens, cost, tool calls and policy denials',
  'Breakdown by agent or by model, and hourly time series with empty hours as zeros',
  'Trace rebuilt in stored sequence order, with start offsets and durations',
  'Masking of e-mail, card-like and phone-like values before storage and before replies',
  'Tenant scope from the X-Tenant-Id header, on every route except the health checks',
  'Publish of KPI values to a metrics sink (none by default; CloudWatch adapter behind an interface)',
  'Operator assistant (POST /v1/agent/ask) with a deterministic offline model',
  'Four MCP tools in app/mcp_server.py: metrics.summary, metrics.breakdown, metrics.timeseries, trace.rebuild',
  'Docker compose stack: the API and PostgreSQL 16 with pgvector, plus this UI',
];

// Quoted from README.md, section "Not exercised", without changes.
export const NOT_EXERCISED: string[] = [
  'AWS adapters: the CloudWatch sink (`app/aws.py`) and the Bedrock router (`app/llm.py`) are tested only with fake clients. No real AWS call is made.',
  'Live compose stack: Docker was not running when this project was built. `docker compose config` validates, but the containers were not started, and the PostgreSQL store path has not run.',
  'Live AWS acceptance tests (PRD week 3), CloudWatch dashboards, and the runbook.',
  'Load test at production volume. The budget check uses 2,000 synthetic runs only.',
];

export const NOT_EXERCISED_NOTE =
  'The README also records a later compose check (31 Dec 2026): the API and PostgreSQL containers started and GET /health/live returned HTTP 200.';

export const NOT_IMPLEMENTED: string[] = [
  'DynamoDB event store. The PRD names DynamoDB; this project uses the PostgreSQL records table behind the same Store interface.',
  'AWS X-Ray or an OpenTelemetry exporter. The trace is rebuilt from stored events, and each response carries X-Request-Latency-Ms.',
  'Dashboards and alerts (out of scope in the PRD).',
  'Azure: not used.',
];

export interface Criterion {
  criterion: string;
  status: 'Met' | 'Met for test data' | 'Open';
  evidence: string;
}

// PRD section 8 acceptance criteria, with the named test that covers each one.
export const CRITERIA: Criterion[] = [
  {
    criterion: 'Latency percentiles match a reference calculation on a fixed test dataset',
    status: 'Met',
    evidence: 'test_latency_percentiles_match_reference_calculation (p50 188.5 ms, p95 414.5 ms)',
  },
  {
    criterion: 'A rebuilt trace reproduces the stored step order',
    status: 'Met',
    evidence: 'test_rebuilt_trace_reproduces_stored_step_order',
  },
  {
    criterion: 'No personal data appears in metric labels in tests',
    status: 'Met',
    evidence: 'test_no_personal_data_in_metric_labels',
  },
  {
    criterion: 'The summary endpoint responds within the agreed limit for the test dataset',
    status: 'Met for test data',
    evidence: 'test_summary_endpoint_within_latency_budget (2,000 synthetic runs). Production volume is not tested.',
  },
];
