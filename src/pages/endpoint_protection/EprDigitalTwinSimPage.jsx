import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function EprDigitalTwinSimPage({ refreshSignal }) {
  const [sim, setSim] = useState(null);
  const [err, setErr] = useState('');
  const load = useCallback(async () => {
    setErr('');
    try { setSim(await apiFetch('/api/v3/endpoint-protection/isolation-sim')); }
    catch (x) { setErr(x?.message || 'Failed to load isolation simulation.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);
  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Digital Twin Device Isolation Simulator</h1>
        <p className="text-xs text-slate-500">Zero packets generated; zero real network adapters modified; preserves management &amp; backup paths</p>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      {sim && (
        <div className="grid sm:grid-cols-3 gap-3 text-xs">
          <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-slate-500 text-[11px]">Target Virtual Node</div><div className="font-mono font-semibold mt-0.5">{sim.target_node} ({sim.proposed_state})</div></div>
          <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-slate-500 text-[11px]">Mgmt / Backup Preserved</div><div className="font-mono font-semibold mt-0.5">{String(sim.management_connectivity_preserved)} / {String(sim.backup_connectivity_preserved)}</div></div>
          <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-slate-500 text-[11px]">Packets / Real Isolated</div><div className="font-mono font-semibold mt-0.5">{sim.packets_generated} / {String(sim.real_device_isolated)}</div></div>
        </div>
      )}
    </div>
  );
}
