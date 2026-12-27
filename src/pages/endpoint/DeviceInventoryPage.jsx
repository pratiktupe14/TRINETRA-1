import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function DeviceInventoryPage({ refreshSignal }) {
  const [devices, setDevices] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    (async () => {
      try {
        setError('');
        const res = await apiFetch('/api/v1/endpoint/devices');
        setDevices(res.devices || []);
      } catch (e) {
        setError(e?.message || 'Failed to load device inventory');
      } finally {
        setLoading(false);
      }
    })();
  }, [refreshSignal]);

  if (loading) return <div className="p-6 text-sm text-slate-500">Loading device inventory…</div>;
  if (error) return <div className="p-6 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">{error}</div>;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Device Inventory</h1>
        <p className="text-xs text-slate-500">Authorized endpoints only (remote discovery disabled in Phase 7.1).</p>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 overflow-x-auto shadow-sm">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-600 border-b border-slate-200">
            <tr>
              <th className="px-4 py-2.5">Device ID</th>
              <th className="px-4 py-2.5">Display Name</th>
              <th className="px-4 py-2.5">OS</th>
              <th className="px-4 py-2.5">CPU / RAM</th>
              <th className="px-4 py-2.5">Health</th>
              <th className="px-4 py-2.5">Scope</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {devices.length === 0 ? (
              <tr><td colSpan={6} className="px-4 py-6 text-center text-slate-500">No endpoints registered yet.</td></tr>
            ) : devices.map((d) => (
              <tr key={d.device_id} className="hover:bg-slate-50">
                <td className="px-4 py-2.5 font-mono text-slate-900">{d.device_id}</td>
                <td className="px-4 py-2.5 text-slate-800">{d.display_name}</td>
                <td className="px-4 py-2.5 text-slate-600">{d.os_family} ({d.architecture})</td>
                <td className="px-4 py-2.5 text-slate-600">{d.physical_cpus}C/{d.logical_cpus}T • {d.total_ram_gb} GB</td>
                <td className="px-4 py-2.5"><span className="px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 border border-emerald-200">{d.health_status}</span></td>
                <td className="px-4 py-2.5 text-slate-500">{d.authorized_scope}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
