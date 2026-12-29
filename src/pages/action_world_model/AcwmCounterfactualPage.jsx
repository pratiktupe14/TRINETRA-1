import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function AcwmCounterfactualPage({ refreshSignal }) {
  const [items, setItems] = useState([]);
  const [scen, setScen] = useState('ALL');
  const [err, setErr] = useState('');
  const load = useCallback(async () => {
    setErr('');
    try {
      const qs = scen !== 'ALL' ? `?scenario_id=${encodeURIComponent(scen)}` : '';
      const r = await apiFetch(`/api/v3/action-world-model/counterfactuals${qs}`);
      setItems(r?.items || []);
    } catch (x) { setErr(x?.message || 'Failed to load counterfactual estimates.'); }
  }, [scen]);
  useEffect(() => { load(); }, [load, refreshSignal]);
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div><h1 className="text-lg font-semibold text-slate-900">Counterfactual Recovery Explorer</h1><p className="text-xs text-slate-500">Matched-state comparison vs NO_ACTION baseline • Scoped strictly to CONTROLLED_FIXTURE or SYNTHETIC_SIMULATED</p></div>
        <select aria-label="Filter scenario" value={scen} onChange={(e) => setScen(e.target.value)} className="text-xs border border-slate-300 rounded-lg px-2.5 py-1.5 bg-white">
          <option value="ALL">All Scenarios (F01–F20)</option>
          {Array.from({ length: 20 }, (_, i) => `F${String(i + 1).padStart(2, '0')}`).map((id) => <option key={id} value={id}>{id}</option>)}
        </select>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1.5 pr-2">Scenario</th><th className="py-1.5 pr-2">Action</th><th className="py-1.5 pr-2">Evidence</th><th className="py-1.5 pr-2">n</th><th className="py-1.5 pr-2">No-Action H</th><th className="py-1.5 pr-2">Action H</th><th className="py-1.5 pr-2">Gain</th><th className="py-1.5 pr-2">Verified %</th><th className="py-1.5 pr-2">Dur (ms)</th></tr></thead>
          <tbody>{items.map((r, i) => (<tr key={`${r.scenario_id}_${r.action_id}_${i}`} className="border-b border-slate-100"><td className="py-1.5 pr-2 font-mono font-medium">{r.scenario_id}</td><td className="py-1.5 pr-2 font-mono">{r.action_id}</td><td className="py-1.5 pr-2 font-mono text-[11px]">{r.evidence_class}</td><td className="py-1.5 pr-2 font-mono">{r.n_matched}</td><td className="py-1.5 pr-2 font-mono">{r.no_action_mean_health}</td><td className="py-1.5 pr-2 font-mono">{r.action_mean_health}</td><td className="py-1.5 pr-2 font-mono">{r.estimated_health_gain >= 0 ? '+' : ''}{r.estimated_health_gain}</td><td className="py-1.5 pr-2 font-mono">{(r.verified_recovery_rate * 100).toFixed(0)}%</td><td className="py-1.5 pr-2 font-mono">{r.mean_duration_ms}</td></tr>))}</tbody>
        </table>
      </div>
    </div>
  );
}
