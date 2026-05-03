import React, { useState, useRef, useEffect } from 'react';
import { post, uploadCSV } from '../hooks/useApi.jsx';

export default function SetupWizard() {
  const [sessionId,  setSessionId]  = useState(null);
  const [messages,   setMessages]   = useState([]);
  const [input,      setInput]      = useState('');
  const [loading,    setLoading]    = useState(false);
  const [confirmed,  setConfirmed]  = useState(null);
  const [csvFile,    setCsvFile]    = useState('');
  const [uploading,  setUploading]  = useState(false);
  const fileRef = useRef();
  const chatRef = useRef();

  useEffect(() => {
    if (chatRef.current) chatRef.current.scrollTop = chatRef.current.scrollHeight;
  }, [messages]);

  async function handleUpload(e) {
    const file = e.target.files[0];
    if (!file) return;
    setUploading(true);
    try {
      await uploadCSV(file);
      setCsvFile(file.name);
      addMsg('system', `✓ Uploaded ${file.name}. Starting setup wizard…`);
      await startWizard(file.name);
    } catch (err) {
      addMsg('system', `✗ Upload failed: ${err.message}`);
    } finally {
      setUploading(false);
    }
  }

  function addMsg(role, text) {
    setMessages(m => [...m, { role, text, ts: new Date().toLocaleTimeString() }]);
  }

  async function startWizard(filename) {
    setLoading(true);
    try {
      const res = await post('/setup/wizard/start', { csv_filename: filename });
      setSessionId(res.session_id);
      addMsg('assistant', res.reply);
    } catch (e) {
      addMsg('system', `Error starting wizard: ${e.message}`);
    } finally {
      setLoading(false);
    }
  }

  async function send() {
    if (!input.trim() || !sessionId) return;
    const msg = input.trim();
    setInput('');
    addMsg('user', msg);
    setLoading(true);
    try {
      const res = await post('/setup/wizard/chat', { session_id: sessionId, message: msg });
      addMsg('assistant', res.reply);
      if (res.mapping_confirmed && !res.mapping_confirmed.error) {
        setConfirmed(res.mapping_confirmed);
      }
    } catch (e) {
      addMsg('system', `Error: ${e.message}`);
    } finally {
      setLoading(false);
    }
  }

  const roleStyles = {
    user:      { background: 'var(--navy-600)', color: '#fff', alignSelf: 'flex-end', borderRadius: '12px 12px 2px 12px' },
    assistant: { background: 'var(--surface-2)', color: 'var(--text-primary)', alignSelf: 'flex-start', borderRadius: '12px 12px 12px 2px', border: '1px solid var(--border)' },
    system:    { background: 'transparent', color: 'var(--text-muted)', alignSelf: 'center', fontSize: 11 },
  };

  return (
    <div>
      <div className="card" style={{ marginBottom: 16 }}>
        <div className="card-header">
          <div>
            <div className="card-title">CSV setup wizard</div>
            <div className="card-sub">Claude interviews you about your data and adapts the pipeline to your CSV column names</div>
          </div>
        </div>

        {!sessionId && (
          <div className="upload-zone" onClick={() => fileRef.current?.click()}
            onDragOver={e => e.preventDefault()}
            onDrop={e => { e.preventDefault(); const f = e.dataTransfer.files[0]; if (f) { fileRef.current.files = e.dataTransfer.files; handleUpload({ target: { files: e.dataTransfer.files } }); } }}>
            <input type="file" accept=".csv" ref={fileRef} onChange={handleUpload} />
            <div style={{ fontSize: 13, color: 'var(--text-secondary)' }}>
              {uploading ? 'Uploading…' : '+ Drop your invoice CSV here to start the setup wizard'}
            </div>
            <div style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 4 }}>
              Claude will map your column names to PriceIQ's required fields
            </div>
          </div>
        )}

        {sessionId && <div style={{ fontSize: 12, color: 'var(--teal-500)', marginTop: 4 }}>✓ Session active — {csvFile}</div>}
      </div>

      {messages.length > 0 && (
        <div className="card" style={{ marginBottom: 16 }}>
          <div ref={chatRef} style={{ display: 'flex', flexDirection: 'column', gap: 10, maxHeight: 400, overflowY: 'auto', padding: '4px 0', marginBottom: 12 }}>
            {messages.map((m, i) => (
              <div key={i} style={{ display: 'flex', flexDirection: 'column', alignItems: m.role === 'user' ? 'flex-end' : m.role === 'system' ? 'center' : 'flex-start' }}>
                <div style={{ maxWidth: '85%', padding: m.role === 'system' ? '4px 0' : '10px 14px', fontSize: 13, lineHeight: 1.55, whiteSpace: 'pre-wrap', ...roleStyles[m.role] }}>
                  {m.text}
                </div>
                {m.role !== 'system' && <span style={{ fontSize: 10, color: 'var(--text-muted)', marginTop: 2, padding: '0 4px' }}>{m.ts}</span>}
              </div>
            ))}
            {loading && (
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '8px 12px', background: 'var(--surface-2)', borderRadius: '12px 12px 12px 2px', alignSelf: 'flex-start', border: '1px solid var(--border)' }}>
                <span className="spinner" style={{ width: 12, height: 12, borderWidth: 1.5 }} />
                <span style={{ fontSize: 12, color: 'var(--text-secondary)' }}>Claude is thinking…</span>
              </div>
            )}
          </div>

          {sessionId && !confirmed && (
            <div style={{ display: 'flex', gap: 8, borderTop: '1px solid var(--border)', paddingTop: 12 }}>
              <input type="text" value={input} onChange={e => setInput(e.target.value)}
                onKeyDown={e => e.key === 'Enter' && send()}
                placeholder="Reply to Claude…"
                style={{ flex: 1, padding: '8px 12px', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border-strong)', fontFamily: 'var(--font-sans)', fontSize: 13, background: 'var(--surface)' }} />
              <button className="btn btn-primary" onClick={send} disabled={loading || !input.trim()}>Send</button>
            </div>
          )}
        </div>
      )}

      {confirmed && !confirmed.error && (
        <div className="card" style={{ borderColor: 'var(--teal-400)', borderWidth: 2 }}>
          <div className="card-header">
            <div>
              <div className="card-title" style={{ color: 'var(--teal-500)' }}>✓ Column mapping confirmed</div>
              <div className="card-sub">Mapping saved to scripts/column_map.json — run the pipeline to use it</div>
            </div>
          </div>
          <table className="data-table">
            <thead>
              <tr><th>PriceIQ field</th><th>Your CSV column</th></tr>
            </thead>
            <tbody>
              {Object.entries(confirmed).filter(([k]) => k !== 'discount_is_decimal').map(([field, col]) => (
                <tr key={field}>
                  <td className="mono" style={{ color: 'var(--navy-600)' }}>{field}</td>
                  <td className="mono">{col}</td>
                </tr>
              ))}
              <tr>
                <td className="mono" style={{ color: 'var(--navy-600)' }}>discount format</td>
                <td style={{ fontSize: 12 }}>{confirmed.discount_is_decimal ? 'Decimal (0.1 = 10%)' : 'Percentage (10 = 10%) — will be converted'}</td>
              </tr>
            </tbody>
          </table>
          <div style={{ marginTop: 14 }}>
            <button className="btn btn-primary" onClick={() => window.location.href = '/pipeline'} style={{ marginRight: 8 }}>
              → Go to Pipeline and run
            </button>
            <button className="btn btn-ghost" onClick={() => { setConfirmed(null); setMessages([]); setSessionId(null); setCsvFile(''); }}>
              Start over
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
