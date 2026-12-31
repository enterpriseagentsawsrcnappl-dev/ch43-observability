import { describe, expect, it } from 'vitest';
import fixture from '../test/openapi.fixture.json';
import type { OpenApiDocument } from '../api/types';
import { filterOperations, flattenOperations, groupByTag, requestSchemaName } from './openapi';

const doc = fixture as unknown as OpenApiDocument;

// The routes declared in app/main.py (method, path). Health routes are in the same document.
const ROUTES_IN_MAIN_PY: [string, string][] = [
  ['GET', '/health/live'],
  ['GET', '/health/ready'],
  ['POST', '/v1/runs'],
  ['GET', '/v1/runs'],
  ['POST', '/v1/runs/{run_id}/events'],
  ['GET', '/v1/runs/{run_id}/trace'],
  ['GET', '/v1/metrics/summary'],
  ['GET', '/v1/metrics/breakdown'],
  ['GET', '/v1/metrics/timeseries'],
  ['POST', '/v1/metrics/publish'],
  ['POST', '/v1/agent/ask'],
];

describe('openapi helpers', () => {
  it('flattens every operation in the document', () => {
    const ops = flattenOperations(doc);
    expect(ops).toHaveLength(ROUTES_IN_MAIN_PY.length);
  });

  it('contains every route declared in app/main.py with the same method', () => {
    const ops = flattenOperations(doc).map((o) => `${o.method} ${o.path}`);
    for (const [method, path] of ROUTES_IN_MAIN_PY) {
      expect(ops).toContain(`${method} ${path}`);
    }
  });

  it('gives every operation a summary and at least one tag', () => {
    for (const o of flattenOperations(doc)) {
      expect(o.op.summary, `${o.method} ${o.path}`).toBeTruthy();
      expect(o.op.tags?.length ?? 0, `${o.method} ${o.path}`).toBeGreaterThan(0);
    }
  });

  it('groups by tag in the requested order', () => {
    const groups = groupByTag(flattenOperations(doc), ['health', 'runs', 'metrics', 'agent']);
    expect(groups.map(([t]) => t)).toEqual(['health', 'runs', 'metrics', 'agent']);
  });

  it('filters by path, method and summary text', () => {
    const ops = flattenOperations(doc);
    expect(filterOperations(ops, '/v1/agent').map((o) => o.path)).toEqual(['/v1/agent/ask']);
    expect(filterOperations(ops, '')).toHaveLength(ops.length);
    expect(filterOperations(ops, 'no-such-thing')).toHaveLength(0);
  });

  it('names the request model of a POST route', () => {
    const post = flattenOperations(doc).find((o) => o.method === 'POST' && o.path === '/v1/runs');
    expect(post).toBeDefined();
    expect(requestSchemaName(post!.op)).toBe('RunIn');
  });
});
