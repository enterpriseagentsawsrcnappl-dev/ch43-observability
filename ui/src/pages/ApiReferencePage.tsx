import { useMemo, useState } from 'react';
import { api } from '../api/client';
import type { OpenApiDocument, OpenApiOperation } from '../api/types';
import { Card, EmptyState, ErrorBanner, PageHeader, Skeleton } from '../components/ui';
import { useAsync } from '../hooks/useAsync';
import { filterOperations, flattenOperations, groupByTag, requestSchemaName, type FlatOperation } from '../lib/openapi';

const TAG_ORDER = ['health', 'runs', 'metrics', 'agent'];

/** Response models of an operation, as "201 RunOut" style labels. */
export function responseModels(op: OpenApiOperation): string[] {
  return Object.entries(op.responses ?? {}).map(([code, res]) => {
    const schema = res.content?.['application/json']?.schema;
    const name = schema?.$ref ? schema.$ref.split('/').pop() : schema?.type;
    return name ? `${code} ${name}` : code;
  });
}

/** API reference: every operation in /openapi.json, grouped by tag, with a link to Swagger UI. */
export function ApiReferencePage() {
  const doc = useAsync(() => api<OpenApiDocument>('/openapi.json'), []);
  const [query, setQuery] = useState('');

  const all = useMemo(() => (doc.data ? flattenOperations(doc.data) : []), [doc.data]);
  const shown = useMemo(() => filterOperations(all, query), [all, query]);
  const groups = useMemo(() => groupByTag(shown, TAG_ORDER), [shown]);

  return (
    <>
      <PageHeader
        eyebrow="Developer"
        title="API reference"
        subtitle="Every operation in the OpenAPI document served by the API. Try a call in Swagger UI."
        actions={
          <div className="page-links">
            <a className="btn btn-primary" href="/docs" target="_blank" rel="noreferrer">Open Swagger UI</a>
            <a className="btn btn-ghost" href="/openapi.json" target="_blank" rel="noreferrer">openapi.json</a>
          </div>
        }
      />

      {doc.error !== null && <ErrorBanner error={doc.error} onRetry={doc.reload} />}
      {doc.loading && !doc.data && <Skeleton lines={6} />}

      {doc.data && (
        <>
          <div className="api-toolbar">
            <label className="search-box">
              <span className="sr-only">Filter operations</span>
              <input
                type="search"
                placeholder="Filter by method, path, tag or summary"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
              />
            </label>
            <span className="small muted">{shown.length} of {all.length} operations</span>
          </div>

          {groups.length === 0 && <EmptyState title="No operation matches" text="Clear the filter to see all operations." icon="api" />}

          {groups.map(([tag, items], gi) => (
            <Card key={tag} title={<>{tag} <span className="muted small">({items.length})</span></>} delay={gi * 60}>
              <ul className="op-list">
                {items.map((item) => (
                  <OperationRow key={`${item.method} ${item.path}`} item={item} />
                ))}
              </ul>
            </Card>
          ))}
        </>
      )}
    </>
  );
}

function OperationRow({ item }: { item: FlatOperation }) {
  const request = requestSchemaName(item.op);
  const responses = responseModels(item.op);
  return (
    <li className="op-row">
      <span className={`method method-${item.method.toLowerCase()}`}>{item.method}</span>
      <div className="op-main">
        <code className="op-path">{item.path}</code>
        <p className="op-summary">{item.op.summary ?? 'No summary'}</p>
        <p className="small muted">
          tags: {(item.op.tags ?? []).join(', ') || '-'}
          {request && <> · request: <strong>{request}</strong></>}
        </p>
        <p className="small muted">responses: {responses.join(' · ') || '-'}</p>
      </div>
    </li>
  );
}
