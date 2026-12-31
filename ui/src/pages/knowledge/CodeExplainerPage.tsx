import { EXCERPTS, FLOW, LAYOUT } from '../../content/codeExplainer';
import { KnowledgeTabs } from '../../components/KnowledgeTabs';
import { Card, PageHeader } from '../../components/ui';

export function CodeExplainerPage() {
  return (
    <>
      <PageHeader eyebrow="Knowledge Base" title="Code explainer" subtitle="How the code is laid out, what one request does, and short excerpts from the real files." />
      <KnowledgeTabs />

      <Card title="Layout, file by file" delay={0}>
        <div className="table-wrap">
          <table className="layout-table">
            <thead><tr><th>File</th><th>What it does</th></tr></thead>
            <tbody>
              {LAYOUT.map((f) => (
                <tr key={f.file}><td><code>{f.file}</code></td><td>{f.role}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <Card title="Request flow" delay={80}>
        <ol className="flow-steps">
          {FLOW.map((step, i) => (
            <li key={step} className="phase" style={{ animationDelay: `${i * 80}ms` }}>
              <span className="phase-badge">Step {i + 1}</span>
              <span>{step}</span>
            </li>
          ))}
        </ol>
      </Card>

      <Card title="Excerpts from the code" delay={160}>
        {EXCERPTS.map((ex) => (
          <figure className="excerpt" key={ex.title}>
            <figcaption><strong>{ex.title}</strong> <code className="small">{ex.file}</code></figcaption>
            <pre className="code-block">{ex.lines.join('\n')}</pre>
          </figure>
        ))}
        <p className="small muted">Lines are shown in file order. Blank lines and lines that are not needed are left out.</p>
      </Card>
    </>
  );
}
