import React, { useState, useRef, useEffect, memo, useMemo } from 'react';
import { useApi, post, uploadCSV, invalidateApiCache } from '../hooks/useApi.jsx';
import { STAGE_ORDER as STAGES } from '../constants/pipelineStages.js';

const LogLine = memo(function LogLine({ line }) {
  const cls = line.includes('✓') ? 'success' : (line.includes('✗') || line.includes('FAIL')) ? 'error' : '';
  return <div className={`log-line ${cls}`}>{line}</div>;
});

function FixModal({ stage, onClose, onFixed }) {
  const [chunks, setChunks] = useState([]);
  const [done,   setDone]   = useState(false);
  const [error,  setError]  = useState('');
  const ref = useRef();

  useEffect(() => {
    const es = new EventSource(`/api/pipeline/fix-stage-stream?stage=${encodeURIComponent(stage)}`);
    // Use fetch with streaming instead
    fetch('/api/pipeline/fix-stage', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ stage })
    }).then(async resp => {
      const reader = resp.body.getReader();
      const dec = new TextDecoder();
      while (true) {
        const { value, done: streamDone } = await reader.read();
        if (streamDone) break;
        const lines = dec.decode(value).split('\n');
        for (const line of lines) {
          if (!line.startsWith('data: ')) continue;
          try {
            const obj = JSON.parse(line.slice(6));
            if (obj.chunk) setChunks(ch => [...ch, obj.chunk]);
            if (obj.done)  setDone(true);
            if (obj.error) setError(obj.error);
          } catch {}
        }
      }
    }).catch(e => setError(e.message));
  }, [stage]);

  useEffect(() => {
    if (ref.current) ref.current.scrollTop = ref.current.scrollHeight;
  }, [chunks]);

  return (
    <div style={{ position:'fixed',inset:0,background:'rgba(0,0,0,0.55)',zIndex:1000,display:'flex',alignItems:'center',justifyContent:'center' }}
      onClick={e => e.target===e.currentTarget && onClose()}>
      <div style={{ background:'var(--surface)',borderRadius:'var(--radius-lg)',padding:24,width:'100%',maxWidth:640,maxHeight:'80vh',display:'flex',flexDirection:'column',margin:16 }}>
        <div style={{ display:'flex',justifyContent:'space-between',alignItems:'center',marginBottom:12 }}>
          <div style={{ fontSize:14,fontWeight:500 }}>✦ Claude is fixing: <span style={{ fontFamily:'var(--font-mono)',color:'var(--navy-600)' }}>{stage}</span></div>
          <button onClick={onClose} style={{ background:'none',border:'none',cursor:'pointer',fontSize:18,color:'var(--text-muted)' }}>×</button>
        </div>
        <div ref={ref} style={{ flex:1,overflowY:'auto',background:'var(--navy-950)',borderRadius:'var(--radius)',padding:'12px 14px',fontFamily:'var(--font-mono)',fontSize:12,color:'rgba(255,255,255,0.8)',lineHeight:1.7,whiteSpace:'pre-wrap',minHeight:200,maxHeight:400 }}>
          {chunks.join('') || <span style={{ opacity:0.4 }}>Claude is analysing the error…</span>}
          {!done && !error && <span className="pulse" style={{ display:'inline-block',marginLeft:2 }}>▊</span>}
        </div>
        {error && <div style={{ marginTop:10,color:'var(--red-500)',fontSize:12 }}>Error: {error}</div>}
        {done && (
          <div style={{ marginTop:12,display:'flex',gap:8 }}>
            <button className="btn btn-primary" onClick={() => { onFixed(); onClose(); }}>
              ▶ Re-run this stage
            </button>
            <button className="btn btn-ghost" onClick={onClose}>Close</button>
          </div>
        )}
      </div>
    </div>
  );
}
import axios from 'axios';

const STAGE_AGENTS = {
  ingest:            { agent: 'data-profiler',      model: 'sonnet' },
  waterfall:         { agent: 'waterfall-engineer', model: 'sonnet' },
  views:             { agent: 'waterfall-engineer', model: 'sonnet' },
  charts:            { agent: 'chart-builder',      model: 'sonnet' },
  waterfall_deck:    { agent: 'deck-builder',       model: 'sonnet' },
  train_model:       { agent: 'model-trainer',      model: 'sonnet' },
  narrate:           { agent: 'insight-narrator',   model: 'opus'   },
  optimization_deck: { agent: 'deck-optimizer',     model: 'sonnet' },
};

function StageRow({ name, info, onRepair }) {
  const status = info?.status || 'pending';
  const pct    = status === 'pass' ? 100 : status === 'running' ? 55 : status === 'fail' ? 100 : 0;
  return (
    <div className={`stage-row ${status}`}>
      <div className="stage-indicator">
        {status === 'pass'    && '✓'}
        {status === 'running' && <span className="spinner" style={{ width: 12, height: 12, borderWidth: 1.5 }} />}
        {status === 'fail'    && '✗'}
        {status === 'pending' && '·'}
      </div>
      <span className="stage-name">{name}</span>
      <span style={{ fontSize: 11, color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
        {STAGE_AGENTS[name]?.agent}
      </span>
      <span className={`badge ${STAGE_AGENTS[name]?.model}`} style={{ fontSize: 9 }}>
        {STAGE_AGENTS[name]?.model}
      </span>
      <div className="stage-bar-wrap">
        <div className="stage-bar-fill" style={{ width: `${pct}%` }} />
      </div>
      <span className="stage-elapsed">{info?.elapsed ? `${info.elapsed}s` : '—'}</span>
      {status === 'fail' && (
        <button
          className="btn btn-danger"
          style={{ fontSize: 11, padding: '3px 10px', marginLeft: 4 }}
          onClick={() => onRepair(name, info?.error || '')}
        >
          ✦ Fix with Claude
        </button>
      )}
    </div>
  );
}

export default function Pipeline() {
  const { data: ps, refetch } = useApi('/pipeline/status', { interval: 2000 });
  const [startStage, setStartStage] = useState('ingest');
  const [msg,        setMsg]        = useState('');
  const [uploading,  setUploading]  = useState(false);
  const [repairing,  setRepairing]  = useState(null);
  const [repairLog,  setRepairLog]  = useState([]);
  const fileRef = useRef();
  const isRunning = ps?.status === 'running';
  const stages    = ps?.stages || {};
  const logs      = ps?.log    || [];
  const doneCt    = useMemo(() => Object.values(stages).filter(s => s?.status === 'pass').length, [stages]);
  const totalPct  = Math.round((doneCt / STAGES.length) * 100);
  const logElements = useMemo(() => logs.map((line, i) => <LogLine key={`${i}-${line.slice(0, 24)}`} line={line} />), [logs]);

  async function handleRun() {
    try {
      await post('/pipeline/run', { start_stage: startStage });
      invalidateApiCache();
      setMsg('Pipeline started.');
      setTimeout(refetch, 500);
    } catch (e) { setMsg(e.response?.data?.detail || e.message); }
  }

  async function handleReset() {
    if (!window.confirm('Delete all outputs and reset the database?')) return;
    try {
      await post('/pipeline/reset');
      invalidateApiCache();
      setMsg('Pipeline reset.');
      refetch();
    } catch (e) { setMsg(e.response?.data?.detail || e.message); }
  }

  async function handleUpload(e) {
    const file = e.target.files[0]; if (!file) return;
    setUploading(true);
    try { const r = await uploadCSV(file); setMsg(r.message); }
    catch (err) { setMsg('Upload failed: ' + err.message); }
    finally { setUploading(false); }
  }

  async function handleRepair(stageName, errorText) {
    setRepairing(stageName);
    setRepairLog([`[${new Date().toLocaleTimeString()}] Starting AI repair for stage: ${stageName}...`]);
    try {
      const res = await fetch('/api/pipeline/fix-stage', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ stage: stageName, error_log: errorText })
      });
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        const chunk = decoder.decode(value);
        const lines = chunk.split('\n').filter(l => l.startsWith('data: '));
        for (const line of lines) {
          try {
            const data = JSON.parse(line.slice(6));
            if (data.type === 'text') {
              setRepairLog(prev => {
                const last = prev[prev.length - 1];
                if (last?.startsWith('[Claude]')) {
                  return [...prev.slice(0, -1), last + data.text];
                }
                return [...prev, '[Claude] ' + data.text];
              });
            } else if (data.type === 'done') {
              setRepairLog(prev => [...prev, `[${new Date().toLocaleTimeString()}] ✓ Repair complete — retrying stage...`]);
              setTimeout(refetch, 1000);
            }
          } catch {}
        }
      }
    } catch (e) {
      setRepairLog(prev => [...prev, `Error: ${e.message}`]);
    } finally {
      setRepairing(null);
    }
  }

  return (
    <div>
      <div className="grid-2" style={{ marginBottom: 16 }}>
        <div className="card">
          <div className="card-header">
            <div>
              <div className="card-title">Pipeline control</div>
              <div className="card-sub">
                Status: <strong style={{ color: isRunning ? 'var(--amber-500)' : ps?.status === 'complete' ? 'var(--teal-500)' : 'var(--text-secondary)' }}>
                  {ps?.status || 'idle'}
                </strong>
                {ps?.elapsed ? ` · ${ps.elapsed}s` : ''}
              </div>
            </div>
          </div>

          <div style={{ marginBottom: 16 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 8 }}>
              <div style={{ flex: 1, height: 6, background: 'var(--surface-3)', borderRadius: 3, overflow: 'hidden' }}>
                <div style={{ width: `${totalPct}%`, height: '100%', background: isRunning ? 'var(--amber-400)' : 'var(--teal-400)', borderRadius: 3, transition: 'width 0.5s' }} />
              </div>
              <span style={{ fontSize: 12, color: 'var(--text-secondary)', minWidth: 36 }}>{totalPct}%</span>
            </div>
            <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>
              {doneCt}/{STAGES.length} stages complete
              {ps?.started_at && ` · started ${new Date(ps.started_at).toLocaleTimeString()}`}
            </div>
          </div>

          <div style={{ display: 'flex', gap: 8, alignItems: 'center', marginBottom: 12, flexWrap: 'wrap' }}>
            <select value={startStage} onChange={e => setStartStage(e.target.value)} disabled={isRunning}
              style={{ flex: 1, minWidth: 140, padding: '7px 10px', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border-strong)', fontFamily: 'var(--font-mono)', fontSize: 12, background: 'var(--surface)' }}>
              {STAGES.map(s => <option key={s} value={s}>{s}</option>)}
            </select>
            <button className="btn btn-primary" onClick={handleRun} disabled={isRunning}>
              {isRunning ? <><span className="spinner" style={{ width: 12, height: 12, borderWidth: 1.5 }} /> Running…</> : '▶ Run pipeline'}
            </button>
            <button className="btn btn-danger" onClick={handleReset} disabled={isRunning}>↺ Reset</button>
          </div>

          {msg && <div style={{ fontSize: 12, padding: '8px 12px', borderRadius: 'var(--radius-sm)', background: 'var(--surface-2)', color: 'var(--text-secondary)', marginBottom: 8 }}>{msg}</div>}

          <div className="upload-zone" onClick={() => fileRef.current?.click()}
            onDragOver={e => e.preventDefault()}
            onDrop={e => { e.preventDefault(); handleUpload({ target: { files: e.dataTransfer.files } }); }}>
            <input type="file" accept=".csv" ref={fileRef} onChange={handleUpload} />
            <div style={{ fontSize: 13, color: 'var(--text-secondary)' }}>
              {uploading ? 'Uploading…' : '+ Drop CSV file or click to upload'}
            </div>
            <div style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 4 }}>Uploads to data/raw/</div>
          </div>
        </div>

        <div className="card">
          <div className="card-header">
            <div className="card-title">Run log</div>
          </div>
          <div className="log-viewer">
            {logs.length === 0
              ? <span style={{ opacity: 0.4 }}>No logs yet. Start the pipeline.</span>
              : logElements}
          </div>
          {repairing && (
            <>
              <div style={{ fontSize: 11, color: 'var(--navy-400)', marginTop: 10, marginBottom: 4, fontWeight: 500 }}>
                ✦ Claude is repairing: {repairing}
              </div>
              <div className="repair-log">
                {repairLog.map((l, i) => (
                  <div key={i} className={l.includes('✓') ? 'ok' : l.startsWith('[Claude]') ? '' : ''}>{l}</div>
                ))}
              </div>
            </>
          )}
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <div className="card-title">Stage status</div>
          <div className="card-sub">8 agents · 2× Opus · 6× Sonnet · Failed stages can be repaired by Claude</div>
        </div>
        <div className="stage-list">
          {STAGES.map(s => (
            <StageRow key={s} name={s} info={stages[s]} onRepair={handleRepair} />
          ))}
        </div>
      </div>
    </div>
  );
}
