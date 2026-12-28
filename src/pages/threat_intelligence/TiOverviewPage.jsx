import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function TiOverviewPage({ refreshSignal }) {
  const [ti, setTi] = useState(null);
  const [kg, setKg] = useState(null);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const [t, k] = await Promise.all([
        apiFetch('/api/v3/threat-intelligence/overview'),
        apiFetch('/api/v3/knowledge-graph/overview'),
      ]);
      setTi(t);
      setKg(k);
    } catch (e) { setError(e?.message || 'Failed to load threat intelligence overview.'); }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);

  const snap = kg?.active_snapshot;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Threat Intelligence Overview</h1>
          <p className="text-xs text-slate-500">Advisory-only knowledge &amp; graph • SAFE_MODE=True • Auto-block/quarantine/patch OFF</p>
        </div>
        <span className="px-2.5 py-1 rounded-full border border-emerald-200 bg-emerald-50 text-xs font-semibold text-emerald-700">
          Graph: {snap?.snapshot_id || 'NONE'}
        </span>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] text-slate-500 uppercase">KG Entities</div><div className="text-2xl font-semibold mt-1">{(snap?.entity_count ?? 0).toLocaleString()}</div><div className="text-xs text-slate-500 mt-1">Typed &amp; indexed SQLite</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] text-slate-500 uppercase">KG Relationships</div><div className="text-2xl font-semibold mt-1">{(snap?.relationship_count ?? 0).toLocaleString()}</div><div className="text-xs text-slate-500 mt-1">0 dangling internal refs</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] text-slate-500 uppercase">ATT&amp;CK Entities</div><div className="text-2xl font-semibold mt-1">{((ti?.attack_enterprise_entities ?? 0) + (ti?.attack_ics_mobile_entities ?? 0)).toLocaleString()}</div><div className="text-xs text-slate-500 mt-1">Enterprise + ICS + Mobile</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] text-slate-500 uppercase">Malware Metadata</div><div className="text-2xl font-semibold mt-1">{(ti?.malware_metadata_rows ?? 0).toLocaleString()}</div><div className="text-xs text-slate-500 mt-1">Metadata only (no samples)</div></div>
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] text-slate-500 uppercase">D3FEND Entities</div><div className="text-xl font-semibold mt-1">{(ti?.d3fend_entities ?? 0).toLocaleString()}</div><div className="text-xs text-slate-500 mt-1">{(ti?.d3fend_relationship_assertions ?? 0).toLocaleString()} raw assertions</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] text-slate-500 uppercase">CWE / CAPEC</div><div className="text-xl font-semibold mt-1">{(ti?.cwe_weaknesses ?? 0).toLocaleString()} / {(ti?.capec_patterns ?? 0).toLocaleString()}</div><div className="text-xs text-slate-500 mt-1">Weakness &amp; attack patterns</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] text-slate-500 uppercase">NVD 2025 (CVSS/SSVC split)</div><div className="text-xl font-semibold mt-1">{(ti?.nvd_2025_vulns ?? 0).toLocaleString()}</div><div className="text-xs text-slate-500 mt-1">Full annual partition</div></div>
      </div>
    </div>
  );
}
