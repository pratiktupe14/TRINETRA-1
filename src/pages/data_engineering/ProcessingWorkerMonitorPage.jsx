import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

function tone(s) {
  const v = String(s || '').toUpperCase();
  if (['ALLOWED', 'COMPLETED', 'OK'].includes(v)) return 'bg-emerald-50 text-emerald-700 border-emerald-200';
  if (['RESOURCE_BLOCKED', 'PAUSED', 'PAUSE_REQUESTED', 'QUEUED', 'RUNNING'].includes(v)) return 'bg-amber-50 text-amber-800 border-amber-200';
  if (['FAILED', 'CANCELLED'].includes(v)) return 'bg-red-50 text-red-700 border-red-200';
  return 'bg-slate-100 text-slate-600 border-slate-200';
}

export default function ProcessingWorkerMonitorPage({ refreshSignal }) {
  const [status, setStatus] = useState(null);
  const [jobs, setJobs] = useState([]);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const [s, j] = await Promise.all([
        apiFetch('/api/v3/data-engineering/worker/status'),
        apiFetch('/api/v3/data-engineering/worker/jobs?limit=50'),
      ]);
      setStatus(s);
      setJobs(j?.items || []);
    } catch (e) {
      setError(e?.message || 'Failed to load worker monitor.');
    }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);

  const adm = status?.resource_admission;
  const snap = adm?.snapshot || {};
  const states = Object.entries(status?.counts_by_state || {});

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Processing Worker Monitor</h1>
          <p className="text-xs text-slate-500">Single-worker governed executor • Leases, heartbeats, checkpoints &amp; resource admission</p>
        </div>
        <div className="flex gap-2">
          <span className={`px-2.5 py-1 rounded-full border text-xs font-semibold ${tone(adm?.status)}`}>{adm?.status || 'UNKNOWN'}</span>
          <span className="px-2.5 py-1 rounded-full border border-slate-200 bg-slate-50 text-xs font-semibold text-slate-700">SAFE_MODE</span>
        </div>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      {adm?.reasons?.length > 0 && (
        <div className="p-3 bg-amber-50 border border-amber-200 rounded-lg text-xs text-amber-900">
          <span className="font-semibold">Resource Warnings:</span> {adm.reasons.join(' • ')}
        </div>
      )}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] text-slate-500 uppercase">Worker Mode</div>
          <div className="text-sm font-semibold mt-1 text-slate-900">{status?.worker_mode || '—'}</div>
          <div className="text-xs text-slate-500 mt-1">Active job: {status?.active_job?.job_id || 'Idle'}</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] text-slate-500 uppercase">Queue / Blocked</div>
          <div className="text-2xl font-semibold mt-1">{status?.queue_length ?? 0} <span className="text-sm text-amber-700">/ {status?.resource_blocked_count ?? 0}</span></div>
          <div className="text-xs text-slate-500 mt-1">Max concurrency: {snap.max_workers ?? 1}</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] text-slate-500 uppercase">RAM Available</div>
          <div className="text-2xl font-semibold mt-1">{snap.avail_ram_gb ?? '—'} GB</div>
          <div className="text-xs text-slate-500 mt-1">of {snap.total_ram_gb ?? '—'} GB • CPU {snap.cpu_pct ?? '—'}%</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] text-slate-500 uppercase">Storage Free (C / D)</div>
          <div className="text-lg font-semibold mt-1">{snap.c_free_gb ?? '—'} / {snap.d_free_gb ?? '—'} GB</div>
          <div className="text-xs text-slate-500 mt-1">Host: {status?.physical_host_remediation || 'HOST_DISABLED'}</div>
        </div>
      </div>
      {states.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {states.map(([st, cnt]) => (
            <span key={st} className={`px-2.5 py-1 rounded-full border text-xs font-semibold ${tone(st)}`}>{st}: {cnt}</span>
          ))}
        </div>
      )}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <div className="px-3 py-2 border-b border-slate-200 text-xs font-semibold text-slate-700">Persistent Job Queue v2 ({jobs.length})</div>
        <table className="w-full text-xs">
          <thead><tr className="text-left text-slate-500 border-b border-slate-200 bg-slate-50/60"><th className="py-2 px-3">Job ID</th><th className="py-2 px-3">Adapter</th><th className="py-2 px-3">State</th><th className="py-2 px-3">Stage</th><th className="py-2 px-3">Attempts</th><th className="py-2 px-3">Rows</th><th className="py-2 px-3">Reason</th></tr></thead>
          <tbody>
            {jobs.length === 0 ? (
              <tr><td colSpan={7} className="py-4 px-3 text-slate-500 text-center">No v2 background jobs queued yet. Use operator-authenticated POST /api/v3/data-engineering/worker/jobs.</td></tr>
            ) : jobs.map((j) => (
              <tr key={j.job_id} className="border-b border-slate-100 last:border-0">
                <td className="py-2 px-3 font-mono text-[11px]">{j.job_id}</td>
                <td className="py-2 px-3">{j.adapter_id}</td>
                <td className="py-2 px-3"><span className={`px-2 py-0.5 rounded-full border text-[10px] font-semibold ${tone(j.status)}`}>{j.status}</span></td>
                <td className="py-2 px-3 text-slate-600">{j.stage}</td>
                <td className="py-2 px-3">{j.attempts}/{j.max_attempts}</td>
                <td className="py-2 px-3">{j.committed_rows}</td>
                <td className="py-2 px-3 text-slate-500">{j.failure_reason || '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
