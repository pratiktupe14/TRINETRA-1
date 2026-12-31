import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function FirewallAuditPage({ refreshSignal }) {
  const [drift, setDrift] = useState([]);
  const [rollbacks, setRollbacks] = useState([]);
  const [audit, setAudit] = useState([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        setError('');
        const [d, r, a] = await Promise.all([
          apiFetch('/api/v1/firewall/drift?limit=100'),
          apiFetch('/api/v1/firewall/rollbacks?limit=100'),
          apiFetch('/api/v1/firewall/audit?limit=100'),
        ]);
        if (active) {
          setDrift(d.items || []);
          setRollbacks(r.items || []);
          setAudit(a.items || []);
        }
      } catch (e) {
        if (active && e?.name !== 'AbortError') setError(e?.message || 'Failed to load firewall audit history');
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => { active = false; };
  }, [refreshSignal]);

  if (loading) return <div className="p-6 text-sm text-slate-500">Loading firewall audit &amp; rollback history…</div>;
  if (error) return <div className="p-4 rounded-xl border border-red-200 bg-red-50 text-xs text-red-700">{error}</div>;
  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Firewall Audit &amp; Rollback</h1>
        <p className="text-xs text-slate-500">Configuration drift, ownership-bound rollback records, and sanitized audit log.</p>
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-xs text-slate-500 uppercase">Drift Events</div><div className="text-xl font-semibold mt-1">{drift.length}</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-xs text-slate-500 uppercase">Rollbacks</div><div className="text-xl font-semibold mt-1">{rollbacks.length}</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-xs text-slate-500 uppercase">Audit Entries</div><div className="text-xl font-semibold mt-1">{audit.length}</div></div>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 overflow-x-auto shadow-sm">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-600 border-b border-slate-200"><tr><th className="px-3 py-2">Event</th><th className="px-3 py-2">Entity</th><th className="px-3 py-2">Detail</th></tr></thead>
          <tbody className="divide-y divide-slate-100">
            {audit.length === 0 ? <tr><td colSpan={3} className="px-4 py-6 text-center text-slate-500">No audit entries logged yet.</td></tr> : audit.map((ev) => (
              <tr key={ev.seq}><td className="px-3 py-2 font-medium">{ev.event_type}</td><td className="px-3 py-2 font-mono text-slate-500">{ev.entity_id || '—'}</td><td className="px-3 py-2 text-slate-600">{ev.detail}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
