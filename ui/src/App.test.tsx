import { screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import fixture from './test/openapi.fixture.json';
import App from './App';
import { mockFetch, reply } from './test/fetchMock';
import { renderAt } from './test/render';
import { NAV_GROUPS, LEARN_ITEM } from './components/AppShell';

const SUMMARY = {
  window: '24h', runs_total: 3, runs_by_status: { succeeded: 2, failed: 1 }, success_rate: 0.6667,
  latency_ms: { p50: 188.5, p95: 414.5, p99: 420, samples: 3 }, prompt_tokens: 100, completion_tokens: 50,
  estimated_cost_usd: 0.001, tool_calls: 2, policy_denials: 0, waiting_approval: 0,
};

const TRACE = {
  run_id: 'run-0001', trace_id: 'trace-run-0001',
  steps: [{ seq: 1, name: 'run.started', kind: 'run', event_type: 'run.started', start_ms: 0, duration_ms: 0, status: 'ok', attributes: {} }],
};

// Every left-menu item, with the heading the page must show.
const PAGES: [string, string][] = [
  ['Overview', 'Agent run overview'],
  ['API reference', 'API reference'],
  ['Term glossary', 'Term glossary'],
  ['About this Project', 'About this Project'],
  ['Tools & Frameworks', 'Tools & Frameworks'],
  ['Code explainer', 'Code explainer'],
  ['Check My Understanding', 'Check My Understanding'],
];

describe('routing and left menu', () => {
  it('lists the menu in the required order, with Check My Understanding last', () => {
    const labels = NAV_GROUPS.flatMap((g) => g.items.map((i) => i.label));
    expect(labels).toEqual(['Overview', 'API reference', 'Term glossary', 'About this Project', 'Tools & Frameworks', 'Code explainer']);
    expect(LEARN_ITEM.label).toBe('Check My Understanding');
  });

  it.each(PAGES)('renders the %s page at its route', async (label, heading) => {
    mockFetch([
      ['GET', '/health/ready', reply({ status: 'ok', model: 'offline', store: 'memory', metrics_sink: 'none' })],
      ['GET', '/v1/metrics/summary', SUMMARY],
      ['GET', '/v1/runs', [{ run_id: 'run-0001', trace_id: 'trace-run-0001', agent_name: 'support-triage', model: 'model-alpha', status: 'succeeded', created_at: '2026-12-31T10:00:00Z', latency_ms: 188.5 }]],
      ['GET', '/v1/runs/:id/trace', TRACE],
      ['GET', '/openapi.json', reply(fixture)],
    ]);
    const path = PAGES.findIndex(([l]) => l === label) === 0 ? '/' : undefined;
    renderAt(<App />, path ?? (label === 'API reference' ? '/api' : label === 'Check My Understanding' ? '/learn' : routeFor(label)));
    expect((await screen.findAllByText(heading)).length).toBeGreaterThan(0);
    const link = screen.getAllByRole('link', { name: label })[0];
    expect(link).toBeInTheDocument();
  });

  it('shows the KPI cards and the run trace on the overview', async () => {
    mockFetch([
      ['GET', '/health/ready', reply({ status: 'ok', model: 'offline', store: 'memory', metrics_sink: 'none' })],
      ['GET', '/v1/metrics/summary', SUMMARY],
      ['GET', '/v1/runs', [{ run_id: 'run-0001', trace_id: 'trace-run-0001', agent_name: 'support-triage', model: 'model-alpha', status: 'succeeded', created_at: '2026-12-31T10:00:00Z', latency_ms: 188.5 }]],
      ['GET', '/v1/runs/:id/trace', TRACE],
    ]);
    renderAt(<App />, '/');
    expect(await screen.findByTestId('kpi-grid')).toBeInTheDocument();
    expect(await screen.findByRole('table', { name: 'Run trace steps' })).toBeInTheDocument();
    expect(screen.getByText('run.started')).toBeInTheDocument();
  });
});

function routeFor(label: string): string {
  const map: Record<string, string> = {
    'Term glossary': '/knowledge/glossary',
    'About this Project': '/knowledge/about',
    'Tools & Frameworks': '/knowledge/tools',
    'Code explainer': '/knowledge/code',
  };
  return map[label] ?? '/';
}
