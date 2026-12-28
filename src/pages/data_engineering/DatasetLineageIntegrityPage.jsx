import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch, formatBytes } from '../../utils/api';

export default function DatasetLineageIntegrityPage({ refreshSignal }) {
  const [lin, setLin] = useState(null);
  const [recon, setRecon] = useState(null);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const [l, r] = await Promise.all([
        apiFetch('/api/v3/data-engineering/lineage'),
        apiFetch('/api/v3/data-engineering/benchmarks/reconciliation'),
      ]);
      setLin(l);
      setRecon(r);
    } catch (e) {
      setError(e?.message || 'Failed to load lineage & reconciliation.');
    }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);

  const items = lin?.semantic_items || [];
  const p90d = recon?.phase9_0d_reconciliation || [];

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Dataset Lineage &amp; Integrity</h1>
        <p className="text-xs text-slate-500">Source-to-output SHA-256 lineage &amp; Phase 9.0D equivalent-scope compression reconciliation</p>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] text-slate-500 uppercase">Phase 9.0D Items</div><div className="text-2xl font-semibold mt-1">{lin?.phase9_0d_manifest_items ?? 0}</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] text-slate-500 uppercase">Phase 9.0E Semantic Items</div><div className="text-2xl font-semibold mt-1">{lin?.phase9_0e_manifest_items ?? 0}</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] text-slate-500 uppercase">Worker Lineage Rows</div><div className="text-2xl font-semibold mt-1">{lin?.worker_lineage_records?.length ?? 0}</div></div>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <div className="px-3 py-2 border-b border-slate-200 text-xs font-semibold text-slate-700">Phase 9.0E Semantic Artifact Lineage</div>
        <table className="w-full text-xs">
          <thead><tr className="text-left text-slate-500 border-b border-slate-200 bg-slate-50/60"><th className="py-2 px-3">Dataset</th><th className="py-2 px-3">Scope</th><th className="py-2 px-3">Source Bytes Consumed</th><th className="py-2 px-3">Outputs &amp; SHA Prefix</th><th className="py-2 px-3">Validation</th></tr></thead>
          <tbody>
            {items.map((it) => (
              <tr key={it.dataset_id} className="border-b border-slate-100 last:border-0">
                <td className="py-2 px-3 font-mono text-[11px] text-slate-900">{it.dataset_id}</td>
                <td className="py-2 px-3 text-slate-700">{it.scope}</td>
                <td className="py-2 px-3 text-slate-700">{formatBytes(it.source_bytes_consumed ?? 0)}</td>
                <td className="py-2 px-3 font-mono text-[10px] text-slate-600">{(it.outputs || []).map((o) => `${o.relative_path.split('/').pop()} (${o.sha256_prefix})`).join(', ')}</td>
                <td className="py-2 px-3"><span className={`px-2 py-0.5 rounded-full border text-[10px] font-semibold ${it.validation_passed ? 'bg-emerald-50 text-emerald-700 border-emerald-200' : 'bg-red-50 text-red-700 border-red-200'}`}>{it.validation_passed ? 'PASS' : 'FAIL'}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <div className="px-3 py-2 border-b border-slate-200 text-xs font-semibold text-slate-700">Phase 9.0D Compression Ratio Reconciliation</div>
        <table className="w-full text-xs">
          <thead><tr className="text-left text-slate-500 border-b border-slate-200 bg-slate-50/60"><th className="py-2 px-3">Source Dataset</th><th className="py-2 px-3">9.0D Ratio</th><th className="py-2 px-3">Scope</th><th className="py-2 px-3">Eq-Scope Valid?</th><th className="py-2 px-3">Note</th></tr></thead>
          <tbody>
            {p90d.map((r) => (
              <tr key={r.source_dataset} className="border-b border-slate-100 last:border-0">
                <td className="py-2 px-3 font-medium text-slate-900">{r.source_dataset}</td>
                <td className="py-2 px-3">{r.phase9_0d_reported_ratio}×</td>
                <td className="py-2 px-3">{r.processing_scope}</td>
                <td className="py-2 px-3"><span className={`px-2 py-0.5 rounded-full border text-[10px] font-semibold ${r.valid_equivalent_scope_ratio ? 'bg-emerald-50 text-emerald-700 border-emerald-200' : 'bg-amber-50 text-amber-800 border-amber-200'}`}>{r.valid_equivalent_scope_ratio ? 'YES' : 'NO (SAMPLE)'}</span></td>
                <td className="py-2 px-3 text-slate-600">{r.correction_note}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
