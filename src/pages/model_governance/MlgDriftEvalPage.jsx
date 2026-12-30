import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function MlgDriftEvalPage({ refreshSignal }) {
  const [res, setRes] = useState(null);
  const [p181, setP181] = useState(null);
  const [err, setErr] = useState('');

  const load = useCallback(async () => {
    setErr('');
    try {
      const [r, x181] = await Promise.all([
        apiFetch('/api/v3/model-governance/results'),
        apiFetch('/api/v3/model-governance/phase9-18-1'),
      ]);
      setRes(r);
      setP181(x181);
    }
    catch (x) { setErr(x?.message || 'Failed to load evaluation & drift results.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  const cal = res?.calibration || {};
  const hist = res?.historical_p99 || {};
  const rev = hist?.reconciled_classifications || {};
  const ridgeRows = hist?.ridge_aligned || [];
  const drifts = (res?.scenarios || []).filter((s) => s.group === 'DRIFT');

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Drift Monitoring, Calibration &amp; Historical P9.9 Evaluation</h1>
        <p className="text-xs text-slate-500">Partition status: <strong>{hist?.partition_status || 'HISTORICAL_PREVIOUSLY_EXAMINED'}</strong> · Calibrators fit_on_test={String(Boolean(cal.fit_on_test))}</p>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="grid lg:grid-cols-2 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <h2 className="text-xs font-semibold text-slate-800 uppercase mb-2">Calibration Experiment (Strict Split Isolation)</h2>
          <table className="w-full text-xs text-left border-collapse">
            <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">Method</th><th className="py-1 pr-2">Brier</th><th className="py-1 pr-2">ECE</th></tr></thead>
            <tbody>
              <tr className="border-b border-slate-100"><td className="py-1 pr-2 font-mono">Raw (uncalibrated)</td><td className="py-1 pr-2 font-mono">{cal.raw?.brier ?? '—'}</td><td className="py-1 pr-2 font-mono">{cal.raw?.ece ?? '—'}</td></tr>
              <tr className="border-b border-slate-100"><td className="py-1 pr-2 font-mono font-semibold text-emerald-700">Logistic (Platt)</td><td className="py-1 pr-2 font-mono">{cal.logistic_platt?.brier ?? '—'}</td><td className="py-1 pr-2 font-mono">{cal.logistic_platt?.ece ?? '—'}</td></tr>
              <tr className="border-b border-slate-100"><td className="py-1 pr-2 font-mono">Isotonic</td><td className="py-1 pr-2 font-mono">{cal.isotonic?.brier ?? '—'}</td><td className="py-1 pr-2 font-mono">{cal.isotonic?.ece ?? '—'}</td></tr>
            </tbody>
          </table>
          {cal.conformal?.status === 'EVALUATED' && (
            <div className="mt-2 text-[11px] font-mono text-slate-600">
              Conformal: target={cal.conformal.target_coverage} · empirical={cal.conformal.empirical_coverage} · width={cal.conformal.interval_half_width}
            </div>
          )}
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <h2 className="text-xs font-semibold text-slate-800 uppercase mb-2">Historical Phase 9.9 Warning Calibration &amp; Ridge</h2>
          <div className="text-xs font-mono mb-2 text-amber-800 bg-amber-50 border border-amber-200 rounded p-2">
            Fri-DDoS K=10 warning ECE={hist.warning_calibration_fri_ddos_k10?.ece ?? '—'} · Brier={hist.warning_calibration_fri_ddos_k10?.brier ?? '—'} (n={hist.warning_calibration_fri_ddos_k10?.n_samples ?? '—'})
          </div>
          <table className="w-full text-[11px] text-left border-collapse">
            <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">Horizon</th><th className="py-1 pr-2">Ridge MAE</th><th className="py-1 pr-2">Persist MAE</th><th className="py-1 pr-2">Skill %</th></tr></thead>
            <tbody>{ridgeRows.map((r, i) => (<tr key={i} className="border-b border-slate-100"><td className="py-1 pr-2 font-mono">K={r.horizon}</td><td className="py-1 pr-2 font-mono">{r.mae}</td><td className="py-1 pr-2 font-mono">{r.persistence_mae}</td><td className="py-1 pr-2 font-mono">{r.improvement_pct}%</td></tr>))}</tbody>
          </table>
        </div>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <h2 className="text-xs font-semibold text-slate-800 uppercase mb-2">Statistical Drift Scenarios (ML21–ML25)</h2>
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">ID</th><th className="py-1 pr-2">Title</th><th className="py-1 pr-2">Outcome</th><th className="py-1 pr-2">Status</th></tr></thead>
          <tbody>{drifts.map((d) => (<tr key={d.id} className="border-b border-slate-100"><td className="py-1 pr-2 font-mono font-semibold">{d.id}</td><td className="py-1 pr-2">{d.title}</td><td className="py-1 pr-2 font-mono">{d.actual}</td><td className="py-1 pr-2 font-mono text-emerald-700">{d.status}</td></tr>))}</tbody>
        </table>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm text-[11px] font-mono space-y-1">
        <div className="font-sans font-semibold text-xs text-slate-800 uppercase mb-1">Reconciled Phase 9.9E.1 Classifications</div>
        {Object.entries(rev).map(([k, v]) => (<div key={k}><strong>{k}:</strong> {String(v)}</div>))}
      </div>
      {p181?.manifest?.phase && (
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2">
          <h2 className="text-xs font-semibold text-slate-800 uppercase">Phase 9.18.1 — Scientific Validation &amp; Publication Pack</h2>
          <div className="flex flex-wrap gap-2 text-[11px] font-mono">
            <span className="px-2 py-0.5 rounded bg-blue-50 border border-blue-200 text-blue-800">Protocol SHA: {String(p181.manifest.protocol_sha256 || '').slice(0, 12)}</span>
            <span className="px-2 py-0.5 rounded bg-emerald-50 border border-emerald-200 text-emerald-800">RV01–RV60: {JSON.stringify(p181.rv_counts || {})}</span>
            <span className="px-2 py-0.5 rounded bg-slate-50 border border-slate-200 text-slate-800">Figures: {p181.manifest.figures_generated ?? 0} generated / {p181.manifest.figures_not_generated ?? 0} NOT_GENERATED</span>
            <span className="px-2 py-0.5 rounded bg-amber-50 border border-amber-200 text-amber-900">Ridge roundtrip: {p181.manifest.ridge_reload_audit?.joblib_roundtrip_max_abs_diff ?? '—'} (f32/f64={p181.manifest.ridge_reload_audit?.float32_vs_float64_max_abs_diff?.toExponential?.(2) ?? '—'})</span>
          </div>
          <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-1.5 text-[11px] font-mono max-h-40 overflow-y-auto">
            {(p181.figures || []).map((f) => (
              <div key={f.id} className={`px-2 py-1 rounded border ${f.status === 'GENERATED' ? 'bg-emerald-50/50 border-emerald-200 text-emerald-900' : 'bg-slate-50 border-slate-200 text-slate-600'}`}>
                <strong>{f.status}</strong> · {f.id}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
