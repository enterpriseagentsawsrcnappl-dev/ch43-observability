import { useState } from 'react';
import { api } from '../api/client';
import type { RunSummary, RunTrace, Summary, Window } from '../api/types';
import { ObservabilityFlow } from '../components/ObservabilityFlow';
import { KpiCard, Ring } from '../components/Infographic';
import { BarRow, Card, EmptyState, ErrorBanner, PageHeader, Skeleton, TabBar } from '../components/ui';
import { useAsync } from '../hooks/useAsync';

const WINDOWS: { id: Window; label: string }[] = [
  { id: '1h', label: 'Last hour' },
  { id: '24h', label: 'Last 24 hours' },
  { id: '7d', label: 'Last 7 days' },
];

const fmtMs = (v: number | null) => (v === null ? '-' : `${v.toFixed(1)} ms`);
const fmtUsd = (n: number) => `$${n.toFixed(4)}`;

/** Overview: KPI cards, latency percentiles, a run picker and the run trace, all from the API. */
export function OverviewPage() {
  const [win, setWin] = useState<Window>('24h');
  const summary = useAsync(() => api<Summary>('/v1/metrics/summary', { query: { window: win } }), [win]);
  const runs = useAsync(() => api<RunSummary[]>('/v1/runs'), []);
  const [picked, setPicked] = useState<string | null>(null);
  const runId = picked ?? runs.data?.[0]?.run_id ?? null;
  const trace = useAsync(
    () => (runId ? api<RunTrace>(`/v1/runs/${encodeURIComponent(runId)}/trace`) : Promise.resolve(null)),
    [runId],
  );

  const s = summary.data;
  const p95 = s?.latency_ms.p95 ?? null;
  const maxLatency = Math.max(1, s?.latency_ms.p99 ?? 1);

  return (
    <>
      <PageHeader
        eyebrow="Observability"
        title="Agent run overview"
        subtitle="KPIs, latency percentiles and one run trace, read from the API (GET /v1/metrics/summary, GET /v1/runs/{run_id}/trace)."
        actions={<TabBar tabs={WINDOWS} active={win} onChange={setWin} label="Time window" />}
      />

      <Card title="How a run reaches this page" delay={0}>
        <ObservabilityFlow />
      </Card>

      {summary.error !== null && <ErrorBanner error={summary.error} onRetry={summary.reload} />}
      {!s && summary.loading && <Skeleton lines={4} />}

      {s && (
        <div className="kpi-grid" data-testid="kpi-grid">
          <KpiCard label="Runs" value={s.runs_total} icon="runs" hint={`${s.runs_by_status.waiting_approval ?? 0} waiting approval`} tone="accent" delay={0} />
          <KpiCard label="Success rate" value={s.success_rate === null ? null : s.success_rate * 100} format={(n) => `${n.toFixed(1)}%`} icon="check" hint="succeeded / finished" tone="good" delay={60} />
          <KpiCard label="Latency p95" value={p95} format={(n) => `${n.toFixed(1)} ms`} icon="refresh" hint={`${s.latency_ms.samples} samples`} tone="warn" delay={120} />
          <KpiCard label="Tool calls" value={s.tool_calls} icon="tools" hint="tool.call.requested events" tone="info" delay={180} />
          <KpiCard label="Policy denials" value={s.policy_denials} icon="shield" hint="policy.decision = deny" tone="bad" delay={240} />
          <KpiCard label="Estimated cost" value={s.estimated_cost_usd} format={fmtUsd} icon="download" hint={`${s.prompt_tokens + s.completion_tokens} tokens`} tone="accent" delay={300} />
        </div>
      )}

      <div className="grid-2">
        <Card title="Latency percentiles" delay={120} aside={<span className="muted small">{win}</span>}>
          {s && s.latency_ms.samples > 0 ? (
            <>
              <BarRow label="p50 (median)" value={s.latency_ms.p50 ?? 0} max={maxLatency} display={fmtMs(s.latency_ms.p50)} tone="good" />
              <BarRow label="p95" value={s.latency_ms.p95 ?? 0} max={maxLatency} display={fmtMs(s.latency_ms.p95)} tone="warn" />
              <BarRow label="p99" value={s.latency_ms.p99 ?? 0} max={maxLatency} display={fmtMs(s.latency_ms.p99)} tone="bad" />
              <p className="small muted">Linear interpolation between closest ranks, the same as PostgreSQL percentile_cont.</p>
            </>
          ) : s ? (
            <EmptyState title="No latency samples" text="No runs in this window have a latency." icon="runs" />
          ) : (
            <Skeleton />
          )}
        </Card>

        <Card title="Success" delay={180}>
          <div className="ring-wrap">
            <Ring fraction={s?.success_rate ?? null} label="Success rate" />
            <div>
              {s && Object.entries(s.runs_by_status).map(([status, n]) => (
                <p key={status} className="small"><span className={`status-dot status-${status}`} /> {status.replace(/_/g, ' ')}: <strong>{n}</strong></p>
              ))}
            </div>
          </div>
        </Card>
      </div>

      <Card
        title="Run trace"
        delay={240}
        aside={
          runs.data && runs.data.length > 0 ? (
            <label className="field-inline small">
              Run{' '}
              <select value={runId ?? ''} onChange={(e) => setPicked(e.target.value)} aria-label="Choose a run">
                {runs.data.map((r) => (
                  <option key={r.run_id} value={r.run_id}>{r.run_id} · {r.agent_name} · {r.status}</option>
                ))}
              </select>
            </label>
          ) : null
        }
      >
        {runs.error !== null && <ErrorBanner error={runs.error} onRetry={runs.reload} />}
        {trace.error !== null && <ErrorBanner error={trace.error} onRetry={trace.reload} />}
        {!runId && runs.loading && <Skeleton />}
        {runId && trace.data && trace.data.steps.length === 0 && (
          <EmptyState title="No steps recorded" text={`Run ${runId} has no events.`} icon="runs" />
        )}
        {trace.data && trace.data.steps.length > 0 && <TraceView steps={trace.data.steps} />}
        {trace.loading && !trace.data && <Skeleton lines={5} />}
      </Card>
    </>
  );
}

function TraceView({ steps }: { steps: RunTrace['steps'] }) {
  const total = Math.max(1, ...steps.map((st) => st.start_ms + st.duration_ms));
  return (
    <div className="waterfall" role="table" aria-label="Run trace steps">
      <div className="wf-row wf-head" role="row">
        <span role="columnheader">Step</span>
        <span role="columnheader">Timing (ms from first event)</span>
        <span role="columnheader">Duration</span>
      </div>
      {steps.map((st, i) => {
        const left = (st.start_ms / total) * 100;
        const width = Math.max(1.5, (st.duration_ms / total) * 100);
        const cls = st.status === 'denied' ? 'wf-denied' : st.status === 'error' ? 'wf-error' : 'wf-bar-ok';
        return (
          <div className="wf-row" role="row" key={st.seq} style={{ animation: `slide-in 0.4s ease ${i * 50}ms both` }}>
            <span className="wf-name" role="cell">
              <span className="step-index">{st.seq}</span>
              {st.name}
              {st.status !== 'ok' && <span className="pill pill-bad pill-inline">{st.status}</span>}
            </span>
            <span className="wf-track" role="cell" aria-hidden="true">
              <span className={`wf-bar ${cls}`} style={{ left: `${left}%`, width: `${width}%` }} />
            </span>
            <span className="wf-dur" role="cell">{st.duration_ms} ms</span>
          </div>
        );
      })}
    </div>
  );
}
