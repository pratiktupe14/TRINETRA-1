import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function DependencySecurityPage({ refreshSignal }) {
  const [deps, setDeps] = useState([]);
  const [sboms, setSboms] = useState([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        setError('');
        const [dRes, sRes] = await Promise.all([
          apiFetch('/api/v1/code-security/dependencies'),
          apiFetch('/api/v1/code-security/sboms'),
        ]);
        setDeps(dRes?.items || []);
        setSboms(sRes?.items || []);
      } catch (e) {
        setError(e?.message || 'Failed to load dependency inventory');
      } finally {
        setLoading(false);
      }
    })();
  }, [refreshSignal]);

  if (loading) return <div className="p-6 text-sm text-slate-500">Loading dependencies &amp; SBOMs…</div>;
  if (error) return <div className="p-6 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">{error}</div>;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Dependency Security &amp; SBOM</h1>
        <p className="text-xs text-slate-500">Parsed Python/Node manifests &amp; CycloneDX 1.5 SBOM snapshots • Offline advisory status explicitly marked</p>
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs text-slate-500 uppercase">Tracked Components</div>
          <div className="text-xl font-semibold text-slate-900 mt-1">{deps.length}</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs text-slate-500 uppercase">Generated SBOMs</div>
          <div className="text-xl font-semibold text-slate-900 mt-1">{sboms.length}</div>
        </div>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-600 uppercase">
            <tr>
              <th className="px-3 py-2">Component</th>
              <th className="px-3 py-2">Version</th>
              <th className="px-3 py-2">Ecosystem</th>
              <th className="px-3 py-2">Manifest</th>
              <th className="px-3 py-2">Advisory Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {deps.map((d, idx) => (
              <tr key={`${d.ecosystem}-${d.name}-${idx}`}>
                <td className="px-3 py-2 font-medium text-slate-900">{d.name}</td>
                <td className="px-3 py-2 font-mono text-slate-600">{d.version}</td>
                <td className="px-3 py-2 text-slate-600">{d.ecosystem}</td>
                <td className="px-3 py-2 font-mono text-slate-500">{d.manifest_ref}</td>
                <td className="px-3 py-2 text-slate-600">{d.vulnerability_status}</td>
              </tr>
            ))}
            {deps.length === 0 && (
              <tr><td colSpan={5} className="px-3 py-6 text-center text-slate-500">No dependency manifests scanned yet.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
