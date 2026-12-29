import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function NetiPrivacyAuditPage({ refreshSignal }) {
  const [policy, setPolicy] = useState(null);
  const [exportsList, setExportsList] = useState([]);
  const [audit, setAudit] = useState([]);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const [p, e, a] = await Promise.all([
        apiFetch('/api/v3/network-intelligence/privacy'),
        apiFetch('/api/v3/network-intelligence/exports'),
        apiFetch('/api/v3/network-intelligence/audit'),
      ]);
      setPolicy(p); setExportsList(e?.items || []); setAudit(a?.items || []);
    } catch (err) { setError(err?.message || 'Failed to load privacy & audit log.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Privacy Governance & Audit Log</h1>
        <p className="text-xs text-slate-500">Metadata-only posture, export SHA-256 history & append-only audit trail</p>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      {policy && (
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2 text-xs">
          {Object.entries(policy).map(([k, v]) => (
            <div key={k} className="p-2 rounded bg-slate-50 border border-slate-100"><div className="text-[10px] uppercase text-slate-500">{k}</div><div className="font-mono font-semibold text-slate-800 mt-0.5 truncate">{String(v)}</div></div>
          ))}
        </div>
      )}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
        <div className="text-xs font-semibold uppercase text-slate-600 mb-2">Export History ({exportsList.length})</div>
        {exportsList.length === 0 ? <div className="text-xs text-slate-400">No operator exports recorded yet.</div> : (
          <div className="space-y-1 text-xs font-mono">{exportsList.map((x) => <div key={x.export_id}>{x.export_id} • {x.format} • {x.row_count} rows • {x.output_sha256?.slice(0, 12)}</div>)}</div>
        )}
      </div>
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="min-w-full text-xs text-left">
          <thead className="bg-slate-50 border-b border-slate-200 text-[10px] uppercase text-slate-600">
            <tr><th className="px-3 py-2">Time</th><th className="px-3 py-2">Action</th><th className="px-3 py-2">Actor</th><th className="px-3 py-2">Summary</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {audit.map((a) => (
              <tr key={a.audit_id} className="hover:bg-slate-50">
                <td className="px-3 py-2 font-mono text-[11px] whitespace-nowrap">{a.created_at}</td>
                <td className="px-3 py-2 font-mono text-[11px]">{a.action_type}</td>
                <td className="px-3 py-2 font-mono text-[11px]">{a.actor}</td>
                <td className="px-3 py-2 text-[11px] text-slate-600">{a.summary}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
