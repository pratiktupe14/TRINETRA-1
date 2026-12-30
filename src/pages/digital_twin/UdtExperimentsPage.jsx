import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function UdtExperimentsPage({ refreshSignal }) {
  const [rows, setRows] = useState([]);
  const [bench, setBench] = useState([]);
  const [cls, setCls] = useState('ALL');
  const [err, setErr] = useState('');
  const load = useCallback(async () => {
    setErr('');
    try {
      const [e, b] = await Promise.all([apiFetch('/api/v3/digital-twin/experiments'), apiFetch('/api/v3/digital-twin/benchmarks')]);
      setRows(e?.items || []); setBench(b?.items || []);
    } catch (x) { setErr(x?.message || 'Failed to load DT01–DT60 experiments.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);
  const shown = cls === 'ALL' ? rows : rows.filter((r) => r.evidence_class === cls);
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">DT01–DT60 Experiments &amp; Scalability Benchmarks</h1>
          <p className="text-xs text-slate-500">Backend graph entity count explicitly separated from rendered UI subset cap</p>
        </div>
        <select aria-label="Filter evidence class" value={cls} onChange={(e) => setCls(e.target.value)} className="text-xs border border-slate-300 rounded-lg px-2.5 py-1.5 bg-white">
          <option value="ALL">All (60)</option><option value="OBSERVED">OBSERVED</option><option value="CONTROLLED_FIXTURE">CONTROLLED_FIXTURE</option><option value="SIMULATED">SIMULATED</option><option value="POLICY_REJECTION">POLICY_REJECTION</option><option value="READ_ONLY">READ_ONLY</option><option value="PREDICTED">PREDICTED</option>
        </select>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      {bench.length > 0 && (
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
          <h2 className="text-xs font-semibold text-slate-700 mb-2 uppercase">Synthetic Graph Scalability Benchmarks</h2>
          <table className="w-full text-xs text-left border-collapse">
            <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">Backend Entities</th><th className="py-1 pr-2">UI Subset Cap</th><th className="py-1 pr-2">Build (ms)</th><th className="py-1 pr-2">BFS Query (ms)</th><th className="py-1 pr-2">RSS (MB)</th></tr></thead>
            <tbody>{bench.map((b) => (<tr key={b.backend_entities} className="border-b border-slate-100"><td className="py-1 pr-2 font-mono font-semibold">{b.backend_entities}</td><td className="py-1 pr-2 font-mono">{b.ui_rendered_subset_cap}</td><td className="py-1 pr-2 font-mono">{b.build_ms}</td><td className="py-1 pr-2 font-mono">{b.query_bfs_ms}</td><td className="py-1 pr-2 font-mono">{b.rss_mb}</td></tr>))}</tbody>
          </table>
        </div>
      )}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">ID</th><th className="py-1 pr-2">Group</th><th className="py-1 pr-2">Evidence</th><th className="py-1 pr-2">Title</th><th className="py-1 pr-2">Status</th></tr></thead>
          <tbody>{shown.map((r) => (<tr key={r.id} className="border-b border-slate-100"><td className="py-1 pr-2 font-mono font-bold">{r.id}</td><td className="py-1 pr-2 font-mono text-[11px]">{r.group}</td><td className="py-1 pr-2 font-mono text-[11px]">{r.evidence_class}</td><td className="py-1 pr-2">{r.title}</td><td className="py-1 pr-2 font-mono font-semibold">{r.status}</td></tr>))}</tbody>
        </table>
      </div>
    </div>
  );
}
