import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function BdrExperimentsPage({ refreshSignal }) {
  const [rows, setRows] = useState([]);
  const [cat, setCat] = useState('ALL');
  const [err, setErr] = useState('');
  const load = useCallback(async () => {
    setErr('');
    try { setRows((await apiFetch('/api/v3/backup-recovery/experiments'))?.items || []); }
    catch (x) { setErr(x?.message || 'Failed to load BR01–BR40 experiments.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);
  const shown = cat === 'ALL' ? rows : rows.filter((r) => r.category === cat);
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Controlled Backup &amp; DR Experiments (BR01–BR40)</h1>
          <p className="text-xs text-slate-500">Verified backups, fixture restores, policy rejections, resilience simulations &amp; unconfigured providers separated</p>
        </div>
        <select aria-label="Filter BR category" value={cat} onChange={(e) => setCat(e.target.value)} className="text-xs border border-slate-300 rounded-lg px-2.5 py-1.5 bg-white">
          <option value="ALL">All (40)</option><option value="VERIFIED_BACKUP">VERIFIED_BACKUP</option><option value="VERIFIED_FIXTURE_RESTORE">VERIFIED_FIXTURE_RESTORE</option><option value="POLICY_REJECTION">POLICY_REJECTION</option><option value="RESILIENCE_SIMULATION">RESILIENCE_SIMULATION</option><option value="VERIFIED_ROLLBACK">VERIFIED_ROLLBACK</option><option value="UNCONFIGURED_PROVIDER">UNCONFIGURED_PROVIDER</option>
        </select>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">ID</th><th className="py-1 pr-2">Category</th><th className="py-1 pr-2">Title</th><th className="py-1 pr-2">Outcome</th><th className="py-1 pr-2">Evidence</th><th className="py-1 pr-2">ms</th></tr></thead>
          <tbody>{shown.map((r) => (<tr key={r.id} className="border-b border-slate-100"><td className="py-1.5 pr-2 font-mono font-bold">{r.id}</td><td className="py-1.5 pr-2 font-mono text-[11px]">{r.category}</td><td className="py-1.5 pr-2">{r.title}</td><td className="py-1.5 pr-2 font-mono font-semibold">{r.outcome}</td><td className="py-1.5 pr-2 font-mono text-slate-600">{r.evidence}</td><td className="py-1.5 pr-2 font-mono">{r.duration_ms}</td></tr>))}</tbody>
        </table>
      </div>
    </div>
  );
}
