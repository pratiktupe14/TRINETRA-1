import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function SystemIntegrityConfigPage({ refreshSignal }) {
  const [baselines, setBaselines] = useState([]);
  const [adapters, setAdapters] = useState([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        setError('');
        const [bRes, aRes] = await Promise.all([
          apiFetch('/api/v1/system-recovery/config-baselines'),
          apiFetch('/api/v1/system-recovery/os-adapters'),
        ]);
        setBaselines(bRes?.items || []);
        setAdapters(aRes?.items || []);
      } catch (e) {
        setError(e?.message || 'Failed to load integrity and configuration state');
      } finally {
        setLoading(false);
      }
    })();
  }, [refreshSignal]);

  if (loading) return <div className="p-6 text-sm text-slate-500">Loading system integrity &amp; configuration…</div>;
  if (error) return <div className="p-6 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">{error}</div>;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">System Integrity &amp; Configuration</h1>
        <p className="text-xs text-slate-500">Versioned redacted config baselines &amp; Windows OS repair adapter readiness (HOST_DISABLED)</p>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
        <h2 className="text-sm font-semibold text-slate-900 mb-3">Windows OS Repair Adapters</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="bg-slate-50 text-slate-600 uppercase">
              <tr>
                <th className="px-3 py-2">Adapter</th>
                <th className="px-3 py-2">Capability</th>
                <th className="px-3 py-2">Execution Mode</th>
                <th className="px-3 py-2">Lab Status</th>
                <th className="px-3 py-2">Notes</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {adapters.map((a) => (
                <tr key={a.adapter_id}>
                  <td className="px-3 py-2 font-medium text-slate-900">{a.name}</td>
                  <td className="px-3 py-2 text-slate-600">{a.capability_state}</td>
                  <td className="px-3 py-2 font-mono text-amber-700">{a.execution_mode}</td>
                  <td className="px-3 py-2 text-slate-600">{a.lab_status}</td>
                  <td className="px-3 py-2 text-slate-500">{a.notes}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
        <h2 className="text-sm font-semibold text-slate-900 mb-2">Configuration Baselines ({baselines.length})</h2>
        {baselines.length === 0 ? (
          <div className="text-xs text-slate-500 py-4">No configuration baselines stored yet. Ordinary user configuration files are never overwritten.</div>
        ) : (
          <div className="space-y-2 text-xs">
            {baselines.map((b) => (
              <div key={b.baseline_id} className="border border-slate-200 rounded-lg p-2 flex justify-between">
                <span className="font-mono">{b.baseline_id} ({b.app_id})</span>
                <span className="font-mono text-slate-500">{(b.canonical_hash || '').slice(0, 16)}</span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
