import { TOOLS_BACKEND, TOOLS_DATA, TOOLS_UI, type ToolEntry } from '../../content/tools';
import { KnowledgeTabs } from '../../components/KnowledgeTabs';
import { Card, PageHeader } from '../../components/ui';

const SECTIONS: { title: string; items: ToolEntry[] }[] = [
  { title: 'Backend (Python API, pyproject.toml)', items: TOOLS_BACKEND },
  { title: 'Data and runtime (docker-compose.yml)', items: TOOLS_DATA },
  { title: 'UI (ui/package.json)', items: TOOLS_UI },
];

export function ToolsPage() {
  return (
    <>
      <PageHeader eyebrow="Knowledge Base" title="Tools & Frameworks" subtitle="Each tool, library or framework the project uses, with its version and its role." />
      <KnowledgeTabs />
      {SECTIONS.map((section, si) => (
        <Card key={section.title} title={section.title} delay={si * 80}>
          <div className="tool-grid">
            {section.items.map((t, i) => (
              <article className="tool-card" key={t.name} style={{ animationDelay: `${i * 40}ms` }}>
                <h3>{t.name}</h3>
                <p className="chip chip-muted">{t.version}</p>
                <p className="small">{t.role}</p>
                <p className="small muted">Where: <code>{t.where}</code></p>
              </article>
            ))}
          </div>
        </Card>
      ))}
    </>
  );
}
