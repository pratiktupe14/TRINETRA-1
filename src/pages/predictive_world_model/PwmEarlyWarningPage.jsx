import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function PwmEarlyWarningPage({ refreshSignal }) {
  const [data, setData] = useState(null);
  const [datasetFilter, setDatasetFilter] = useState('ALL');
  const [err, setErr] = useState('');

  const load = useCallback(async () => {
    setErr('');
    try {
      const qs = datasetFilter !== 'ALL' ? `?dataset_id=${encodeURIComponent(datasetFilter)}` : '';
      const res = await apiFetch(`/api/v3/predictive-world-model/phase9-9e/early-warnings${qs}`);
      setData(res);
    } catch (x) {
      setErr(x?.message || 'Failed to load Phase 9.9E early-warning results.');
    }
  }, [datasetFilter]);

  useEffect(() => { load(); }, [load, refreshSignal]);

  const items = data?.items || [];
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Multi-Horizon Early Warning (Phase 9.9E)</h1>
          <p className="text-xs text-slate-500">
            Step-level &amp; episode-level evaluation • Lead unit: <span className="font-mono">{data?.lead_unit || 'window_step'}</span> • Evidence: <span className="font-mono">{data?.evidence_class || 'PREDICTED'}</span> • Remediation disabled
          </p>
        </div>
        <select
          aria-label="Filter dataset"
          value={datasetFilter}
          onChange={(e) => setDatasetFilter(e.target.value)}
          className="text-xs border border-slate-300 rounded-lg px-2.5 py-1.5 bg-white text-slate-700"
        >
          <option value="ALL">All Evaluated Sessions</option>
          <option value="CIC17_Fri_DDos_UNTOUCHED">Fri-DDos (Untouched)</option>
          <option value="CIC17_Thu_WebAttacks_UNTOUCHED">Thu-WebAttacks (Untouched)</option>
          <option value="CIC17_Wed_PREV_EVAL">Wed (Previously Evaluated)</option>
        </select>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="bg-amber-50 border border-amber-200 rounded-lg p-3 text-xs text-amber-900">
        Honest limitation: Strong ranking on volumetric DDoS (ROC-AUC up to 0.9665 on Fri-DDos), weak near-random ranking on stealthier Thu-WebAttacks (ROC-AUC 0.4145–0.4325). Never converted into wall-clock seconds.
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <div className="text-xs font-semibold text-slate-700 mb-2">Early-Warning Evaluations ({items.length})</div>
        <table className="w-full text-xs text-left border-collapse">
          <thead>
            <tr className="border-b border-slate-200 text-slate-500">
              <th className="py-1.5 pr-2">Dataset</th>
              <th className="py-1.5 pr-2">Model</th>
              <th className="py-1.5 pr-2">ROC-AUC</th>
              <th className="py-1.5 pr-2">PR-AUC</th>
              <th className="py-1.5 pr-2">Precision</th>
              <th className="py-1.5 pr-2">Recall</th>
              <th className="py-1.5 pr-2">F1</th>
              <th className="py-1.5 pr-2">Ep Early</th>
              <th className="py-1.5 pr-2">Missed</th>
              <th className="py-1.5 pr-2">Median Lead (steps)</th>
              <th className="py-1.5 pr-2">Unmatched FP</th>
            </tr>
          </thead>
          <tbody>
            {items.map((r, i) => {
              const sm = r.step_metrics || {};
              const em = r.episode_metrics || {};
              return (
                <tr key={`${r.dataset_id}_${r.model_id}_${i}`} className="border-b border-slate-100">
                  <td className="py-1.5 pr-2 font-mono">{r.dataset_id}</td>
                  <td className="py-1.5 pr-2 font-mono font-medium">{r.model_id}</td>
                  <td className="py-1.5 pr-2 font-mono">{sm.roc_auc ?? '—'}</td>
                  <td className="py-1.5 pr-2 font-mono">{sm.pr_auc ?? '—'}</td>
                  <td className="py-1.5 pr-2 font-mono">{sm.precision ?? '—'}</td>
                  <td className="py-1.5 pr-2 font-mono">{sm.recall ?? '—'}</td>
                  <td className="py-1.5 pr-2 font-mono">{sm.f1 ?? '—'}</td>
                  <td className="py-1.5 pr-2 font-mono">{em.early_warnings_matched ?? 0}/{em.total_episodes ?? 0}</td>
                  <td className="py-1.5 pr-2 font-mono">{em.missed_events ?? 0}</td>
                  <td className="py-1.5 pr-2 font-mono">{em.median_lead_steps ?? '—'}</td>
                  <td className="py-1.5 pr-2 font-mono">{em.unmatched_false_warnings ?? 0}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
