import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function NetiDeviceInventoryPage({ refreshSignal }) {
  const [data, setData] = useState({ items: [], total: 0 });
  const [search, setSearch] = useState('');
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const qs = new URLSearchParams({ search, limit: '60' });
      setData(await apiFetch(`/api/v3/network-intelligence/devices?${qs.toString()}`));
    } catch (e) { setError(e?.message || 'Failed to load devices.'); }
  }, [search]);
  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Passive Device Inventory</h1>
          <p className="text-xs text-slate-500">Pseudonymized devices observed passively • {data.total || 0} total</p>
        </div>
        <input aria-label="Search devices" value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search ID or category..." className="text-xs border border-slate-300 rounded-lg px-2.5 py-1.5 bg-white w-52" />
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="min-w-full text-xs text-left">
          <thead className="bg-slate-50 border-b border-slate-200 text-[10px] uppercase text-slate-600">
            <tr><th className="px-3 py-2">Device ID</th><th className="px-3 py-2">Class</th><th className="px-3 py-2">Category</th><th className="px-3 py-2">Source</th><th className="px-3 py-2">Flows</th><th className="px-3 py-2">Bytes</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {(data.items || []).map((d) => (
              <tr key={d.device_id} className="hover:bg-slate-50">
                <td className="px-3 py-2 font-mono">{d.device_id}</td>
                <td className="px-3 py-2"><span className="px-2 py-0.5 rounded-full bg-slate-100 text-slate-700 text-[10px] font-mono">{d.classification}</span></td>
                <td className="px-3 py-2 text-[11px]">{d.device_category}</td>
                <td className="px-3 py-2 font-mono text-[11px]">{d.source_id}</td>
                <td className="px-3 py-2 font-mono">{d.flow_count}</td>
                <td className="px-3 py-2 font-mono">{d.bytes_total}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
