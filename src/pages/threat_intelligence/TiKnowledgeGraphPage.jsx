import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function TiKnowledgeGraphPage({ refreshSignal }) {
  const [rootId, setRootId] = useState('CWE-79');
  const [depth, setDepth] = useState(1);
  const [graph, setGraph] = useState(null);
  const [selected, setSelected] = useState(null);
  const [error, setError] = useState('');

  const load = useCallback(async (rid, d) => {
    setError('');
    try {
      const r = await apiFetch(`/api/v3/knowledge-graph/neighborhood/${encodeURIComponent(rid)}?max_depth=${d}&max_nodes=24&max_edges=36`);
      setGraph(r);
      const found = (r?.nodes || []).find((n) => n.entity_id === rid) || (r?.nodes || [])[0] || null;
      setSelected(found);
    } catch (e) { setError(e?.message || 'Failed to load graph neighborhood.'); }
  }, []);

  useEffect(() => { load(rootId, depth); }, [refreshSignal]); // eslint-disable-line react-hooks/exhaustive-deps

  const nodes = graph?.nodes || [];
  const edges = graph?.edges || [];
  const pos = {};
  nodes.forEach((n, i) => {
    if (n.entity_id === graph?.root_id) {
      pos[n.entity_id] = { x: 340, y: 170 };
    } else {
      const ang = (2 * Math.PI * i) / Math.max(1, nodes.length);
      pos[n.entity_id] = { x: 340 + 190 * Math.cos(ang), y: 170 + 125 * Math.sin(ang) };
    }
  });

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Security Knowledge Graph</h1>
          <p className="text-xs text-slate-500">Bounded BFS neighborhood (max 24 nodes / 36 edges) • Real SQLite graph data only</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <input value={rootId} onChange={(e) => setRootId(e.target.value)} className="px-2.5 py-1.5 rounded-lg border border-slate-300 bg-white text-xs font-mono" />
          <select value={depth} onChange={(e) => setDepth(Number(e.target.value))} className="px-2 py-1.5 rounded-lg border border-slate-300 bg-white text-xs">
            <option value={1}>Depth 1</option>
            <option value={2}>Depth 2</option>
          </select>
          <button onClick={() => load(rootId, depth)} className="px-3 py-1.5 rounded-lg bg-slate-900 text-white text-xs font-medium">Explore</button>
          <button onClick={() => { setRootId('CWE-79'); setDepth(1); load('CWE-79', 1); }} className="px-2.5 py-1.5 rounded-lg border border-slate-300 bg-white text-xs">Reset</button>
        </div>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-3">
        <div className="lg:col-span-2 bg-white rounded-xl border border-slate-200 p-3 shadow-sm">
          <svg viewBox="0 0 680 340" className="w-full h-[340px] bg-slate-50 rounded-lg">
            {edges.map((e) => {
              const a = pos[e.source_entity_id]; const b = pos[e.target_entity_id];
              if (!a || !b) return null;
              return <line key={e.relationship_id} x1={a.x} y1={a.y} x2={b.x} y2={b.y} stroke="#94a3b8" strokeWidth="1.2" />;
            })}
            {nodes.map((n) => {
              const pt = pos[n.entity_id] || { x: 340, y: 170 };
              const isRoot = n.entity_id === graph?.root_id;
              return (
                <g key={n.entity_id} onClick={() => setSelected(n)} style={{ cursor: 'pointer' }}>
                  <circle cx={pt.x} cy={pt.y} r={isRoot ? 18 : 11} fill={isRoot ? '#1d4ed8' : '#0f172a'} fillOpacity={isRoot ? 0.92 : 0.78} />
                  <text x={pt.x} y={pt.y + (isRoot ? 30 : 22)} textAnchor="middle" fontSize="9" fill="#334155">{String(n.source_id || n.display_name).slice(0, 16)}</text>
                </g>
              );
            })}
          </svg>
          <div className="text-[11px] text-slate-500 mt-2">Nodes: {nodes.length} • Edges: {edges.length} • Truncated: {String(Boolean(graph?.truncated))}</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2">
          <div className="text-xs font-semibold text-slate-900">Selected Entity Evidence</div>
          {selected ? (
            <div className="text-xs space-y-1.5">
              <div><span className="text-slate-500">ID:</span> <span className="font-mono break-all">{selected.entity_id}</span></div>
              <div><span className="text-slate-500">Type:</span> <span className="font-semibold">{selected.entity_type}</span></div>
              <div><span className="text-slate-500">Domain:</span> {selected.domain || '—'}</div>
              <div><span className="text-slate-500">Name:</span> {selected.display_name}</div>
              <div><span className="text-slate-500">Source:</span> {selected.source_namespace}</div>
              <div className="text-slate-600 text-[11px] border-t pt-2">{selected.description || 'No description supplied.'}</div>
              <button onClick={() => { setRootId(selected.entity_id); load(selected.entity_id, 1); }} className="mt-2 px-2.5 py-1 rounded bg-slate-100 border border-slate-300 text-[11px] font-medium">Expand Direct Edges</button>
            </div>
          ) : (
            <div className="text-xs text-slate-500">Click any node to inspect evidence.</div>
          )}
        </div>
      </div>
    </div>
  );
}
