import React from 'react';
import { useApi } from '../hooks/useApi.jsx';

const CAT_CONFIG = {
  deck:    { label: 'PowerPoint deck', color: '#1A4070', bg: '#EBF3FB' },
  chart:   { label: 'Chart PNG',       color: '#0FA87A', bg: '#EDFAF5' },
  model:   { label: 'ML model',        color: '#EFA020', bg: '#FEF9EC' },
  parquet: { label: 'Parquet backup',  color: '#8B5CF6', bg: '#F3F0FF' },
};

export default function Outputs() {
  const { data, loading } = useApi('/outputs', { interval: 5000, ttl: 10000 });

  const files = data?.files || [];
  const grouped = files.reduce((acc, f) => {
    if (!acc[f.category]) acc[f.category] = [];
    acc[f.category].push(f);
    return acc;
  }, {});

  if (loading && files.length === 0) return (
    <div style={{ textAlign: 'center', padding: 60 }}><span className="spinner"/></div>
  );

  if (files.length === 0) return (
    <div className="empty-state">
      <div className="empty-icon">📁</div>
      <div className="empty-title">No output files yet</div>
      <div className="empty-sub">Run the full pipeline to generate PPTX decks, charts, models, and Parquet backups.</div>
    </div>
  );

  return (
    <div>
      <div className="kpi-grid" style={{ gridTemplateColumns: 'repeat(4,1fr)', marginBottom: 24 }}>
        {Object.entries(CAT_CONFIG).map(([cat, cfg]) => {
          const count = (grouped[cat] || []).length;
          const totalKb = (grouped[cat] || []).reduce((s, f) => s + f.size_kb, 0);
          return (
            <div className="kpi-card" key={cat}>
              <div className="kpi-label">{cfg.label}s</div>
              <div className="kpi-value" style={{ color: cfg.color }}>{count}</div>
              <div className="kpi-sub">{totalKb > 0 ? `${totalKb.toFixed(0)} KB total` : '—'}</div>
            </div>
          );
        })}
      </div>

      {Object.entries(grouped).map(([cat, items]) => {
        const cfg = CAT_CONFIG[cat] || { label: cat, color: '#888', bg: '#F5F5F5' };
        return (
          <div className="card" key={cat} style={{ marginBottom: 16 }}>
            <div className="card-header">
              <div>
                <div className="card-title">{cfg.label}s</div>
                <div className="card-sub">{items.length} file{items.length !== 1 ? 's' : ''}</div>
              </div>
            </div>
            <table className="data-table">
              <thead>
                <tr><th>Filename</th><th>Size</th><th>Action</th></tr>
              </thead>
              <tbody>
                {items.map(f => (
                  <tr key={f.name}>
                    <td>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                        <span style={{ width: 28, height: 28, borderRadius: 6, background: cfg.bg, display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 13, flexShrink: 0 }}>
                          {cat === 'deck' ? '📊' : cat === 'chart' ? '📈' : cat === 'model' ? '🤖' : '🗄️'}
                        </span>
                        <span className="mono">{f.name}</span>
                      </div>
                    </td>
                    <td style={{ color: 'var(--text-secondary)' }}>{f.size_kb} KB</td>
                    <td>
                      <a
                        href={`/api/outputs/download/${f.category}/${f.name}`}
                        download={f.name}
                        style={{ display: 'inline-flex', alignItems: 'center', gap: 4, fontSize: 12, color: 'var(--navy-400)', textDecoration: 'none', padding: '4px 10px', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border-strong)' }}
                      >
                        ↓ Download
                      </a>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        );
      })}
    </div>
  );
}
