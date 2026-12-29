import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function AcwmOverviewPage({ refreshSignal }) {
  const [ov, setOv] = useState(null);
  const [err, setErr] = useState('');
  const load = useCallback(async () => {
    setErr('');
    try { setOv(await apiFetch('/api/v3/action-world-model/overview')); }
    catch (x) { setErr(x?.message || 'Failed to load Action World Model overview.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);
  const m = ov?.dataset_manifest || {};
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Action-Conditioned World Model Command Centre</h1>
          <p className="text-xs text-slate-500">Phase {ov?.phase || '9.9F'} • Schema {ov?.schema_version || 'acwm-v3.9f'} • SAFE_MODE=True • Guardian required • Zero host execution</p>
        </div>
        <span className="px-2.5 py-1 rounded-full border border-emerald-200 bg-emerald-50 text-emerald-800 text-xs font-mono font-semibold">
          DB: {ov?.db_integrity || '—'}
        </span>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] uppercase text-slate-500">Synthetic Episodes</div><div className="text-2xl font-semibold mt-1">{m.synthetic_episodes ?? 0}</div><div className="text-xs text-slate-500 mt-1">SYNTHETIC_SIMULATED ({m.synthetic_interventions ?? 0} recs)</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] uppercase text-slate-500">Fixture Interventions</div><div className="text-2xl font-semibold mt-1">{m.fixture_interventions ?? 0}</div><div className="text-xs text-slate-500 mt-1">{m.fixture_measured_only_count ?? 0} CONTROLLED_FIXTURE</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] uppercase text-slate-500">Neural ACWM Runs</div><div className="text-2xl font-semibold mt-1">{ov?.neural_runs_count ?? 0}</div><div className="text-xs text-slate-500 mt-1">6 archs × 3 seeds (CPU)</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] uppercase text-slate-500">Actions / Scenarios</div><div className="text-2xl font-semibold mt-1">{ov?.actions_count ?? 0} / {ov?.scenarios_count ?? 0}</div><div className="text-xs text-slate-500 mt-1">NO_ACTION controls: {m.no_action_controls_total ?? 0}</div></div>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm text-xs space-y-1">
        <div className="font-semibold text-slate-700">Safety &amp; Isolation Governance</div>
        <div className="font-mono text-slate-600">guardian_required={String(ov?.safety?.guardian_required ?? true)} | host_execution={String(ov?.safety?.host_execution_enabled ?? false)} | prod_remediation={String(ov?.safety?.production_remediation ?? false)} | prod_promotion={String(ov?.safety?.production_promotion_enabled ?? false)} | auto_retrain={String(ov?.safety?.auto_retrain_enabled ?? false)}</div>
      </div>
    </div>
  );
}
