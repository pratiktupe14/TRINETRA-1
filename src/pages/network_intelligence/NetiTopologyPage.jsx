import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function NetiTopologyPage({ refreshSignal }) {
  const [topo, setTopo] = useState({ nodes: [], edges: [] });
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try { setTopo(await apiFetch('/api/v3/network-intelligence/topology?limit=60')); }
    catch (e) { setError(e?.message || 'Failed to load topology.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  const nodes = (topo.nodes || []).slice(0, 12);
  const pos = new Map();
  nodes.forEach((n, i) => {
    const angle = (2 * Math.PI * i) / Math.max(1, nodes.length);
    pos.set(n.device_id, { x: 260 + 180 * Math.cos(angle), y: 120 + 88 * Math.sin(angle) });
  });

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Private Communication Topology</h1>
        <p className="text-xs text-slate-500">Pseudonymized communication graph built strictly from passive flow metadata ({(topo.nodes || []).length} nodes, {(topo.edges || []).length} edges)</p>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <svg viewBox="0 0 520 240" className="w-full max-w-2xl h-60 mx-auto">
          {(topo.edges || []).slice(0, 30).map((e) => {
            const a = pos.get(e.src_id); const b = pos.get(e.dst_id);
            if (!a || !b) return null;
            return <line key={e.edge_id} x1={a.x} y1={a.y} x2={b.x} y2={b.y} stroke="#94A3B8" strokeWidth="1.2" opacity="0.65" />;
          })}
          {nodes.map((n) => {
            const p = pos.get(n.device_id);
            return (
              <g key={n.device_id}>
                <circle cx={p.x} cy={p.y} r="10" fill="#2563EB" opacity="0.88" />
                <text x={p.x} y={p.y + 20} textAnchor="middle" fontSize="8" fill="#334155" fontFamily="monospace">{n.device_id.slice(0, 10)}</text>
              </g>
            );
          })}
        </svg>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="min-w-full text-xs text-left">
          <thead className="bg-slate-50 border-b border-slate-200 text-[10px] uppercase text-slate-600">
            <tr><th className="px-3 py-2">Source</th><th className="px-3 py-2">Destination</th><th className="px-3 py-2">Service</th><th className="px-3 py-2">Dataset</th><th className="px-3 py-2">Flows</th><th className="px-3 py-2">Bytes</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {(topo.edges || []).slice(0, 40).map((e) => (
              <tr key={e.edge_id} className="hover:bg-slate-50">
                <td className="px-3 py-2 font-mono">{e.src_id}</td>
                <td className="px-3 py-2 font-mono">{e.dst_id}</td>
                <td className="px-3 py-2 font-mono">{e.service_category}</td>
                <td className="px-3 py-2 font-mono text-[11px]">{e.source_id}</td>
                <td className="px-3 py-2 font-mono">{e.flow_count}</td>
                <td className="px-3 py-2 font-mono">{e.bytes_total}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
