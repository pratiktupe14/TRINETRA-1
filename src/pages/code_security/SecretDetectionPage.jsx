import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function SecretDetectionPage({ refreshSignal }) {
  const [items, setItems] = useState([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        setError('');
        const res = await apiFetch('/api/v1/code-security/secrets');
        setItems(res?.items || []);
      } catch (e) {
        setError(e?.message || 'Failed to load secret findings');
      } finally {
        setLoading(false);
      }
    })();
  }, [refreshSignal]);

  if (loading) return <div className="p-6 text-sm text-slate-500">Loading secret detections…</div>;
  if (error) return <div className="p-6 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">{error}</div>;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Secret Detection</h1>
        <p className="text-xs text-slate-500">Strict redaction enforced • Raw secret values are never stored or displayed in UI/logs</p>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-600 uppercase">
            <tr>
              <th className="px-3 py-2">Secret ID</th>
              <th className="px-3 py-2">Category</th>
              <th className="px-3 py-2">Severity</th>
              <th className="px-3 py-2">Location</th>
              <th className="px-3 py-2">Preview</th>
              <th className="px-3 py-2">Fingerprint (SHA-256)</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {items.map((s) => (
              <tr key={s.secret_id}>
                <td className="px-3 py-2 font-mono text-slate-900">{s.secret_id}</td>
                <td className="px-3 py-2 font-medium text-slate-900">{s.category}</td>
                <td className="px-3 py-2 text-slate-700">{s.severity}</td>
                <td className="px-3 py-2 font-mono text-slate-600">{s.file_ref}:{s.line_start}</td>
                <td className="px-3 py-2 font-mono text-amber-700">[REDACTED]</td>
                <td className="px-3 py-2 font-mono text-slate-500">{(s.fingerprint_sha256 || '').slice(0, 16) || '—'}</td>
              </tr>
            ))}
            {items.length === 0 && (
              <tr><td colSpan={6} className="px-3 py-6 text-center text-slate-500">No secret findings recorded.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
