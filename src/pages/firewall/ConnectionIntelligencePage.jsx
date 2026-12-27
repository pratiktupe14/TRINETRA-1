import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function ConnectionIntelligencePage({ refreshSignal }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        setData(await apiFetch('/api/v1/endpoint/correlate'));
      } finally {
        setLoading(false);
      }
    })();
  }, [refreshSignal]);

  if (loading) return <div className="p-6 text-sm text-slate-500">Loading connection intelligence…</div>;
  const links = data?.observed_process_connection_links || [];
  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Connection Intelligence</h1>
        <p className="text-xs text-slate-500">Observed local socket-to-process relationships (read-only; remediation_authorized = false).</p>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 overflow-x-auto shadow-sm">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-600 border-b border-slate-200">
            <tr><th className="px-3 py-2">Process</th><th className="px-3 py-2">PID</th><th className="px-3 py-2">Proto</th><th className="px-3 py-2">Local Port</th><th className="px-3 py-2">Remote</th><th className="px-3 py-2">Classification</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {links.length === 0 ? <tr><td colSpan={6} className="px-4 py-6 text-center text-slate-500">No correlated connections observed.</td></tr> : links.map((l) => (
              <tr key={l.link_id}>
                <td className="px-3 py-2 font-medium">{l.process_name}</td>
                <td className="px-3 py-2 font-mono">{l.pid}</td>
                <td className="px-3 py-2">{l.protocol}</td>
                <td className="px-3 py-2 font-mono">{l.local_port}</td>
                <td className="px-3 py-2 font-mono">{l.remote_ip || '—'}:{l.remote_port}</td>
                <td className="px-3 py-2 text-slate-500">{l.relationship_type}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
