import { CountUp } from './ui';
import type { IconName } from './icons';
import { Icon } from './icons';

export type Tone = 'accent' | 'good' | 'warn' | 'bad' | 'info';

/** KPI card: icon badge, animated value and a hint line. Colour comes from the tone class. */
export function KpiCard({
  label,
  value,
  format,
  hint,
  icon,
  tone = 'accent',
  delay = 0,
}: {
  label: string;
  value: number | null;
  format?: (n: number) => string;
  hint: string;
  icon: IconName;
  tone?: Tone;
  delay?: number;
}) {
  return (
    <article className={`kpi kpi-${tone} enter`} style={{ animationDelay: `${delay}ms` }}>
      <span className="kpi-icon" aria-hidden="true"><Icon name={icon} size={18} /></span>
      <p className="kpi-label">{label}</p>
      <p className="kpi-value">{value === null ? <span className="muted">no data</span> : <CountUp value={value} format={format} />}</p>
      <p className="kpi-hint">{hint}</p>
    </article>
  );
}

/** Ring that fills to a fraction (0 to 1). Used for the success rate. */
export function Ring({ fraction, label }: { fraction: number | null; label: string }) {
  const r = 34;
  const c = 2 * Math.PI * r;
  const f = fraction === null ? 0 : Math.max(0, Math.min(1, fraction));
  return (
    <svg className="ring" viewBox="0 0 90 90" role="img" aria-label={`${label}: ${fraction === null ? 'no data' : `${Math.round(f * 100)} percent`}`}>
      <circle cx="45" cy="45" r={r} className="ring-track" />
      <circle cx="45" cy="45" r={r} className="ring-fill" strokeDasharray={`${c * f} ${c}`} transform="rotate(-90 45 45)" />
      <text x="45" y="50" textAnchor="middle" className="ring-text">{fraction === null ? '-' : `${Math.round(f * 100)}%`}</text>
    </svg>
  );
}
