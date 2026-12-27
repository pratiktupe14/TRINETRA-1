import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function RansomwareIntelligencePage({ refreshSignal }) {
  const [items, setItems] = useState([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        setError('');
        const res = await apiFetch('/api/v1/backup-recovery/ransomware-assessments');
        setItems(res?.items || []);
      } catch (e) {
        setError(e?.message || 'Failed to load ransomware assessments');
      } finally {
        setLoading(false);
      }
    })();
  }, [refreshSignal]);

  if (loading) return <div className="p-6 text-sm text-slate-500">Loading ransomware intelligence…</div>;
  if (error) return <div className="p-6 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">{error}</div>;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Ransomware Intelligence</h1>
        <p className="text-xs text-slate-500">Explainable metadata-only heuristic assessment • Suspicion strictly separated from provider-confirmed threats</p>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-600 uppercase">
            <tr><th className="px-3 py-2">Assessment ID</th><th className="px-3 py-2">Scope</th><th className="px-3 py-2">Posture</th><th className="px-3 py-2">Mod / Ren / Del</th><th className="px-3 py-2">Confidence</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {items.map((a) => (
              <tr key={a.assessment_id}>
                <td className="px-3 py-2 font-mono text-slate-900">{a.assessment_id}</td>
                <td className="px-3 py-2 font-mono text-slate-600">{a.scope_id}</td>
                <td className="px-3 py-2 font-medium text-slate-800">{a.posture}</td>
                <td className="px-3 py-2 text-slate-600">{a.observed_modifications} / {a.observed_renames} / {a.observed_deletions}</td>
                <td className="px-3 py-2 text-slate-600">{a.confidence}</td>
              </tr>
            ))}
            {items.length === 0 && (
              <tr><td colSpan={5} className="px-3 py-6 text-center text-slate-500">No ransomware behaviour assessments recorded yet.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
