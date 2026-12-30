import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function MlgDataFeaturesPage({ refreshSignal }) {
  const [ds, setDs] = useState([]);
  const [fs, setFs] = useState([]);
  const [err, setErr] = useState('');

  const load = useCallback(async () => {
    setErr('');
    try {
      const [d, f] = await Promise.all([
        apiFetch('/api/v3/model-governance/datasets'),
        apiFetch('/api/v3/model-governance/features'),
      ]);
      setDs(d.items || []); setFs(f.items || []);
    } catch (x) { setErr(x?.message || 'Failed to load datasets & feature schemas.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Dataset Versions &amp; Feature Schema Registry</h1>
        <p className="text-xs text-slate-500">5 distinct feature contracts (no silent zero-padding) · jsonschema Draft-2020-12 active</p>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <h2 className="text-xs font-semibold text-slate-800 uppercase mb-2">Distinct Feature Contracts ({fs.length})</h2>
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">Contract ID</th><th className="py-1 pr-2">Dim</th><th className="py-1 pr-2">DType</th><th className="py-1 pr-2">Domain</th><th className="py-1 pr-2">Missing Policy</th><th className="py-1 pr-2">Fingerprint</th></tr></thead>
          <tbody>{fs.map((f) => (<tr key={f.contract_id} className="border-b border-slate-100"><td className="py-1 pr-2 font-mono font-semibold">{f.contract_id}</td><td className="py-1 pr-2 font-mono">{f.dim}</td><td className="py-1 pr-2 font-mono">{f.dtype}</td><td className="py-1 pr-2">{f.domain}</td><td className="py-1 pr-2 font-mono text-[10px]">{f.missing_policy}</td><td className="py-1 pr-2 font-mono text-[10px]">{String(f.fingerprint_sha256).slice(0, 12)}…</td></tr>))}</tbody>
        </table>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <h2 className="text-xs font-semibold text-slate-800 uppercase mb-2">Immutable Research Dataset Manifests ({ds.length})</h2>
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">Dataset ID</th><th className="py-1 pr-2">Version</th><th className="py-1 pr-2">Schema</th><th className="py-1 pr-2">Rows</th><th className="py-1 pr-2">Privacy</th><th className="py-1 pr-2">Provenance</th></tr></thead>
          <tbody>{ds.map((d) => (<tr key={d.dataset_id} className="border-b border-slate-100"><td className="py-1 pr-2 font-mono font-semibold">{d.dataset_id}</td><td className="py-1 pr-2 font-mono">{d.source_version}</td><td className="py-1 pr-2 font-mono">{d.feature_schema}</td><td className="py-1 pr-2 font-mono">{d.row_count}</td><td className="py-1 pr-2 font-mono text-[10px]">{d.privacy_classification}</td><td className="py-1 pr-2 font-mono text-[10px] text-slate-500">{d.provenance}</td></tr>))}</tbody>
        </table>
      </div>
    </div>
  );
}
