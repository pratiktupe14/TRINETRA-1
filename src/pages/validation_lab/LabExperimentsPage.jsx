import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function LabExperimentsPage({ refreshSignal }) {
  const [exps, setExps] = useState([]);
  const [grp, setGrp] = useState('ALL');
  const [err, setErr] = useState('');

  const load = useCallback(async () => {
    setErr('');
    try { setExps((await apiFetch('/api/v3/validation-lab/experiments')).items || []); }
    catch (x) { setErr(x?.message || 'Failed to load LAB01-LAB80 experiments.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  const groups = Array.from(new Set(exps.map((e) => e.group))).sort();
  const rows = grp === 'ALL' ? exps : exps.filter((e) => e.group === grp);
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">LAB01–LAB80 Validation Scenarios Explorer</h1>
          <p className="text-xs text-slate-500">Showing {rows.length} / {exps.length} · Windows/Ubuntu guest scenarios stay honestly GUEST_UNAVAILABLE</p>
        </div>
        <select value={grp} onChange={(e) => setGrp(e.target.value)} className="text-xs border border-slate-300 rounded px-2 py-1 bg-white">
          <option value="ALL">All Groups</option>
          {groups.map((g) => (<option key={g} value={g}>{g}</option>))}
        </select>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto max-h-[540px] overflow-y-auto">
        <table className="w-full text-[11px] text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">ID</th><th className="py-1 pr-2">Group</th><th className="py-1 pr-2">Req Env</th><th className="py-1 pr-2">Title</th><th className="py-1 pr-2">Actual</th><th className="py-1 pr-2">Status</th></tr></thead>
          <tbody>{rows.map((r) => (<tr key={r.id} className="border-b border-slate-100"><td className="py-1 pr-2 font-mono font-semibold">{r.id}</td><td className="py-1 pr-2 font-mono">{r.group}</td><td className="py-1 pr-2 font-mono text-[10px]">{r.required_env}</td><td className="py-1 pr-2">{r.title}</td><td className="py-1 pr-2 font-mono">{r.actual}</td><td className={`py-1 pr-2 font-mono font-semibold ${r.status === 'PASS' ? 'text-emerald-700' : r.status === 'FAIL' ? 'text-red-700' : 'text-amber-700'}`}>{r.status}</td></tr>))}</tbody>
        </table>
      </div>
    </div>
  );
}
