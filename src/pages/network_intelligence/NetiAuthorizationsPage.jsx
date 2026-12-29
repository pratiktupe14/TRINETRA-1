import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function NetiAuthorizationsPage({ refreshSignal }) {
  const [items, setItems] = useState([]);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try { const r = await apiFetch('/api/v3/network-intelligence/authorizations'); setItems(r?.items || []); }
    catch (e) { setError(e?.message || 'Failed to load authorizations.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Network Monitoring Authorizations</h1>
        <p className="text-xs text-slate-500">Scoped, time-bounded authorization records • Creating or transitioning requires local operator token (HTTP 401)</p>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="min-w-full text-xs text-left">
          <thead className="bg-slate-50 border-b border-slate-200 text-[10px] uppercase text-slate-600">
            <tr><th className="px-3 py-2">ID</th><th className="px-3 py-2">Mode</th><th className="px-3 py-2">Source</th><th className="px-3 py-2">State</th><th className="px-3 py-2">Operator</th><th className="px-3 py-2">Expires</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {items.map((a) => (
              <tr key={a.authorization_id} className="hover:bg-slate-50">
                <td className="px-3 py-2 font-mono">{a.authorization_id}</td>
                <td className="px-3 py-2 font-mono text-[11px]">{a.mode}</td>
                <td className="px-3 py-2 font-mono">{a.approved_source}</td>
                <td className="px-3 py-2"><span className={`px-2 py-0.5 rounded-full text-[10px] font-mono ${a.state === 'ACTIVE' ? 'bg-emerald-50 text-emerald-700' : 'bg-slate-100 text-slate-700'}`}>{a.state}</span></td>
                <td className="px-3 py-2 font-mono text-[11px]">{a.operator}</td>
                <td className="px-3 py-2 font-mono text-[11px]">{a.expires_at}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
