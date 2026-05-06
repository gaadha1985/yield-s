import React, { useState } from 'react';
import { post } from '../hooks/useApi.jsx';

const AUDIENCES = ['CFO', 'Sales team', 'Board', 'Customer X'];
const FOCUSES = [
  { value: 'overview',         label: 'Full overview' },
  { value: 'quarterly',        label: 'Quarterly review' },
  { value: 'action_plan',      label: 'Action plan' },
  { value: 'customer_review',  label: 'Customer account review' },
];

export default function ReportWriter() {
  const [audience,    setAudience]    = useState('CFO');
  const [focus,       setFocus]       = useState('overview');
  const [customerId,  setCustomerId]  = useState('');
  const [loading,     setLoading]     = useState(false);
  const [report,      setReport]      = useState(null);
  const [error,       setError]       = useState('');
  const [savedAs,     setSavedAs]     = useState('');

  async function generate() {
    setLoading(true); setError(''); setReport(null); setSavedAs('');
    try {
      const body = { audience, focus };
      if (audience === 'Customer X' && customerId) body.customer_id = customerId;
      const res = await post('/outputs/generate-report', body);
      if (res.success) { setReport(res.report); setSavedAs(res.saved_as); }
      else setError(res.error || 'Generation failed');
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  function downloadReport() {
    const blob = new Blob([report], { type: 'text/markdown' });
    const url  = URL.createObjectURL(blob);
    const a    = document.createElement('a');
    a.href = url; a.download = savedAs || 'yield-s_report.md'; a.click();
    URL.revokeObjectURL(url);
  }

  // Very simple markdown → HTML renderer
  function renderMarkdown(md) {
    const lines = md.split('\n');
    const out   = [];
    lines.forEach((line, i) => {
      if (line.startsWith('### ')) out.push(<h3 key={i} style={{ fontSize: 14, fontWeight: 500, color: 'var(--navy-600)', marginTop: 16, marginBottom: 6 }}>{line.slice(4)}</h3>);
      else if (line.startsWith('## ')) out.push(<h2 key={i} style={{ fontSize: 16, fontWeight: 500, color: 'var(--navy-800)', marginTop: 20, marginBottom: 8, paddingTop: 12, borderTop: '1px solid var(--border)' }}>{line.slice(3)}</h2>);
      else if (line.startsWith('# ')) out.push(<h1 key={i} style={{ fontSize: 18, fontWeight: 500, color: 'var(--navy-950)', marginBottom: 12 }}>{line.slice(2)}</h1>);
      else if (line.startsWith('- ') || line.startsWith('* ')) out.push(<li key={i} style={{ fontSize: 13, color: 'var(--text-primary)', marginBottom: 4, marginLeft: 16 }}>{line.slice(2)}</li>);
      else if (line.match(/^\d+\. /)) out.push(<li key={i} style={{ fontSize: 13, color: 'var(--text-primary)', marginBottom: 4, marginLeft: 16, listStyleType: 'decimal' }}>{line.replace(/^\d+\. /, '')}</li>);
      else if (line.startsWith('**') && line.endsWith('**')) out.push(<p key={i} style={{ fontSize: 13, fontWeight: 500, marginBottom: 4 }}>{line.slice(2, -2)}</p>);
      else if (line.trim()) out.push(<p key={i} style={{ fontSize: 13, color: 'var(--text-primary)', marginBottom: 6, lineHeight: 1.6 }}>{line}</p>);
    });
    return out;
  }

  return (
    <div>
      <div className="card" style={{ marginBottom: 16 }}>
        <div className="card-header">
          <div>
            <div className="card-title">Generate a tailored report</div>
            <div className="card-sub">Claude writes a complete analytical report based on your pipeline data, tailored to your audience</div>
          </div>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12, marginBottom: 16 }}>
          <div>
            <label style={{ fontSize: 11, color: 'var(--text-muted)', display: 'block', marginBottom: 4, textTransform: 'uppercase', letterSpacing: '0.06em' }}>Audience</label>
            <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
              {AUDIENCES.map(a => (
                <button key={a} className={`btn ${audience === a ? 'btn-primary' : 'btn-ghost'}`}
                  style={{ fontSize: 12, padding: '5px 12px' }} onClick={() => setAudience(a)}>
                  {a}
                </button>
              ))}
            </div>
          </div>
          <div>
            <label style={{ fontSize: 11, color: 'var(--text-muted)', display: 'block', marginBottom: 4, textTransform: 'uppercase', letterSpacing: '0.06em' }}>Report focus</label>
            <select value={focus} onChange={e => setFocus(e.target.value)}
              style={{ width: '100%', padding: '7px 10px', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border-strong)', fontFamily: 'var(--font-sans)', fontSize: 13, background: 'var(--surface)' }}>
              {FOCUSES.map(f => <option key={f.value} value={f.value}>{f.label}</option>)}
            </select>
          </div>
        </div>

        {audience === 'Customer X' && (
          <div style={{ marginBottom: 16 }}>
            <label style={{ fontSize: 11, color: 'var(--text-muted)', display: 'block', marginBottom: 4, textTransform: 'uppercase', letterSpacing: '0.06em' }}>Customer ID</label>
            <input type="text" value={customerId} onChange={e => setCustomerId(e.target.value)}
              placeholder="e.g. CUST-ENT-0042"
              style={{ width: '100%', padding: '7px 10px', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border-strong)', fontFamily: 'var(--font-mono)', fontSize: 13, background: 'var(--surface)' }} />
          </div>
        )}

        <button className="btn btn-primary" onClick={generate} disabled={loading} style={{ width: '100%', justifyContent: 'center', padding: 10 }}>
          {loading ? <><span className="spinner" style={{ width: 14, height: 14, borderWidth: 2 }} /> Generating report…</> : '✦ Generate report with Claude Opus'}
        </button>

        {error && <div style={{ marginTop: 10, padding: '8px 12px', background: 'var(--red-50)', color: 'var(--red-600)', borderRadius: 'var(--radius-sm)', fontSize: 12 }}>{error}</div>}
      </div>

      {loading && (
        <div style={{ textAlign: 'center', padding: 60 }}>
          <span className="spinner" />
          <div style={{ marginTop: 14, fontSize: 13, color: 'var(--text-secondary)' }}>Claude Opus is writing your {audience} report…</div>
          <div style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 4 }}>This takes 15–30 seconds</div>
        </div>
      )}

      {report && !loading && (
        <div className="card">
          <div className="card-header">
            <div>
              <div className="card-title">Report for {audience} — {focus}</div>
              {savedAs && <div className="card-sub">Saved as {savedAs}</div>}
            </div>
            <button className="btn btn-ghost" onClick={downloadReport} style={{ fontSize: 12 }}>
              ↓ Download .md
            </button>
          </div>
          <div style={{ borderTop: '1px solid var(--border)', paddingTop: 16 }}>
            {renderMarkdown(report)}
          </div>
        </div>
      )}
    </div>
  );
}
