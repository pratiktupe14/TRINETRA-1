import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Maximize2,
  PlayCircle,
  RefreshCw,
  Server,
  Share2,
  ShieldAlert,
  ZoomIn,
  ZoomOut,
} from 'lucide-react';
import {
  Badge,
  Button,
  Card,
  CardHeader,
  EmptyState,
  ErrorBanner,
  NoticeBanner,
  SeverityBadge,
  StatusBadge,
} from '../components/ui/Primitives';
import { apiFetch, formatBytes, formatTimestamp } from '../utils/api';

const NODE_COLORS = {
  HIGH: { fill: '#fef2f2', stroke: '#dc2626', text: '#991b1b' },
  MEDIUM: { fill: '#fffbeb', stroke: '#d97706', text: '#92400e' },
  MAINTENANCE: { fill: '#eff6ff', stroke: '#2563eb', text: '#1e40af' },
  NORMAL: { fill: '#ffffff', stroke: '#94a3b8', text: '#1e293b' },
};

export default function NetworkTopologyPage({ onNavigate, refreshSignal }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [protocolFilter, setProtocolFilter] = useState('ALL');
  const [ipVersionFilter, setIpVersionFilter] = useState('ALL');
  const [onlyLiveNodes, setOnlyLiveNodes] = useState(false);
  const [showAllLabels, setShowAllLabels] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedNodeId, setSelectedNodeId] = useState(null);
  const [hoveredNodeId, setHoveredNodeId] = useState(null);
  const [selectedEdgeId, setSelectedEdgeId] = useState(null);
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [dragging, setDragging] = useState(null);

  const loadTopology = useCallback(async () => {
    try {
      const res = await apiFetch('/api/v1/dashboard/topology');
      setData(res);
      setError(null);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadTopology();
  }, [loadTopology, refreshSignal]);

  const filteredEdges = useMemo(() => {
    const edges = data?.edges || [];
    if (protocolFilter === 'ALL') return edges;
    return edges.filter((e) => e.protocol === protocolFilter);
  }, [data, protocolFilter]);

  const filteredNodes = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return (data?.nodes || []).filter((n) => {
      if (onlyLiveNodes && !n.observed_in_live_flows) return false;
      const isV6 = String(n.ip || '').includes(':');
      if (ipVersionFilter === 'IPv4' && isV6) return false;
      if (ipVersionFilter === 'IPv6' && !isV6) return false;
      if (!q) return true;
      return (
        String(n.ip || '').toLowerCase().includes(q) ||
        String(n.hostname || '').toLowerCase().includes(q) ||
        String(n.role || '').toLowerCase().includes(q)
      );
    });
  }, [data, onlyLiveNodes, ipVersionFilter, searchQuery]);

  // Deterministic circular/layered layout
  const positionedNodes = useMemo(() => {
    const cx = 420;
    const cy = 230;
    const n = filteredNodes.length;
    return filteredNodes.map((node, idx) => {
      const angle = (2 * Math.PI * idx) / Math.max(n, 1) - Math.PI / 2;
      const radius = n <= 4 ? 120 : n <= 10 ? 175 : 200;
      return {
        ...node,
        x: n === 1 ? cx : cx + Math.cos(angle) * radius * 1.35,
        y: n === 1 ? cy : cy + Math.sin(angle) * radius * 0.9,
      };
    });
  }, [filteredNodes]);

  const nodePosMap = useMemo(() => {
    const m = {};
    positionedNodes.forEach((n) => {
      m[n.id] = n;
    });
    return m;
  }, [positionedNodes]);

  const selectedNode = positionedNodes.find((n) => n.id === selectedNodeId) || null;
  const selectedEdge = filteredEdges.find((e) => e.id === selectedEdgeId) || null;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900 tracking-tight">Network Topology</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Interactive host communication graph constructed from observed flows, AssetContextStore, and incidents.
          </p>
        </div>
        <div className="flex items-center gap-2 flex-wrap">
          <Button variant="secondary" size="sm" onClick={loadTopology}>
            <RefreshCw size={13} /> Refresh
          </Button>
          <Button variant="primary" size="sm" onClick={() => onNavigate('traffic_replay')}>
            <PlayCircle size={13} /> Capture via Replay
          </Button>
        </div>
      </div>

      <ErrorBanner error={error} onRetry={loadTopology} />

      <NoticeBanner tone="amber" title="Passive L3/L4 Observation Disclosure">
        {data?.non_inference_disclosure || 'Displays passively observed endpoints, protocol links, byte/packet volume, and evidence-backed risk only. TRINETRA does not actively scan external hosts or infer physical wiring, device OS, identity, or ownership without explicit asset records.'}
      </NoticeBanner>

      {data && !data.has_live_edges && (
        <NoticeBanner tone="blue" title="Registered Assets Displayed">
          {data.note} Currently showing {positionedNodes.length} known infrastructure/incident hosts without live packet edges.
        </NoticeBanner>
      )}

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
        {/* Interactive Canvas */}
        <Card className="xl:col-span-8" padding="p-0 overflow-hidden">
          <div className="px-4 py-3 border-b border-slate-200 flex flex-wrap items-center justify-between gap-2 bg-white">
            <div className="flex items-center gap-1.5 flex-wrap">
              <span className="text-xs font-medium text-slate-500 mr-1">Protocol:</span>
              {['ALL', 'TCP', 'UDP', 'ICMP'].map((p) => (
                <button
                  key={p}
                  type="button"
                  onClick={() => setProtocolFilter(p)}
                  className={`px-2 py-1 rounded-md text-[11px] font-medium border ${
                    protocolFilter === p
                      ? 'bg-blue-600 text-white border-blue-600'
                      : 'bg-white text-slate-600 border-slate-200 hover:bg-slate-50'
                  }`}
                >
                  {p}
                </button>
              ))}
              <span className="text-xs font-medium text-slate-500 ml-2 mr-1">IP:</span>
              {['ALL', 'IPv4', 'IPv6'].map((v) => (
                <button
                  key={v}
                  type="button"
                  onClick={() => setIpVersionFilter(v)}
                  className={`px-2 py-1 rounded-md text-[11px] font-medium border ${
                    ipVersionFilter === v
                      ? 'bg-indigo-600 text-white border-indigo-600'
                      : 'bg-white text-slate-600 border-slate-200 hover:bg-slate-50'
                  }`}
                >
                  {v}
                </button>
              ))}
              <label className="ml-2 inline-flex items-center gap-1.5 text-xs text-slate-600 cursor-pointer">
                <input
                  type="checkbox"
                  checked={onlyLiveNodes}
                  onChange={(e) => setOnlyLiveNodes(e.target.checked)}
                  className="rounded border-slate-300 text-blue-600 focus:ring-blue-500"
                />
                Live flow peers only
              </label>
              <label className="ml-2 inline-flex items-center gap-1.5 text-xs text-slate-600 cursor-pointer">
                <input
                  type="checkbox"
                  checked={showAllLabels}
                  onChange={(e) => setShowAllLabels(e.target.checked)}
                  className="rounded border-slate-300 text-blue-600 focus:ring-blue-500"
                />
                All labels
              </label>
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search endpoint IP / role..."
                className="ml-2 px-2.5 py-1 text-[11px] rounded-md border border-slate-200 bg-white w-44"
              />
            </div>

            <div className="flex items-center gap-1">
              <Button variant="secondary" size="sm" ariaLabel="Zoom out" onClick={() => setZoom((z) => Math.max(0.5, z - 0.15))}>
                <ZoomOut size={13} />
              </Button>
              <span className="text-[11px] font-mono text-slate-500 px-1.5 tabular-nums">
                {Math.round(zoom * 100)}%
              </span>
              <Button variant="secondary" size="sm" ariaLabel="Zoom in" onClick={() => setZoom((z) => Math.min(2.2, z + 0.15))}>
                <ZoomIn size={13} />
              </Button>
              <Button
                variant="secondary"
                size="sm"
                ariaLabel="Reset view"
                onClick={() => {
                  setZoom(1);
                  setPan({ x: 0, y: 0 });
                }}
              >
                <Maximize2 size={13} />
              </Button>
            </div>
          </div>

          <div
            className="relative h-[470px] bg-slate-50 cursor-grab active:cursor-grabbing select-none overflow-hidden"
            onMouseDown={(e) => setDragging({ startX: e.clientX - pan.x, startY: e.clientY - pan.y })}
            onMouseMove={(e) => {
              if (!dragging) return;
              setPan({ x: e.clientX - dragging.startX, y: e.clientY - dragging.startY });
            }}
            onMouseUp={() => setDragging(null)}
            onMouseLeave={() => setDragging(null)}
          >
            {loading && !data ? (
              <div className="h-full flex items-center justify-center text-xs text-slate-500">
                Loading network topology...
              </div>
            ) : positionedNodes.length === 0 ? (
              <div className="h-full flex items-center justify-center p-6">
                <EmptyState
                  icon={Share2}
                  title="No Matching Topology Nodes"
                  description="Clear the live-flow filter or start a PCAP replay to populate observed host communications."
                />
              </div>
            ) : (
              <svg viewBox="0 0 840 460" className="w-full h-full">
                <defs>
                  <pattern id="topo-grid" width="24" height="24" patternUnits="userSpaceOnUse">
                    <path d="M 24 0 L 0 0 0 24" fill="none" stroke="#e2e8f0" strokeWidth="0.6" />
                  </pattern>
                  <marker
                    id="arrow-blue"
                    viewBox="0 0 10 10"
                    refX="22"
                    refY="5"
                    markerWidth="6"
                    markerHeight="6"
                    orient="auto-start-reverse"
                  >
                    <path d="M 0 1 L 10 5 L 0 9 z" fill="#64748b" />
                  </marker>
                </defs>
                <rect width="840" height="460" fill="url(#topo-grid)" />

                <g transform={`translate(${pan.x}, ${pan.y}) scale(${zoom})`}>
                  {/* Edges */}
                  {filteredEdges.map((edge) => {
                    const src = nodePosMap[edge.source];
                    const dst = nodePosMap[edge.target];
                    if (!src || !dst) return null;
                    const isSel = selectedEdgeId === edge.id;
                    const dx = dst.x - src.x;
                    const dy = dst.y - src.y;
                    const len = Math.hypot(dx, dy) || 1;
                    const nx = -dy / len;
                    const ny = dx / len;
                    const lx = (src.x + dst.x) / 2 + nx * 13;
                    const ly = (src.y + dst.y) / 2 + ny * 13;
                    return (
                      <g
                        key={edge.id}
                        className="cursor-pointer"
                        onClick={(ev) => {
                          ev.stopPropagation();
                          setSelectedEdgeId(edge.id);
                          setSelectedNodeId(null);
                        }}
                      >
                        <line
                          x1={src.x}
                          y1={src.y}
                          x2={dst.x}
                          y2={dst.y}
                          stroke={isSel ? '#2563eb' : '#94a3b8'}
                          strokeOpacity={filteredEdges.length > 35 && !isSel ? 0.45 : 0.9}
                          strokeWidth={isSel ? 3 : Math.min(3, 1.2 + Math.log10(edge.flow_count + 1))}
                          markerEnd="url(#arrow-blue)"
                        />
                        {(filteredEdges.length <= 28 || isSel) && (
                          <text
                            x={lx}
                            y={ly}
                            textAnchor="middle"
                            dominantBaseline="middle"
                            stroke="#ffffff"
                            strokeWidth="3.5"
                            paintOrder="stroke"
                            className="fill-slate-600 text-[9px] font-mono select-none"
                          >
                            {edge.protocol} ({edge.flow_count})
                          </text>
                        )}
                      </g>
                    );
                  })}

                  {/* Nodes */}
                  {positionedNodes.map((node) => {
                    const palette = NODE_COLORS[node.severity] || NODE_COLORS.NORMAL;
                    const isSel = selectedNodeId === node.id;
                    const isHov = hoveredNodeId === node.id;
                    const denseGraph = positionedNodes.length > 24;
                    const showLabel = !denseGraph || showAllLabels || isSel || isHov;
                    const circleR = isSel || isHov ? 20 : denseGraph ? 8 : 20;
                    const shortLabel = String(node.ip).includes(':')
                      ? String(node.ip).split(':').slice(-1)[0].slice(0, 5)
                      : String(node.ip).split('.').slice(-2).join('.');
                    return (
                      <g
                        key={node.id}
                        transform={`translate(${node.x}, ${node.y})`}
                        className="cursor-pointer"
                        onMouseEnter={() => setHoveredNodeId(node.id)}
                        onMouseLeave={() => setHoveredNodeId(null)}
                        onClick={(ev) => {
                          ev.stopPropagation();
                          setSelectedNodeId(node.id);
                          setSelectedEdgeId(null);
                        }}
                      >
                        <title>{`${node.ip} (${node.role}) • ${node.flows_total} flows`}</title>
                        <circle
                          r={circleR}
                          fill={palette.fill}
                          stroke={isSel || isHov ? '#2563eb' : palette.stroke}
                          strokeWidth={isSel || isHov ? 3 : 2}
                        />
                        {!denseGraph && (
                          <text
                            y="3"
                            textAnchor="middle"
                            className="text-[9px] font-semibold font-mono"
                            fill={palette.text}
                          >
                            {shortLabel}
                          </text>
                        )}
                        {showLabel && (
                          <text
                            y={circleR + 13}
                            textAnchor="middle"
                            stroke="#ffffff"
                            strokeWidth="3"
                            paintOrder="stroke"
                            className="fill-slate-800 text-[10px] font-mono font-medium"
                          >
                            {node.ip}
                          </text>
                        )}
                        {node.incident_count > 0 && (
                          <circle cx="15" cy="-15" r="7" fill="#dc2626" stroke="#fff" strokeWidth="1.5" />
                        )}
                      </g>
                    );
                  })}
                </g>
              </svg>
            )}

            {/* Legend */}
            <div className="absolute bottom-3 left-3 bg-white/95 border border-slate-200 rounded-lg px-3 py-1.5 flex items-center gap-3 text-[11px] text-slate-600 shadow-card">
              <span className="flex items-center gap-1"><span className="w-2.5 h-2.5 rounded-full border-2 border-red-600 bg-red-50" /> High Risk</span>
              <span className="flex items-center gap-1"><span className="w-2.5 h-2.5 rounded-full border-2 border-amber-500 bg-amber-50" /> Medium</span>
              <span className="flex items-center gap-1"><span className="w-2.5 h-2.5 rounded-full border-2 border-blue-600 bg-blue-50" /> Maintenance</span>
              <span className="flex items-center gap-1"><span className="w-2.5 h-2.5 rounded-full border-2 border-slate-400 bg-white" /> Normal</span>
            </div>
          </div>
        </Card>

        {/* Inspection Panel */}
        <Card className="xl:col-span-4">
          <CardHeader
            title={selectedNode ? `Host ${selectedNode.ip}` : selectedEdge ? 'Connection Details' : 'Topology Inspector'}
            subtitle={
              selectedNode
                ? selectedNode.hostname
                : selectedEdge
                ? `${selectedEdge.source} → ${selectedEdge.target}`
                : 'Select any host node or edge on the topology canvas'
            }
            icon={selectedNode ? Server : Share2}
          />

          {selectedNode ? (
            <div className="space-y-4 text-xs">
              <div className="flex flex-wrap items-center gap-2">
                <SeverityBadge severity={selectedNode.severity} />
                <Badge tone="neutral">{selectedNode.role}</Badge>
                <Badge tone="blue">Criticality: {selectedNode.criticality}</Badge>
                {selectedNode.ioc_matched && <Badge tone="red">IOC Match</Badge>}
                {selectedNode.in_maintenance && <Badge tone="blue">In Maintenance</Badge>}
              </div>

              <div className="border border-slate-200 rounded-lg divide-y divide-slate-100">
                <div className="px-3 py-2 flex justify-between"><span className="text-slate-500">Risk Score</span><strong className="tabular-nums">{selectedNode.risk_score.toFixed(4)}</strong></div>
                <div className="px-3 py-2 flex justify-between"><span className="text-slate-500">Observed Flows</span><strong className="tabular-nums">{selectedNode.flows_total}</strong></div>
                <div className="px-3 py-2 flex justify-between"><span className="text-slate-500">Observed Volume</span><strong className="tabular-nums">{formatBytes(selectedNode.bytes_total)}</strong></div>
                <div className="px-3 py-2 flex justify-between"><span className="text-slate-500">First Seen</span><span className="font-mono">{formatTimestamp(selectedNode.first_seen_ts)}</span></div>
                <div className="px-3 py-2 flex justify-between"><span className="text-slate-500">Last Seen</span><span className="font-mono">{formatTimestamp(selectedNode.last_seen_ts)}</span></div>
                <div className="px-3 py-2 flex justify-between"><span className="text-slate-500">Related Incidents</span><strong className="tabular-nums">{selectedNode.incident_count}</strong></div>
              </div>

              {selectedNode.incidents?.length > 0 && (
                <div>
                  <div className="font-semibold text-slate-800 mb-1.5 flex items-center gap-1.5">
                    <ShieldAlert size={13} className="text-red-600" /> Associated Incidents
                  </div>
                  <div className="space-y-1.5">
                    {selectedNode.incidents.map((inc) => (
                      <button
                        key={inc.id}
                        type="button"
                        onClick={() => onNavigate('incident_management', { incidentId: inc.id })}
                        className="w-full p-2 rounded-lg border border-slate-200 hover:border-blue-300 hover:bg-blue-50/40 text-left flex items-center justify-between gap-2"
                      >
                        <div className="min-w-0">
                          <div className="font-mono font-semibold text-blue-700">{inc.id}</div>
                          <div className="truncate text-slate-600">{inc.title}</div>
                        </div>
                        <StatusBadge status={inc.status} />
                      </button>
                    ))}
                  </div>
                </div>
              )}

              <div className="flex flex-wrap gap-2 pt-1">
                <Button size="sm" onClick={() => onNavigate('host_intelligence', { hostIp: selectedNode.ip })}>
                  Host Intelligence Profile
                </Button>
                <Button variant="secondary" size="sm" onClick={() => onNavigate('threat_intelligence', { targetIp: selectedNode.ip })}>
                  Correlate 6 Signals
                </Button>
              </div>
            </div>
          ) : selectedEdge ? (
            <div className="space-y-3 text-xs">
              <div className="border border-slate-200 rounded-lg divide-y divide-slate-100">
                <div className="px-3 py-2 flex justify-between"><span className="text-slate-500">Source IP</span><span className="font-mono font-semibold">{selectedEdge.source}</span></div>
                <div className="px-3 py-2 flex justify-between"><span className="text-slate-500">Destination IP</span><span className="font-mono font-semibold">{selectedEdge.target}</span></div>
                <div className="px-3 py-2 flex justify-between"><span className="text-slate-500">Protocol</span><Badge tone="blue">{selectedEdge.protocol}</Badge></div>
                <div className="px-3 py-2 flex justify-between"><span className="text-slate-500">Flows</span><strong className="tabular-nums">{selectedEdge.flow_count}</strong></div>
                <div className="px-3 py-2 flex justify-between"><span className="text-slate-500">Packets</span><strong className="tabular-nums">{selectedEdge.packet_count}</strong></div>
                <div className="px-3 py-2 flex justify-between"><span className="text-slate-500">Bytes</span><strong className="tabular-nums">{formatBytes(selectedEdge.byte_count)}</strong></div>
                <div className="px-3 py-2 flex justify-between"><span className="text-slate-500">First Seen</span><span className="font-mono">{formatTimestamp(selectedEdge.first_seen_ts)}</span></div>
                <div className="px-3 py-2 flex justify-between"><span className="text-slate-500">Last Seen</span><span className="font-mono">{formatTimestamp(selectedEdge.last_seen_ts)}</span></div>
              </div>
              {selectedEdge.ports?.length > 0 && (
                <div>
                  <div className="text-slate-500 mb-1">Observed Destination Ports</div>
                  <div className="flex flex-wrap gap-1">
                    {selectedEdge.ports.map((p) => (
                      <Badge key={p} tone="neutral">:{p}</Badge>
                    ))}
                  </div>
                </div>
              )}
            </div>
          ) : (
            <div className="space-y-2 text-xs text-slate-500">
              <p>Drag canvas to pan, use zoom controls, or click a node/edge to inspect entity details and linked incidents.</p>
              <div className="pt-2 border-t border-slate-100">
                <div className="font-medium text-slate-700 mb-1.5">Hosts Overview ({positionedNodes.length})</div>
                <div className="max-h-64 overflow-y-auto space-y-1">
                  {positionedNodes.map((n) => (
                    <button
                      key={n.id}
                      type="button"
                      onClick={() => setSelectedNodeId(n.id)}
                      className="w-full px-2.5 py-1.5 rounded-lg border border-slate-100 hover:bg-slate-50 flex items-center justify-between text-left"
                    >
                      <span className="font-mono text-slate-800">{n.ip}</span>
                      <SeverityBadge severity={n.severity} />
                    </button>
                  ))}
                </div>
              </div>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
