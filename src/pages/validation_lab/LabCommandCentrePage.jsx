import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function LabCommandCentrePage({ refreshSignal }) {
  const [ov, setOv] = useState(null);
  const [reuse, setReuse] = useState([]);
  const [err, setErr] = useState('');

  const load = useCallback(async () => {
    setErr('');
    try {
      const [o, r] = await Promise.all([
        apiFetch('/api/v3/validation-lab/overview'),
        apiFetch('/api/v3/validation-lab/reuse-matrix'),
      ]);
      setOv(o); setReuse(r.items || []);
    } catch (x) { setErr(x?.message || 'Failed to load lab overview.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  const hw = ov?.hardware || {};
  const cnts = ov?.metrics?.counts || {};
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Isolated Validation &amp; Recovery Lab Command Centre</h1>
          <p className="text-xs text-slate-500">Phase 9.18.2 + 9.19 · DB={ov?.db_integrity || '…'} · OS={hw.os_caption || '…'}</p>
        </div>
        <button onClick={load} className="text-xs px-3 py-1.5 rounded bg-slate-900 text-white">Refresh</button>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] uppercase text-slate-500">LAB01–LAB80</div><div className="text-2xl font-bold text-emerald-700">{cnts.PASS ?? 0}/80</div><div className="text-[11px] text-amber-700">Guest Unavail: {cnts.GUEST_UNAVAILABLE ?? 0} · Blocked: {cnts.BLOCKED_RESOURCE ?? 0}</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] uppercase text-slate-500">VM Providers</div><div className="text-lg font-bold text-amber-700">{hw.any_vm_provider_installed ? 'INSTALLED' : 'UNAVAILABLE'}</div><div className="text-[11px] text-slate-500">HypervisorPresent={String(hw.hypervisor_present)}</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] uppercase text-slate-500">Live Resources</div><div className="text-lg font-bold text-slate-900">RAM {hw.ram_available_gb ?? 0}G</div><div className="text-[11px] text-slate-500">C: {hw.c_free_gb ?? 0}G · D: {hw.d_free_gb ?? 0}G</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] uppercase text-slate-500">Host Remediations</div><div className="text-2xl font-bold text-slate-900">{ov?.metrics?.physical_host_remediations ?? 0}</div><div className="text-[11px] text-slate-500">Unauth Guest Ops: {ov?.metrics?.unauthorized_guest_operations ?? 0}</div></div>
      </div>
      <div className="flex flex-wrap gap-2 text-[11px] font-mono">
        {['LOCAL FIXTURE', 'SIMULATED', 'OPERATOR APPROVAL REQUIRED', 'RESOURCE BLOCKED', 'UNAVAILABLE', 'RESEARCH_ONLY'].map((b) => (
          <span key={b} className="px-2 py-0.5 rounded bg-slate-100 border border-slate-300 text-slate-800">{b}</span>
        ))}
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <h2 className="text-xs font-semibold text-slate-800 uppercase mb-2">Existing Component Reuse Matrix</h2>
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">Phase</th><th className="py-1 pr-2">Component</th><th className="py-1 pr-2">Reuse Strategy</th></tr></thead>
          <tbody>{reuse.map((r) => (<tr key={r.phase} className="border-b border-slate-100"><td className="py-1 pr-2 font-mono font-semibold">{r.phase}</td><td className="py-1 pr-2">{r.component}</td><td className="py-1 pr-2 text-slate-600">{r.reuse}</td></tr>))}</tbody>
        </table>
      </div>
    </div>
  );
}
