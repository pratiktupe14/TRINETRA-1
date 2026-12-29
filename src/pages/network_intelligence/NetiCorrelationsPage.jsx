import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function NetiCorrelationsPage({ refreshSignal }) {
  const [items, setItems] = useState([]);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try { const r = await apiFetch('/api/v3/network-intelligence/correlations'); setItems(r?.items || []); }
    catch (e) { setError(e?.message || 'Failed to load correlations.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Cross-Domain Defensive Correlation</h1>
        <p className="text-xs text-slate-500">Transparent linkage between pseudonymized network devices & endpoint references (including conflicting evidence)</p>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="min-w-full text-xs text-left">
          <thead className="bg-slate-50 border-b border-slate-200 text-[10px] uppercase text-slate-600">
            <tr><th className="px-3 py-2">Device ID</th><th className="px-3 py-2">Endpoint Ref</th><th className="px-3 py-2">Association</th><th className="px-3 py-2">Evidence</th><th className="px-3 py-2">Conflicting Evidence</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {items.map((c) => (
              <tr key={c.correlation_id} className="hover:bg-slate-50">
                <td className="px-3 py-2 font-mono">{c.device_id}</td>
                <td className="px-3 py-2 font-mono">{c.endpoint_ref || 'None'}</td>
                <td className="px-3 py-2 font-mono text-[11px]">{c.association_type}</td>
                <td className="px-3 py-2 text-[11px]">{(c.evidence_refs || []).join(', ')}</td>
                <td className="px-3 py-2 text-[11px] text-slate-500">{(c.conflicting_evidence || []).join('; ') || 'None'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
