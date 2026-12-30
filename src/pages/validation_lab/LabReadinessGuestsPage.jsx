import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function LabReadinessGuestsPage({ refreshSignal }) {
  const [provs, setProvs] = useState([]);
  const [guests, setGuests] = useState([]);
  const [snaps, setSnaps] = useState([]);
  const [err, setErr] = useState('');

  const load = useCallback(async () => {
    setErr('');
    try {
      const [p, g, s] = await Promise.all([
        apiFetch('/api/v3/validation-lab/providers'),
        apiFetch('/api/v3/validation-lab/guests'),
        apiFetch('/api/v3/validation-lab/snapshots'),
      ]);
      setProvs(p.items || []); setGuests(g.items || []); setSnaps(s.items || []);
    } catch (x) { setErr(x?.message || 'Failed to load readiness & guest profiles.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Hardware, Providers, Guest Profiles &amp; Isolation Checklist</h1>
        <p className="text-xs text-slate-500">Disconnected network default · Zero host sharing · Zero running VMs (honest UNAVAILABLE status)</p>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <h2 className="text-xs font-semibold text-slate-800 uppercase mb-2">Virtualization Provider Compatibility</h2>
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">Provider</th><th className="py-1 pr-2">Installed</th><th className="py-1 pr-2">OS Supported</th><th className="py-1 pr-2">Readiness</th><th className="py-1 pr-2">Notes</th></tr></thead>
          <tbody>{provs.map((p) => (<tr key={p.provider_id} className="border-b border-slate-100"><td className="py-1 pr-2 font-semibold">{p.name}</td><td className="py-1 pr-2 font-mono">{String(p.installed)}</td><td className="py-1 pr-2 font-mono">{String(p.supported_on_host_os)}</td><td className="py-1 pr-2 font-mono text-amber-800">{p.readiness}</td><td className="py-1 pr-2 text-slate-600">{p.notes}</td></tr>))}</tbody>
        </table>
      </div>
      <div className="grid lg:grid-cols-2 gap-3">
        {guests.map((g) => (
          <div key={g.guest_id} className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm text-xs space-y-1.5">
            <div className="flex items-center justify-between"><h2 className="font-semibold text-slate-900">{g.name}</h2><span className="px-2 py-0.5 rounded bg-amber-50 border border-amber-200 text-amber-800 font-mono text-[10px]">{g.verification_status}</span></div>
            <div className="font-mono text-[11px]">ID: {g.guest_id} · {g.os_version}</div>
            <div className="font-mono text-[11px]">Spec: {g.allocated_cpus} vCPU · {g.allocated_ram_gb} GB RAM · {g.virtual_disk_gb} GB disk</div>
            <div className="font-mono text-[11px]">Network: {g.network_mode} · Isolated: {String(g.isolation?.all_isolated)}</div>
            <div className="font-mono text-[11px] text-slate-600">RAM plan (w/ 2.5G host reserve): {g.resource_plan?.ram_needed_with_host_reserve_gb}G needed / {g.resource_plan?.ram_available_gb}G free (ok={String(g.resource_plan?.ram_ok)})</div>
          </div>
        ))}
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <h2 className="text-xs font-semibold text-slate-800 uppercase mb-2">Provider-Independent Snapshot Contracts</h2>
        <table className="w-full text-[11px] text-left border-collapse font-mono">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">Snapshot</th><th className="py-1 pr-2">Guest</th><th className="py-1 pr-2">Role</th><th className="py-1 pr-2">Exists</th><th className="py-1 pr-2">Est GB</th></tr></thead>
          <tbody>{snaps.map((s) => (<tr key={s.snapshot_id} className="border-b border-slate-100"><td className="py-1 pr-2">{s.snapshot_id}</td><td className="py-1 pr-2">{s.guest_id}</td><td className="py-1 pr-2">{s.role}</td><td className="py-1 pr-2">{String(s.exists)}</td><td className="py-1 pr-2">{s.estimated_size_gb}</td></tr>))}</tbody>
        </table>
      </div>
    </div>
  );
}
