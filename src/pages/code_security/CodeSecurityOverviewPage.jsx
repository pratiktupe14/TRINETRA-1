import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function CodeSecurityOverviewPage({ refreshSignal }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        setError('');
        setData(await apiFetch('/api/v1/code-security/overview'));
      } catch (e) {
        setError(e?.message || 'Failed to load code security overview');
      } finally {
        setLoading(false);
      }
    })();
  }, [refreshSignal]);

  if (loading) return <div className="p-6 text-sm text-slate-500">Loading code security overview…</div>;
  if (error) return <div className="p-6 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">{error}</div>;

  const scanners = Array.isArray(data?.scanners) ? data.scanners : [];

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Code Security Overview</h1>
        <p className="text-xs text-slate-500">
          Authorized local repository scanning &amp; isolated secure code healing • SAFE_MODE=True • Auto-push/merge disabled
        </p>
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs text-slate-500 uppercase">Repositories</div>
          <div className="text-xl font-semibold text-slate-900 mt-1">{data?.repositories_count ?? 0}</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs text-slate-500 uppercase">SAST Findings</div>
          <div className="text-xl font-semibold text-slate-900 mt-1">{data?.findings_count ?? 0}</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs text-slate-500 uppercase">Secrets (Redacted)</div>
          <div className="text-xl font-semibold text-slate-900 mt-1">{data?.secrets_redacted_count ?? 0}</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs text-slate-500 uppercase">Dependencies</div>
          <div className="text-xl font-semibold text-slate-900 mt-1">{data?.dependencies_count ?? 0}</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs text-slate-500 uppercase">Patch Proposals</div>
          <div className="text-xl font-semibold text-slate-900 mt-1">{data?.patches_count ?? 0}</div>
        </div>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
        <h2 className="text-sm font-semibold text-slate-900 mb-3">Scanner Capability Matrix</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="bg-slate-50 text-slate-600 uppercase">
              <tr>
                <th className="px-3 py-2">Provider</th>
                <th className="px-3 py-2">Status</th>
                <th className="px-3 py-2">Local Only</th>
                <th className="px-3 py-2">Languages</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {scanners.map((s) => {
                const ok = s.status === 'AVAILABLE';
                return (
                  <tr key={s.provider}>
                    <td className="px-3 py-2 font-medium text-slate-900">{s.provider}</td>
                    <td className="px-3 py-2">
                      <span className={`px-2 py-0.5 rounded-full text-[11px] font-medium ${ok ? 'bg-emerald-50 text-emerald-700' : 'bg-amber-50 text-amber-700'}`}>
                        {s.status}
                      </span>
                    </td>
                    <td className="px-3 py-2 text-slate-600">{String(s.local_only ?? true)}</td>
                    <td className="px-3 py-2 text-slate-500">{Array.isArray(s.languages) ? s.languages.join(', ') : 'CLI'}</td>
                  </tr>
                );
              })}
              {scanners.length === 0 && (
                <tr><td colSpan={4} className="px-3 py-4 text-center text-slate-500">No scanner entries reported.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
