import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function SystemHealingCentrePage({ refreshSignal }) {
  const [diagnoses, setDiagnoses] = useState([]);
  const [proposals, setProposals] = useState([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        setError('');
        const [dRes, pRes] = await Promise.all([
          apiFetch('/api/v1/system-recovery/diagnoses'),
          apiFetch('/api/v1/system-recovery/proposals'),
        ]);
        setDiagnoses(dRes?.items || []);
        setProposals(pRes?.items || []);
      } catch (e) {
        setError(e?.message || 'Failed to load healing centre data');
      } finally {
        setLoading(false);
      }
    })();
  }, [refreshSignal]);

  if (loading) return <div className="p-6 text-sm text-slate-500">Loading system healing centre…</div>;
  if (error) return <div className="p-6 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">{error}</div>;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">System Healing Centre</h1>
        <p className="text-xs text-slate-500">Deterministic root-cause hypotheses &amp; 24-check Guardian-governed recovery proposals</p>
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs text-slate-500 uppercase">RCA Hypotheses</div>
          <div className="text-xl font-semibold text-slate-900 mt-1">{diagnoses.length}</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs text-slate-500 uppercase">Recovery Proposals</div>
          <div className="text-xl font-semibold text-slate-900 mt-1">{proposals.length}</div>
        </div>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-600 uppercase">
            <tr>
              <th className="px-3 py-2">Action ID</th>
              <th className="px-3 py-2">Incident</th>
              <th className="px-3 py-2">Category</th>
              <th className="px-3 py-2">Env</th>
              <th className="px-3 py-2">Risk</th>
              <th className="px-3 py-2">Approval Ref</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {proposals.map((p) => (
              <tr key={p.action_id}>
                <td className="px-3 py-2 font-mono text-slate-900">{p.action_id}</td>
                <td className="px-3 py-2 font-mono text-slate-600">{p.incident_id}</td>
                <td className="px-3 py-2 text-slate-700">{p.category}</td>
                <td className="px-3 py-2 text-slate-600">{p.execution_environment}</td>
                <td className="px-3 py-2 text-slate-600">{p.risk_classification}</td>
                <td className="px-3 py-2 font-mono text-slate-500">{p.approval_ref || 'PENDING'}</td>
              </tr>
            ))}
            {proposals.length === 0 && (
              <tr><td colSpan={6} className="px-3 py-6 text-center text-slate-500">No recovery proposals recorded yet.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
