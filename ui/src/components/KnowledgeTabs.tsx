import { NavLink } from 'react-router-dom';

const TABS = [
  { to: '/knowledge/glossary', label: 'Term glossary' },
  { to: '/knowledge/about', label: 'About this Project' },
  { to: '/knowledge/tools', label: 'Tools & Frameworks' },
  { to: '/knowledge/code', label: 'Code explainer' },
];

/** Tab strip shown on every Knowledge Base page. The same four items are in the left menu. */
export function KnowledgeTabs() {
  return (
    <nav className="tabbar" aria-label="Knowledge Base sections">
      {TABS.map((t) => (
        <NavLink key={t.to} to={t.to} className={({ isActive }) => `tab ${isActive ? 'tab-active' : ''}`}>
          {t.label}
        </NavLink>
      ))}
    </nav>
  );
}
