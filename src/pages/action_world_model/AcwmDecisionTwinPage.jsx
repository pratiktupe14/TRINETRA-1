import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function AcwmDecisionTwinPage({ refreshSignal }) {
  const [recs, setRecs] = useState([]);
  const [twin, setTwin] = useState(null);
  const [adv, setAdv] = useState(null);
  const [err, setErr] = useState('');
  const load = useCallback(async () => {
    setErr('');
    try {
      const [r, t, a] = await Promise.all([apiFetch('/api/v3/action-world-model/recommendations'), apiFetch('/api/v3/action-world-model/digital-twin'), apiFetch('/api/v3/action-world-model/advisory')]);
      setRecs(r?.items || []); setTwin(t); setAdv(a);
    } catch (x) { setErr(x?.message || 'Failed to load decision support & Digital Twin.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);
  return (
    <div className="space-y-4">
      <div><h1 className="text-lg font-semibold text-slate-900">Decision Support, Recovery Digital Twin &amp; CyberHeal</h1><p className="text-xs text-slate-500">Advisory rankings include NO_ACTION • Unsupported actions fail closed • 14 canonical CyberHeal roles • Guardian mandatory</p></div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <div className="text-xs font-semibold text-slate-700 mb-2">Ranked Advisory Recommendations (F05 Fixture Example)</div>
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1.5 pr-2">Action</th><th className="py-1.5 pr-2">Score</th><th className="py-1.5 pr-2">Status</th><th className="py-1.5 pr-2">Explanation</th></tr></thead>
          <tbody>{recs.map((r, i) => (<tr key={`${r.action_id}_${i}`} className="border-b border-slate-100"><td className="py-1.5 pr-2 font-mono font-medium">{r.action_id}</td><td className="py-1.5 pr-2 font-mono">{r.score ?? '—'}</td><td className="py-1.5 pr-2 font-mono">{r.status}</td><td className="py-1.5 pr-2 text-slate-600">{r.explanation}</td></tr>))}</tbody>
        </table>
      </div>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm text-xs space-y-2">
          <div className="font-semibold text-slate-700">Recovery Digital Twin Snapshot ({twin?.snapshot_id || '—'})</div>
          <div className="grid grid-cols-3 gap-2">
            <div className="rounded-lg border border-blue-200 bg-blue-50 p-2"><div className="font-semibold text-blue-700">OBSERVED</div><div className="font-mono mt-1">H: {twin?.observed_state?.health ?? '—'}</div></div>
            <div className="rounded-lg border border-amber-200 bg-amber-50 p-2"><div className="font-semibold text-amber-700">NO_ACTION</div><div className="font-mono mt-1">H: {twin?.no_action_timeline?.health ?? '—'}</div></div>
            <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-2"><div className="font-semibold text-emerald-700">ACTION</div><div className="font-mono mt-1">H: {twin?.intervention_timeline?.health ?? '—'}</div></div>
          </div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm text-xs space-y-1">
          <div className="font-semibold text-slate-700">CyberHeal 14-Role Advisory ({adv?.advisory_id || '—'})</div>
          <div className="font-mono text-slate-600">roles={adv?.canonical_roles_count ?? 14} | guardian={String(adv?.guardian_required ?? true)} | host_exec={String(adv?.host_execution_enabled ?? false)} | auto_close={String(adv?.incident_auto_close_allowed ?? false)}</div>
        </div>
      </div>
    </div>
  );
}
