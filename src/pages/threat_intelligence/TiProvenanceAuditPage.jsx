import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function TiProvenanceAuditPage({ refreshSignal }) {
  const [snaps, setSnaps] = useState([]);
  const [val, setVal] = useState(null);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const [s, v] = await Promise.all([
        apiFetch('/api/v3/knowledge-graph/snapshots'),
        apiFetch('/api/v3/knowledge-graph/validation'),
      ]);
      setSnaps(s?.items || []);
      setVal(v?.validation);
    } catch (e) { setError(e?.message || 'Failed to load knowledge provenance.'); }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Knowledge Provenance &amp; Audit</h1>
        <p className="text-xs text-slate-500">Graph validation results, raw assertion preservation &amp; snapshot history</p>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      {val && (
        <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
          <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] text-slate-500 uppercase">Raw Assertions</div><div className="text-xl font-semibold mt-1">{(val.raw_source_assertions ?? 0).toLocaleString()}</div></div>
          <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] text-slate-500 uppercase">Unique Edges</div><div className="text-xl font-semibold mt-1">{(val.unique_semantic_edges_inserted ?? 0).toLocaleString()}</div></div>
          <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] text-slate-500 uppercase">Dangling Internal</div><div className="text-xl font-semibold mt-1 text-emerald-700">{val.dangling_internal_references ?? 0}</div></div>
          <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] text-slate-500 uppercase">External Refs</div><div className="text-xl font-semibold mt-1">{(val.legitimate_external_references ?? 0).toLocaleString()}</div></div>
        </div>
      )}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <div className="px-3 py-2 border-b border-slate-200 text-xs font-semibold text-slate-700">Graph Snapshot History ({snaps.length})</div>
        <table className="w-full text-xs">
          <thead><tr className="text-left text-slate-500 border-b border-slate-200 bg-slate-50/60"><th className="py-2 px-3">Snapshot ID</th><th className="py-2 px-3">Status</th><th className="py-2 px-3">Entities</th><th className="py-2 px-3">Relationships</th><th className="py-2 px-3">Created</th></tr></thead>
          <tbody>
            {snaps.map((s) => (
              <tr key={s.snapshot_id} className="border-b border-slate-100 last:border-0">
                <td className="py-2 px-3 font-mono font-semibold">{s.snapshot_id}</td>
                <td className="py-2 px-3">{s.status}{s.is_active ? ' (ACTIVE)' : ''}</td>
                <td className="py-2 px-3">{(s.entity_count ?? 0).toLocaleString()}</td>
                <td className="py-2 px-3">{(s.relationship_count ?? 0).toLocaleString()}</td>
                <td className="py-2 px-3 text-slate-500">{s.created_at}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
