import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function DataRelationshipExplorerPage({ refreshSignal }) {
  const [source, setSource] = useState('d3fend');
  const [search, setSearch] = useState('');
  const [relType, setRelType] = useState('');
  const [data, setData] = useState(null);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const p = new URLSearchParams({ source, limit: '40' });
      if (search.trim()) p.set('search', search.trim());
      if (relType.trim()) p.set('rel_type', relType.trim());
      const r = await apiFetch(`/api/v3/data-engineering/relationships?${p.toString()}`);
      setData(r);
    } catch (e) {
      setError(e?.message || 'Failed to load relationships.');
    }
  }, [source, search, relType]);

  useEffect(() => { load(); }, [load, refreshSignal]);

  const items = data?.items || [];
  const rtypes = data?.relationship_types || [];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Data Relationship Explorer</h1>
          <p className="text-xs text-slate-500">Bounded searchable graph edge explorer (max 40 displayed; never loads full graph into browser)</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <select value={source} onChange={(e) => { setSource(e.target.value); setRelType(''); }} className="px-2.5 py-1.5 rounded-lg border border-slate-300 bg-white text-xs">
            <option value="d3fend">MITRE D3FEND</option>
            <option value="attack">MITRE ATT&amp;CK (ICS + Mobile)</option>
          </select>
          <select value={relType} onChange={(e) => setRelType(e.target.value)} className="px-2.5 py-1.5 rounded-lg border border-slate-300 bg-white text-xs">
            <option value="">All Relationship Types</option>
            {rtypes.map((rt) => <option key={rt.relationship_type} value={rt.relationship_type}>{rt.relationship_type} ({rt.len})</option>)}
          </select>
          <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Filter entity ID..." className="px-2.5 py-1.5 rounded-lg border border-slate-300 bg-white text-xs" />
        </div>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] text-slate-500 uppercase">Total Entities</div><div className="text-2xl font-semibold mt-1">{(data?.entities_total ?? 0).toLocaleString()}</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] text-slate-500 uppercase">Total Relationships</div><div className="text-2xl font-semibold mt-1">{(data?.relationships_total ?? 0).toLocaleString()}</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] text-slate-500 uppercase">Rows Shown (Bounded)</div><div className="text-2xl font-semibold mt-1">{items.length} / {data?.bounded_limit ?? 40}</div></div>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs">
          <thead><tr className="text-left text-slate-500 border-b border-slate-200 bg-slate-50/60"><th className="py-2 px-3">Source ID</th><th className="py-2 px-3">Predicate / Type</th><th className="py-2 px-3">Target ID</th><th className="py-2 px-3">Evidence / Domain</th></tr></thead>
          <tbody>
            {items.length === 0 ? (
              <tr><td colSpan={4} className="py-4 px-3 text-slate-500 text-center">No matching relationships found.</td></tr>
            ) : items.map((r, i) => (
              <tr key={r.relationship_id || r.stix_id || i} className="border-b border-slate-100 last:border-0">
                <td className="py-2 px-3 font-mono text-[10px] text-slate-900">{r.source_entity_id || r.source_ref}</td>
                <td className="py-2 px-3"><span className="px-2 py-0.5 rounded bg-blue-50 border border-blue-200 text-[10px] font-mono text-blue-700">{r.predicate || r.relationship_type}</span></td>
                <td className="py-2 px-3 font-mono text-[10px] text-slate-900">{r.target_entity_id || r.target_ref}</td>
                <td className="py-2 px-3 text-slate-500">{r.evidence_provenance || r.attack_domain || '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
