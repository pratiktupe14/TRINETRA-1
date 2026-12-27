import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function PatchReviewPage({ refreshSignal }) {
  const [items, setItems] = useState([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        setError('');
        const res = await apiFetch('/api/v1/code-security/patches');
        setItems(res?.items || []);
      } catch (e) {
        setError(e?.message || 'Failed to load patch proposals');
      } finally {
        setLoading(false);
      }
    })();
  }, [refreshSignal]);

  if (loading) return <div className="p-6 text-sm text-slate-500">Loading patch proposals…</div>;
  if (error) return <div className="p-6 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">{error}</div>;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Patch Review</h1>
        <p className="text-xs text-slate-500">Human approval required before isolated validation • Hash-verified unified diffs</p>
      </div>
      <div className="space-y-3">
        {items.map((p) => (
          <div key={p.patch_id} className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="font-semibold text-slate-900 font-mono">{p.patch_id}</div>
              <div className="text-slate-600">{p.mode} • {p.risk_classification} • {p.state}</div>
            </div>
            <div className="text-slate-600">{p.explanation}</div>
            <div className="text-[11px] font-mono text-slate-500">SHA-256: {p.patch_hash}</div>
            <pre className="bg-slate-50 border border-slate-200 rounded-lg p-3 overflow-x-auto text-[11px] font-mono text-slate-800">{p.unified_diff}</pre>
          </div>
        ))}
        {items.length === 0 && (
          <div className="bg-white rounded-xl border border-slate-200 p-6 text-center text-xs text-slate-500">No patch proposals awaiting review.</div>
        )}
      </div>
    </div>
  );
}
