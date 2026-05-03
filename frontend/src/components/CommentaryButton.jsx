import React, { useState } from 'react';
import { post } from '../hooks/useApi.jsx';

export default function CommentaryButton({ chartType, data, style = {} }) {
  const [commentary, setCommentary] = useState('');
  const [loading,    setLoading]    = useState(false);
  const [open,       setOpen]       = useState(false);

  async function explain() {
    if (commentary) { setOpen(o => !o); return; }
    setLoading(true); setOpen(true);
    try {
      const res = await post('/explain', { chart_type: chartType, data });
      setCommentary(res.commentary || 'No commentary available.');
    } catch (e) {
      setCommentary(`Error: ${e.message}`);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div style={{ display: 'inline-block', ...style }}>
      <button className="card-action" onClick={explain} title="Get AI commentary on this chart">
        {loading ? '…' : '✦ Explain'}
      </button>
      {open && (
        <div style={{
          position: 'absolute', zIndex: 100, right: 0, top: '100%', marginTop: 4,
          width: 320, padding: '12px 14px',
          background: 'var(--surface)', border: '1px solid var(--border-strong)',
          borderRadius: 'var(--radius)', boxShadow: '0 4px 16px rgba(0,0,0,0.1)',
        }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 6 }}>
            <span style={{ fontSize: 11, fontWeight: 500, color: 'var(--navy-600)' }}>✦ AI Commentary</span>
            <button onClick={() => setOpen(false)} style={{ background: 'none', border: 'none', cursor: 'pointer', fontSize: 14, color: 'var(--text-muted)', lineHeight: 1 }}>×</button>
          </div>
          {loading
            ? <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}><span className="spinner" style={{ width: 12, height: 12, borderWidth: 1.5 }} /><span style={{ fontSize: 12, color: 'var(--text-secondary)' }}>Claude is thinking…</span></div>
            : <p style={{ fontSize: 12, color: 'var(--text-primary)', lineHeight: 1.6, margin: 0 }}>{commentary}</p>
          }
        </div>
      )}
    </div>
  );
}
