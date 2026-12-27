import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function EndpointEventExplorerPage({ refreshSignal }) {
  const [events, setEvents] = useState([]);
  const [anomalies, setAnomalies] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    (async () => {
      try {
        setError('');
        const [evRes, anRes] = await Promise.all([
          apiFetch('/api/v1/endpoint/events?limit=100'),
          apiFetch('/api/v1/endpoint/anomalies?limit=100'),
        ]);
        setEvents(evRes.items || []);
        setAnomalies(anRes.items || []);
      } catch (e) {
        setError(e?.message || 'Failed to load endpoint events');
      } finally {
        setLoading(false);
      }
    })();
  }, [refreshSignal]);

  if (loading) return <div className="p-6 text-sm text-slate-500">Loading endpoint event explorer…</div>;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Endpoint Event Explorer</h1>
        <p className="text-xs text-slate-500">Sanitized event metadata and causal statistical anomalies (never labeled as confirmed malware).</p>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="bg-white rounded-xl border border-slate-200 overflow-x-auto shadow-sm">
        <div className="px-4 py-2.5 border-b border-slate-200 text-xs font-semibold text-slate-600 uppercase">Statistical Anomalies ({anomalies.length})</div>
        <table className="w-full text-xs text-left">
          <tbody className="divide-y divide-slate-100">
            {anomalies.length === 0 ? (
              <tr><td className="px-4 py-4 text-slate-500">No endpoint anomalies recorded (warm-up baseline active).</td></tr>
            ) : anomalies.map((a) => (
              <tr key={a.anomaly_id} className="hover:bg-slate-50">
                <td className="px-3 py-2 font-mono">{a.metric_name}</td>
                <td className="px-3 py-2">{a.severity}</td>
                <td className="px-3 py-2 text-slate-600">{a.detail}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 overflow-x-auto shadow-sm">
        <div className="px-4 py-2.5 border-b border-slate-200 text-xs font-semibold text-slate-600 uppercase">Security Event Metadata ({events.length})</div>
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-600 border-b border-slate-200">
            <tr>
              <th className="px-3 py-2">Source</th>
              <th className="px-3 py-2">Severity</th>
              <th className="px-3 py-2">Summary</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {events.length === 0 ? (
              <tr><td colSpan={3} className="px-4 py-6 text-center text-slate-500">No event log entries collected (or insufficient permissions).</td></tr>
            ) : events.map((e) => (
              <tr key={e.event_id} className="hover:bg-slate-50">
                <td className="px-3 py-2 font-medium">{e.source}</td>
                <td className="px-3 py-2">{e.severity}</td>
                <td className="px-3 py-2 text-slate-600">{e.summary}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
