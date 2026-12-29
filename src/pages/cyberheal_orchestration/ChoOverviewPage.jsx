import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function ChoOverviewPage({ refreshSignal }) {
  const [ov, setOv] = useState(null);
  const [err, setErr] = useState('');
  const load = useCallback(async () => {
    setErr('');
    try { setOv(await apiFetch('/api/v3/cyberheal-orchestration/overview')); }
    catch (x) { setErr(x?.message || 'Failed to load CyberHeal orchestration overview.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);
  const m = ov?.metrics || {};
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div><h1 className="text-lg font-semibold text-slate-900">CyberHeal Multi-Agent Orchestration Command Centre</h1><p className="text-xs text-slate-500">Phase {ov?.phase || '9.10'} • Schema {ov?.schema_version || 'cho-v3.10'} • 14 canonical roles • SAFE_MODE=True • Zero host remediation</p></div>
        <span className="px-2.5 py-1 rounded-full border border-emerald-200 bg-emerald-50 text-emerald-800 text-xs font-mono font-semibold">DB: {ov?.db_integrity || '—'}</span>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] uppercase text-slate-500">Canonical Agents</div><div className="text-2xl font-semibold mt-1">{ov?.agents_count ?? 14}</div><div className="text-xs text-slate-500 mt-1">Zero duplicate roles</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] uppercase text-slate-500">Fixture Verified</div><div className="text-2xl font-semibold mt-1">{m.fixture_verified_recovered ?? 0}/{m.fixture_total ?? 0}</div><div className="text-xs text-slate-500 mt-1">VERIFIED_FIXTURE_RECOVERY</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] uppercase text-slate-500">Policy Tests Passed</div><div className="text-2xl font-semibold mt-1">{m.policy_correctly_blocked_or_escalated ?? 0}/{m.policy_tests_total ?? 0}</div><div className="text-xs text-slate-500 mt-1">Host exec: {m.host_remediations_executed ?? 0}</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] uppercase text-slate-500">Rollbacks Verified</div><div className="text-2xl font-semibold mt-1">{m.rollback_verified_count ?? 0}/{m.rollback_tests_total ?? 0}</div><div className="text-xs text-slate-500 mt-1">Typed msgs: {m.total_messages ?? 0}</div></div>
      </div>
      <div className="bg-amber-50 border border-amber-200 rounded-lg p-3 text-xs text-amber-900">
        Separate denominators enforced: disposable fixture recovery, simulation, Guardian policy rejections, rollback tests, and human-review escalations are never merged into one fake accuracy percentage.
      </div>
    </div>
  );
}
