import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function ManagedEndpointsPage({ refreshSignal }) {
  const [ov, setOv] = useState(null);
  const [endpoints, setEndpoints] = useState([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        setError('');
        const [oRes, eRes] = await Promise.all([
          apiFetch('/api/v1/containment/overview'),
          apiFetch('/api/v1/containment/endpoints'),
        ]);
        setOv(oRes);
        setEndpoints(eRes?.items || []);
      } catch (e) {
        setError(e?.message || 'Failed to load managed endpoints');
      } finally {
        setLoading(false);
      }
    })();
  }, [refreshSignal]);

  if (loading) return <div className="p-6 text-sm text-slate-500">Loading managed endpoints…</div>;
  if (error) return <div className="p-6 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">{error}</div>;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Managed Endpoints</h1>
        <p className="text-xs text-slate-500">
          Explicitly enrolled devices only • SAFE_MODE=True • Physical-host isolation disabled ({ov?.real_endpoint_lab_status})
        </p>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
        <h2 className="text-sm font-semibold text-slate-900 mb-3">Management Provider Capability Matrix</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="bg-slate-50 text-slate-600 uppercase">
              <tr>
                <th className="px-3 py-2">Provider</th>
                <th className="px-3 py-2">Status</th>
                <th className="px-3 py-2">Host Isolation</th>
                <th className="px-3 py-2">Notes</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(ov?.providers || []).map((p) => (
                <tr key={p.provider_id}>
                  <td className="px-3 py-2 font-medium text-slate-900">{p.provider_name}</td>
                  <td className="px-3 py-2">
                    <span className={`px-2 py-0.5 rounded-full text-[11px] font-medium ${p.overall_state === 'AVAILABLE' ? 'bg-emerald-50 text-emerald-700' : 'bg-amber-50 text-amber-700'}`}>
                      {p.overall_state}
                    </span>
                  </td>
                  <td className="px-3 py-2 text-slate-600">{String(p.host_isolation_enabled)}</td>
                  <td className="px-3 py-2 text-slate-500">{p.notes}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-600 uppercase">
            <tr>
              <th className="px-3 py-2">Endpoint ID</th>
              <th className="px-3 py-2">Name</th>
              <th className="px-3 py-2">Enrollment</th>
              <th className="px-3 py-2">Provider</th>
              <th className="px-3 py-2">State</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {endpoints.map((ep) => (
              <tr key={ep.managed_endpoint_id}>
                <td className="px-3 py-2 font-mono text-slate-900">{ep.managed_endpoint_id}</td>
                <td className="px-3 py-2 font-medium text-slate-900">{ep.display_name}</td>
                <td className="px-3 py-2 text-slate-600">{ep.enrollment_class}</td>
                <td className="px-3 py-2 text-slate-600">{ep.management_provider}</td>
                <td className="px-3 py-2 text-slate-700">{ep.containment_state}</td>
              </tr>
            ))}
            {endpoints.length === 0 && (
              <tr><td colSpan={5} className="px-3 py-6 text-center text-slate-500">No managed endpoints enrolled yet. Observed IPs are never auto-enrolled.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
