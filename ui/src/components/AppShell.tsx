import { useEffect, useState } from 'react';
import { NavLink, Outlet, useLocation } from 'react-router-dom';
import { api, TENANT_ID } from '../api/client';
import { useAsync } from '../hooks/useAsync';
import { Icon, type IconName } from './icons';
import { StatusPill } from './ui';

interface NavItem {
  to: string;
  label: string;
  icon: IconName;
  end?: boolean;
}

export interface NavGroup {
  id: string;
  label: string;
  items: NavItem[];
}

/** Left navigation. Order matters: it is the order users see on screen. */
export const NAV_GROUPS: NavGroup[] = [
  {
    id: 'main',
    label: 'Observability',
    items: [
      { to: '/', label: 'Overview', icon: 'dashboard', end: true },
      { to: '/api', label: 'API reference', icon: 'api' },
    ],
  },
  {
    id: 'knowledge',
    label: 'Knowledge Base',
    items: [
      { to: '/knowledge/glossary', label: 'Term glossary', icon: 'glossary' },
      { to: '/knowledge/about', label: 'About this Project', icon: 'about' },
      { to: '/knowledge/tools', label: 'Tools & Frameworks', icon: 'tools' },
      { to: '/knowledge/code', label: 'Code explainer', icon: 'code' },
    ],
  },
];

/** Check My Understanding sits at the bottom of the left menu. */
export const LEARN_ITEM: NavItem = { to: '/learn', label: 'Check My Understanding', icon: 'learn' };

export function AppShell() {
  const location = useLocation();
  const [navOpen, setNavOpen] = useState(false);
  const health = useAsync(() => api<{ status: string }>('/health/ready'), []);

  useEffect(() => setNavOpen(false), [location.pathname]);

  return (
    <div className={`shell ${navOpen ? 'nav-open' : ''}`}>
      <aside className="sidebar" id="primary-nav" aria-label="Primary">
        <div className="brand">
          <span className="brand-mark" aria-hidden="true">
            <Icon name="runs" size={20} />
          </span>
          <div>
            <strong>Run Metrics</strong>
            <span className="brand-sub">Agent observability (ch43)</span>
          </div>
        </div>
        <nav aria-label="Main navigation" className="nav">
          {NAV_GROUPS.map((group) => (
            <div className="nav-group" key={group.id}>
              <p className="nav-label" id={`nav-${group.id}`}>{group.label}</p>
              <ul aria-labelledby={`nav-${group.id}`}>
                {group.items.map((item) => (
                  <li key={item.to}>
                    <NavLink to={item.to} end={item.end} className={({ isActive }) => `nav-link ${isActive ? 'nav-link-active' : ''}`}>
                      <Icon name={item.icon} />
                      <span>{item.label}</span>
                    </NavLink>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </nav>
        <div className="nav-footer">
          <hr className="nav-divider" />
          <NavLink to={LEARN_ITEM.to} className={({ isActive }) => `nav-link ${isActive ? 'nav-link-active' : ''}`}>
            <Icon name={LEARN_ITEM.icon} />
            <span>{LEARN_ITEM.label}</span>
          </NavLink>
        </div>
      </aside>

      <div className="main-col">
        <header className="topbar">
          <button
            type="button"
            className="btn btn-ghost btn-icon nav-toggle"
            aria-expanded={navOpen}
            aria-controls="primary-nav"
            onClick={() => setNavOpen((v) => !v)}
            aria-label="Toggle navigation"
          >
            <Icon name="menu" />
          </button>
          <div className="topbar-meta">
            <span className="chip" title="Tenant sent in the X-Tenant-Id header">
              <span className="chip-label">Tenant</span> {TENANT_ID}
            </span>
            {health.error !== null ? (
              <StatusPill status="unavailable" label="API unavailable" />
            ) : (
              <StatusPill status={health.data?.status === 'ok' ? 'ok' : 'queued'} label={health.data ? 'API ready' : 'checking API'} />
            )}
          </div>
        </header>
        <main id="main" className="content" key={location.pathname} tabIndex={-1}>
          <Outlet />
        </main>
      </div>
    </div>
  );
}
