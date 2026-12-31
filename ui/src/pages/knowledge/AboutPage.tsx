import { CRITERIA, IMPLEMENTED, NOT_EXERCISED, NOT_EXERCISED_NOTE, NOT_IMPLEMENTED, PRD_ID, PRD_PATH, PURPOSE } from '../../content/about';
import { KnowledgeTabs } from '../../components/KnowledgeTabs';
import { Card, PageHeader } from '../../components/ui';

const TONE: Record<string, string> = { Met: 'pill-good', 'Met for test data': 'pill-info', Open: 'pill-warn' };

export function AboutPage() {
  return (
    <>
      <PageHeader eyebrow="Knowledge Base" title="About this Project" subtitle="What the project is for, what it does, what it does not do, and the PRD it answers to." />
      <KnowledgeTabs />

      <div className="grid-2">
        <Card title="Purpose" delay={0}>
          <p>{PURPOSE}</p>
          <p className="small">
            PRD: <strong>{PRD_ID}</strong> at <code>{PRD_PATH}</code> (relative to this folder).
          </p>
        </Card>

        <Card title="What is implemented" delay={60}>
          <ul className="check-list">
            {IMPLEMENTED.map((item) => (
              <li key={item}><span className="check-mark" aria-hidden="true">✓</span> {item}</li>
            ))}
          </ul>
        </Card>
      </div>

      <div className="grid-2">
        <Card title="What is not implemented" delay={120}>
          <ul className="cross-list">
            {NOT_IMPLEMENTED.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </Card>

        <Card title="Not exercised (from the README)" delay={180}>
          <ul className="cross-list">
            {NOT_EXERCISED.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
          <p className="small muted">{NOT_EXERCISED_NOTE}</p>
        </Card>
      </div>

      <Card title="PRD acceptance criteria" delay={240}>
        <div className="table-wrap">
          <table className="criteria-table">
            <thead>
              <tr><th>Criterion</th><th>Status</th><th>Evidence</th></tr>
            </thead>
            <tbody>
              {CRITERIA.map((c) => (
                <tr key={c.criterion}>
                  <td>{c.criterion}</td>
                  <td><span className={`pill ${TONE[c.status] ?? 'pill-neutral'}`}><span className="pill-dot" aria-hidden="true" />{c.status}</span></td>
                  <td className="small">{c.evidence}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </>
  );
}
