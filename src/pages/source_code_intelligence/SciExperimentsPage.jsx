import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function SciExperimentsPage({ refreshSignal }) {
  const [rows, setRows] = useState([]);
  const [grp, setGrp] = useState('ALL');
  const [err, setErr] = useState('');
  const load = useCallback(async () => {
    setErr('');
    try { setRows((await apiFetch('/api/v3/source-code-intelligence/experiments'))?.items || []); }
    catch (x) { setErr(x?.message || 'Failed to load SC01–SC40 experiments.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);
  const shown = grp === 'ALL' ? rows : rows.filter((r) => r.group === grp);
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Controlled Experiments (SC01–SC40)</h1>
          <p className="text-xs text-slate-500">Inventory, dependency, advisory, repair, policy, rollback, SBOM &amp; CyberHeal verification separated</p>
        </div>
        <select aria-label="Filter SC group" value={grp} onChange={(e) => setGrp(e.target.value)} className="text-xs border border-slate-300 rounded-lg px-2.5 py-1.5 bg-white">
          <option value="ALL">All (40)</option><option value="INVENTORY">INVENTORY</option><option value="DEPENDENCY">DEPENDENCY</option><option value="ADVISORY">ADVISORY</option><option value="FIXTURE_REPAIR">FIXTURE_REPAIR</option><option value="POLICY">POLICY</option><option value="ROLLBACK">ROLLBACK</option><option value="SBOM_PRIVACY">SBOM_PRIVACY</option><option value="GOVERNANCE">GOVERNANCE</option>
        </select>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">ID</th><th className="py-1 pr-2">Group</th><th className="py-1 pr-2">Title</th><th className="py-1 pr-2">Status</th><th className="py-1 pr-2">Evidence</th><th className="py-1 pr-2">Actual</th></tr></thead>
          <tbody>{shown.map((r) => (<tr key={r.id} className="border-b border-slate-100"><td className="py-1.5 pr-2 font-mono font-bold">{r.id}</td><td className="py-1.5 pr-2 font-mono text-[11px]">{r.group}</td><td className="py-1.5 pr-2">{r.title}</td><td className="py-1.5 pr-2 font-mono font-semibold">{r.status}</td><td className="py-1.5 pr-2 font-mono text-[11px]">{r.evidence_type}</td><td className="py-1.5 pr-2 font-mono text-slate-600">{r.actual}</td></tr>))}</tbody>
        </table>
      </div>
    </div>
  );
}
