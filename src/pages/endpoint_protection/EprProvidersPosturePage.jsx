import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function EprProvidersPosturePage({ refreshSignal }) {
  const [provs, setProvs] = useState([]);
  const [fw, setFw] = useState(null);
  const [err, setErr] = useState('');
  const load = useCallback(async () => {
    setErr('');
    try {
      const [p, f] = await Promise.all([apiFetch('/api/v3/endpoint-protection/providers'), apiFetch('/api/v3/endpoint-protection/firewall-sim')]);
      setProvs(p?.items || []); setFw(f || null);
    } catch (x) { setErr(x?.message || 'Failed to load providers/firewall posture.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);
  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Protection Providers &amp; Firewall Posture Simulator</h1>
        <p className="text-xs text-slate-500">Availability, authorization &amp; enabled state separated; virtual firewall drift simulation only (0 host changes)</p>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">Provider</th><th className="py-1 pr-2">Category</th><th className="py-1 pr-2">Availability</th><th className="py-1 pr-2">Auth State</th><th className="py-1 pr-2">Enabled</th><th className="py-1 pr-2">Reason</th></tr></thead>
          <tbody>{provs.map((p) => (<tr key={p.provider_id} className="border-b border-slate-100"><td className="py-1.5 pr-2 font-semibold">{p.name}</td><td className="py-1.5 pr-2 font-mono">{p.category}</td><td className="py-1.5 pr-2 font-mono">{p.availability}</td><td className="py-1.5 pr-2 font-mono">{p.authorization_state}</td><td className="py-1.5 pr-2 font-mono">{p.enabled_state}</td><td className="py-1.5 pr-2 text-slate-600">{p.reason}</td></tr>))}</tbody>
        </table>
      </div>
      {fw && (
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm text-xs space-y-1.5">
          <h2 className="font-semibold text-slate-800 uppercase">Virtual Firewall Policy Simulation (real_firewall_modified={String(fw.real_firewall_modified)})</h2>
          <div className="font-mono text-[11px]">Drift added: {(fw.drift_added_rules || []).join(', ') || 'none'} · Drift removed: {(fw.drift_removed_rules || []).join(', ') || 'none'} · Critical disrupted: {fw.critical_services_disrupted}</div>
        </div>
      )}
    </div>
  );
}
