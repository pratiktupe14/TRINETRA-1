import React, { useState } from 'react';

export default function ArConfigValidatorPage() {
  const [fmt, setFmt] = useState('json');
  const [text, setText] = useState('{"service": "fixture", "DB_PASSWORD": "demo"}');
  const [token, setToken] = useState('');
  const [res, setRes] = useState(null);
  const [err, setErr] = useState('');
  const run = async () => {
    setErr(''); setRes(null);
    try {
      const r = await fetch('/api/v3/application-recovery/validate-config', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...(token ? { 'X-TRINETRA-Token': token } : {}) },
        body: JSON.stringify({ fmt, text }),
      });
      const d = await r.json();
      if (!r.ok) throw new Error(d?.detail || `HTTP ${r.status}`);
      setRes(d);
    } catch (x) { setErr(x?.message || 'Validation failed'); }
  };
  return (
    <div className="space-y-4">
      <div><h1 className="text-lg font-semibold text-slate-900">Secure Configuration Integrity Validator</h1><p className="text-xs text-slate-500">JSON / YAML / TOML / INI / XML (XXE-blocked) / ENV with automatic secret redaction</p></div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-3 text-xs">
        <div className="flex flex-wrap gap-2">
          <select aria-label="Format" value={fmt} onChange={(e) => setFmt(e.target.value)} className="border border-slate-300 rounded-lg px-2 py-1.5 bg-white">
            <option value="json">JSON</option><option value="yaml">YAML</option><option value="toml">TOML</option><option value="ini">INI</option><option value="xml">XML</option><option value="env">ENV</option>
          </select>
          <input type="password" aria-label="Operator Token" placeholder="Operator token (X-TRINETRA-Token)" value={token} onChange={(e) => setToken(e.target.value)} className="border border-slate-300 rounded-lg px-2 py-1.5 w-60" />
          <button type="button" onClick={run} className="px-3 py-1.5 rounded-lg bg-blue-600 text-white font-medium hover:bg-blue-700">Validate Config</button>
        </div>
        <textarea aria-label="Config content" rows={5} value={text} onChange={(e) => setText(e.target.value)} className="w-full font-mono border border-slate-300 rounded-lg p-2" />
        {err && <div className="p-2 bg-red-50 border border-red-200 rounded text-red-700">{err}</div>}
        {res && <pre className="p-3 bg-slate-50 border border-slate-200 rounded font-mono overflow-x-auto">{JSON.stringify(res, null, 2)}</pre>}
      </div>
    </div>
  );
}
