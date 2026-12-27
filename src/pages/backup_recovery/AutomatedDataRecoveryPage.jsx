import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function AutomatedDataRecoveryPage({ refreshSignal }) {
  const [plans, setPlans] = useState([]);
  const [runs, setRuns] = useState([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        setError('');
        const [pRes, rRes] = await Promise.all([
          apiFetch('/api/v1/backup-recovery/plans'),
          apiFetch('/api/v1/backup-recovery/restorations'),
        ]);
        setPlans(pRes?.items || []);
        setRuns(rRes?.items || []);
      } catch (e) {
        setError(e?.message || 'Failed to load data recovery runs');
      } finally {
        setLoading(false);
      }
    })();
  }, [refreshSignal]);

  if (loading) return <div className="p-6 text-sm text-slate-500">Loading automated data recovery…</div>;
  if (error) return <div className="p-6 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">{error}</div>;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Automated Data Recovery</h1>
        <p className="text-xs text-slate-500">25-check Guardian-governed restoration to separate isolated destination • Human approval required</p>
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-xs text-slate-500 uppercase">Recovery Plans</div><div className="text-xl font-semibold text-slate-900 mt-1">{plans.length}</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-xs text-slate-500 uppercase">Restorations</div><div className="text-xl font-semibold text-slate-900 mt-1">{runs.length}</div></div>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-600 uppercase">
            <tr><th className="px-3 py-2">Run ID</th><th className="px-3 py-2">Plan ID</th><th className="px-3 py-2">Files</th><th className="px-3 py-2">Verification</th><th className="px-3 py-2">Duration</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {runs.map((r) => (
              <tr key={r.run_id}>
                <td className="px-3 py-2 font-mono text-slate-900">{r.run_id}</td>
                <td className="px-3 py-2 font-mono text-slate-600">{r.plan_id}</td>
                <td className="px-3 py-2 text-slate-600">{r.restored_count}</td>
                <td className="px-3 py-2 font-medium text-slate-700">{r.verification_status}</td>
                <td className="px-3 py-2 text-slate-500">{r.duration_ms} ms</td>
              </tr>
            ))}
            {runs.length === 0 && (
              <tr><td colSpan={5} className="px-3 py-6 text-center text-slate-500">No restoration runs recorded yet.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
