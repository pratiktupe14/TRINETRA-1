import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { apiFetch } from '../../utils/api';

const EV_COLORS = {
  OBSERVED: '#2563EB',
  DERIVED: '#0F766E',
  PREDICTED: '#7C3AED',
  SIMULATED: '#0891B2',
  HUMAN_REVIEWED: '#16A34A',
  UNKNOWN: '#64748B',
};

export default function UdtTopology2dPage({ refreshSignal }) {
  const [topo, setTopo] = useState({ nodes: [], edges: [] });
  const [sel, setSel] = useState(null);
  const [domain, setDomain] = useState('ALL');
  const [zoom, setZoom] = useState(1);
  const [showTable, setShowTable] = useState(false);
  const [err, setErr] = useState('');

  const load = useCallback(async () => {
    setErr('');
    try { setTopo(await apiFetch('/api/v3/digital-twin/topology')); }
    catch (x) { setErr(x?.message || 'Failed to load 2D topology.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  const nodes = useMemo(() => domain === 'ALL' ? (topo.nodes || []) : (topo.nodes || []).filter((n) => n.domain === domain), [topo, domain]);
  const pos = useMemo(() => {
    const map = {};
    const cx = 420; const cy = 220; const r = 165;
    nodes.forEach((n, i) => {
      const a = (2 * Math.PI * i) / Math.max(1, nodes.length) - Math.PI / 2;
      map[n.entity_id] = { x: cx + r * Math.cos(a), y: cy + r * Math.sin(a) };
    });
    return map;
  }, [nodes]);

  const edges = useMemo(() => (topo.edges || []).filter((e) => pos[e.src_id] && pos[e.dst_id]), [topo, pos]);
  const domains = useMemo(() => Array.from(new Set((topo.nodes || []).map((n) => n.domain))).sort(), [topo]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Interactive 2D Digital Twin Topology</h1>
          <p className="text-xs text-slate-500">Default accessible SVG view · Backend nodes={topo.backend_total_nodes ?? 0} · Rendered={nodes.length} · Cycles={String(Boolean(topo.cycles_detected))}</p>
        </div>
        <div className="flex flex-wrap gap-1.5 items-center">
          <select aria-label="Domain filter" value={domain} onChange={(e) => setDomain(e.target.value)} className="text-xs border border-slate-300 rounded px-2 py-1 bg-white">
            <option value="ALL">All Domains</option>
            {domains.map((d) => (<option key={d} value={d}>{d}</option>))}
          </select>
          <button onClick={() => setZoom((z) => Math.min(2, z + 0.2))} className="text-xs px-2 py-1 rounded border border-slate-300 bg-white">+</button>
          <button onClick={() => setZoom((z) => Math.max(0.6, z - 0.2))} className="text-xs px-2 py-1 rounded border border-slate-300 bg-white">-</button>
          <button onClick={() => setZoom(1)} className="text-xs px-2 py-1 rounded border border-slate-300 bg-white">Fit</button>
          <button onClick={() => setShowTable((t) => !t)} className="text-xs px-2.5 py-1 rounded bg-slate-900 text-white">{showTable ? 'Show Graph' : 'Table View'}</button>
        </div>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      {!showTable ? (
        <div className="grid lg:grid-cols-3 gap-3">
          <div className="lg:col-span-2 bg-white rounded-xl border border-slate-200 p-3 shadow-sm overflow-auto">
            <svg viewBox="0 0 840 440" className="w-full h-[390px]" style={{ transform: `scale(${zoom})`, transformOrigin: 'center center' }} role="img" aria-label="2D Digital Twin Topology">
              {edges.map((e) => {
                const a = pos[e.src_id]; const b = pos[e.dst_id];
                const hi = sel && (sel.entity_id === e.src_id || sel.entity_id === e.dst_id);
                return <line key={e.rel_id} x1={a.x} y1={a.y} x2={b.x} y2={b.y} stroke={hi ? '#0F172A' : '#CBD5E1'} strokeWidth={hi ? 2.2 : 1.3} />;
              })}
              {nodes.map((n) => {
                const p = pos[n.entity_id];
                const col = EV_COLORS[n.evidence_class] || '#64748B';
                const active = sel?.entity_id === n.entity_id;
                return (
                  <g key={n.entity_id} onClick={() => setSel(n)} className="cursor-pointer">
                    <circle cx={p.x} cy={p.y} r={active ? 21 : 17} fill="#FFFFFF" stroke={col} strokeWidth={active ? 3.2 : 2} />
                    <text x={p.x} y={p.y + 4} textAnchor="middle" fontSize="9" fontWeight="700" fill="#0F172A">{n.domain.slice(0, 3).toUpperCase()}</text>
                    <text x={p.x} y={p.y + 30} textAnchor="middle" fontSize="9.5" fill="#334155">{n.display_label.slice(0, 18)}</text>
                  </g>
                );
              })}
            </svg>
          </div>
          <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm text-xs space-y-2">
            <h2 className="font-semibold text-slate-800 uppercase">Entity Inspector</h2>
            {sel ? (
              <div className="font-mono text-[11px] space-y-1">
                <div><strong>ID:</strong> {sel.entity_id}</div>
                <div><strong>Label:</strong> {sel.display_label}</div>
                <div><strong>Domain:</strong> {sel.domain}</div>
                <div><strong>Category:</strong> {sel.category}</div>
                <div><strong>Evidence:</strong> {sel.evidence_class}</div>
                <div><strong>State:</strong> {sel.state}</div>
                <div><strong>Source:</strong> {sel.source_ref}</div>
              </div>
            ) : (
              <div className="text-slate-500">Click any node in the 2D topology to inspect its provenance &amp; evidence class.</div>
            )}
          </div>
        </div>
      ) : (
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
          <table className="w-full text-xs text-left border-collapse">
            <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">ID</th><th className="py-1 pr-2">Label</th><th className="py-1 pr-2">Domain</th><th className="py-1 pr-2">Evidence</th><th className="py-1 pr-2">State</th></tr></thead>
            <tbody>{nodes.map((n) => (<tr key={n.entity_id} className="border-b border-slate-100"><td className="py-1 pr-2 font-mono font-semibold">{n.entity_id}</td><td className="py-1 pr-2">{n.display_label}</td><td className="py-1 pr-2 font-mono">{n.domain}</td><td className="py-1 pr-2 font-mono">{n.evidence_class}</td><td className="py-1 pr-2 font-mono">{n.state}</td></tr>))}</tbody>
          </table>
        </div>
      )}
    </div>
  );
}
