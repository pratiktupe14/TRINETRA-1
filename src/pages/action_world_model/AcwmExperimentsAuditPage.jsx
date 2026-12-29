import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function AcwmExperimentsAuditPage({ refreshSignal }) {
  const [exps, setExps] = useState([]);
  const [err, setErr] = useState('');
  const load = useCallback(async () => {
    setErr('');
    try {
      const r = await apiFetch('/api/v3/action-world-model/experiments');
      setExps(r?.items || []);
    } catch (x) { setErr(x?.message || 'Failed to load controlled experiments A–Z.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);
  return (
    <div className="space-y-4">
      <div><h1 className="text-lg font-semibold text-slate-900">Controlled Experiments A–Z &amp; Audit</h1><p className="text-xs text-slate-500">Complete matrix of measured Phase 9.9E.1 + 9.9F verification outcomes (PASS / PARTIAL / BLOCKED_RESOURCE)</p></div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1.5 pr-2">ID</th><th className="py-1.5 pr-2">Experiment</th><th className="py-1.5 pr-2">Status</th><th className="py-1.5 pr-2">Measured Evidence</th></tr></thead>
          <tbody>{exps.map((e) => (<tr key={e.id} className="border-b border-slate-100"><td className="py-1.5 pr-2 font-mono font-bold">{e.id}</td><td className="py-1.5 pr-2 font-medium">{e.name}</td><td className="py-1.5 pr-2 font-mono">{e.status}</td><td className="py-1.5 pr-2 text-slate-600 font-mono">{e.evidence}</td></tr>))}</tbody>
        </table>
      </div>
    </div>
  );
}
