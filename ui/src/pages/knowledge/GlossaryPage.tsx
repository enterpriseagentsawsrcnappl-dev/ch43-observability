import { useMemo, useState } from 'react';
import { GLOSSARY } from '../../content/glossary';
import { KnowledgeTabs } from '../../components/KnowledgeTabs';
import { Card, EmptyState, PageHeader } from '../../components/ui';

export function GlossaryPage() {
  const [query, setQuery] = useState('');
  const terms = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return GLOSSARY;
    return GLOSSARY.filter((t) => `${t.term} ${t.definition} ${t.location}`.toLowerCase().includes(q));
  }, [query]);

  return (
    <>
      <PageHeader eyebrow="Knowledge Base" title="Term glossary" subtitle={`${GLOSSARY.length} terms from this project, each with the place it appears in the code.`} />
      <KnowledgeTabs />
      <label className="search-box">
        <span className="sr-only">Search terms</span>
        <input type="search" placeholder="Search terms" value={query} onChange={(e) => setQuery(e.target.value)} />
      </label>
      {terms.length === 0 && <EmptyState title="No matching term" text="Try another word." icon="glossary" />}
      <div className="grid-2">
        {terms.map((t, i) => (
          <Card key={t.term} delay={Math.min(i, 8) * 40} className="term-card">
            <dl className="term">
              <dt>{t.term}</dt>
              <dd>{t.definition}</dd>
              <dd className="where">Where: <code>{t.location}</code></dd>
            </dl>
          </Card>
        ))}
      </div>
    </>
  );
}
