import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function DeviceTrustContainmentPage({ refreshSignal }) {
  const [items, setItems] = useState([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        setError('');
        const res = await apiFetch('/api/v1/containment/trust');
        setItems(res?.items || []);
      } catch (e) {
        setError(e?.message || 'Failed to load trust assessments');
      } finally {
        setLoading(false);
      }
    })();
  }, [refreshSignal]);

  if (loading) return <div className="p-6 text-sm text-slate-500">Loading device trust assessments…</div>;
  if (error) return <div className="p-6 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">{error}</div>;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Device Trust &amp; Containment Intelligence</h1>
        <p className="text-xs text-slate-500">Evidence-based posture classification • Observations strictly separated from confirmed threats</p>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-600 uppercase">
            <tr>
              <th className="px-3 py-2">Assessment ID</th>
              <th className="px-3 py-2">Endpoint</th>
              <th className="px-3 py-2">Posture</th>
              <th className="px-3 py-2">Confidence</th>
              <th className="px-3 py-2">Explanation</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {items.map((t) => (
              <tr key={t.assessment_id}>
                <td className="px-3 py-2 font-mono text-slate-900">{t.assessment_id}</td>
                <td className="px-3 py-2 font-mono text-slate-600">{t.managed_endpoint_id}</td>
                <td className="px-3 py-2 font-medium text-slate-800">{t.posture}</td>
                <td className="px-3 py-2 text-slate-600">{t.confidence}</td>
                <td className="px-3 py-2 text-slate-500">{t.explanation}</td>
              </tr>
            ))}
            {items.length === 0 && (
              <tr><td colSpan={5} className="px-3 py-6 text-center text-slate-500">No device trust assessments recorded yet.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
