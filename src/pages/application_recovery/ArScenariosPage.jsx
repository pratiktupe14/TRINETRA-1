import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function ArScenariosPage({ refreshSignal }) {
  const [rows, setRows] = useState([]);
  const [cat, setCat] = useState('ALL');
  const [err, setErr] = useState('');
  const load = useCallback(async () => {
    setErr('');
    try { setRows((await apiFetch('/api/v3/application-recovery/scenarios'))?.items || []); }
    catch (x) { setErr(x?.message || 'Failed to load AR01–AR40 scenarios.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);
  const shown = cat === 'ALL' ? rows : rows.filter((r) => r.category === cat);
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div><h1 className="text-lg font-semibold text-slate-900">Controlled Recovery Scenarios (AR01–AR40)</h1><p className="text-xs text-slate-500">Measured fixtures, rollback tests, config/XXE policy guards, simulated &amp; missing runtimes separated</p></div>
        <select aria-label="Filter category" value={cat} onChange={(e) => setCat(e.target.value)} className="text-xs border border-slate-300 rounded-lg px-2.5 py-1.5 bg-white">
          <option value="ALL">All (40)</option><option value="MEASURED_FIXTURE">MEASURED_FIXTURE</option><option value="ROLLBACK_TEST">ROLLBACK_TEST</option><option value="POLICY_TEST">POLICY_TEST</option><option value="SIMULATED">SIMULATED</option><option value="UNAVAILABLE_RUNTIME">UNAVAILABLE_RUNTIME</option>
        </select>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1.5 pr-2">ID</th><th className="py-1.5 pr-2">Category</th><th className="py-1.5 pr-2">Title</th><th className="py-1.5 pr-2">Status</th><th className="py-1.5 pr-2">Evidence</th><th className="py-1.5 pr-2">ms</th></tr></thead>
          <tbody>{shown.map((r) => (<tr key={r.id} className="border-b border-slate-100"><td className="py-1.5 pr-2 font-mono font-bold">{r.id}</td><td className="py-1.5 pr-2 font-mono text-[11px]">{r.category}</td><td className="py-1.5 pr-2">{r.title}</td><td className="py-1.5 pr-2 font-mono font-medium">{r.status}</td><td className="py-1.5 pr-2 font-mono text-slate-600">{r.evidence}</td><td className="py-1.5 pr-2 font-mono">{r.duration_ms}</td></tr>))}</tbody>
        </table>
      </div>
    </div>
  );
}
