import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function FileIntegrityPage({ refreshSignal }) {
  const [roots, setRoots] = useState([]);
  const [events, setEvents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    (async () => {
      try {
        setError('');
        const [r1, r2] = await Promise.all([
          apiFetch('/api/v1/endpoint/fim/roots'),
          apiFetch('/api/v1/endpoint/fim/events?limit=100'),
        ]);
        setRoots(r1.roots || []);
        setEvents(r2.items || []);
      } catch (e) {
        setError(e?.message || 'Failed to load file integrity telemetry');
      } finally {
        setLoading(false);
      }
    })();
  }, [refreshSignal]);

  if (loading) return <div className="p-6 text-sm text-slate-500">Loading file integrity status…</div>;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">File Integrity Monitoring</h1>
        <p className="text-xs text-slate-500">
          SHA-256 baseline monitoring for explicitly authorized directories only (read-only; exclusions enforced for .git, .venv, node_modules, DBs, and model weights).
        </p>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
        <div className="text-xs font-semibold text-slate-500 uppercase mb-2">Authorized Monitored Directories ({roots.length})</div>
        {roots.length === 0 ? (
          <div className="text-xs text-slate-500">No directories registered yet. Registration requires explicit operator authorization via POST /api/v1/endpoint/fim/roots.</div>
        ) : roots.map((r) => (
          <div key={r.root_path} className="text-xs py-1 flex justify-between border-b border-slate-100 last:border-0">
            <span className="font-mono text-slate-800">{r.root_path}</span>
            <span className="text-slate-500">{r.baseline_file_count} files baselined</span>
          </div>
        ))}
      </div>
      <div className="bg-white rounded-xl border border-slate-200 overflow-x-auto shadow-sm">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-600 border-b border-slate-200">
            <tr>
              <th className="px-3 py-2">Event</th>
              <th className="px-3 py-2">Path Ref</th>
              <th className="px-3 py-2">Severity</th>
              <th className="px-3 py-2">Observed SHA-256</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {events.length === 0 ? (
              <tr><td colSpan={4} className="px-4 py-6 text-center text-slate-500">No integrity events observed.</td></tr>
            ) : events.map((ev) => (
              <tr key={ev.event_id} className="hover:bg-slate-50">
                <td className="px-3 py-2 font-medium">{ev.event_type}</td>
                <td className="px-3 py-2 font-mono">{ev.path_ref}</td>
                <td className="px-3 py-2">{ev.severity}</td>
                <td className="px-3 py-2 font-mono text-slate-500">{(ev.observed_sha256 || '').slice(0, 16) || '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
