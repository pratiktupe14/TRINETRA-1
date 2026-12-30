import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function MlgInterventionPage({ refreshSignal }) {
  const [iv, setIv] = useState(null);
  const [err, setErr] = useState('');

  const load = useCallback(async () => {
    setErr('');
    try { setIv(await apiFetch('/api/v3/model-governance/interventions')); }
    catch (x) { setErr(x?.message || 'Failed to load intervention audit.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  const d8 = iv?.defensive_intervention || {};
  const d9 = iv?.recovery_outcome || {};
  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Defensive Intervention, Recovery Outcomes &amp; Reflective Learning</h1>
        <p className="text-xs text-slate-500">Action-conditioned readiness: <strong>{iv?.action_conditioned_status || '…'}</strong> · Real operational interventions: <strong>{iv?.real_world_operational_interventions ?? 0}</strong></p>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      {iv?.evidence_warning && <div className="p-3 bg-amber-50 border border-amber-200 rounded-lg text-xs text-amber-900">{iv.evidence_warning}</div>}
      <div className="grid lg:grid-cols-2 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
          <h2 className="text-xs font-semibold text-slate-800 uppercase mb-2">08_defensive_intervention ({d8.total_rows ?? 0} rows)</h2>
          <table className="w-full text-[11px] text-left border-collapse font-mono">
            <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">File</th><th className="py-1 pr-2">Rows</th><th className="py-1 pr-2">Bytes</th></tr></thead>
            <tbody>{(d8.files || []).map((f) => (<tr key={f.file} className="border-b border-slate-100"><td className="py-1 pr-2">{f.file}</td><td className="py-1 pr-2">{f.rows}</td><td className="py-1 pr-2">{f.bytes}</td></tr>))}</tbody>
          </table>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
          <h2 className="text-xs font-semibold text-slate-800 uppercase mb-2">09_recovery_outcome ({d9.total_rows ?? 0} rows)</h2>
          <table className="w-full text-[11px] text-left border-collapse font-mono">
            <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">File</th><th className="py-1 pr-2">Rows</th><th className="py-1 pr-2">Bytes</th></tr></thead>
            <tbody>{(d9.files || []).map((f) => (<tr key={f.file} className="border-b border-slate-100"><td className="py-1 pr-2">{f.file}</td><td className="py-1 pr-2">{f.rows}</td><td className="py-1 pr-2">{f.bytes}</td></tr>))}</tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
