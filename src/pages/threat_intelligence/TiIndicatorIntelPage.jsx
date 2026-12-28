import React, { useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function TiIndicatorIntelPage() {
  const [raw, setRaw] = useState('https://example.invalid/test');
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');

  const lookup = async () => {
    setError('');
    try {
      setResult(await apiFetch(`/api/v3/threat-intelligence/indicators/lookup?value=${encodeURIComponent(raw)}`));
    } catch (e) { setError(e?.message || 'Offline indicator lookup failed.'); }
  };

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Indicator Intelligence</h1>
        <p className="text-xs text-slate-500">Offline format validator, URL defanger &amp; metadata hash lookup • Zero external network lookups</p>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex flex-wrap gap-2">
        <input value={raw} onChange={(e) => setRaw(e.target.value)} placeholder="IP, domain, URL, SHA-256, SHA-1, MD5..." className="flex-1 min-w-[240px] px-2.5 py-1.5 rounded-lg border border-slate-300 text-xs font-mono" />
        <button onClick={lookup} className="px-3 py-1.5 rounded-lg bg-slate-900 text-white text-xs font-medium">Offline Lookup</button>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      {result && (
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm text-xs space-y-1.5">
          <div><span className="text-slate-500">Valid:</span> <span className="font-semibold">{String(result.valid)}</span></div>
          <div><span className="text-slate-500">Type:</span> {result.indicator_type || '—'}</div>
          <div><span className="text-slate-500">Defanged:</span> <span className="font-mono">{result.defanged || result.input_defanged}</span></div>
          <div><span className="text-slate-500">Offline Matches:</span> {result.matches_count ?? 0}</div>
          <div><span className="text-slate-500">Network Lookup:</span> {String(result.network_lookup_performed ?? false)} • <span className="text-slate-500">Confirmed Compromise:</span> {String(result.confirmed_compromise ?? false)}</div>
          <div className="text-slate-500 pt-1">{result.note}</div>
        </div>
      )}
    </div>
  );
}
