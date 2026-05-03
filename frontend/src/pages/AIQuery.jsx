import React, { useState } from 'react';
import { post } from '../hooks/useApi.jsx';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from 'recharts';

const SUGGESTIONS = [
  "Which customers have the highest leakage scores?",
  "Show average discount by payment terms",
  "Which products have freight absorption above 15%?",
  "Compare leakage rate: Enterprise vs Mid-market",
  "Top 10 orders by list price with high leakage",
  "Monthly order count trend",
];

export default function AIQuery() {
  const [question, setQuestion] = useState('');
  const [result,   setResult]   = useState(null);
  const [loading,  setLoading]  = useState(false);
  const [history,  setHistory]  = useState([]);

  async function ask(q) {
    if (!q.trim()) return;
    setLoading(true);
    setResult(null);
    try {
      const res = await post('/query/nl', { question: q });
      setResult(res);
      if (res.success) setHistory(h => [{ question: q, result: res }, ...h.slice(0, 4)]);
    } catch (e) {
      setResult({ success: false, error: e.message });
    } finally {
      setLoading(false);
    }
  }

  function renderResult(res) {
    if (!res.success) return (
      <div style={{ padding: 16, background: 'var(--red-50)', borderRadius: 'var(--radius)', color: 'var(--red-600)', fontSize: 13 }}>
        {res.error}
        {res.sql && <pre style={{ marginTop: 8, fontSize: 11, fontFamily: 'var(--font-mono)', overflowX: 'auto' }}>{res.sql}</pre>}
      </div>
    );

    const { rows, columns, chart_type, explanation, sql, row_count } = res;
    const isNum = chart_type === 'number' && rows.length === 1 && columns.length <= 2;

    return (
      <div>
        {explanation && (
          <div style={{ fontSize: 12, color: 'var(--text-secondary)', marginBottom: 12, padding: '8px 12px', background: 'var(--surface-2)', borderRadius: 'var(--radius-sm)', borderLeft: '3px solid var(--navy-400)' }}>
            {explanation}
          </div>
        )}

        {isNum && (
          <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', marginBottom: 12 }}>
            {columns.map(col => (
              <div key={col} style={{ background: 'var(--surface-2)', borderRadius: 'var(--radius)', padding: '14px 20px' }}>
                <div style={{ fontSize: 11, color: 'var(--text-muted)', marginBottom: 4, textTransform: 'uppercase', letterSpacing: '0.06em' }}>{col}</div>
                <div style={{ fontSize: 28, fontWeight: 500 }}>{rows[0][col]}</div>
              </div>
            ))}
          </div>
        )}

        {chart_type === 'bar' && rows.length > 0 && columns.length >= 2 && (
          <div style={{ marginBottom: 12 }}>
            <ResponsiveContainer width="100%" height={220}>
              <BarChart data={rows} margin={{ top: 5, right: 10, bottom: 30, left: 0 }}>
                <XAxis dataKey={columns[0]} tick={{ fontSize: 10, fill: 'var(--text-secondary)' }} angle={-30} textAnchor="end" />
                <YAxis tick={{ fontSize: 10, fill: 'var(--text-secondary)' }} />
                <Tooltip />
                <Bar dataKey={columns[1]} radius={[4,4,0,0]}>
                  {rows.map((_, i) => <Cell key={i} fill={['#133058','#1A4070','#3D7CC9','#8FBDE8'][i % 4]} />)}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}

        {(!isNum) && (
          <div style={{ overflowX: 'auto', marginBottom: 8 }}>
            <table className="data-table">
              <thead>
                <tr>{columns.map(c => <th key={c}>{c}</th>)}</tr>
              </thead>
              <tbody>
                {rows.map((row, i) => (
                  <tr key={i}>
                    {columns.map(c => <td key={c} style={{ fontFamily: typeof row[c] === 'number' ? 'var(--font-mono)' : 'inherit', fontSize: 12 }}>{row[c] !== null && row[c] !== undefined ? String(row[c]) : '—'}</td>)}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <span style={{ fontSize: 11, color: 'var(--text-muted)' }}>{row_count} rows</span>
          <details style={{ fontSize: 11 }}>
            <summary style={{ cursor: 'pointer', color: 'var(--text-muted)' }}>View SQL</summary>
            <pre style={{ marginTop: 6, padding: '8px 10px', background: 'var(--navy-950)', color: 'rgba(255,255,255,0.75)', borderRadius: 'var(--radius-sm)', fontSize: 11, fontFamily: 'var(--font-mono)', overflowX: 'auto' }}>{sql}</pre>
          </details>
        </div>
      </div>
    );
  }

  return (
    <div>
      <div className="card" style={{ marginBottom: 16 }}>
        <div style={{ fontSize: 13, color: 'var(--text-secondary)', marginBottom: 12 }}>
          Ask any question about your invoice data in plain English. Claude will translate it to DuckDB SQL and show you the results.
        </div>

        <div style={{ display: 'flex', gap: 8, marginBottom: 12 }}>
          <input
            type="text"
            value={question}
            onChange={e => setQuestion(e.target.value)}
            onKeyDown={e => e.key === 'Enter' && ask(question)}
            placeholder="e.g. Which customers have the highest leakage scores?"
            style={{ flex: 1, padding: '9px 12px', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border-strong)', fontFamily: 'var(--font-sans)', fontSize: 13, background: 'var(--surface)' }}
          />
          <button className="btn btn-primary" onClick={() => ask(question)} disabled={loading || !question.trim()}>
            {loading ? <span className="spinner" style={{ width: 14, height: 14, borderWidth: 2 }} /> : '↵ Ask'}
          </button>
        </div>

        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
          {SUGGESTIONS.map(s => (
            <button key={s} className="btn btn-ghost" style={{ fontSize: 11, padding: '3px 10px' }}
              onClick={() => { setQuestion(s); ask(s); }}>
              {s}
            </button>
          ))}
        </div>
      </div>

      {loading && (
        <div style={{ textAlign: 'center', padding: 40 }}>
          <span className="spinner" />
          <div style={{ marginTop: 12, fontSize: 12, color: 'var(--text-secondary)' }}>Claude is writing your query…</div>
        </div>
      )}

      {result && !loading && (
        <div className="card" style={{ marginBottom: 16 }}>
          <div style={{ fontSize: 13, fontWeight: 500, color: 'var(--navy-600)', marginBottom: 12 }}>"{question}"</div>
          {renderResult(result)}
        </div>
      )}

      {history.length > 0 && (
        <div className="card">
          <div className="card-header"><div className="card-title">Recent queries</div></div>
          {history.map((h, i) => (
            <div key={i} style={{ marginBottom: i < history.length - 1 ? 16 : 0 }}>
              <button style={{ fontSize: 12, color: 'var(--navy-400)', background: 'none', border: 'none', cursor: 'pointer', padding: 0, textAlign: 'left', marginBottom: 6 }}
                onClick={() => { setQuestion(h.question); setResult(h.result); }}>
                ↺ {h.question}
              </button>
              {i < history.length - 1 && <div style={{ height: '0.5px', background: 'var(--border)', marginTop: 12 }} />}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
