import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function ArOverviewPage({ refreshSignal }) {
  const [ov, setOv] = useState(null);
  const [err, setErr] = useState('');
  const load = useCallback(async () => {
    setErr('');
    try { setOv(await apiFetch('/api/v3/application-recovery/overview')); }
    catch (x) { setErr(x?.message || 'Failed to load application recovery overview.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);
  const m = ov?.metrics || {};
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div><h1 className="text-lg font-semibold text-slate-900">Application Self-Healing Command Centre</h1><p className="text-xs text-slate-500">Phase {ov?.phase || '9.12'} • Schema {ov?.schema_version || 'app-recovery-v3.12'} • SAFE_MODE=True • Disposable fixtures only</p></div>
        <span className="px-2.5 py-1 rounded-full border border-emerald-200 bg-emerald-50 text-emerald-800 text-xs font-mono font-semibold">DB: {ov?.db_integrity || '—'}</span>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] uppercase text-slate-500">Verified Fixture Recoveries</div><div className="text-2xl font-semibold mt-1">{m.measured_verified_recoveries ?? 0}</div><div className="text-xs text-slate-500 mt-1">of {m.measured_fixture_total ?? 0} measured tests</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] uppercase text-slate-500">Rollbacks Verified</div><div className="text-2xl font-semibold mt-1">{m.rollbacks_verified ?? 0}</div><div className="text-xs text-slate-500 mt-1">Checksum-guarded snapshots</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] uppercase text-slate-500">Unavailable Runtimes</div><div className="text-2xl font-semibold mt-1">{m.unavailable_runtimes ?? 0}</div><div className="text-xs text-slate-500 mt-1">Honest DEPENDENCY_MISSING</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] uppercase text-slate-500">Host Remediations</div><div className="text-2xl font-semibold mt-1 text-emerald-700">{m.host_remediations_executed ?? 0}</div><div className="text-xs text-slate-500 mt-1">Incorrect claims: {m.incorrect_recovery_claims ?? 0}</div></div>
      </div>
      <div className="bg-amber-50 border border-amber-200 rounded-lg p-3 text-xs text-amber-900">
        Separate evidence classes enforced: measured Python/FastAPI/Node.js/React/SQLite fixture recoveries are never blended with simulated outcomes, policy rejections, or missing runtimes.
      </div>
    </div>
  );
}
