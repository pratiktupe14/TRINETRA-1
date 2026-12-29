import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function AiiDeepLearningLabPage({ refreshSignal }) {
  const [jobs, setJobs] = useState([]);
  const [catalog, setCatalog] = useState([]);
  const [error, setError] = useState('');
  const load = useCallback(async () => {
    setError('');
    try {
      const [jRes, cRes] = await Promise.all([
        apiFetch('/api/v3/anomaly-intelligence/training/jobs?limit=50'),
        apiFetch('/api/v3/anomaly-intelligence/neural-catalog'),
      ]);
      setJobs(jRes?.items || []);
      setCatalog(cRes?.items || []);
    } catch (e) {
      setError(e?.message || 'Failed to load deep learning jobs.');
    }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Deep Learning Research Lab</h1>
        <p className="text-xs text-slate-500">M5–M10 real PyTorch CPU-trained checkpoints • Multi-seed validated • RTX 3050 GPU training gate enforced (BLOCKED_RESOURCE when C:&lt;15GB or RAM&lt;4GB)</p>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <div className="text-xs font-semibold text-slate-700 mb-2">Architecture Catalog ({catalog.length})</div>
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1.5 pr-3">Architecture</th><th className="py-1.5 pr-3">Family</th><th className="py-1.5 pr-3">Input</th><th className="py-1.5 pr-3">Causality</th></tr></thead>
          <tbody>
            {catalog.map((c) => (
              <tr key={c.model_id} className="border-b border-slate-100"><td className="py-1.5 pr-3 font-mono font-medium">{c.model_id}</td><td className="py-1.5 pr-3">{c.family}</td><td className="py-1.5 pr-3">{c.input_type}</td><td className="py-1.5 pr-3">{c.causal}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <div className="text-xs font-semibold text-slate-700 mb-2">Real Training Jobs ({jobs.length})</div>
        {jobs.length === 0 ? (
          <div className="text-xs text-slate-500">No completed neural training jobs recorded yet.</div>
        ) : (
          <table className="w-full text-xs text-left border-collapse">
            <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1.5 pr-2">Model</th><th className="py-1.5 pr-2">Seed</th><th className="py-1.5 pr-2">Device</th><th className="py-1.5 pr-2">Epochs</th><th className="py-1.5 pr-2">Best Val Loss</th><th className="py-1.5 pr-2">dW L2</th><th className="py-1.5 pr-2">ROC-AUC</th><th className="py-1.5 pr-2">SHA-256</th></tr></thead>
            <tbody>
              {jobs.map((j) => {
                const det = j.details || {};
                const roc = det?.eval_cic17_wed_test?.roc_auc;
                return (
                  <tr key={j.job_id} className="border-b border-slate-100">
                    <td className="py-1.5 pr-2 font-mono font-medium">{j.arch}</td>
                    <td className="py-1.5 pr-2">{j.seed}</td>
                    <td className="py-1.5 pr-2"><span className="px-1.5 py-0.5 rounded bg-slate-100 font-mono">{j.device_used}</span></td>
                    <td className="py-1.5 pr-2">{j.epochs_completed} (best {j.best_epoch})</td>
                    <td className="py-1.5 pr-2 font-mono">{j.best_val_loss ?? '—'}</td>
                    <td className="py-1.5 pr-2 font-mono">{Number(j.param_delta_l2 || 0).toFixed(4)}</td>
                    <td className="py-1.5 pr-2 font-mono">{roc ?? '—'}</td>
                    <td className="py-1.5 pr-2 font-mono text-slate-500">{(j.checkpoint_sha256 || '').slice(0, 12)}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
