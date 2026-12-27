import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function BackupManagementPage({ refreshSignal }) {
  const [scopes, setScopes] = useState([]);
  const [backups, setBackups] = useState([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        setError('');
        const [sRes, bRes] = await Promise.all([
          apiFetch('/api/v1/backup-recovery/scopes'),
          apiFetch('/api/v1/backup-recovery/backups'),
        ]);
        setScopes(sRes?.items || []);
        setBackups(bRes?.items || []);
      } catch (e) {
        setError(e?.message || 'Failed to load backup management');
      } finally {
        setLoading(false);
      }
    })();
  }, [refreshSignal]);

  if (loading) return <div className="p-6 text-sm text-slate-500">Loading backup management…</div>;
  if (error) return <div className="p-6 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">{error}</div>;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Backup Management</h1>
        <p className="text-xs text-slate-500">Authorized scopes ({scopes.length}) &amp; versioned backups ({backups.length}) • Protected ML/DB assets excluded</p>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-600 uppercase">
            <tr><th className="px-3 py-2">Backup ID</th><th className="px-3 py-2">Scope</th><th className="px-3 py-2">Version</th><th className="px-3 py-2">Files</th><th className="px-3 py-2">Bytes</th><th className="px-3 py-2">Integrity</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {backups.map((b) => (
              <tr key={b.backup_id}>
                <td className="px-3 py-2 font-mono text-slate-900">{b.backup_id}</td>
                <td className="px-3 py-2 font-mono text-slate-600">{b.scope_id}</td>
                <td className="px-3 py-2 text-slate-600">v{b.version_number}</td>
                <td className="px-3 py-2 text-slate-600">{b.file_count}</td>
                <td className="px-3 py-2 text-slate-600">{b.total_bytes}</td>
                <td className="px-3 py-2 text-slate-700">{b.integrity_status}</td>
              </tr>
            ))}
            {backups.length === 0 && (
              <tr><td colSpan={6} className="px-3 py-6 text-center text-slate-500">No authorized backups recorded yet.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
