import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function MlgLearningFedPage({ refreshSignal }) {
  const [res, setRes] = useState(null);
  const [props, setProps] = useState([]);
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const load = useCallback(async () => {
    setErr('');
    try {
      const [r, p] = await Promise.all([
        apiFetch('/api/v3/model-governance/results'),
        apiFetch('/api/v3/model-governance/proposals'),
      ]);
      setRes(r); setProps(p.items || []);
    } catch (x) { setErr(x?.message || 'Failed to load learning & federated data.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  const createProp = async () => {
    setErr(''); setMsg('');
    try {
      const d = await apiFetch('/api/v3/model-governance/proposals/create', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ target_model_id: 'p99bc_b6_ridge_residual_k1_cic17', dataset_id: 'cic17_280d_wed', feature_contract: 'network_state_280d', trigger_reason: 'DATA_DRIFT_REVIEW' }),
      });
      setMsg(`Proposal ${d.proposal_id}: ${d.status} (auto_started=${d.auto_started})`);
      load();
    } catch (x) { setErr(x?.message || 'Proposal creation failed.'); }
  };

  const inc = res?.incremental || {};
  const fed = res?.federated || [];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Continuous Learning, Incremental &amp; Federated Simulation</h1>
          <p className="text-xs text-slate-500">AUTO_RETRAIN_ENABLED=False · LOCAL_FEDERATED_RESEARCH_SIMULATION (no DP/network claims)</p>
        </div>
        <button onClick={createProp} className="text-xs px-3 py-1.5 rounded bg-slate-900 text-white">Create Governed Proposal</button>
      </div>
      {msg && <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-lg text-xs text-emerald-800">{msg}</div>}
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="grid lg:grid-cols-2 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm text-xs space-y-1.5">
          <h2 className="font-semibold text-slate-800 uppercase">Offline Incremental Learning ({inc.algorithm || 'SGD'})</h2>
          <div className="font-mono text-[11px]">Evidence: {inc.evidence_class} · Batches: {inc.batches} · Checkpoint batch: {inc.checkpoint_batch}</div>
          <div className="font-mono text-[11px]">Pre-update MAEs: {(inc.predict_before_update_maes || []).join(', ')}</div>
          <div className="font-mono text-[11px]">Task-1 Retention MAEs: {(inc.task1_retention_maes || []).join(', ')}</div>
          <div className="font-mono text-[11px]">Frozen Task-1 MAE: {inc.frozen_baseline_task1_mae} · Forgetting delta: {inc.forgetting_delta_mae}</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm text-xs">
          <h2 className="font-semibold text-slate-800 uppercase mb-2">Training Proposals ({props.length})</h2>
          <div className="space-y-1 max-h-40 overflow-y-auto font-mono text-[11px]">
            {props.length === 0 ? <div className="text-slate-500 font-sans">No proposals submitted yet.</div> : props.map((p) => (
              <div key={p.proposal_id} className="border-b border-slate-100 py-1">{p.proposal_id} · {p.status} · auto={String(p.auto_started)}</div>
            ))}
          </div>
        </div>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <h2 className="text-xs font-semibold text-slate-800 uppercase mb-2">Local Federated Averaging Simulation (3 / 5 / 10 Clients)</h2>
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">Clients</th><th className="py-1 pr-2">Rounds</th><th className="py-1 pr-2">Dropouts</th><th className="py-1 pr-2">Centralized MAE</th><th className="py-1 pr-2">FedAvg MAE</th><th className="py-1 pr-2">Local Mean MAE</th><th className="py-1 pr-2">Comm Bytes Est</th><th className="py-1 pr-2">DP Claimed</th></tr></thead>
          <tbody>{fed.map((f) => (<tr key={f.clients} className="border-b border-slate-100 font-mono"><td className="py-1 pr-2 font-semibold">{f.clients}</td><td className="py-1 pr-2">{f.rounds}</td><td className="py-1 pr-2">{f.simulated_dropouts}</td><td className="py-1 pr-2">{f.centralized_mae}</td><td className="py-1 pr-2">{f.fedavg_mae}</td><td className="py-1 pr-2">{f.mean_local_mae}</td><td className="py-1 pr-2">{f.comm_volume_bytes_est}</td><td className="py-1 pr-2">{String(f.differential_privacy)}</td></tr>))}</tbody>
        </table>
      </div>
    </div>
  );
}
