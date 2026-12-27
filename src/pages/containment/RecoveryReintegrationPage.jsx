import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function RecoveryReintegrationPage({ refreshSignal }) {
  const [assessments, setAssessments] = useState([]);
  const [reints, setReints] = useState([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        setError('');
        const [aRes, rRes] = await Promise.all([
          apiFetch('/api/v1/containment/recovery-assessments'),
          apiFetch('/api/v1/containment/reintegrations'),
        ]);
        setAssessments(aRes?.items || []);
        setReints(rRes?.items || []);
      } catch (e) {
        setError(e?.message || 'Failed to load recovery and reintegration records');
      } finally {
        setLoading(false);
      }
    })();
  }, [refreshSignal]);

  if (loading) return <div className="p-6 text-sm text-slate-500">Loading recovery &amp; reintegration…</div>;
  if (error) return <div className="p-6 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">{error}</div>;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Recovery &amp; Secure Reintegration</h1>
        <p className="text-xs text-slate-500">Verified recovery assessment &amp; human approval required before reintegration • No automatic timer reconnect</p>
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs text-slate-500 uppercase">Recovery Assessments</div>
          <div className="text-xl font-semibold text-slate-900 mt-1">{assessments.length}</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs text-slate-500 uppercase">Reintegrations</div>
          <div className="text-xl font-semibold text-slate-900 mt-1">{reints.length}</div>
        </div>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-600 uppercase">
            <tr>
              <th className="px-3 py-2">Assessment ID</th>
              <th className="px-3 py-2">Endpoint</th>
              <th className="px-3 py-2">Eligibility</th>
              <th className="px-3 py-2">Confidence</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {assessments.map((a) => (
              <tr key={a.assessment_id}>
                <td className="px-3 py-2 font-mono text-slate-900">{a.assessment_id}</td>
                <td className="px-3 py-2 font-mono text-slate-600">{a.managed_endpoint_id}</td>
                <td className="px-3 py-2 font-medium text-slate-700">{a.eligibility}</td>
                <td className="px-3 py-2 text-slate-600">{a.confidence}</td>
              </tr>
            ))}
            {assessments.length === 0 && (
              <tr><td colSpan={4} className="px-3 py-6 text-center text-slate-500">No recovery assessments recorded yet.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
