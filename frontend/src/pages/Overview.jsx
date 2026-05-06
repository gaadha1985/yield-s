import React, { useState, useMemo } from 'react';
import { useApi } from '../hooks/useApi.jsx';
import axios from 'axios';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from 'recharts';

function fmt(n, prefix = '') {
  if (n === null || n === undefined) return '—';
  if (n >= 1e6) return `${prefix}${(n / 1e6).toFixed(1)}M`;
  if (n >= 1e3) return `${prefix}${(n / 1e3).toFixed(0)}K`;
  return `${prefix}${Number(n).toFixed(2)}`;
}

function ExplainButton({ chartType, data }) {
  const [explanation, setExplanation] = useState('');
  const [loading,     setLoading]     = useState(false);
  const [open,        setOpen]        = useState(false);

  async function explain() {
    if (open) { setOpen(false); return; }
    if (explanation) { setOpen(true); return; }
    setLoading(true);
    try {
      const res = await axios.post('/api/explain', { chart_type: chartType, data });
      setExplanation(res.data.explanation || res.data.error || 'No explanation returned.');
      setOpen(true);
    } catch (e) {
      setExplanation('Error: ' + (e.response?.data?.detail || e.message));
      setOpen(true);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div>
      <button className="explain-btn" onClick={explain} disabled={loading}>
        {loading ? <span className="spinner" style={{ width: 10, height: 10, borderWidth: 1.5 }} /> : '✦'}
        {loading ? 'Explaining…' : open ? 'Hide' : 'Explain'}
      </button>
      {open && explanation && (
        <div className="explanation-box">{explanation}</div>
      )}
    </div>
  );
}

export default function Overview() {
  const live = { interval: 5000, ttl: 10000 };
  const { data: kpis, loading: kL, error: kErr } = useApi('/kpis', live);
  const { data: wf,   loading: wL } = useApi('/waterfall', live);
  const { data: terms,loading: tL } = useApi('/leakage/by-payment-terms', live);
  const { data: segs, loading: sL } = useApi('/leakage/by-segment', live);

  // Hooks must run every render — never place returns above useMemo/useEffect/etc.
  const wfAvg = wf?.avg || {};
  const listP = wfAvg.list_price || 1;
  const waterfallData = useMemo(() => ([
    { name: 'List price',    value: wfAvg.list_price,              color: '#0D1F3C' },
    { name: 'Inv. discount', value: -(wfAvg.invoice_discount || 0), color: '#DE4A4A' },
    { name: 'Freight abs.',  value: -(wfAvg.freight_absorption||0), color: '#EFA020' },
    { name: 'Terms adj.',    value: -(wfAvg.terms_adjustment || 0), color: '#EFA020' },
    { name: 'Pocket price',  value: wfAvg.pocket_price,            color: '#0FA87A' },
  ].filter(d => d.value !== undefined)), [wfAvg.list_price, wfAvg.invoice_discount, wfAvg.freight_absorption, wfAvg.terms_adjustment, wfAvg.pocket_price]);
  const termsRows = terms?.rows || [];
  const segRows   = segs?.rows  || [];

  if (kErr && !kpis) return (
    <div className="empty-state">
      <div className="empty-title">Cannot reach the Yield S API</div>
      <div className="empty-sub" style={{ maxWidth: 460 }}>
        {kErr}. Start the backend on port 8000 (run <span className="mono">./start.sh --dev</span> from the project folder) or open <a href="http://localhost:8000/docs" style={{ color: 'var(--ys-blue)' }}>localhost:8000/docs</a>.
      </div>
    </div>
  );

  if (!kpis?.available && !kL) return (
    <div className="empty-state">
      <div className="empty-icon">📊</div>
      <div className="empty-title">No data yet</div>
      <div className="empty-sub">Run the pipeline from the Pipeline page to populate the dashboard.</div>
    </div>
  );

  return (
    <div>
      <div className="kpi-grid">
        <div className="kpi-card accent-navy">
          <div className="kpi-label">Total list revenue</div>
          <div className="kpi-value">{fmt(kpis?.total_list, '$')}</div>
          <div className="kpi-sub">{(kpis?.total_orders || 0).toLocaleString()} orders</div>
        </div>
        <div className="kpi-card accent-teal">
          <div className="kpi-label">Pocket revenue</div>
          <div className="kpi-value">{fmt(kpis?.total_pocket, '$')}</div>
          <div className="kpi-sub">{kpis?.customers} customers · {kpis?.products} products</div>
        </div>
        <div className="kpi-card accent-red">
          <div className="kpi-label">Total leakage</div>
          <div className="kpi-value">{fmt(kpis?.leakage_dollars, '$')}</div>
          <div className="kpi-sub">{kpis?.avg_leakage_pct}% of list price</div>
        </div>
        <div className="kpi-card accent-amber">
          <div className="kpi-label">Model R² (XGBoost)</div>
          <div className="kpi-value">{kpis?.xgb_r2 != null ? kpis.xgb_r2.toFixed(3) : '—'}</div>
          <div className="kpi-sub">RMSE {kpis?.xgb_rmse != null ? kpis.xgb_rmse.toFixed(4) : '—'}</div>
        </div>
      </div>

      <div className="grid-2" style={{ marginBottom: 16 }}>
        <div className="card">
          <div className="card-header">
            <div>
              <div className="card-title">Avg pocket-price waterfall</div>
              <div className="card-sub">Per order — list price down to pocket</div>
            </div>
            <ExplainButton chartType="waterfall" data={wfAvg} />
          </div>
          {wL ? <div style={{ textAlign: 'center', padding: 40 }}><span className="spinner"/></div> : (
            <div className="wf-list">
              {waterfallData.map(d => {
                const pct = Math.abs(d.value) / listP * 100;
                return (
                  <div className="wf-row" key={d.name}>
                    <span className="wf-label">{d.name}</span>
                    <div className="wf-track">
                      <div className="wf-bar" style={{ width: `${Math.min(pct, 100)}%`, background: d.color }}>
                        {pct > 12 && <span>${Math.abs(d.value || 0).toFixed(2)}</span>}
                      </div>
                    </div>
                    <span className="wf-amount" style={{ color: d.value < 0 ? '#DE4A4A' : '#0FA87A' }}>
                      {d.value < 0 ? '-' : ''}${Math.abs(d.value || 0).toFixed(2)}
                    </span>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        <div className="card">
          <div className="card-header">
            <div>
              <div className="card-title">Leakage by customer segment</div>
              <div className="card-sub">Average leakage % of list</div>
            </div>
            <ExplainButton chartType="segment_bar" data={segRows} />
          </div>
          {sL ? <div style={{ textAlign: 'center', padding: 40 }}><span className="spinner"/></div> : (
            segRows.length === 0 ? <div className="empty-state"><div className="empty-sub">Run pipeline to see segment data</div></div> : (
              <ResponsiveContainer width="100%" height={180}>
                <BarChart data={segRows} margin={{ top: 5, right: 10, bottom: 5, left: 0 }}>
                  <XAxis dataKey="segment" tick={{ fontSize: 11, fill: 'var(--text-secondary)' }} />
                  <YAxis tick={{ fontSize: 11, fill: 'var(--text-secondary)' }} unit="%" />
                  <Tooltip formatter={v => `${v}%`} />
                  <Bar dataKey="leakage_pct" radius={[4,4,0,0]}>
                    {segRows.map((_, i) => <Cell key={i} fill={['#DE4A4A','#EFA020','#3D7CC9'][i % 3]} />)}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            )
          )}
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <div>
            <div className="card-title">Pocket margin by payment terms</div>
            <div className="card-sub">Average pocket price % and leakage score per terms type</div>
          </div>
          <ExplainButton chartType="payment_terms_table" data={termsRows} />
        </div>
        {tL ? <div style={{ textAlign: 'center', padding: 30 }}><span className="spinner"/></div> : (
          termsRows.length === 0 ? <div className="empty-state"><div className="empty-sub">Run pipeline</div></div> : (
            <table className="data-table">
              <thead><tr><th>Payment terms</th><th>Orders</th><th>Avg pocket %</th><th>Avg leakage %</th><th>Leakage score</th></tr></thead>
              <tbody>
                {termsRows.map(row => (
                  <tr key={row.payment_terms}>
                    <td className="mono">{row.payment_terms}</td>
                    <td>{(row.orders || 0).toLocaleString()}</td>
                    <td style={{ color: 'var(--teal-500)', fontWeight: 500 }}>{row.avg_pocket_pct}%</td>
                    <td style={{ color: 'var(--red-500)',  fontWeight: 500 }}>{row.avg_leakage_pct}%</td>
                    <td>
                      <div className="score-cell">
                        <div className="score-track"><div className="score-fill high" style={{ width: `${row.avg_score || 0}%` }} /></div>
                        <span className="score-num">{row.avg_score}</span>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )
        )}
      </div>
    </div>
  );
}
