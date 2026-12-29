import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function PwmAttributionPage({ refreshSignal }) {
  const [data, setData] = useState(null);
  const [err, setErr] = useState('');

  const load = useCallback(async () => {
    setErr('');
    try {
      const res = await apiFetch('/api/v3/predictive-world-model/phase9-9e/attribution');
      setData(res);
    } catch (x) {
      setErr(x?.message || 'Failed to load state-delta attribution data.');
    }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);

  const attr = data?.state_delta_attribution_sample || {};
  const stab = data?.attribution_seed_stability_lstm || {};
  const groups = attr?.group_contributions || [];
  const top = attr?.top_features || [];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Explainable State-Delta Attribution (Phase 9.9E)</h1>
          <p className="text-xs text-slate-500">280-D feature-group decomposition (150+48+66+6+10) • Causality claimed: {String(data?.causality_claimed ?? false)} • MITRE status: {data?.mitre_mapping_status || 'UNMAPPED_STATISTICAL_STATE_ONLY'}</p>
        </div>
        <span className="px-2.5 py-1 rounded-full border border-blue-200 bg-blue-50 text-blue-800 text-xs font-mono font-semibold">
          Seed Spearman &rho;: {stab?.spearman_rho ?? '—'}
        </span>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="bg-slate-50 border border-slate-200 rounded-lg p-3 text-xs text-slate-700">
        {attr?.human_summary || 'Statistical forecast delta summary unavailable.'}
      </div>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
          <div className="text-xs font-semibold text-slate-700 mb-2">Feature Group Contributions (280-D)</div>
          <table className="w-full text-xs text-left border-collapse">
            <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1.5 pr-2">Group</th><th className="py-1.5 pr-2">Dims</th><th className="py-1.5 pr-2">Mean |Delta|</th><th className="py-1.5 pr-2">Share %</th></tr></thead>
            <tbody>
              {groups.map((g) => (
                <tr key={g.group} className="border-b border-slate-100">
                  <td className="py-1.5 pr-2 font-mono font-medium">{g.group}</td>
                  <td className="py-1.5 pr-2 font-mono">{g.dims}</td>
                  <td className="py-1.5 pr-2 font-mono">{g.mean_abs_delta}</td>
                  <td className="py-1.5 pr-2 font-mono">{g.share_pct}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
          <div className="text-xs font-semibold text-slate-700 mb-2">Top Projected Feature Deltas</div>
          <table className="w-full text-xs text-left border-collapse">
            <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1.5 pr-2">Feature</th><th className="py-1.5 pr-2">Current</th><th className="py-1.5 pr-2">Forecast</th><th className="py-1.5 pr-2">Delta</th><th className="py-1.5 pr-2">Share %</th></tr></thead>
            <tbody>
              {top.slice(0, 12).map((f) => (
                <tr key={f.index} className="border-b border-slate-100">
                  <td className="py-1.5 pr-2 font-mono font-medium">{f.feature}</td>
                  <td className="py-1.5 pr-2 font-mono">{f.current}</td>
                  <td className="py-1.5 pr-2 font-mono">{f.forecast}</td>
                  <td className="py-1.5 pr-2 font-mono">{f.delta}</td>
                  <td className="py-1.5 pr-2 font-mono">{f.share_pct}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
