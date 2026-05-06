import React, { Suspense, lazy } from 'react';
import { BrowserRouter, Routes, Route, NavLink, useLocation } from 'react-router-dom';
import PipelineOutputSync from './components/PipelineOutputSync.jsx';
import './index.css';

function loadPage(importer) {
  return lazy(() =>
    importer().catch((err) => {
      console.error('Chunk load failed — refresh the page or re-run npm install.', err);
      return {
        default: function ChunkError() {
          return (
            <div className="empty-state" style={{ minHeight: 240 }}>
              <div className="empty-title">Could not load this screen</div>
              <div className="empty-sub" style={{ maxWidth: 420 }}>
                A JavaScript chunk failed to load (often a stale dev-server cache or network interruption).
                Refresh the page. If it persists, stop the dev server and run <code className="mono">npm install</code> then <code className="mono">npm start</code> again.
              </div>
            </div>
          );
        },
      };
    })
  );
}

const Overview      = loadPage(() => import('./pages/Overview.jsx'));
const Waterfall     = loadPage(() => import('./pages/Waterfall.jsx'));
const LeakageScores = loadPage(() => import('./pages/LeakageScores.jsx'));
const ModelMetrics  = loadPage(() => import('./pages/ModelMetrics.jsx'));
const Insights      = loadPage(() => import('./pages/Insights.jsx'));
const Outputs       = loadPage(() => import('./pages/Outputs.jsx'));
const Pipeline      = loadPage(() => import('./pages/Pipeline.jsx'));
const AIQuery       = loadPage(() => import('./pages/AIQuery.jsx'));
const ReportWriter  = loadPage(() => import('./pages/ReportWriter.jsx'));
const SetupWizard   = loadPage(() => import('./pages/SetupWizard.jsx'));

function RouteFallback() {
  return (
    <div
      className="route-loading-fallback"
      style={{
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        padding: '64px 24px',
        minHeight: 200,
        color: 'var(--text-secondary)',
      }}
    >
      <span className="spinner" style={{ width: 28, height: 28 }} />
      <p style={{ marginTop: 20, fontSize: 13, fontWeight: 500 }}>Loading…</p>
    </div>
  );
}

class AppErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { err: null };
  }
  static getDerivedStateFromError(err) {
    return { err };
  }
  componentDidCatch(err, info) {
    console.error('React render error:', err, info);
  }
  render() {
    if (this.state.err) {
      return (
        <div className="empty-state" style={{ minHeight: '60vh' }}>
          <div className="empty-title">Something went wrong</div>
          <pre
            className="mono"
            style={{
              marginTop: 12,
              textAlign: 'left',
              maxWidth: 560,
              padding: 14,
              background: 'var(--surface-3)',
              borderRadius: 'var(--radius)',
              fontSize: 11,
              whiteSpace: 'pre-wrap',
            }}
          >
            {String(this.state.err?.message || this.state.err)}
          </pre>
        </div>
      );
    }
    return this.props.children;
  }
}

const NAV = [
  { to: '/',          label: 'Overview',        icon: 'grid',         section: 'Analytics' },
  { to: '/pipeline',  label: 'Pipeline',        icon: 'activity',     section: 'Analytics' },
  { to: '/waterfall', label: 'Waterfall',       icon: 'bar-chart',    section: 'Analytics' },
  { to: '/leakage',   label: 'Leakage scores',  icon: 'alert-circle', section: 'Analytics' },
  { to: '/model',     label: 'Model metrics',   icon: 'trending-up',  section: 'Analytics' },
  { to: '/insights',  label: 'AI insights',     icon: 'zap',          section: 'Claude AI' },
  { to: '/query',     label: 'Ask the data',    icon: 'search',       section: 'Claude AI' },
  { to: '/report',    label: 'Write a report',  icon: 'file-text',    section: 'Claude AI' },
  { to: '/wizard',    label: 'Setup wizard',    icon: 'settings',     section: 'Claude AI' },
  { to: '/outputs',   label: 'Outputs',         icon: 'download',     section: 'Outputs' },
];

function Icon({ name, size = 16 }) {
  const icons = {
    grid:           <><rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/></>,
    activity:       <><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></>,
    'bar-chart':    <><line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/></>,
    'alert-circle': <><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></>,
    'trending-up':  <><polyline points="23 6 13.5 15.5 8.5 10.5 1 18"/><polyline points="17 6 23 6 23 12"/></>,
    zap:            <><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></>,
    search:         <><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></>,
    'file-text':    <><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/><polyline points="10 9 9 9 8 9"/></>,
    settings:       <><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></>,
    download:       <><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></>,
  };
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none"
      stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      {icons[name]}
    </svg>
  );
}

const SECTIONS = ['Analytics', 'Claude AI', 'Outputs'];

function Sidebar() {
  return (
    <aside className="sidebar">
      <div className="sidebar-brand">
        <img src="/assets/yield-s-logo.png" alt="Yield S" className="brand-logo" />
        <div>
          <div className="brand-name">Yield S</div>
          <div className="brand-sub">Win on Price. Everytime.</div>
        </div>
      </div>
      <nav className="sidebar-nav">
        {SECTIONS.map(section => (
          <div key={section}>
            <div className="nav-section-label">{section}</div>
            {NAV.filter(n => n.section === section).map(({ to, label, icon }) => (
              <NavLink key={to} to={to} end={to === '/'} className={({ isActive }) => 'nav-item' + (isActive ? ' active' : '')}>
                <Icon name={icon} size={15} />
                <span>{label}</span>
              </NavLink>
            ))}
          </div>
        ))}
      </nav>
      <div className="sidebar-footer">
        <div className="footer-info">B2B Pricing Intelligence</div>
        <div className="footer-info muted">Powered by Claude</div>
      </div>
    </aside>
  );
}

function TopBar() {
  const loc  = useLocation();
  const page = NAV.find(n => n.to === loc.pathname) || NAV[0];
  return (
    <header className="topbar">
      <h1 className="topbar-title">{page.label}</h1>
      <div className="topbar-right">
        <span className="status-dot online" />
        <span className="status-label">API connected</span>
      </div>
    </header>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <PipelineOutputSync />
      <div className="app-shell">
        <Sidebar />
        <div className="main-area">
          <TopBar />
          <main className="content">
            <AppErrorBoundary>
              <Suspense fallback={<RouteFallback />}>
                <Routes>
                  <Route path="/"          element={<Overview />} />
                  <Route path="/pipeline"  element={<Pipeline />} />
                  <Route path="/waterfall" element={<Waterfall />} />
                  <Route path="/leakage"   element={<LeakageScores />} />
                  <Route path="/model"     element={<ModelMetrics />} />
                  <Route path="/insights"  element={<Insights />} />
                  <Route path="/query"     element={<AIQuery />} />
                  <Route path="/report"    element={<ReportWriter />} />
                  <Route path="/wizard"    element={<SetupWizard />} />
                  <Route path="/outputs"   element={<Outputs />} />
                </Routes>
              </Suspense>
            </AppErrorBoundary>
          </main>
        </div>
      </div>
    </BrowserRouter>
  );
}
