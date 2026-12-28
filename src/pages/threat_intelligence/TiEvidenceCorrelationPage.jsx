import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function TiEvidenceCorrelationPage({ refreshSignal }) {
  const [kg, setKg] = useState(null);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try { setKg(await apiFetch('/api/v3/knowledge-graph/overview')); }
    catch (e) { setError(e?.message || 'Failed to load evidence correlation summary.'); }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);

  const ebt = kg?.entities_by_type || [];
  const rbt = kg?.relationships_by_type || [];

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Evidence Correlation Centre</h1>
        <p className="text-xs text-slate-500">Advisory-only graph correlation • Never infers confirmed compromise from isolated indicators or advisories</p>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
          <div className="px-3 py-2 border-b border-slate-200 text-xs font-semibold text-slate-700">Entities by Type</div>
          <table className="w-full text-xs">
            <thead><tr className="text-left text-slate-500 border-b border-slate-200 bg-slate-50/60"><th className="py-2 px-3">Entity Type</th><th className="py-2 px-3">Count</th></tr></thead>
            <tbody>{ebt.map((r) => <tr key={r.entity_type} className="border-b border-slate-100 last:border-0"><td className="py-2 px-3 font-mono text-[11px]">{r.entity_type}</td><td className="py-2 px-3 font-semibold">{r.count.toLocaleString()}</td></tr>)}</tbody>
          </table>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
          <div className="px-3 py-2 border-b border-slate-200 text-xs font-semibold text-slate-700">Relationships by Type</div>
          <table className="w-full text-xs">
            <thead><tr className="text-left text-slate-500 border-b border-slate-200 bg-slate-50/60"><th className="py-2 px-3">Relationship Type</th><th className="py-2 px-3">Count</th></tr></thead>
            <tbody>{rbt.map((r) => <tr key={r.relationship_type} className="border-b border-slate-100 last:border-0"><td className="py-2 px-3 font-mono text-[11px]">{r.relationship_type}</td><td className="py-2 px-3 font-semibold">{r.count.toLocaleString()}</td></tr>)}</tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
