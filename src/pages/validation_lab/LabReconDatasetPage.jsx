import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function LabReconDatasetPage({ refreshSignal }) {
  const [rec, setRec] = useState(null);
  const [err, setErr] = useState('');

  const load = useCallback(async () => {
    setErr('');
    try { setRec(await apiFetch('/api/v3/validation-lab/reconciliation-p9182')); }
    catch (x) { setErr(x?.message || 'Failed to load Phase 9.18.2 reconciliation.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  const rv = rec?.rv || {};
  const conf = rv?.conformal_sample_semantics || {};
  const dv2 = rec?.dataset_v2 || {};
  const figs = rec?.figure_matrix_40 || [];

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Phase 9.18.2 Reconciliation, 40-Figure Matrix &amp; Dataset V2</h1>
        <p className="text-xs text-slate-500">Original 08/09 files untouched · Quarantined conflicts separated · Conformal scalar semantics verified</p>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="p-3 bg-blue-50 border border-blue-200 rounded-lg text-xs text-blue-900 font-mono">
        Conformal semantics: n_cal={conf.reported_n_cal} = {conf.forecast_windows} windows × {conf.scalar_feature_dims} scalar dims ({conf.verification})
      </div>
      <div className="grid lg:grid-cols-2 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
          <h2 className="text-xs font-semibold text-slate-800 uppercase mb-2">Outstanding RV01–RV60 Reconciled</h2>
          <table className="w-full text-[11px] text-left border-collapse">
            <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">ID</th><th className="py-1 pr-2">Status</th><th className="py-1 pr-2">Reason</th></tr></thead>
            <tbody>{(rv.outstanding_reconciled || []).map((o) => (<tr key={o.id} className="border-b border-slate-100"><td className="py-1 pr-2 font-mono font-semibold">{o.id}</td><td className="py-1 pr-2 font-mono text-amber-800">{o.status}</td><td className="py-1 pr-2">{o.reason}</td></tr>))}</tbody>
          </table>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm text-xs space-y-1 font-mono">
          <h2 className="font-sans font-semibold text-slate-800 uppercase mb-2">Intervention Dataset V2 (Parquet)</h2>
          <div>08 unique={dv2['08_defensive_intervention']?.unique_lines} · dups={dv2['08_defensive_intervention']?.exact_duplicate_lines} · conflicts={dv2['08_defensive_intervention']?.quarantined_shared_id_conflicts}</div>
          <div>09 unique={dv2['09_recovery_outcome']?.unique_lines} · dups={dv2['09_recovery_outcome']?.exact_duplicate_lines} · conflicts={dv2['09_recovery_outcome']?.quarantined_shared_id_conflicts}</div>
          <div>Linked pairs={dv2.linked_pairs} · Missing outcomes={dv2.missing_outcomes}</div>
          <div className="text-amber-800 font-semibold pt-1">Status: {dv2.action_conditioned_status}</div>
        </div>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto max-h-72 overflow-y-auto">
        <h2 className="text-xs font-semibold text-slate-800 uppercase mb-2">40-Row Research Figure Requirement Matrix ({figs.filter((f) => f.status === 'GENERATED').length} generated / {figs.filter((f) => f.status !== 'GENERATED').length} NOT_GENERATED)</h2>
        <table className="w-full text-[11px] text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">Fig</th><th className="py-1 pr-2">Requirement</th><th className="py-1 pr-2">Status</th><th className="py-1 pr-2">Note</th></tr></thead>
          <tbody>{figs.map((f) => (<tr key={f.figure_id} className="border-b border-slate-100"><td className="py-1 pr-2 font-mono font-semibold">{f.figure_id}</td><td className="py-1 pr-2">{f.requirement}</td><td className={`py-1 pr-2 font-mono ${f.status === 'GENERATED' ? 'text-emerald-700' : 'text-slate-500'}`}>{f.status}</td><td className="py-1 pr-2 text-slate-600">{f.reason}</td></tr>))}</tbody>
        </table>
      </div>
    </div>
  );
}
