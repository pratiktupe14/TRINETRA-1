import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function InciCommandCentrePage({ refreshSignal }) {
  const [ov, setOv] = useState(null);
  const [error, setError] = useState('');
  const load = useCallback(async () => {
    setError('');
    try { setOv(await apiFetch('/api/v3/incident-intelligence/overview')); }
    catch (e) { setError(e?.message || 'Failed to load Incident Intelligence overview.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);
  const c = ov?.counts || {};
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Unified Incident Command Centre</h1>
          <p className="text-xs text-slate-500">Phase {ov?.phase || '9.8'} • SAFE_MODE=True • Guardian required • Remediation disabled • Isolated DB</p>
        </div>
        <span className="px-2.5 py-1 rounded-full border border-emerald-200 bg-emerald-50 text-emerald-700 text-xs font-mono font-semibold">
          DB: {ov?.db_integrity || 'CHECKING'}
        </span>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] uppercase text-slate-500">Domain Bridges</div><div className="text-2xl font-semibold mt-1">{ov?.domains_available ?? 0}/{ov?.domains_total ?? 10}</div><div className="text-xs text-slate-500 mt-1">Read-only mode</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] uppercase text-slate-500">Evidence Records</div><div className="text-2xl font-semibold mt-1">{c.ii_evidence ?? 0}</div><div className="text-xs text-slate-500 mt-1">Correlations: {c.ii_correlations ?? 0}</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] uppercase text-slate-500">Incidents (v3)</div><div className="text-2xl font-semibold mt-1">{c.ii_incidents ?? 0}</div><div className="text-xs text-slate-500 mt-1">Hypotheses: {c.ii_hypotheses ?? 0}</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] uppercase text-slate-500">CyberHeal Roles</div><div className="text-2xl font-semibold mt-1">{ov?.cyberheal_roles_count ?? 14}</div><div className="text-xs text-slate-500 mt-1">Advisory only • Zero auto-retrain</div></div>
      </div>
      <div className="p-3 bg-slate-50 border border-slate-200 rounded-lg text-xs text-slate-700">
        <b>Posture:</b> Controlled fixture/replay records remain strictly isolated from legacy operational <code>cyberheal.db</code>. All response plans enforce <code>guardian_required=True</code> and <code>remediation_authorized=False</code>.
      </div>
    </div>
  );
}
