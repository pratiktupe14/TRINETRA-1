import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function DeAttackCoveragePage({ refreshSignal }) {
  const [cov, setCov] = useState(null);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      setCov(await apiFetch('/api/v3/detection/coverage'));
    } catch (e) { setError(e?.message || 'Failed to load ATT&CK coverage.'); }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">MITRE ATT&amp;CK Detection Coverage</h1>
        <p className="text-xs text-slate-500">Read-only cross-mapping against Phase 9.2 Knowledge Graph snapshot {cov?.kg_snapshot_id || 'N/A'}</p>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] text-slate-500 uppercase">KG Coverage</div><div className="text-2xl font-semibold mt-1">{cov?.coverage_percent ?? 0}%</div><div className="text-xs text-slate-500">{cov?.techniques_matched_in_kg ?? 0} / {cov?.kg_active_enterprise_techniques ?? 0} active ({cov?.arithmetic_reconciliation?.excluded_non_active_enterprise ?? 0} revoked excl.)</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] text-slate-500 uppercase">SigmaHQ Covered</div><div className="text-2xl font-semibold mt-1">{cov?.sigma_techniques_covered ?? 0}</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] text-slate-500 uppercase">Elastic (Quarantined)</div><div className="text-2xl font-semibold mt-1">{cov?.elastic_techniques_covered ?? 0}</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] text-slate-500 uppercase">Cross-Source Overlap</div><div className="text-2xl font-semibold mt-1">{cov?.cross_source_overlap_techniques ?? 0}</div></div>
      </div>
      {cov?.denominators_8_levels && (
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs font-semibold uppercase text-slate-600 mb-2">8-Level Audited Coverage Denominators (Metadata vs Validated)</div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2 text-xs">
            {Object.entries(cov.denominators_8_levels).map(([k, v]) => (
              <div key={k} className="p-2 rounded border border-slate-100 bg-slate-50">
                <div className="text-[10px] text-slate-500 font-mono truncate">{k}</div>
                <div className="font-semibold mt-0.5">{v.coverage_percent}% <span className="font-normal text-slate-500">({v.active_enterprise_matched}/{v.denominator})</span></div>
              </div>
            ))}
          </div>
        </div>
      )}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-500 uppercase text-[11px] border-b border-slate-200">
            <tr><th className="p-3">Technique</th><th className="p-3">Name</th><th className="p-3">Total Rules</th><th className="p-3">SigmaHQ</th><th className="p-3">Elastic TOML</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {(cov?.top_covered || []).map((t) => (
              <tr key={t.technique_id} className="hover:bg-slate-50">
                <td className="p-3 font-mono font-semibold">{t.technique_id}</td>
                <td className="p-3">{t.name}</td>
                <td className="p-3 font-semibold">{t.total_rules}</td>
                <td className="p-3">{t.sources?.sigma_hq ?? 0}</td>
                <td className="p-3">{t.sources?.elastic_protection_toml ?? 0}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
