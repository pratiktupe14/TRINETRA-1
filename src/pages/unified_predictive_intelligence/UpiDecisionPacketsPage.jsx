import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function UpiDecisionPacketsPage({ refreshSignal }) {
  const [pkts, setPkts] = useState([]);
  const [err, setErr] = useState('');
  const load = useCallback(async () => {
    setErr('');
    try { setPkts((await apiFetch('/api/v3/predictive-intelligence/decisions'))?.items || []); }
    catch (x) { setErr(x?.message || 'Failed to load unified decision packets.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);
  return (
    <div className="space-y-4">
      <div><h1 className="text-lg font-semibold text-slate-900">Unified Decision Support &amp; Abstention</h1><p className="text-xs text-slate-500">Strict PREDICTED separation • Expired/shifted forecasts abstain automatically • NO_ACTION always included</p></div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
        {pkts.map((p) => (
          <div key={p.packet_id} className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm text-xs space-y-1.5">
            <div className="flex items-center justify-between"><span className="font-mono font-bold">{p.packet_id}</span><span className="px-2 py-0.5 rounded-full bg-slate-100 border border-slate-300 font-mono text-[11px]">{p.decision_status}</span></div>
            <div className="text-slate-700">{p.rationale}</div>
            <div className="text-slate-600">{p.what_happened} {p.what_may_happen_next}</div>
            <div className="font-mono text-[11px] text-slate-500">evidence={p.evidence_class} | promoted_obs={String(p.promoted_to_observed)} | dist={p.distribution_status} | cal={p.calibration_status}</div>
            <div className="font-mono text-[11px] text-emerald-700">guardian={String(p.guardian_required)} | host_exec={String(p.host_execution_enabled)}</div>
          </div>
        ))}
      </div>
    </div>
  );
}
