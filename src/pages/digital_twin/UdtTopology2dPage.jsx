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

function wrapLabel(text, maxChars = 22) {
  const words = String(text || '').split(/\s+/);
  const lines = [];
  let cur = '';
  for (const w of words) {
    if (!cur) cur = w;
    else if ((cur + ' ' + w).length <= maxChars) cur += ' ' + w;
    else { lines.push(cur); cur = w; }
  }
  if (cur) lines.push(cur);
  return lines.slice(0, 2);
}

export default function UdtTopology2dPage({ refreshSignal }) {
  const [topo, setTopo] = useState({ nodes: [], edges: [] });
  const [sel, setSel] = useState(null);
  const [domain, setDomain] = useState('ALL');
  const [search, setSearch] = useState('');
  const [clusterByDomain, setClusterByDomain] = useState(false);
  const [visibleLimit, setVisibleLimit] = useState(200);
  const [zoom, setZoom] = useState(1);
  const [showTable, setShowTable] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const [err, setErr] = useState('');

  const load = useCallback(async () => {
    setErr('');
    try { setTopo(await apiFetch('/api/v3/digital-twin/topology')); }
    catch (x) { setErr(x?.message || 'Failed to load 2D topology.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  const filteredNodes = useMemo(() => {
    const q = search.trim().toLowerCase();
    return (topo.nodes || []).filter((n) => {
      if (domain !== 'ALL' && n.domain !== domain) return false;
      if (q && !(`${n.entity_id} ${n.display_label} ${n.domain} ${n.source_ref}`).toLowerCase().includes(q)) return false;
      return true;
    });
  }, [topo, domain, search]);

  const nodes = useMemo(() => filteredNodes.slice(0, visibleLimit), [filteredNodes, visibleLimit]);

  const pos = useMemo(() => {
    const map = {};
    const cx = 480;
    const cy = 270;
    const rx = 250;
    const ry = 175;
    if (clusterByDomain) {
      const groups = {};
      nodes.forEach((n) => { (groups[n.domain] = groups[n.domain] || []).push(n); });
      const dKeys = Object.keys(groups).sort();
      dKeys.forEach((dk, gi) => {
        const ga = (2 * Math.PI * gi) / Math.max(1, dKeys.length) - Math.PI / 2;
        const gcx = cx + (rx - 40) * Math.cos(ga);
        const gcy = cy + (ry - 25) * Math.sin(ga);
        const members = groups[dk];
        members.forEach((n, mi) => {
          const offset = members.length === 1 ? 0 : (mi - (members.length - 1) / 2) * 56;
          map[n.entity_id] = { x: gcx + offset * Math.sin(ga), y: gcy - offset * Math.cos(ga), angle: ga };
        });
      });
    } else {
      nodes.forEach((n, i) => {
        const a = (2 * Math.PI * i) / Math.max(1, nodes.length) - Math.PI / 2;
        map[n.entity_id] = { x: cx + rx * Math.cos(a), y: cy + ry * Math.sin(a), angle: a };
      });
    }
    return map;
  }, [nodes, clusterByDomain]);

  const edges = useMemo(() => (topo.edges || []).filter((e) => pos[e.src_id] && pos[e.dst_id]), [topo, pos]);
  const domains = useMemo(() => Array.from(new Set((topo.nodes || []).map((n) => n.domain))).sort(), [topo]);

  const focusNode = useCallback((n) => {
    setSel(n);
    setExpanded(false);
  }, []);

  const handleNodeKey = (e, n, idx) => {
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      focusNode(n);
    } else if (e.key === 'ArrowRight' || e.key === 'ArrowDown') {
      e.preventDefault();
      focusNode(nodes[(idx + 1) % nodes.length]);
    } else if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') {
      e.preventDefault();
      focusNode(nodes[(idx - 1 + nodes.length) % nodes.length]);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Interactive 2D Digital Twin Topology</h1>
          <p className="text-xs text-slate-500">
            Accessible SVG view (default) · Backend entities={topo.backend_total_nodes ?? 0} · Filtered={filteredNodes.length} · Visible={nodes.length} · Cycles={String(Boolean(topo.cycles_detected))}
          </p>
        </div>
        <div className="flex flex-wrap gap-1.5 items-center">
          <input
            aria-label="Search entities"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search ID, label, domain…"
            className="text-xs border border-slate-300 rounded px-2 py-1 bg-white w-44"
          />
          <select aria-label="Domain filter" value={domain} onChange={(e) => setDomain(e.target.value)} className="text-xs border border-slate-300 rounded px-2 py-1 bg-white">
            <option value="ALL">All Domains</option>
            {domains.map((d) => (<option key={d} value={d}>{d}</option>))}
          </select>
          <button
            onClick={() => setClusterByDomain((c) => !c)}
            className={`text-xs px-2 py-1 rounded border ${clusterByDomain ? 'bg-blue-600 text-white border-blue-600' : 'border-slate-300 bg-white text-slate-700'}`}
          >
            {clusterByDomain ? 'Clustered' : 'Radial'}
          </button>
          <button
            onClick={() => setVisibleLimit((v) => (v >= 200 ? 8 : Math.min(200, v + 50)))}
            className="text-xs px-2 py-1 rounded border border-slate-300 bg-white"
            title="Progressive node expansion"
          >
            Cap: {visibleLimit}
          </button>
          <button onClick={() => setZoom((z) => Math.min(2, z + 0.2))} aria-label="Zoom in" className="text-xs px-2 py-1 rounded border border-slate-300 bg-white">+</button>
          <button onClick={() => setZoom((z) => Math.max(0.6, z - 0.2))} aria-label="Zoom out" className="text-xs px-2 py-1 rounded border border-slate-300 bg-white">-</button>
          <button onClick={() => setZoom(1)} className="text-xs px-2 py-1 rounded border border-slate-300 bg-white">Fit</button>
          <button onClick={() => setShowTable((t) => !t)} className="text-xs px-2.5 py-1 rounded bg-slate-900 text-white">{showTable ? 'Show Graph' : 'Table View'}</button>
        </div>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      {!showTable ? (
        <div className="grid lg:grid-cols-3 gap-3">
          <div className="lg:col-span-2 bg-white rounded-xl border border-slate-200 p-3 shadow-sm overflow-auto">
            <svg viewBox="0 0 960 540" className="w-full h-[440px]" style={{ transform: `scale(${zoom})`, transformOrigin: 'center center' }} role="img" aria-label="2D Digital Twin Topology">
              {edges.map((e) => {
                const a = pos[e.src_id]; const b = pos[e.dst_id];
                const hi = sel && (sel.entity_id === e.src_id || sel.entity_id === e.dst_id);
                return (
                  <line key={e.rel_id} x1={a.x} y1={a.y} x2={b.x} y2={b.y} stroke={hi ? '#0F172A' : '#CBD5E1'} strokeWidth={hi ? 2.2 : 1.3}>
                    <title>{`${e.src_id} —[${e.rel_type}]→ ${e.dst_id} (${e.evidence_class})`}</title>
                  </line>
                );
              })}
              {nodes.map((n, idx) => {
                const p = pos[n.entity_id];
                const col = EV_COLORS[n.evidence_class] || '#64748B';
                const active = sel?.entity_id === n.entity_id;
                const cosA = Math.cos(p.angle);
                const sinA = Math.sin(p.angle);
                const anchor = cosA > 0.25 ? 'start' : cosA < -0.25 ? 'end' : 'middle';
                const lx = p.x + cosA * 30;
                const ly = p.y + sinA * 29 + (Math.abs(cosA) <= 0.25 ? (sinA >= 0 ? 10 : -8) : 0);
                const lines = wrapLabel(n.display_label, 24);
                return (
                  <g
                    key={n.entity_id}
                    tabIndex={0}
                    role="button"
                    aria-label={`${n.display_label} (${n.domain}, ${n.evidence_class})`}
                    onClick={() => focusNode(n)}
                    onKeyDown={(e) => handleNodeKey(e, n, idx)}
                    className="cursor-pointer focus:outline-none"
                  >
                    <title>{`${n.display_label}\nID: ${n.entity_id}\nDomain: ${n.domain}\nEvidence: ${n.evidence_class}\nState: ${n.state}`}</title>
                    <circle cx={p.x} cy={p.y} r={active ? 22 : 18} fill={active ? '#EFF6FF' : '#FFFFFF'} stroke={col} strokeWidth={active ? 3.2 : 2} />
                    <text x={p.x} y={p.y + 4} textAnchor="middle" fontSize="9" fontWeight="700" fill="#0F172A">{n.domain.slice(0, 3).toUpperCase()}</text>
                    <text x={lx} y={ly} textAnchor={anchor} fontSize="10" fontWeight={active ? '700' : '500'} fill="#1E293B">
                      {lines.map((ln, li) => (
                        <tspan key={li} x={lx} dy={li === 0 ? 0 : 12}>{ln}</tspan>
                      ))}
                    </text>
                  </g>
                );
              })}
            </svg>
            <div className="flex flex-wrap gap-3 text-[11px] text-slate-500 pt-2 border-t border-slate-100">
              {Object.entries(EV_COLORS).map(([k, v]) => (
                <span key={k} className="flex items-center gap-1"><span className="inline-block w-2.5 h-2.5 rounded-full border-2 bg-white" style={{ borderColor: v }} />{k}</span>
              ))}
              <span className="ml-auto">Tip: Tab + Enter or Arrow keys navigate nodes</span>
            </div>
          </div>
          <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm text-xs space-y-2">
            <div className="flex items-center justify-between">
              <h2 className="font-semibold text-slate-800 uppercase">Entity Inspector</h2>
              {sel && (
                <button onClick={() => setExpanded((v) => !v)} className="text-[11px] text-blue-600 hover:underline">
                  {expanded ? 'Collapse' : 'Expand details'}
                </button>
              )}
            </div>
            {sel ? (
              <div className="font-mono text-[11px] space-y-1.5 break-all">
                <div><strong>ID:</strong> {sel.entity_id}</div>
                <div><strong>Label:</strong> {sel.display_label}</div>
                <div><strong>Domain:</strong> {sel.domain}</div>
                <div><strong>Category:</strong> {sel.category}</div>
                <div><strong>Evidence:</strong> {sel.evidence_class}</div>
                <div><strong>State:</strong> {sel.state}</div>
                <div><strong>Source:</strong> {sel.source_ref}</div>
                {sel.confidence_note && <div className="p-2 bg-amber-50 border border-amber-200 rounded text-amber-800 font-sans"><strong>Note:</strong> {sel.confidence_note}</div>}
                {expanded && (
                  <div className="pt-2 border-t border-slate-200 space-y-1">
                    <div><strong>Tenant:</strong> {sel.tenant_namespace}</div>
                    <div><strong>Namespace:</strong> {sel.source_namespace}</div>
                    <div><strong>Attributes:</strong> <pre className="bg-slate-50 p-2 rounded overflow-auto max-h-40">{JSON.stringify(sel.attributes || {}, null, 2)}</pre></div>
                  </div>
                )}
              </div>
            ) : (
              <div className="text-slate-500">Click or focus any node in the 2D topology to inspect its provenance, confidence note &amp; evidence class.</div>
            )}
          </div>
        </div>
      ) : (
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
          <table className="w-full text-xs text-left border-collapse">
            <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">ID</th><th className="py-1 pr-2">Label</th><th className="py-1 pr-2">Domain</th><th className="py-1 pr-2">Evidence</th><th className="py-1 pr-2">State</th><th className="py-1 pr-2">Source</th></tr></thead>
            <tbody>{nodes.map((n) => (<tr key={n.entity_id} onClick={() => { focusNode(n); setShowTable(false); }} className="border-b border-slate-100 hover:bg-slate-50 cursor-pointer"><td className="py-1 pr-2 font-mono font-semibold">{n.entity_id}</td><td className="py-1 pr-2">{n.display_label}</td><td className="py-1 pr-2 font-mono">{n.domain}</td><td className="py-1 pr-2 font-mono">{n.evidence_class}</td><td className="py-1 pr-2 font-mono">{n.state}</td><td className="py-1 pr-2 font-mono text-slate-500">{n.source_ref}</td></tr>))}</tbody>
          </table>
        </div>
      )}
    </div>
  );
}
