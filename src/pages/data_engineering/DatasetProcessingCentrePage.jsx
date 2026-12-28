import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

function modeTone(m) {
  const v = String(m || '').toUpperCase();
  if (['SAMPLE_PARQUET_READY', 'COMPLETED', 'ALLOWED'].includes(v)) return 'bg-emerald-50 text-emerald-700 border-emerald-200';
  if (['NO_EXECUTION', 'LEGACY_READ_ONLY', 'CANCELLED', 'FAILED'].includes(v)) return 'bg-slate-100 text-slate-600 border-slate-200';
  return 'bg-amber-50 text-amber-800 border-amber-200';
}

export default function DatasetProcessingCentrePage({ refreshSignal }) {
  const [adapters, setAdapters] = useState([]);
  const [jobs, setJobs] = useState([]);
  const [v2Jobs, setV2Jobs] = useState([]);
  const [res, setRes] = useState(null);
  const [domain, setDomain] = useState('');
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const qs = domain ? `?domain=${encodeURIComponent(domain)}` : '';
      const [a, j, j2, r] = await Promise.all([
        apiFetch(`/api/v3/data-engineering/adapters${qs}`),
        apiFetch('/api/v3/data-engineering/jobs'),
        apiFetch('/api/v3/data-engineering/worker/jobs?limit=50'),
        apiFetch('/api/v3/data-engineering/resources'),
      ]);
      setAdapters(a?.items || []);
      setJobs(j?.items || []);
      setV2Jobs(j2?.items || []);
      setRes(r);
    } catch (e) {
      setError(e?.message || 'Failed to load processing centre.');
    }
  }, [domain]);

  useEffect(() => { load(); }, [load, refreshSignal]);

  const domains = ['', 'NETWORK_SECURITY', 'IDENTITY_SECURITY', 'SYSTEM_INTELLIGENCE', 'VULNERABILITY_INTELLIGENCE', 'THREAT_INTELLIGENCE', 'CODE_SECURITY'];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Dataset Processing Centre</h1>
          <p className="text-xs text-slate-500">Resource preflight, {adapters.length} adapters &amp; persistent v2 worker queue • Mutations enforce operator auth (401)</p>
        </div>
        <div className="flex gap-2">
          <span className={`px-2.5 py-1 rounded-full border text-xs font-semibold ${modeTone(res?.status)}`}>Preflight: {res?.status || '—'}</span>
          <select value={domain} onChange={(e) => setDomain(e.target.value)} className="px-2.5 py-1.5 rounded-lg border border-slate-300 bg-white text-xs text-slate-700">
            {domains.map((d) => <option key={d || 'ALL'} value={d}>{d || 'All Domains'}</option>)}
          </select>
        </div>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <div className="px-3 py-2 border-b border-slate-200 text-xs font-semibold text-slate-700">Phase 9.0E Worker Queue v2 ({v2Jobs.length}) &amp; Phase 9.0D Checkpoints ({jobs.length})</div>
        <table className="w-full text-xs">
          <thead><tr className="text-left text-slate-500 border-b border-slate-200 bg-slate-50/60"><th className="py-2 px-3">Job ID</th><th className="py-2 px-3">Adapter</th><th className="py-2 px-3">Status</th><th className="py-2 px-3">Stage / Checkpoint</th><th className="py-2 px-3">Updated</th></tr></thead>
          <tbody>
            {v2Jobs.map((j) => (
              <tr key={j.job_id} className="border-b border-slate-100">
                <td className="py-2 px-3 font-mono text-[11px]">{j.job_id}</td>
                <td className="py-2 px-3">{j.adapter_id}</td>
                <td className="py-2 px-3"><span className={`px-2 py-0.5 rounded-full border text-[10px] font-semibold ${modeTone(j.status)}`}>{j.status}</span></td>
                <td className="py-2 px-3 text-slate-600">{j.stage} ({j.committed_rows} rows)</td>
                <td className="py-2 px-3 text-slate-500">{j.updated_at}</td>
              </tr>
            ))}
            {jobs.map((j) => (
              <tr key={j.job_id} className="border-b border-slate-100 last:border-0">
                <td className="py-2 px-3 font-mono text-[11px] text-slate-900">{j.job_id}</td>
                <td className="py-2 px-3 text-slate-700">{j.adapter_id}</td>
                <td className="py-2 px-3"><span className={`px-2 py-0.5 rounded-full border text-[10px] font-semibold ${modeTone(j.status)}`}>{j.status}</span></td>
                <td className="py-2 px-3 text-slate-700">{j.checkpoint_row} / {j.total_rows}</td>
                <td className="py-2 px-3 text-slate-500">{j.updated_at}</td>
              </tr>
            ))}
            {jobs.length === 0 && v2Jobs.length === 0 && (
              <tr><td colSpan={5} className="py-4 px-3 text-slate-500 text-center">No processing jobs recorded yet.</td></tr>
            )}
          </tbody>
        </table>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <div className="px-3 py-2 border-b border-slate-200 text-xs font-semibold text-slate-700">Registered Adapters ({adapters.length})</div>
        <table className="w-full text-xs">
          <thead><tr className="text-left text-slate-500 border-b border-slate-200 bg-slate-50/60"><th className="py-2 px-3">Adapter ID</th><th className="py-2 px-3">Dataset</th><th className="py-2 px-3">Domain</th><th className="py-2 px-3">Schema</th><th className="py-2 px-3">Format</th><th className="py-2 px-3">Mode</th></tr></thead>
          <tbody>
            {adapters.map((a) => (
              <tr key={a.adapter_id} className="border-b border-slate-100 last:border-0">
                <td className="py-2 px-3 font-mono text-[11px] text-slate-900">{a.adapter_id}</td>
                <td className="py-2 px-3 font-medium text-slate-900">{a.dataset}</td>
                <td className="py-2 px-3 text-slate-600">{a.domain}</td>
                <td className="py-2 px-3 font-mono text-[11px] text-slate-600">{a.schema}</td>
                <td className="py-2 px-3 text-slate-600">{a.format}</td>
                <td className="py-2 px-3"><span className={`px-2 py-0.5 rounded-full border text-[10px] font-semibold ${modeTone(a.mode)}`}>{a.mode}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
