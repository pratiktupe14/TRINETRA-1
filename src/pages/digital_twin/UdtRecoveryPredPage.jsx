import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function UdtRecoveryPredPage({ refreshSignal }) {
  const [opts, setOpts] = useState([]);
  const [pred, setPred] = useState(null);
  const [err, setErr] = useState('');
  const load = useCallback(async () => {
    setErr('');
    try {
      const [o, p] = await Promise.all([apiFetch('/api/v3/digital-twin/recovery-options'), apiFetch('/api/v3/digital-twin/prediction-overlay')]);
      setOpts(o?.items || []); setPred(p || null);
    } catch (x) { setErr(x?.message || 'Failed to load recovery options/predictions.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);
  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Recovery Strategy Comparison &amp; Prediction Overlay</h1>
        <p className="text-xs text-slate-500">NO_ACTION baseline explicit; observational forecasting strictly separated from causal intervention claims</p>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <h2 className="text-xs font-semibold text-slate-700 mb-2 uppercase">Defensive Recovery Options</h2>
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">Option</th><th className="py-1 pr-2">Label</th><th className="py-1 pr-2">Reversible</th><th className="py-1 pr-2">Risk</th><th className="py-1 pr-2">Est (s)</th><th className="py-1 pr-2">Evidence</th></tr></thead>
          <tbody>{opts.map((o) => (<tr key={o.option_id} className="border-b border-slate-100"><td className="py-1.5 pr-2 font-mono font-semibold">{o.option_id}</td><td className="py-1.5 pr-2">{o.label}</td><td className="py-1.5 pr-2 font-mono">{o.reversibility}</td><td className="py-1.5 pr-2 font-mono">{o.risk}</td><td className="py-1.5 pr-2 font-mono">{o.estimated_duration_s ?? 'unknown'}</td><td className="py-1.5 pr-2 font-mono">{o.evidence_class}</td></tr>))}</tbody>
        </table>
      </div>
      {pred && (
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm text-xs space-y-1">
          <h2 className="font-semibold text-slate-800 uppercase">Phase 9.9 Predictive World Model Contract (280-D)</h2>
          <div className="font-mono text-[11px]">Status: {pred.status} · Horizons: K={(pred.horizons || []).join(',')} · Causal: {String(Boolean(pred.causal_intervention_prediction))}</div>
          <div className="text-slate-600">{pred.limitations}</div>
        </div>
      )}
    </div>
  );
}
