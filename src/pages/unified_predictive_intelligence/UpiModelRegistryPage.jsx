import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function UpiModelRegistryPage({ refreshSignal }) {
  const [models, setModels] = useState([]);
  const [compat, setCompat] = useState([]);
  const [grp, setGrp] = useState('ALL');
  const [err, setErr] = useState('');
  const load = useCallback(async () => {
    setErr('');
    try {
      const [m, c] = await Promise.all([apiFetch('/api/v3/predictive-intelligence/models'), apiFetch('/api/v3/predictive-intelligence/compatibility')]);
      setModels(m?.items || []); setCompat(c?.items || []);
    } catch (x) { setErr(x?.message || 'Failed to load central model registry.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);
  const shown = grp === 'ALL' ? models : models.filter((m) => m.group === grp);
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div><h1 className="text-lg font-semibold text-slate-900">Central Model Registry ({models.length})</h1><p className="text-xs text-slate-500">All 57 retained checkpoints • SHA-256 verified • Zero-padding prohibited on incompatible feature spaces</p></div>
        <select aria-label="Filter model group" value={grp} onChange={(e) => setGrp(e.target.value)} className="text-xs border border-slate-300 rounded-lg px-2.5 py-1.5 bg-white">
          <option value="ALL">All Groups ({models.length})</option>
          <option value="PHASE_9_7_1_ANOMALY">P9.7.1 Anomaly</option>
          <option value="PHASE_9_9D_PREDICTIVE">P9.9D Predictive</option>
          <option value="PHASE_9_9D_TCN_ABLATION">P9.9D TCN Ablation</option>
          <option value="PHASE_9_9F_ACTION_WM">P9.9F Action WM</option>
        </select>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="bg-blue-50 border border-blue-200 rounded-lg p-3 text-xs text-blue-900 font-mono">
        Compatibility Checks: {compat.map((c) => `${c.model_a} vs ${c.model_b}: ${c.compatible ? 'COMPATIBLE' : 'INCOMPATIBLE (no zero-pad)'}`).join(' | ')}
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1.5 pr-2">Model ID</th><th className="py-1.5 pr-2">Group</th><th className="py-1.5 pr-2">Contract</th><th className="py-1.5 pr-2">Lifecycle</th><th className="py-1.5 pr-2">Params</th><th className="py-1.5 pr-2">SHA-256</th></tr></thead>
          <tbody>{shown.map((m) => (<tr key={m.model_id} className="border-b border-slate-100"><td className="py-1.5 pr-2 font-mono font-medium">{m.model_id}</td><td className="py-1.5 pr-2 font-mono text-[11px]">{m.group}</td><td className="py-1.5 pr-2 font-mono text-[11px]">{m.feature_contract}</td><td className="py-1.5 pr-2 font-mono">{m.lifecycle}</td><td className="py-1.5 pr-2 font-mono">{m.params}</td><td className="py-1.5 pr-2 font-mono text-slate-500">{String(m.checkpoint_sha256 || '').slice(0, 12)}</td></tr>))}</tbody>
        </table>
      </div>
    </div>
  );
}
