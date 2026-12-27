import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function DisasterRecoveryAuditPage({ refreshSignal }) {
  const [audit, setAudit] = useState([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        setError('');
        const res = await apiFetch('/api/v1/backup-recovery/audit');
        setAudit(res?.items || []);
      } catch (e) {
        setError(e?.message || 'Failed to load backup audit trail');
      } finally {
        setLoading(false);
      }
    })();
  }, [refreshSignal]);

  if (loading) return <div className="p-6 text-sm text-slate-500">Loading disaster recovery &amp; audit…</div>;
  if (error) return <div className="p-6 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">{error}</div>;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Disaster Recovery &amp; Audit</h1>
        <p className="text-xs text-slate-500">Tamper-evident audit events ({audit.length}) • Bare-metal &amp; immutable cloud remain future capabilities</p>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-600 uppercase">
            <tr><th className="px-3 py-2">Event</th><th className="px-3 py-2">Subject</th><th className="px-3 py-2">Detail</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {audit.map((a, idx) => (
              <tr key={a.id || idx}>
                <td className="px-3 py-2 font-medium text-slate-900">{a.event_type}</td>
                <td className="px-3 py-2 font-mono text-slate-600">{a.subject_id}</td>
                <td className="px-3 py-2 text-slate-600">{a.detail}</td>
              </tr>
            ))}
            {audit.length === 0 && (
              <tr><td colSpan={3} className="px-3 py-6 text-center text-slate-500">No backup/recovery audit events recorded yet.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
