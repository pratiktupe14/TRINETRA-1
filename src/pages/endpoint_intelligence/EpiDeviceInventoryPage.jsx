import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function EpiDeviceInventoryPage({ refreshSignal }) {
  const [items, setItems] = useState([]);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try { setItems((await apiFetch('/api/v3/endpoint-intelligence/inventory'))?.items || []); }
    catch (e) { setError(e?.message || 'Failed to load device inventory.'); }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);

  const latest = items[0];
  return (
    <div className="space-y-4">
      <div><h1 className="text-lg font-semibold text-slate-900">Device Inventory (Pseudonymous)</h1><p className="text-xs text-slate-500">Zero raw MAC addresses, serial numbers, or personal account identifiers stored</p></div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      {latest ? (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
          <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-1"><div className="text-[11px] text-slate-500 uppercase">Identity</div><div className="font-mono font-semibold">{latest.endpoint_ref}</div><div>OS: {latest.os_family} {latest.os_version} ({latest.os_build})</div><div>Arch: {latest.architecture}</div></div>
          <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-1"><div className="text-[11px] text-slate-500 uppercase">Compute</div><div>Cores: {latest.cpu_cores_physical}P / {latest.cpu_cores_logical}L</div><div>RAM: {latest.ram_total_gb} GB</div><div>GPU: {latest.gpu_model}</div></div>
          <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-1"><div className="text-[11px] text-slate-500 uppercase">Storage &amp; Version</div>{Object.entries(latest.disk_summary || {}).map(([k, v]) => <div key={k} className="font-mono">{k}: {v.free_gb} / {v.total_gb} GB free</div>)}<div className="text-slate-500">Inventory v{latest.version} • {latest.observed_at}</div></div>
        </div>
      ) : <div className="p-4 bg-white rounded-xl border border-slate-200 text-xs text-slate-500">No inventory snapshot collected yet.</div>}
    </div>
  );
}
