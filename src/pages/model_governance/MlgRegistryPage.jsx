import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function MlgRegistryPage({ refreshSignal }) {
  const [models, setModels] = useState([]);
  const [q, setQ] = useState('');
  const [grp, setGrp] = useState('ALL');
  const [sel, setSel] = useState(null);
  const [err, setErr] = useState('');

  const load = useCallback(async () => {
    setErr('');
    try { const d = await apiFetch('/api/v3/model-governance/models'); setModels(d.items || []); }
    catch (x) { setErr(x?.message || 'Failed to load model registry.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  const groups = useMemo(() => Array.from(new Set(models.map((m) => m.source_group))).sort(), [models]);
  const rows = useMemo(() => models.filter((m) => (grp === 'ALL' || m.source_group === grp) && (!q.trim() || `${m.model_id} ${m.architecture} ${m.feature_contract}`.toLowerCase().includes(q.toLowerCase()))), [models, grp, q]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Central Model Registry &amp; Version Explorer</h1>
          <p className="text-xs text-slate-500">Showing {rows.length} / {models.length} registered models · Immutable SHA-256 lineage · Binary downloads blocked</p>
        </div>
        <div className="flex gap-2">
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search ID, arch, schema…" className="text-xs border border-slate-300 rounded px-2 py-1 bg-white w-48" />
          <select value={grp} onChange={(e) => setGrp(e.target.value)} className="text-xs border border-slate-300 rounded px-2 py-1 bg-white">
            <option value="ALL">All Groups</option>
            {groups.map((g) => (<option key={g} value={g}>{g}</option>))}
          </select>
        </div>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="grid lg:grid-cols-3 gap-3">
        <div className="lg:col-span-2 bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto max-h-[540px] overflow-y-auto">
          <table className="w-full text-xs text-left border-collapse">
            <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">Model ID</th><th className="py-1 pr-2">Arch</th><th className="py-1 pr-2">Schema</th><th className="py-1 pr-2">Lifecycle</th><th className="py-1 pr-2">Class</th></tr></thead>
            <tbody>{rows.map((m) => (
              <tr key={m.model_id} onClick={() => setSel(m)} className={`border-b border-slate-100 cursor-pointer hover:bg-slate-50 ${sel?.model_id === m.model_id ? 'bg-blue-50' : ''}`}>
                <td className="py-1 pr-2 font-mono font-semibold text-[11px]">{m.model_id}</td>
                <td className="py-1 pr-2 text-[11px]">{m.architecture}</td>
                <td className="py-1 pr-2 font-mono text-[11px]">{m.feature_contract}</td>
                <td className="py-1 pr-2 font-mono text-[10px]">{m.lifecycle}</td>
                <td className="py-1 pr-2 font-mono text-[10px]">{m.deployment_classification}</td>
              </tr>
            ))}</tbody>
          </table>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm text-xs space-y-2">
          <h2 className="font-semibold text-slate-800 uppercase">Model Card Inspector</h2>
          {sel ? (
            <div className="font-mono text-[11px] space-y-1 break-all">
              <div><strong>ID:</strong> {sel.model_id}</div>
              <div><strong>Version:</strong> {sel.model_version}</div>
              <div><strong>Arch:</strong> {sel.architecture}</div>
              <div><strong>Group:</strong> {sel.source_group}</div>
              <div><strong>Task:</strong> {sel.task}</div>
              <div><strong>Contract:</strong> {sel.feature_contract} (in={sel.input_dim ?? 'n/a'})</div>
              <div><strong>Reload:</strong> {sel.reload_status}</div>
              <div><strong>Params:</strong> {sel.param_count ?? 'n/a'}</div>
              <div><strong>Seed:</strong> {sel.random_seed ?? 'n/a'}</div>
              <div><strong>SHA-256:</strong> {sel.artifact_sha256}</div>
              <div><strong>Lifecycle:</strong> {sel.lifecycle}</div>
              <div><strong>Eligibility:</strong> {sel.deployment_classification}</div>
              <div className="pt-2 text-slate-500 font-sans">Intended use: Defensive research &amp; offline evaluation ONLY.</div>
            </div>
          ) : (<div className="text-slate-500">Select any registered model row to inspect its SHA-256 lineage and model card.</div>)}
        </div>
      </div>
    </div>
  );
}
