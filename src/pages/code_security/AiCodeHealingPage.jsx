import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function AiCodeHealingPage({ refreshSignal }) {
  const [patches, setPatches] = useState([]);
  const [repairs, setRepairs] = useState([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        setError('');
        const [pRes, rRes] = await Promise.all([
          apiFetch('/api/v1/code-security/patches'),
          apiFetch('/api/v1/code-security/repairs'),
        ]);
        setPatches(pRes?.items || []);
        setRepairs(rRes?.items || []);
      } catch (e) {
        setError(e?.message || 'Failed to load code healing lifecycle');
      } finally {
        setLoading(false);
      }
    })();
  }, [refreshSignal]);

  if (loading) return <div className="p-6 text-sm text-slate-500">Loading AI code healing runs…</div>;
  if (error) return <div className="p-6 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">{error}</div>;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">AI Code Healing</h1>
        <p className="text-xs text-slate-500">Deterministic template repair &amp; isolated Git validation • Source repo never modified directly</p>
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs text-slate-500 uppercase">Proposed Patches</div>
          <div className="text-xl font-semibold text-slate-900 mt-1">{patches.length}</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs text-slate-500 uppercase">Isolated Validation Runs</div>
          <div className="text-xl font-semibold text-slate-900 mt-1">{repairs.length}</div>
        </div>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-600 uppercase">
            <tr>
              <th className="px-3 py-2">Patch ID</th>
              <th className="px-3 py-2">Status</th>
              <th className="px-3 py-2">Syntax OK</th>
              <th className="px-3 py-2">Source Modified</th>
              <th className="px-3 py-2">Pushed/Merged</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {repairs.map((r, i) => (
              <tr key={`${r.patch_id}-${i}`}>
                <td className="px-3 py-2 font-mono text-slate-900">{r.patch_id}</td>
                <td className="px-3 py-2 text-slate-700">{r.status}</td>
                <td className="px-3 py-2">{String(r.syntax_valid ?? '—')}</td>
                <td className="px-3 py-2">{String(r.source_repo_modified ?? false)}</td>
                <td className="px-3 py-2">{String(r.pushed_or_merged ?? false)}</td>
              </tr>
            ))}
            {repairs.length === 0 && (
              <tr><td colSpan={5} className="px-3 py-6 text-center text-slate-500">No isolated repair validation runs yet.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
