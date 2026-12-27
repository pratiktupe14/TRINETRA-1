import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function RecoveryPointExplorerPage({ refreshSignal }) {
  const [items, setItems] = useState([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        setError('');
        const res = await apiFetch('/api/v1/backup-recovery/recovery-points');
        setItems(res?.items || []);
      } catch (e) {
        setError(e?.message || 'Failed to load recovery points');
      } finally {
        setLoading(false);
      }
    })();
  }, [refreshSignal]);

  if (loading) return <div className="p-6 text-sm text-slate-500">Loading recovery points…</div>;
  if (error) return <div className="p-6 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">{error}</div>;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Recovery Point Explorer</h1>
        <p className="text-xs text-slate-500">Hash-verified snapshots • Valid SHA-256 hash does not prove malware-free creation</p>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-600 uppercase">
            <tr><th className="px-3 py-2">Recovery Point</th><th className="px-3 py-2">Backup ID</th><th className="px-3 py-2">Version</th><th className="px-3 py-2">Files</th><th className="px-3 py-2">Status</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {items.map((rp) => (
              <tr key={rp.recovery_point_id}>
                <td className="px-3 py-2 font-mono text-slate-900">{rp.recovery_point_id}</td>
                <td className="px-3 py-2 font-mono text-slate-600">{rp.backup_id}</td>
                <td className="px-3 py-2 text-slate-600">v{rp.version_number}</td>
                <td className="px-3 py-2 text-slate-600">{rp.file_count}</td>
                <td className="px-3 py-2 text-slate-700">{rp.status}</td>
              </tr>
            ))}
            {items.length === 0 && (
              <tr><td colSpan={5} className="px-3 py-6 text-center text-slate-500">No recovery points recorded yet.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
