import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function PwmUncertaintyPage({ refreshSignal }) {
  const [data, setData] = useState(null);
  const [err, setErr] = useState('');

  const load = useCallback(async () => {
    setErr('');
    try {
      const res = await apiFetch('/api/v3/predictive-world-model/phase9-9e/uncertainty');
      setData(res);
    } catch (x) {
      setErr(x?.message || 'Failed to load uncertainty and calibration data.');
    }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);

  const intervals = data?.prediction_intervals_fri_ddos_k1 || {};
  const cal = data?.calibration_fri_ddos_k10 || {};
  const ci = data?.block_bootstrap_ci_fri_ddos_k1 || {};
  const psi = data?.distribution_shift_psi || {};
  const rob = data?.robustness || {};

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Uncertainty, Calibration &amp; Shift (Phase 9.9E)</h1>
          <p className="text-xs text-slate-500">Split conformal prediction intervals (80/90/95%), warning probability calibration, block bootstrap MAE CIs, PSI drift &amp; 20% missingness check</p>
        </div>
        <span className="px-2.5 py-1 rounded-full border border-amber-200 bg-amber-50 text-amber-800 text-xs font-mono font-semibold">
          Warning ECE: {cal?.ece ?? '—'} (Uncalibrated)
        </span>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] uppercase text-slate-500">Warning Brier (Fri K=10)</div>
          <div className="text-2xl font-semibold font-mono mt-1">{cal?.brier_score ?? '—'}</div>
          <div className="text-xs text-slate-500 mt-1">n={cal?.n_samples ?? 0}</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] uppercase text-slate-500">Warning ECE (Fri K=10)</div>
          <div className="text-2xl font-semibold font-mono mt-1 text-amber-700">{cal?.ece ?? '—'}</div>
          <div className="text-xs text-slate-500 mt-1">Calibration required</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] uppercase text-slate-500">Clean LSTM K=1 MAE</div>
          <div className="text-2xl font-semibold font-mono mt-1">{rob?.clean_lstm_k1_mae ?? '—'}</div>
          <div className="text-xs text-slate-500 mt-1">Fri-DDos untouched</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] uppercase text-slate-500">20% Missingness MAE</div>
          <div className="text-2xl font-semibold font-mono mt-1">{rob?.missing20_lstm_k1_mae ?? '—'}</div>
          <div className="text-xs text-slate-500 mt-1">Finite: {String(rob?.missing20_finite ?? false)}</div>
        </div>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <div className="text-xs font-semibold text-slate-700 mb-2">Conformal Prediction Intervals (Fri-DDos K=1)</div>
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1.5 pr-2">Model</th><th className="py-1.5 pr-2">Nominal</th><th className="py-1.5 pr-2">Empirical</th><th className="py-1.5 pr-2">Gap</th><th className="py-1.5 pr-2">Half-Width</th><th className="py-1.5 pr-2">Full-Width</th><th className="py-1.5 pr-2">n_eval</th></tr></thead>
          <tbody>
            {Object.entries(intervals).flatMap(([model, rows]) =>
              (rows || []).map((r, i) => (
                <tr key={`${model}_${i}`} className="border-b border-slate-100">
                  <td className="py-1.5 pr-2 font-mono font-medium">{model}</td>
                  <td className="py-1.5 pr-2 font-mono">{(r.nominal_coverage * 100).toFixed(0)}%</td>
                  <td className="py-1.5 pr-2 font-mono">{(r.empirical_coverage * 100).toFixed(2)}%</td>
                  <td className="py-1.5 pr-2 font-mono">{r.coverage_gap}</td>
                  <td className="py-1.5 pr-2 font-mono">{r.interval_half_width}</td>
                  <td className="py-1.5 pr-2 font-mono">{r.interval_full_width}</td>
                  <td className="py-1.5 pr-2 font-mono">{r.n_eval}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
          <div className="text-xs font-semibold text-slate-700 mb-2">Block Bootstrap MAE 95% CIs (Fri-DDos K=1)</div>
          <table className="w-full text-xs text-left border-collapse">
            <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1.5 pr-2">Model</th><th className="py-1.5 pr-2">Mean MAE</th><th className="py-1.5 pr-2">CI95 Low</th><th className="py-1.5 pr-2">CI95 High</th><th className="py-1.5 pr-2">Block</th></tr></thead>
            <tbody>
              {Object.entries(ci).map(([m, v]) => (
                <tr key={m} className="border-b border-slate-100">
                  <td className="py-1.5 pr-2 font-mono font-medium">{m}</td>
                  <td className="py-1.5 pr-2 font-mono">{v.mean}</td>
                  <td className="py-1.5 pr-2 font-mono">{v.ci95_low}</td>
                  <td className="py-1.5 pr-2 font-mono">{v.ci95_high}</td>
                  <td className="py-1.5 pr-2 font-mono">{v.block_len}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
          <div className="text-xs font-semibold text-slate-700 mb-2">Distribution Shift PSI (Active Cols = 221)</div>
          <table className="w-full text-xs text-left border-collapse">
            <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1.5 pr-2">Comparison</th><th className="py-1.5 pr-2">Mean PSI</th><th className="py-1.5 pr-2">Max PSI</th><th className="py-1.5 pr-2">Cols &ge; 0.25</th><th className="py-1.5 pr-2">Status</th></tr></thead>
            <tbody>
              {Object.entries(psi).map(([k, v]) => (
                <tr key={k} className="border-b border-slate-100">
                  <td className="py-1.5 pr-2 font-mono font-medium">{k}</td>
                  <td className="py-1.5 pr-2 font-mono">{v.mean_psi}</td>
                  <td className="py-1.5 pr-2 font-mono">{v.max_psi}</td>
                  <td className="py-1.5 pr-2 font-mono">{v.cols_significant_shift_gte_025}</td>
                  <td className="py-1.5 pr-2 font-mono">{v.shift_status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
