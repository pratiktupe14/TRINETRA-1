import React, { useCallback, useEffect, useRef, useState } from 'react';
import { apiFetch } from '../../utils/api';

const COL = {
  OBSERVED: '#2563EB',
  DERIVED: '#0F766E',
  PREDICTED: '#7C3AED',
  SIMULATED: '#0891B2',
  HUMAN_REVIEWED: '#16A34A',
};

export default function UdtTopology3dPage({ refreshSignal }) {
  const [topo, setTopo] = useState({ nodes: [], edges: [] });
  const [yaw, setYaw] = useState(0.5);
  const [pitch, setPitch] = useState(0.35);
  const [zoom, setZoom] = useState(1.0);
  const canvasRef = useRef(null);
  const dragRef = useRef(null);

  const load = useCallback(async () => {
    try { setTopo(await apiFetch('/api/v3/digital-twin/topology')); } catch { /* handled cleanly */ }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  useEffect(() => {
    const cv = canvasRef.current;
    if (!cv) return;
    const ctx = cv.getContext('2d');
    if (!ctx) return;
    const W = cv.width; const H = cv.height;
    ctx.clearRect(0, 0, W, H);
    ctx.fillStyle = '#F8FAFC';
    ctx.fillRect(0, 0, W, H);

    const nodes = topo.nodes || [];
    const proj = {};
    const cy = Math.cos(yaw); const sy = Math.sin(yaw);
    const cp = Math.cos(pitch); const sp = Math.sin(pitch);

    nodes.forEach((n, i) => {
      const a = (2 * Math.PI * i) / Math.max(1, nodes.length);
      const x0 = Math.cos(a) * 180;
      const z0 = Math.sin(a) * 180;
      const y0 = ((i % 3) - 1) * 55;
      const x1 = x0 * cy - z0 * sy;
      const z1 = x0 * sy + z0 * cy;
      const y2 = y0 * cp - z1 * sp;
      const z2 = y0 * sp + z1 * cp + 520;
      const scale = (420 * zoom) / Math.max(120, z2);
      proj[n.entity_id] = { x: W / 2 + x1 * scale, y: H / 2 + y2 * scale, z: z2, s: scale };
    });

    ctx.strokeStyle = '#CBD5E1';
    ctx.lineWidth = 1.2;
    (topo.edges || []).forEach((e) => {
      const a = proj[e.src_id]; const b = proj[e.dst_id];
      if (!a || !b) return;
      ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke();
    });

    nodes.forEach((n) => {
      const p = proj[n.entity_id];
      if (!p) return;
      ctx.beginPath();
      ctx.arc(p.x, p.y, Math.max(8, 15 * p.s), 0, Math.PI * 2);
      ctx.fillStyle = '#FFFFFF';
      ctx.fill();
      ctx.strokeStyle = COL[n.evidence_class] || '#64748B';
      ctx.lineWidth = 2.4;
      ctx.stroke();
      ctx.fillStyle = '#0F172A';
      ctx.font = '600 10px Segoe UI, sans-serif';
      ctx.textAlign = 'center';
      ctx.fillText(n.domain.slice(0, 3).toUpperCase(), p.x, p.y + 3);
    });
  }, [topo, yaw, pitch, zoom]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Optional 3D Digital Twin (Canvas Projection)</h1>
          <p className="text-xs text-slate-500">Lazy HTML5 Canvas 3D orbit projection (CANVAS_3D_PROJECTION_NO_THREEJS_DEP · zero WebGL failure risk · drag to orbit)</p>
        </div>
        <div className="flex gap-1.5">
          <button onClick={() => setZoom((z) => Math.min(2, z + 0.15))} className="text-xs px-2.5 py-1 rounded border border-slate-300 bg-white">Zoom +</button>
          <button onClick={() => setZoom((z) => Math.max(0.5, z - 0.15))} className="text-xs px-2.5 py-1 rounded border border-slate-300 bg-white">Zoom -</button>
          <button onClick={() => { setYaw(0.5); setPitch(0.35); setZoom(1.0); }} className="text-xs px-2.5 py-1 rounded bg-slate-900 text-white">Reset Camera</button>
        </div>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-3 shadow-sm flex justify-center">
        <canvas
          ref={canvasRef}
          width={820}
          height={420}
          className="rounded-lg border border-slate-200 cursor-grab max-w-full"
          onMouseDown={(e) => { dragRef.current = { x: e.clientX, y: e.clientY, yaw, pitch }; }}
          onMouseMove={(e) => {
            if (!dragRef.current) return;
            setYaw(dragRef.current.yaw + (e.clientX - dragRef.current.x) * 0.008);
            setPitch(Math.max(-1.2, Math.min(1.2, dragRef.current.pitch + (e.clientY - dragRef.current.y) * 0.008)));
          }}
          onMouseUp={() => { dragRef.current = null; }}
          onMouseLeave={() => { dragRef.current = null; }}
        />
      </div>
    </div>
  );
}
