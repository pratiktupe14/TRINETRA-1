import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function UdtCommandCentrePage({ refreshSignal }) {
  const [data, setData] = useState(null);
  const [err, setErr] = useState('');
  const load = useCallback(async () => {
    setErr('');
    try { setData(await apiFetch('/api/v3/digital-twin/overview')); }
    catch (x) { setErr(x?.message || 'Failed to load Digital Twin overview.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);
  const m = data?.metrics || {};
  const q = data?.quality || {};
  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Unified Cybersecurity Digital Twin</h1>
        <p className="text-xs text-slate-500">Phase 9.17 · 11 integrated domains, CoW snapshots, interactive 2D SVG &amp; Canvas 3D projection, 0 host commands</p>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        {[
          ['DT01–DT60 Passed', `${m.passed ?? '-'} / ${m.total_scenarios ?? 60}`],
          ['Domains Integrated', `${q.domain_coverage?.numerator ?? '-'} / ${q.domain_coverage?.denominator ?? 11}`],
          ['Provenance Coverage', `${q.provenance_coverage?.numerator ?? '-'} / ${q.provenance_coverage?.denominator ?? '-'}`],
          ['Observed Coverage', `${q.observed_evidence_coverage?.numerator ?? '-'} / ${q.observed_evidence_coverage?.denominator ?? '-'}`],
          ['SQLite Integrity', data?.db_integrity || '-'],
          ['Packets Generated', String(m.packets_generated ?? 0)],
          ['Host Commands', String(m.host_commands_executed ?? 0)],
          ['3D Renderer', 'CANVAS_3D_PROJ'],
        ].map(([k, v]) => (
          <div key={k} className="bg-white rounded-xl border border-slate-200 p-3 shadow-sm">
            <div className="text-[11px] text-slate-500">{k}</div>
            <div className="text-lg font-semibold font-mono text-slate-900 mt-0.5">{v}</div>
          </div>
        ))}
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm text-xs space-y-1">
        <div className="font-semibold text-slate-800 uppercase">Safety &amp; Renderer Honesty</div>
        <div className="font-mono text-[11px] text-slate-700">SAFE_MODE=true · HOST_DISABLED=true · ACCOUNT_MUTATION_ENABLED=false · 3D={data?.visualization_3d_mode || 'CANVAS_3D_PROJECTION_NO_THREEJS_DEP'}</div>
        <div className="text-slate-600">Domains: {(q.domain_coverage?.domains || []).join(', ')}</div>
      </div>
    </div>
  );
}
