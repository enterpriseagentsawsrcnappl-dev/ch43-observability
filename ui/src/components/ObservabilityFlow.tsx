import { useReducedMotion } from '../hooks/useReducedMotion';

// Five stages of one request. Dots travel along the paths with SMIL animateMotion;
// under prefers-reduced-motion the paths are drawn but no dot moves.
const NODES = [
  { id: 'agent', x: 20, label: 'Agent runtime', sub: 'writes runs and events' },
  { id: 'api', x: 200, label: 'FastAPI routes', sub: 'X-Tenant-Id, Pydantic' },
  { id: 'tools', x: 380, label: 'tools.py', sub: 'mask, dedupe, percentiles' },
  { id: 'store', x: 560, label: 'Store', sub: 'PostgreSQL records (JSONB)' },
  { id: 'views', x: 740, label: 'Views', sub: 'UI, MCP, operator ask' },
];
const Y = 70;
const W = 170;
const H = 110;

export function ObservabilityFlow() {
  const reduced = useReducedMotion();
  return (
    <figure className="arch" aria-label="Request flow from agent runs through the API and tools to the store and views">
      <svg className="arch-svg" viewBox="0 0 930 196" role="img" aria-labelledby="flow-title">
        <title id="flow-title">Agent runs flow through the API and tools to the store, and out to views</title>
        {NODES.slice(0, -1).map((n, i) => {
          const next = NODES[i + 1];
          const d = `M${n.x + W},${Y + H / 2} L${next.x},${Y + H / 2}`;
          return (
            <g key={`edge-${n.id}`}>
              <path id={`path-${i}`} d={d} className="flow-line" fill="none" stroke="var(--accent)" />
              {!reduced && (
                <circle r="5" className="flow-dot" aria-hidden="true">
                  <animateMotion dur={`${2.4 + i * 0.3}s`} repeatCount="indefinite" path={d} />
                </circle>
              )}
            </g>
          );
        })}
        {NODES.map((n) => (
          <g key={n.id} className="arch-node" transform={`translate(${n.x}, ${Y})`}>
            <rect width={W} height={H} rx={14} />
            <text x={W / 2} y={44} textAnchor="middle" className="node-label">{n.label}</text>
            <text x={W / 2} y={70} textAnchor="middle" className="node-sub">{n.sub}</text>
          </g>
        ))}
      </svg>
      <figcaption className="small muted">
        Each stage is one file or one route group. The UI reads the same routes that the agent writes through.
      </figcaption>
    </figure>
  );
}
