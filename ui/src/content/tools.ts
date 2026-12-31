// Versions are the pins in pyproject.toml (backend) and the ranges in package.json (UI). No Azure entries.
export interface ToolEntry {
  name: string;
  version: string;
  role: string;
  where: string;
}

export const TOOLS_BACKEND: ToolEntry[] = [
  { name: 'Python', version: '3.12 (python:3.12-slim)', role: 'Runtime for the API, the store, the tools and the MCP server.', where: 'Dockerfile, pyproject.toml' },
  { name: 'FastAPI', version: '0.169.0', role: 'HTTP routes, typed request and response models, /docs and /openapi.json.', where: 'app/main.py' },
  { name: 'Uvicorn', version: '0.38.0', role: 'ASGI server that runs the FastAPI app in the container.', where: 'Dockerfile (CMD)' },
  { name: 'Pydantic', version: '2.14.4', role: 'Validation of run, event and ask payloads (RunIn, EventIn, AskIn).', where: 'app/main.py' },
  { name: 'pydantic-settings', version: '2.10.1', role: 'Reads the OBS_ environment variables into Settings.', where: 'app/config.py' },
  { name: 'psycopg (binary)', version: '3.3.11', role: 'PostgreSQL driver used by PostgresStore.', where: 'app/store.py' },
  { name: 'MCP Python SDK (FastMCP)', version: '1.30.0', role: 'Serves the four metrics and trace tools over stdio.', where: 'app/mcp_server.py' },
  { name: 'boto3', version: '1.40.0', role: 'Clients for the CloudWatch sink and the Bedrock router. Used only when configured.', where: 'app/aws.py, app/llm.py' },
  { name: 'pytest', version: '8.4.1', role: 'Unit test runner (offline, no AWS credentials).', where: 'tests/unit/' },
  { name: 'httpx', version: '0.29.0', role: 'HTTP client used by the FastAPI test client.', where: 'tests/unit/test_api.py' },
  { name: 'pytest-cov', version: '6.2.1', role: 'Line coverage of app/.', where: 'pyproject.toml (test extra)' },
];

export const TOOLS_DATA: ToolEntry[] = [
  { name: 'PostgreSQL 16 with pgvector', version: 'pgvector/pgvector:pg16', role: 'Holds the records table (runs and events) as JSONB in the compose stack.', where: 'docker-compose.yml, app/store.py' },
];

export const TOOLS_UI: ToolEntry[] = [
  { name: 'React', version: '^18.3.1', role: 'Component model for every page of this UI.', where: 'ui/src' },
  { name: 'react-dom', version: '^18.3.1', role: 'Mounts the React tree into the page.', where: 'ui/src/main.tsx' },
  { name: 'React Router (react-router-dom)', version: '^7.18.8', role: 'Routes for the left menu and the Knowledge Base pages.', where: 'ui/src/App.tsx' },
  { name: 'Vite', version: '^7.3.8', role: 'Dev server, preview server and production build. Proxies /v1, /health, /openapi.json and /docs to the API.', where: 'ui/vite.config.ts' },
  { name: '@vitejs/plugin-react', version: '^4.3.4', role: 'React support for Vite.', where: 'ui/vite.config.ts' },
  { name: 'TypeScript', version: '^5.6.3', role: 'Type checking in npm run build (tsc --noEmit).', where: 'ui/tsconfig.json' },
  { name: 'Vitest', version: '^3.2.7', role: 'Offline UI tests (glossary, quiz, OpenAPI rendering, routing).', where: 'ui/src/**/*.test.tsx' },
  { name: 'Testing Library (react)', version: '^16.1.0', role: 'Renders components in tests and queries them by role and text.', where: 'ui/src/test' },
  { name: 'jsdom', version: '^31.3.0', role: 'Browser-like DOM for Vitest.', where: 'ui/vite.config.ts' },
  { name: 'Node.js', version: '22 (node:22-alpine)', role: 'Builds the UI image in the Dockerfile.', where: 'ui/Dockerfile' },
];
