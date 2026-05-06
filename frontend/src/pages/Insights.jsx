import React, { useState } from 'react';
import { useApi, post } from '../hooks/useApi.jsx';

const TOPIC_CONFIG = {
  overall_leakage:  { label: 'Overall leakage',  color: '#133058' },
  customer_segment: { label: 'Customer segment', color: '#0FA87A' },
  product_category: { label: 'Product category', color: '#EFA020' },
  discount_pattern: { label: 'Discount pattern', color: '#DE4A4A' },
  payment_terms:    { label: 'Payment terms',    color: '#8B5CF6' },
  freight:          { label: 'Freight',          color: '#F97316' },
};

const ANGLES = [
  { value: 'quick_wins',        label: '🎯 Quick wins',              desc: 'Actions achievable in 30 days' },
  { value: 'structural',        label: '🏗 Structural issues',       desc: 'Deep pricing policy changes' },
  { value: 'top_customers',     label: '👥 Top customers',           desc: 'Focus on highest-value accounts' },
  { value: 'product_focus',     label: '📦 Product analysis',       desc: 'Margin issues by product line' },
  { value: 'risk_mitigation',   label: '⚠️ Risk mitigation',       desc: 'Protect at-risk revenue' },
  { value: 'growth',            label: '📈 Growth opportunities',   desc: 'Revenue recovery potential' },
];

export default function Insights() {
  const { data, loading, refetch } = useApi('/insights', { interval: 6000, ttl: 10000 });
  const [angle,        setAngle]        = useState('quick_wins');
  const [regenerating, setRegenerating] = useState(false);
  const [regenMsg,     setRegenMsg]     = useState('');
  const [versions,     setVersions]     = useState([]);
  const [activeVersion,setActiveVersion]= useState(null);

  const insights = activeVersion?.insights || data?.insights || [];

  async function handleRegenerate() {
    setRegenerating(true);
    setRegenMsg('');
    try {
      const res = await post('/insights/regenerate', { angle });
      if (res.insights) {
        const ver = { angle, label: ANGLES.find(a => a.value === angle)?.label, insights: res.insights, ts: new Date().toLocaleTimeString() };
        setVersions(v => [ver, ...v]);
        setActiveVersion(ver);
        setRegenMsg(`Generated ${res.insights.length} insights — ${ver.label}`);
        refetch();
      }
    } catch (e) {
      setRegenMsg('Error: ' + (e.response?.data?.detail || e.message));
    } finally {
      setRegenerating(false);
    }
  }

  if (loading) return <div style={{ textAlign: 'center', padding: 60 }}><span className="spinner" /></div>;

  return (
    <div>
      {/* Regeneration panel */}
      <div className="card" style={{ marginBottom: 16 }}>
        <div className="card-header">
          <div>
            <div className="card-title">Regenerate insights</div>
            <div className="card-sub">Ask Claude Opus to re-analyse your data from a different angle</div>
          </div>
        </div>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, marginBottom: 14 }}>
          {ANGLES.map(a => (
            <button
              key={a.value}
              onClick={() => setAngle(a.value)}
              style={{
                padding: '7px 14px', borderRadius: 'var(--radius-sm)', fontSize: 12,
                cursor: 'pointer', fontFamily: 'var(--font-sans)',
                border: `1px solid ${angle === a.value ? 'var(--navy-400)' : 'var(--border-strong)'}`,
                background: angle === a.value ? 'var(--navy-950)' : 'var(--surface)',
                color: angle === a.value ? 'var(--navy-200)' : 'var(--text-secondary)',
              }}
              title={a.desc}
            >{a.label}</button>
          ))}
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
          <button className="btn btn-primary" onClick={handleRegenerate} disabled={regenerating}>
            {regenerating
              ? <><span className="spinner" style={{ width: 12, height: 12, borderWidth: 1.5 }} /> Generating…</>
              : '✦ Regenerate insights'}
          </button>
          {versions.length > 0 && (
            <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
              <button
                onClick={() => setActiveVersion(null)}
                style={{
                  fontSize: 11, padding: '3px 8px', borderRadius: 10, cursor: 'pointer',
                  fontFamily: 'var(--font-sans)',
                  background: !activeVersion ? 'var(--navy-950)' : 'var(--surface)',
                  color: !activeVersion ? 'var(--navy-200)' : 'var(--text-muted)',
                  border: '1px solid var(--border-strong)'
                }}
              >Original</button>
              {versions.map((v, i) => (
                <button key={i} onClick={() => setActiveVersion(v)}
                  style={{
                    fontSize: 11, padding: '3px 8px', borderRadius: 10, cursor: 'pointer',
                    fontFamily: 'var(--font-sans)',
                    background: activeVersion === v ? 'var(--navy-950)' : 'var(--surface)',
                    color: activeVersion === v ? 'var(--navy-200)' : 'var(--text-muted)',
                    border: '1px solid var(--border-strong)'
                  }}
                >v{versions.length - i} · {v.ts}</button>
              ))}
            </div>
          )}
          {regenMsg && <span style={{ fontSize: 12, color: regenMsg.startsWith('Error') ? 'var(--red-500)' : 'var(--teal-500)' }}>{regenMsg}</span>}
        </div>
      </div>

      {/* Topic filters */}
      {insights.length > 0 && (
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginBottom: 16 }}>
          {insights.map(ins => {
            const cfg = TOPIC_CONFIG[ins.topic] || { label: ins.topic, color: '#888' };
            return (
              <span key={ins.id} style={{
                fontSize: 11, padding: '3px 10px', borderRadius: 20, fontWeight: 500,
                background: cfg.color + '18', color: cfg.color,
                border: `1px solid ${cfg.color}33`
              }}>{cfg.label}</span>
            );
          })}
        </div>
      )}

      {/* Insight cards */}
      {!data?.available && insights.length === 0 ? (
        <div className="empty-state">
          <div className="empty-icon">⚡</div>
          <div className="empty-title">No insights yet</div>
          <div className="empty-sub">Run the narrate pipeline stage, or use the Regenerate button above.</div>
        </div>
      ) : (
        <div className="insight-grid">
          {insights.map(ins => {
            const cfg = TOPIC_CONFIG[ins.topic] || { label: ins.topic, color: '#888' };
            return (
              <div key={ins.id} className={`insight-card topic-${ins.topic?.replace('_', '-')}`} style={{ borderLeftColor: cfg.color }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 6 }}>
                  <span className="insight-id">{ins.id}</span>
                  <span style={{ fontSize: 10, padding: '2px 7px', borderRadius: 10, background: cfg.color + '18', color: cfg.color, fontWeight: 500 }}>
                    {cfg.label}
                  </span>
                </div>
                <div className="insight-headline">{ins.headline}</div>
                <div className="insight-body">{ins.body}</div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
