import React, { useEffect, useState, memo } from 'react';
import { useApi } from '../hooks/useApi.jsx';
import axios from 'axios';

const ScoreBar = memo(function ScoreBar({ score }) {
  const s = typeof score === 'number' && Number.isFinite(score) ? score : Number(score);
  const v = Number.isFinite(s) ? Math.max(0, Math.min(100, s)) : 0;
  const cls = v >= 80 ? 'high' : v >= 50 ? 'medium' : 'low';
  return (
    <div className="score-cell">
      <div className="score-track"><div className={`score-fill ${cls}`} style={{ width: `${v}%` }} /></div>
      <span className="score-num" style={{ color: v >= 80 ? 'var(--red-500)' : v >= 50 ? 'var(--amber-500)' : 'var(--teal-500)', fontWeight: 500 }}>{Number.isFinite(s) ? Math.round(s) : '—'}</span>
    </div>
  );
});

const SegBadge = memo(function SegBadge({ customerId }) {
  if (customerId?.includes('-ENT-')) return <span className="badge ent">ENT</span>;
  if (customerId?.includes('-MID-')) return <span className="badge mid">MID</span>;
  return <span className="badge sma">SMA</span>;
});

const LeakageRow = memo(function LeakageRow({ row }) {
  return (
    <tr>
      <td className="mono" style={{ fontSize: 11 }}>{row.order_id}</td>
      <td className="mono" style={{ fontSize: 11 }}>{row.customer_id}</td>
      <td className="mono" style={{ fontSize: 11 }}>{row.product_id}</td>
      <td><SegBadge customerId={row.customer_id} /></td>
      <td className="mono">{row.payment_terms}</td>
      <td>${row.list_price?.toFixed(2)}</td>
      <td style={{ color: row.pocket_pct < 70 ? 'var(--red-500)' : 'var(--teal-500)', fontWeight: 500 }}>{row.pocket_pct}%</td>
      <td><ScoreBar score={row.score} /></td>
      <td><RecommendCell orderId={row.order_id} customerId={row.customer_id} score={row.score} /></td>
    </tr>
  );
});

function RecommendCell({ orderId, customerId, score }) {
  const [rec,     setRec]     = useState(null);
  const [loading, setLoading] = useState(false);
  const [open,    setOpen]    = useState(false);

  async function getRecommendation() {
    if (open) { setOpen(false); return; }
    if (rec)  { setOpen(true);  return; }
    setLoading(true);
    try {
      const res = await axios.post(`/api/leakage/recommend/${orderId}`);
      setRec(res.data);
      setOpen(true);
    } catch (e) {
      setRec({ recommendation: 'Error: ' + (e.response?.data?.detail || e.message), success: false });
      setOpen(true);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div>
      <button className="explain-btn" onClick={getRecommendation} disabled={loading}>
        {loading ? <span className="spinner" style={{ width: 10, height: 10, borderWidth: 1.5 }} /> : '✦'}
        {loading ? 'Analysing…' : open ? 'Hide' : 'Recommend'}
      </button>
      {open && rec && (
        <div className="explanation-box" style={{ borderLeftColor: 'var(--teal-400)', marginTop: 6 }}>
          {rec.success === false ? (
            <div style={{ color: 'var(--red-500)', fontSize: 12 }}>{rec.error || rec.recommendation}</div>
          ) : (
            <>
              <div style={{ fontSize: 11, fontWeight: 500, color: 'var(--teal-600)', marginBottom: 4 }}>
                AI RECOMMENDATION · {customerId}
                {rec.priority && <span style={{ marginLeft: 8, padding: '1px 7px', borderRadius: 10, background: rec.priority === 'high' ? 'var(--red-50)' : 'var(--amber-50)', color: rec.priority === 'high' ? 'var(--red-500)' : 'var(--amber-500)', fontSize: 10 }}>{rec.priority}</span>}
              </div>
              {rec.summary && <div style={{ fontWeight: 500, marginBottom: 4, fontSize: 12 }}>{rec.summary}</div>}
              {rec.recommendation && <div style={{ marginBottom: 6 }}>{rec.recommendation}</div>}
              {rec.root_cause && <div style={{ fontSize: 11, color: 'var(--text-secondary)', marginBottom: 6 }}>Root cause: {rec.root_cause}</div>}
              {rec.talking_points?.length > 0 && (
                <ul style={{ paddingLeft: 16, margin: '4px 0', fontSize: 11, color: 'var(--text-secondary)' }}>
                  {rec.talking_points.map((p, i) => <li key={i}>{p}</li>)}
                </ul>
              )}
              {rec.estimated_recovery && (
                <div style={{ marginTop: 6, fontSize: 11, color: 'var(--teal-600)', fontWeight: 500 }}>
                  Est. annual recovery: {rec.estimated_recovery}
                </div>
              )}
            </>
          )}
        </div>
      )}
    </div>
  );
}

export default function LeakageScores() {
  const [limit, setLimit] = useState(20);
  const live = { interval: 3000, ttl: 5000 };
  const { data: top,  loading: tL } = useApi(`/leakage/top?limit=${limit}`, live);
  const { data: segs, loading: sL } = useApi('/leakage/by-segment', live);
  const { data: prods,loading: pL } = useApi('/products/top-leakage?limit=10', live);
  const [displayTop, setDisplayTop] = useState(null);
  const [displaySegs, setDisplaySegs] = useState([]);
  const [displayProds, setDisplayProds] = useState([]);
  const [lastUpdatedAt, setLastUpdatedAt] = useState(null);
  const [nowMs, setNowMs] = useState(Date.now());

  useEffect(() => {
    if (top?.available) {
      setDisplayTop(top);
      setLastUpdatedAt(Date.now());
    }
  }, [top]);

  useEffect(() => {
    if (Array.isArray(segs?.rows) && segs.rows.length) {
      setDisplaySegs(segs.rows);
      setLastUpdatedAt(Date.now());
    }
  }, [segs]);

  useEffect(() => {
    if (Array.isArray(prods?.rows) && prods.rows.length) {
      setDisplayProds(prods.rows);
      setLastUpdatedAt(Date.now());
    }
  }, [prods]);

  useEffect(() => {
    const id = setInterval(() => setNowMs(Date.now()), 1000);
    return () => clearInterval(id);
  }, []);

  const currentTop = displayTop || top;
  const segR  = (segs?.rows?.length ? segs.rows : displaySegs) || [];
  const prodR = (prods?.rows?.length ? prods.rows : displayProds) || [];
  const ageSeconds = lastUpdatedAt ? Math.max(0, Math.floor((nowMs - lastUpdatedAt) / 1000)) : null;

  if (tL && !currentTop) return (
    <div style={{ textAlign: 'center', padding: 60 }}><span className="spinner" /></div>
  );

  if (!currentTop?.available) return (
    <div className="empty-state">
      <div className="empty-icon">🎯</div>
      <div className="empty-title">No leakage data yet</div>
      <div className="empty-sub">Run the pipeline at least through waterfall (and views for product tables). ML-based scores appear after train_model.</div>
    </div>
  );

  const rows  = currentTop?.rows  || [];

  return (
    <div>
      {currentTop.scores_from_model === false && (
        <div className="card" style={{ marginBottom: 16, borderLeft: '4px solid var(--amber-500)', background: 'var(--surface-2)' }}>
          <div style={{ padding: '12px 16px', fontSize: 13, color: 'var(--text-secondary)' }}>
            <strong style={{ color: 'var(--text-primary)' }}>Using leakage % scores</strong>{' '}
            — Rankings reflect total leakage (% of list) until the <code className="mono">train_model</code> stage fills ML-based leakage scores (0–100).
          </div>
        </div>
      )}
      <div className="grid-2" style={{ marginBottom: 16 }}>
        <div className="card">
          <div className="card-header">
            <div><div className="card-title">Leakage by customer segment</div><div className="card-sub">Average % of revenue lost per segment</div></div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 11, color: 'var(--text-muted)' }}>
              <span className="badge pass" style={{ fontSize: 10 }}>Live</span>
              <span>{ageSeconds == null ? 'Updating…' : `Updated ${ageSeconds}s ago`}</span>
            </div>
          </div>
          {sL && segR.length === 0 ? <div style={{ textAlign: 'center', padding: 30 }}><span className="spinner"/></div> : (
            <table className="data-table">
              <thead><tr><th>Segment</th><th>Customers</th><th>Avg pocket %</th><th>Leakage %</th><th>Leakage $M</th></tr></thead>
              <tbody>
                {segR.map(r => (
                  <tr key={r.segment}>
                    <td><span className={`badge ${r.segment==='Enterprise'?'ent':r.segment==='Mid-market'?'mid':'sma'}`}>{r.segment}</span></td>
                    <td>{(r.customers||0).toLocaleString()}</td>
                    <td style={{ color:'var(--teal-500)',fontWeight:500 }}>{r.avg_pocket_pct}%</td>
                    <td style={{ color:'var(--red-500)', fontWeight:500 }}>{r.leakage_pct}%</td>
                    <td style={{ fontFamily:'var(--font-mono)' }}>${r.leakage_M}M</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>

        <div className="card">
          <div className="card-header">
            <div><div className="card-title">Top 10 leaking products</div><div className="card-sub">By total leakage amount</div></div>
          </div>
          {pL && prodR.length === 0 ? <div style={{ textAlign: 'center', padding: 30 }}><span className="spinner"/></div> : (
            <table className="data-table">
              <thead><tr><th>Product</th><th>Leakage $K</th><th>Pocket %</th><th>Leakage %</th><th>Orders</th></tr></thead>
              <tbody>
                {prodR.map(r => (
                  <tr key={r.product_id}>
                    <td className="mono">{r.product_id}</td>
                    <td style={{ color:'var(--red-500)',fontWeight:500 }}>${r.leakage_K}K</td>
                    <td>{r.pocket_pct}%</td>
                    <td style={{ color:'var(--red-500)' }}>{r.leakage_pct}%</td>
                    <td>{(r.order_count||0).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <div>
            <div className="card-title">Highest leakage score orders</div>
            <div className="card-sub">Score 90+ = top 10% most anomalously under-priced · Click Recommend for AI action suggestion</div>
          </div>
          <select value={limit} onChange={e => setLimit(Number(e.target.value))}
            style={{ padding:'5px 10px',borderRadius:'var(--radius-sm)',border:'1px solid var(--border-strong)',fontSize:12,background:'var(--surface)',fontFamily:'var(--font-sans)' }}>
            {[20,50,100].map(n => <option key={n} value={n}>Top {n}</option>)}
          </select>
        </div>
        {tL && rows.length === 0 ? <div style={{ textAlign:'center',padding:40 }}><span className="spinner"/></div> : (
          <div style={{ overflowX:'auto' }}>
            <table className="data-table">
              <thead><tr><th>Order ID</th><th>Customer</th><th>Product</th><th>Seg.</th><th>Terms</th><th>List $</th><th>Pocket %</th><th>Score</th><th>AI action</th></tr></thead>
              <tbody>
                {rows.map(r => <LeakageRow key={r.order_id} row={r} />)}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
