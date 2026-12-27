import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function BackupOverviewPage({ refreshSignal }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        setError('');
        setData(await apiFetch('/api/v1/backup-recovery/overview'));
      } catch (e) {
        setError(e?.message || 'Failed to load backup overview');
      } finally {
        setLoading(false);
      }
    })();
  }, [refreshSignal]);

  if (loading) return <div className="p-6 text-sm text-slate-500">Loading backup &amp; recovery overview…</div>;
  if (error) return <div className="p-6 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">{error}</div>;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Backup &amp; Recovery Overview</h1>
        <p className="text-xs text-slate-500">Local versioned SHA-256 backups • SAFE_MODE=True • Auto-delete disabled • Immutable cloud storage unconfigured</p>
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-xs text-slate-500 uppercase">Scopes</div><div className="text-xl font-semibold text-slate-900 mt-1">{data?.scopes_count ?? 0}</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-xs text-slate-500 uppercase">Backups</div><div className="text-xl font-semibold text-slate-900 mt-1">{data?.backups_count ?? 0}</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-xs text-slate-500 uppercase">Recovery Points</div><div className="text-xl font-semibold text-slate-900 mt-1">{data?.recovery_points_count ?? 0}</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-xs text-slate-500 uppercase">Assessments</div><div className="text-xl font-semibold text-slate-900 mt-1">{data?.ransomware_assessments_count ?? 0}</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-xs text-slate-500 uppercase">Restorations</div><div className="text-xl font-semibold text-slate-900 mt-1">{data?.restorations_count ?? 0}</div></div>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <h2 className="text-sm font-semibold text-slate-900 mb-3">Backup Provider Capability Matrix</h2>
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-600 uppercase">
            <tr><th className="px-3 py-2">Provider</th><th className="px-3 py-2">State</th><th className="px-3 py-2">Immutable</th><th className="px-3 py-2">Encrypted</th><th className="px-3 py-2">Notes</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {(data?.providers || []).map((p) => (
              <tr key={p.provider_id}>
                <td className="px-3 py-2 font-medium text-slate-900">{p.provider_name}</td>
                <td className="px-3 py-2"><span className={`px-2 py-0.5 rounded-full text-[11px] font-medium ${p.state === 'AVAILABLE' ? 'bg-emerald-50 text-emerald-700' : 'bg-amber-50 text-amber-700'}`}>{p.state}</span></td>
                <td className="px-3 py-2 text-slate-600">{String(p.immutable)}</td>
                <td className="px-3 py-2 text-slate-600">{String(p.encrypted)}</td>
                <td className="px-3 py-2 text-slate-500">{p.notes}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
