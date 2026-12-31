import type { ErrorEnvelope } from './types';

/** Tenant sent on every call. The gateway sets this header in production; the demo seeds `tenant-demo`. */
export const TENANT_ID = 'tenant-demo';

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;

  constructor(status: number, envelope: Partial<ErrorEnvelope>) {
    super(envelope.message ?? `Request failed with status ${status}`);
    this.name = 'ApiError';
    this.status = status;
    this.code = envelope.code ?? `http_${status}`;
  }
}

/** Builds a same-origin relative URL with defined query params only. */
export function buildUrl(path: string, query?: Record<string, string | number | undefined>): string {
  if (!query) return path;
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value === undefined || value === '') continue;
    params.append(key, String(value));
  }
  const qs = params.toString();
  return qs ? `${path}?${qs}` : path;
}

/** One line an operator can paste into a ticket. */
export function formatApiError(err: unknown): string {
  if (err instanceof ApiError) return `${err.message} (${err.code})`;
  if (err instanceof Error) return err.message;
  return 'Unexpected error';
}

/** GET or POST a JSON endpoint of the API. Non-2xx responses throw ApiError with the {code, message} envelope. */
export async function api<T>(path: string, opts: { query?: Record<string, string | number | undefined>; signal?: AbortSignal } = {}): Promise<T> {
  const res = await fetch(buildUrl(path, opts.query), {
    headers: { Accept: 'application/json', 'X-Tenant-Id': TENANT_ID },
    signal: opts.signal,
  });
  const text = await res.text();
  const body: unknown = text ? safeJson(text) : null;
  if (!res.ok) {
    const env = (body && typeof body === 'object' ? body : {}) as Partial<ErrorEnvelope>;
    throw new ApiError(res.status, env);
  }
  return body as T;
}

export function safeJson(text: string): unknown {
  try {
    return JSON.parse(text);
  } catch {
    return text;
  }
}
