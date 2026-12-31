import { fireEvent, screen, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import fixture from '../test/openapi.fixture.json';
import { mockFetch, reply } from '../test/fetchMock';
import { renderAt } from '../test/render';
import { ApiReferencePage, responseModels } from './ApiReferencePage';
import { flattenOperations } from '../lib/openapi';
import type { OpenApiDocument } from '../api/types';

describe('ApiReferencePage', () => {
  it('renders every operation from /openapi.json with method, path, summary and models', async () => {
    mockFetch([['GET', '/openapi.json', reply(fixture)]]);
    renderAt(<ApiReferencePage />, '/api');

    const ops = flattenOperations(fixture as unknown as OpenApiDocument);
    await screen.findAllByText('/v1/runs', { selector: 'code' });
    const rows = Array.from(document.querySelectorAll('li.op-row')) as HTMLElement[];
    expect(rows).toHaveLength(ops.length);
    for (const o of ops) {
      const row = rows.find((r) => r.querySelector('code')?.textContent === o.path && within(r).queryByText(o.method) !== null);
      expect(row, `${o.method} ${o.path} is rendered`).toBeDefined();
      expect(within(row!).getByText(o.op.summary ?? '')).toBeInTheDocument();
    }
    expect(screen.getByRole('link', { name: 'Open Swagger UI' })).toHaveAttribute('href', '/docs');
    expect(screen.getByText(`${ops.length} of ${ops.length} operations`)).toBeInTheDocument();
  });

  it('shows request and response model names', async () => {
    mockFetch([['GET', '/openapi.json', reply(fixture)]]);
    renderAt(<ApiReferencePage />, '/api');
    expect(await screen.findByText('RunIn')).toBeInTheDocument();
    expect(responseModels({ responses: { '200': { content: { 'application/json': { schema: { $ref: '#/components/schemas/RunOut' } } } } } })).toEqual(['200 RunOut']);
  });

  it('filters the list by text', async () => {
    mockFetch([['GET', '/openapi.json', reply(fixture)]]);
    const { container } = renderAt(<ApiReferencePage />, '/api');
    await screen.findByText('/v1/agent/ask', { selector: 'code' });
    const box = container.querySelector('input[type="search"]') as HTMLInputElement;
    fireEvent.change(box, { target: { value: 'agent/ask' } });
    expect(screen.getByText('1 of 11 operations')).toBeInTheDocument();
  });

  it('shows an error banner when the document cannot be loaded', async () => {
    mockFetch([['GET', '/openapi.json', reply({ code: 'boom', message: 'down' }, 500)]]);
    renderAt(<ApiReferencePage />, '/api');
    expect(await screen.findByText(/down/)).toBeInTheDocument();
  });
});
