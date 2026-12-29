import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function NetiRisksPage({ refreshSignal }) {
  const [items, setItems] = useState([]);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try { const r = await apiFetch('/api/v3/network-intelligence/risks'); setItems(r?.items || []); }
    catch (e) { setError(e?.message || 'Failed to load risk assessments.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Multi-Factor Risk Assessments</h1>
        <p className="text-xs text-slate-500">Explainable non-autonomous risk scoring • remediation_authorized=false across all assets</p>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="min-w-full text-xs text-left">
          <thead className="bg-slate-50 border-b border-slate-200 text-[10px] uppercase text-slate-600">
            <tr><th className="px-3 py-2">Asset / Source</th><th className="px-3 py-2">Risk Level</th><th className="px-3 py-2">Likelihood</th><th className="px-3 py-2">Confidence</th><th className="px-3 py-2">Remediation Authorized</th><th className="px-3 py-2">Notes</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {items.map((r) => (
              <tr key={r.risk_id} className="hover:bg-slate-50">
                <td className="px-3 py-2 font-mono">{r.asset_id}</td>
                <td className="px-3 py-2"><span className="px-2 py-0.5 rounded-full bg-slate-100 text-slate-700 text-[10px] font-mono">{r.risk_level}</span></td>
                <td className="px-3 py-2 font-mono">{r.likelihood}</td>
                <td className="px-3 py-2 font-mono">{r.confidence}</td>
                <td className="px-3 py-2 font-mono">{r.remediation_authorized ? 'YES' : 'NO'}</td>
                <td className="px-3 py-2 text-[11px] text-slate-500">{r.contributions?.note || '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
