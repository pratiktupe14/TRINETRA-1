import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function NetiCyberHealPage({ refreshSignal }) {
  const [items, setItems] = useState([]);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try { const r = await apiFetch('/api/v3/network-intelligence/cyberheal-advisories'); setItems(r?.items || []); }
    catch (e) { setError(e?.message || 'Failed to load CyberHeal advisories.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">CyberHeal Advisory Bridge</h1>
        <p className="text-xs text-slate-500">Strictly advisory-only handoffs • Guardian & human approval required • Host execution disabled</p>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="space-y-3">
        {items.map((a) => (
          <div key={a.advisory_id} className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm text-xs space-y-2">
            <div className="flex justify-between items-center"><span className="font-semibold text-slate-900">{a.title}</span><span className="px-2 py-0.5 rounded-full bg-slate-100 text-slate-700 font-mono text-[10px]">{a.severity}</span></div>
            <p className="text-slate-600">{a.recommended_step}</p>
            <div className="flex flex-wrap gap-2 font-mono text-[11px]">
              <span className="px-2 py-0.5 rounded bg-emerald-50 text-emerald-700">guardian_required={String(a.guardian_required)}</span>
              <span className="px-2 py-0.5 rounded bg-emerald-50 text-emerald-700">approval_required={String(a.approval_required)}</span>
              <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700">remediation_authorized={String(a.remediation_authorized)}</span>
              <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700">host_execution_enabled={String(a.host_execution_enabled)}</span>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
