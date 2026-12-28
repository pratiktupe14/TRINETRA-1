import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch, formatBytes } from '../../utils/api';

export default function DatabaseBackupRecoveryPage({ refreshSignal }) {
  const [data, setData] = useState({ items: [], s3_status: 'UNCONFIGURED', off_device_backup_configured: false });
  const [error, setError] = useState('');
  const load = useCallback(async () => {
    setError('');
    try { setData(await apiFetch('/api/v3/storage/backups')); } catch (e) { setError(e?.message || 'Error'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Database Backup &amp; Recovery</h1>
        <p className="text-xs text-slate-500">Same-drive local backups are NOT off-device disaster recovery • S3 status: {data.s3_status}</p>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        {data.items.length === 0 ? (
          <div className="p-6 text-xs text-slate-500 text-center">No backup manifests found (or TRINETRA_BACKUP_ROOT not configured).</div>
        ) : (
          <table className="w-full text-xs">
            <thead><tr className="text-left text-slate-500 border-b border-slate-200 bg-slate-50/60"><th className="py-2 px-3">Manifest</th><th className="py-2 px-3">Classification</th><th className="py-2 px-3">Size</th><th className="py-2 px-3">Verified</th></tr></thead>
            <tbody>
              {data.items.map((b) => (
                <tr key={b.manifest} className="border-b border-slate-100 last:border-0">
                  <td className="py-2 px-3 font-mono">{b.manifest}</td>
                  <td className="py-2 px-3 text-slate-600">{b.classification}</td>
                  <td className="py-2 px-3 tabular-nums">{b.size_bytes ? formatBytes(b.size_bytes) : '—'}</td>
                  <td className="py-2 px-3 font-semibold">{String(b.verified)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
