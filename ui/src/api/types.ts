// Response shapes of the ch43 API (app/main.py). Field names match the Pydantic models in main.py.

export type Window = '1h' | '24h' | '7d';

export interface ErrorEnvelope {
  code: string;
  message: string;
}

export interface LatencyStats {
  p50: number | null;
  p95: number | null;
  p99: number | null;
  samples: number;
}

export interface Summary {
  window: Window;
  runs_total: number;
  runs_by_status: Record<string, number>;
  success_rate: number | null;
  latency_ms: LatencyStats;
  prompt_tokens: number;
  completion_tokens: number;
  estimated_cost_usd: number;
  tool_calls: number;
  policy_denials: number;
  waiting_approval: number;
}

export interface BreakdownRow {
  label: string;
  runs?: number | null;
  calls?: number | null;
  success_rate?: number | null;
  tokens?: number | null;
  latency_ms_p95?: number | null;
  estimated_cost_usd: number;
}

export interface Breakdown {
  window: Window;
  by: 'agent' | 'model';
  rows: BreakdownRow[];
}

export interface RunSummary {
  run_id: string;
  trace_id: string;
  agent_name: string;
  model: string;
  status: string;
  created_at: string;
  latency_ms: number | null;
}

export interface TraceStep {
  seq: number;
  name: string;
  kind: string;
  event_type: string;
  start_ms: number;
  duration_ms: number;
  status: string;
  attributes: Record<string, unknown>;
}

export interface RunTrace {
  run_id: string;
  trace_id: string;
  steps: TraceStep[];
}

export interface AskAnswer {
  answer: string;
  tool: string;
  args: Record<string, unknown>;
  steps: string[];
}

// OpenAPI document shape (only the parts the API reference reads).
export interface OpenApiSchemaRef {
  $ref?: string;
  type?: string;
}

export interface OpenApiMediaType {
  schema?: OpenApiSchemaRef;
}

export interface OpenApiOperation {
  summary?: string;
  description?: string;
  operationId?: string;
  tags?: string[];
  requestBody?: { content?: Record<string, OpenApiMediaType> };
  responses?: Record<string, { description?: string; content?: Record<string, OpenApiMediaType> }>;
}

export interface OpenApiDocument {
  openapi?: string;
  info?: { title?: string; version?: string; description?: string };
  paths: Record<string, Partial<Record<'get' | 'post' | 'put' | 'patch' | 'delete', OpenApiOperation>>>;
}
