import React from 'react';
import { useApi } from '../hooks/useApi.jsx';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell, LabelList } from 'recharts';

export default function Waterfall() {
  const { data: wf, loading, refetch } = useApi('/waterfall', { interval: 4000 });
  const { data: ps } = useApi('/pipeline/status', { interval: 2000 });

  if (loading) return <div style={{ textAlign: 'center', padding: 60 }}><span className="spinner" /></div>;
  if (!wf?.available) return (
    <div className="empty-state">
      <div className="empty-icon">📉</div>
      <div className="empty-title">Waterfall not yet computed</div>
      <div className="empty-sub">
        {ps?.status === 'running'
          ? 'Pipeline is running. This page refreshes automatically.'
          : ps?.status === 'complete'
            ? 'Pipeline completed but this page is still catching up. Refresh now.'
            : 'Run the pipeline stages: ingest → waterfall → views'}
      </div>
      <div style={{ marginTop: 12 }}>
        <button className="btn btn-primary" onClick={() => refetch({ force: true, silent: false })}>
          Refresh waterfall
        </button>
      </div>
    </div>
  );

  const avg = wf.avg;
  const tot = wf.totals;

  const chartData = [
    { name: 'List price',    value: avg.list_price,         type: 'positive' },
    { name: 'Discount',      value: avg.invoice_discount,   type: 'negative' },
    { name: 'Invoice price', value: avg.invoice_price,      type: 'neutral'  },
    { name: 'Freight abs.',  value: avg.freight_absorption, type: 'negative' },
    { name: 'Terms adj.',    value: avg.terms_adjustment,   type: 'negative' },
    { name: 'Pocket price',  value: avg.pocket_price,       type: 'result'   },
  ];

  const colorsMap = { positive: '#133058', negative: '#DE4A4A', neutral: '#3D7CC9', result: '#0FA87A' };

  const buckets = [
    { label: 'List price',        field: 'list_price',         value: avg.list_price,         total: tot.list,     pct: 100,    color: '#133058' },
    { label: 'Invoice discount',  field: 'invoice_discount',   value: avg.invoice_discount,   total: tot.discount, pct: (tot.discount/tot.list*100).toFixed(1), color: '#DE4A4A' },
    { label: 'Invoice price',     field: 'invoice_price',      value: avg.invoice_price,      total: null,         pct: (avg.invoice_price/avg.list_price*100).toFixed(1), color: '#3D7CC9' },
    { label: 'Freight absorption',field: 'freight_absorption', value: avg.freight_absorption, total: tot.freight,  pct: (tot.freight/tot.list*100).toFixed(1), color: '#EFA020' },
    { label: 'Terms adjustment',  field: 'terms_adjustment',   value: avg.terms_adjustment,   total: tot.terms,    pct: (tot.terms/tot.list*100).toFixed(1),   color: '#EFA020' },
    { label: 'Pocket price',      field: 'pocket_price',       value: avg.pocket_price,       total: tot.pocket,   pct: (avg.pocket_price/avg.list_price*100).toFixed(1), color: '#0FA87A' },
  ];

  return (
    <div>
      <div className="kpi-grid" style={{ gridTemplateColumns: 'repeat(4, 1fr)' }}>
        <div className="kpi-card accent-navy">
          <div className="kpi-label">Avg list price</div>
          <div className="kpi-value">${avg.list_price?.toFixed(2)}</div>
        </div>
        <div className="kpi-card accent-teal">
          <div className="kpi-label">Avg pocket price</div>
          <div className="kpi-value">${avg.pocket_price?.toFixed(2)}</div>
          <div className="kpi-sub">{(avg.pocket_price/avg.list_price*100).toFixed(1)}% of list</div>
        </div>
        <div className="kpi-card accent-red">
          <div className="kpi-label">Avg leakage</div>
          <div className="kpi-value">{avg.leakage_pct?.toFixed(1)}%</div>
          <div className="kpi-sub">of list price</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Total pocket revenue</div>
          <div className="kpi-value">${(tot.pocket/1e6).toFixed(1)}M</div>
          <div className="kpi-sub">of ${(tot.list/1e6).toFixed(1)}M list</div>
        </div>
      </div>

      <div className="grid-2" style={{ marginBottom: 16 }}>
        <div className="card">
          <div className="card-header">
            <div>
              <div className="card-title">Average waterfall (per order)</div>
              <div className="card-sub">All buckets from list to pocket price</div>
            </div>
          </div>
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={chartData} margin={{ top: 10, right: 10, bottom: 20, left: 0 }}>
              <XAxis dataKey="name" tick={{ fontSize: 10, fill: 'var(--text-secondary)' }} />
              <YAxis tick={{ fontSize: 10, fill: 'var(--text-secondary)' }} tickFormatter={v => `$${v.toFixed(0)}`} />
              <Tooltip formatter={v => `$${Number(v).toFixed(2)}`} />
              <Bar dataKey="value" radius={[4,4,0,0]}>
                {chartData.map((d, i) => <Cell key={i} fill={colorsMap[d.type]} />)}
                <LabelList dataKey="value" position="top" style={{ fontSize: 10, fill: 'var(--text-secondary)' }} formatter={v => `$${Number(v).toFixed(2)}`} />
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>

        <div className="card">
          <div className="card-header">
            <div className="card-title">Bucket breakdown</div>
            <div className="card-sub">Average per order and total across all invoices</div>
          </div>
          <div className="wf-list">
            {buckets.map(b => (
              <div key={b.label}>
                <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 3 }}>
                  <span style={{ fontSize: 11, color: 'var(--text-secondary)' }}>{b.label}</span>
                  <span style={{ fontSize: 11, fontWeight: 500, color: b.color }}>${b.value?.toFixed(2)} avg</span>
                </div>
                <div style={{ height: 6, background: 'var(--surface-3)', borderRadius: 3, overflow: 'hidden', marginBottom: 6 }}>
                  <div style={{ width: `${b.pct}%`, height: '100%', background: b.color, borderRadius: 3 }} />
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <div className="card-title">Bucket detail table</div>
          <div className="card-sub">Full breakdown including total amounts across all 500K orders</div>
        </div>
        <table className="data-table">
          <thead>
            <tr>
              <th>Bucket</th>
              <th>On/Off invoice</th>
              <th>Avg per order</th>
              <th>% of list</th>
              <th>Total (all orders)</th>
              <th>Source field</th>
            </tr>
          </thead>
          <tbody>
            {[
              ['List price',          'On',  avg.list_price,        '100%',          tot.list,     'list_price'],
              ['Invoice discount',    'On',  avg.invoice_discount,  `${(avg.invoice_discount/avg.list_price*100).toFixed(1)}%`, tot.discount, 'discount_pct'],
              ['Invoice price',       'On',  avg.invoice_price,     `${(avg.invoice_price/avg.list_price*100).toFixed(1)}%`,   null,         'derived'],
              ['Freight absorption',  'On',  avg.freight_absorption,`${(avg.freight_absorption/avg.list_price*100).toFixed(1)}%`, tot.freight, 'freight_charge'],
              ['Payment terms adj.',  'Off', avg.terms_adjustment,  `${(avg.terms_adjustment/avg.list_price*100).toFixed(1)}%`, tot.terms,   'payment_terms'],
              ['Pocket price',        'Off', avg.pocket_price,      `${(avg.pocket_price/avg.list_price*100).toFixed(1)}%`,    tot.pocket,   'derived'],
            ].map(([name, loc, avg_v, pct, total, src]) => (
              <tr key={name}>
                <td style={{ fontWeight: name === 'Pocket price' ? 500 : 400 }}>{name}</td>
                <td><span className={`badge ${loc === 'On' ? 'pass' : 'pending'}`}>{loc}</span></td>
                <td style={{ fontFamily: 'var(--font-mono)', fontSize: 12 }}>${Number(avg_v || 0).toFixed(2)}</td>
                <td style={{ color: name.includes('discount') || name.includes('absorption') || name.includes('adj.') ? 'var(--red-500)' : 'var(--teal-500)', fontWeight: 500 }}>{pct}</td>
                <td style={{ fontFamily: 'var(--font-mono)', fontSize: 12 }}>{total != null ? `$${(total/1e6).toFixed(2)}M` : '—'}</td>
                <td className="mono" style={{ color: 'var(--text-muted)' }}>{src}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
