import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function IgvExperimentsPage({ refreshSignal }) {
  const [rows, setRows] = useState([]);
  const [cls, setCls] = useState('ALL');
  const [err, setErr] = useState('');
  const load = useCallback(async () => {
    setErr('');
    try { setRows((await apiFetch('/api/v3/identity-governance/experiments'))?.items || []); }
    catch (x) { setErr(x?.message || 'Failed to load IG01–IG60 experiments.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);
  const shown = cls === 'ALL' ? rows : rows.filter((r) => r.evidence_class === cls);
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Controlled Identity Experiments (IG01–IG60)</h1>
          <p className="text-xs text-slate-500">Providers, lifecycle, RBAC/ABAC, MFA, privileged, service accounts, certifications, Zero Trust, twin &amp; Guardian</p>
        </div>
        <select aria-label="Filter evidence class" value={cls} onChange={(e) => setCls(e.target.value)} className="text-xs border border-slate-300 rounded-lg px-2.5 py-1.5 bg-white">
          <option value="ALL">All (60)</option><option value="READ_ONLY">READ_ONLY</option><option value="CONTROLLED_FIXTURE">CONTROLLED_FIXTURE</option><option value="SIMULATED">SIMULATED</option><option value="POLICY_REJECTION">POLICY_REJECTION</option><option value="UNCONFIGURED">UNCONFIGURED</option><option value="UNSUPPORTED_PLATFORM">UNSUPPORTED_PLATFORM</option>
        </select>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">ID</th><th className="py-1 pr-2">Group</th><th className="py-1 pr-2">Evidence</th><th className="py-1 pr-2">Title</th><th className="py-1 pr-2">Status</th><th className="py-1 pr-2">Actual</th></tr></thead>
          <tbody>{shown.map((r) => (<tr key={r.id} className="border-b border-slate-100"><td className="py-1.5 pr-2 font-mono font-bold">{r.id}</td><td className="py-1.5 pr-2 font-mono text-[11px]">{r.group}</td><td className="py-1.5 pr-2 font-mono text-[11px]">{r.evidence_class}</td><td className="py-1.5 pr-2">{r.title}</td><td className="py-1.5 pr-2 font-mono font-semibold">{r.status}</td><td className="py-1.5 pr-2 font-mono text-slate-600">{r.actual}</td></tr>))}</tbody>
        </table>
      </div>
    </div>
  );
}
