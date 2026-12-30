import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function MlgCommandCentrePage({ refreshSignal }) {
  const [ov, setOv] = useState(null);
  const [recon, setRecon] = useState(null);
  const [err, setErr] = useState('');

  const load = useCallback(async () => {
    setErr('');
    try {
      const [o, r] = await Promise.all([
        apiFetch('/api/v3/model-governance/overview'),
        apiFetch('/api/v3/model-governance/reconciliation-p9171'),
      ]);
      setOv(o);
      setRecon(r);
    } catch (x) { setErr(x?.message || 'Failed to load model governance overview.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  const res = ov?.resources || {};
  const m = ov?.metrics || {};
  const cnts = ov?.db_counts || {};
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">AI Model Governance &amp; Continuous Learning Command Centre</h1>
          <p className="text-xs text-slate-500">Phase 9.17.1 + 9.18 · DB={ov?.db_integrity || '…'} · Champion Ptr={ov?.research_champion_pointer || '…'} · Roles={ov?.canonical_cyberheal_roles ?? 14}</p>
        </div>
        <button onClick={load} className="text-xs px-3 py-1.5 rounded bg-slate-900 text-white">Refresh</button>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] uppercase text-slate-500">Registered Models</div><div className="text-2xl font-bold text-slate-900">{cnts.model_registry ?? 0}</div><div className="text-[11px] text-slate-500">Versions: {cnts.model_versions ?? 0}</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] uppercase text-slate-500">ML01–ML80</div><div className="text-2xl font-bold text-emerald-700">{m.passed ?? 0}/{m.total_experiments ?? 80}</div><div className="text-[11px] text-amber-700">Blocked: {m.blocked_resource ?? 0} · Failed: {m.failed ?? 0}</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] uppercase text-slate-500">Live Resources</div><div className="text-lg font-bold text-slate-900">RAM {res.ram_available_gb ?? 0}G</div><div className="text-[11px] text-slate-500">C: {res.c_free_gb ?? 0}G · D: {res.d_free_gb ?? 0}G</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] uppercase text-slate-500">GPU Full Training</div><div className={`text-lg font-bold ${res.gpu_full_training_eligible ? 'text-emerald-700' : 'text-amber-700'}`}>{res.gpu_full_training_eligible ? 'ELIGIBLE' : 'BLOCKED'}</div><div className="text-[11px] text-slate-500">{res.gpu_block_reason || 'Gates satisfied'}</div></div>
      </div>
      <div className="flex flex-wrap gap-2 text-[11px] font-mono">
        {['SAFE_MODE=True', 'AUTO_RETRAIN_ENABLED=False', 'PRODUCTION_PROMOTION_ENABLED=False', 'HOST_DISABLED', 'RESEARCH_ONLY'].map((b) => (
          <span key={b} className="px-2 py-0.5 rounded bg-emerald-50 border border-emerald-200 text-emerald-800">{b}</span>
        ))}
        <span className="px-2 py-0.5 rounded bg-blue-50 border border-blue-200 text-blue-800">Protected: {ov?.protected_artifacts?.matched ?? 0}/{ov?.protected_artifacts?.total ?? 9}</span>
      </div>
      {recon && (
        <div className="grid lg:grid-cols-2 gap-3">
          <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
            <h2 className="text-xs font-semibold text-slate-800 uppercase mb-2">Phase 9.17.1 — 11-Domain Reconciliation (Read-Only)</h2>
            <table className="w-full text-[11px] text-left border-collapse">
              <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">Domain</th><th className="py-1 pr-2">Source Table</th><th className="py-1 pr-2">Avail Rows</th><th className="py-1 pr-2">UDT Seed</th></tr></thead>
              <tbody>{(recon.domains?.domains || []).map((d) => (<tr key={d.domain} className="border-b border-slate-100"><td className="py-1 pr-2 font-mono font-semibold">{d.domain}</td><td className="py-1 pr-2 font-mono text-slate-600">{d.primary_table}</td><td className="py-1 pr-2 font-mono">{d.available_source_records}</td><td className="py-1 pr-2 font-mono">{d.seed_entities_in_udt}</td></tr>))}</tbody>
            </table>
          </div>
          <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
            <h2 className="text-xs font-semibold text-slate-800 uppercase mb-2">Phase 9.17.1 — Graph Density Benchmarks (p50 / p95)</h2>
            <table className="w-full text-[11px] text-left border-collapse">
              <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">Density</th><th className="py-1 pr-2">Edges</th><th className="py-1 pr-2">Build p50/p95 ms</th><th className="py-1 pr-2">BFS p50/p95 ms</th></tr></thead>
              <tbody>{(recon.density_benchmarks || []).map((b) => (<tr key={b.density} className="border-b border-slate-100"><td className="py-1 pr-2 font-mono font-semibold">{b.density}</td><td className="py-1 pr-2 font-mono">{b.backend_edges}</td><td className="py-1 pr-2 font-mono">{b.build_p50_ms} / {b.build_p95_ms}</td><td className="py-1 pr-2 font-mono">{b.query_p50_ms} / {b.query_p95_ms}</td></tr>))}</tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
