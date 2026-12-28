import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function DatasetIntegrityPage({ refreshSignal }) {
  const [summary, setSummary] = useState(null);
  const [jobs, setJobs] = useState([]);
  const [msg, setMsg] = useState('');
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const [sum, j] = await Promise.all([
        apiFetch('/api/v3/foundation/datasets/summary'),
        apiFetch('/api/v3/foundation/jobs'),
      ]);
      setSummary(sum);
      setJobs(j?.items || []);
    } catch (err) {
      setError(err?.message || 'Failed to load integrity status.');
    }
  }, []);

  useEffect(() => {
    load();
  }, [load, refreshSignal]);

  const startVerify = async () => {
    setMsg('');
    try {
      const job = await apiFetch('/api/v3/foundation/datasets/verify', {
        method: 'POST',
        body: JSON.stringify({ max_files: 10 }),
      });
      setMsg(`Started bounded streaming verification job ${job.job_id}.`);
      setTimeout(load, 800);
    } catch (err) {
      setMsg(err?.message || 'Verification requires operator authorization.');
    }
  };

  const cancelJob = async (jobId) => {
    setMsg('');
    try {
      await apiFetch(`/api/v3/foundation/jobs/${jobId}/cancel`, { method: 'POST' });
      setMsg(`Cancellation requested for ${jobId}.`);
      load();
    } catch (err) {
      setMsg(err?.message || 'Unable to cancel job.');
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Dataset Integrity</h1>
          <p className="text-xs text-slate-500">Bounded streaming SHA-256 checks • Never extracts archives or runs dataset code</p>
        </div>
        <button type="button" onClick={startVerify} className="px-3 py-1.5 rounded-lg bg-blue-600 text-white text-xs font-medium hover:bg-blue-700">
          Run Bounded Check (Auth)
        </button>
      </div>

      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      {msg && <div className="p-3 bg-blue-50 border border-blue-200 rounded-lg text-xs text-blue-800">{msg}</div>}

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] text-slate-500 uppercase">Verified Datasets</div>
          <div className="text-xl font-semibold text-emerald-700 mt-1">{summary?.verified_datasets ?? 0}</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] text-slate-500 uppercase">Missing Datasets</div>
          <div className="text-xl font-semibold text-red-700 mt-1">{summary?.missing_datasets ?? 0}</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] text-slate-500 uppercase">Unconfirmed Downloads</div>
          <div className="text-xl font-semibold text-amber-700 mt-1">{summary?.unconfirmed_downloads ?? 0}</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] text-slate-500 uppercase">Quarantined Web Assets</div>
          <div className="text-xl font-semibold text-slate-700 mt-1">{summary?.quarantined_files ?? 0}</div>
        </div>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
        <div className="flex items-center justify-between mb-2">
          <div className="text-xs font-semibold text-slate-700 uppercase">Verification Jobs</div>
          <button type="button" onClick={load} className="text-xs text-blue-600 hover:underline">Refresh</button>
        </div>
        {jobs.length === 0 ? (
          <div className="text-xs text-slate-500 py-4 text-center">No bounded verification jobs have been run in this session.</div>
        ) : (
          <table className="w-full text-xs">
            <thead>
              <tr className="text-left text-slate-500 border-b border-slate-100">
                <th className="py-2 pr-3">Job ID</th>
                <th className="py-2 pr-3">Type</th>
                <th className="py-2 pr-3">Status</th>
                <th className="py-2 pr-3">Progress</th>
                <th className="py-2">Action</th>
              </tr>
            </thead>
            <tbody>
              {jobs.map((j) => (
                <tr key={j.job_id} className="border-b border-slate-50 last:border-0">
                  <td className="py-2 pr-3 font-mono">{j.job_id}</td>
                  <td className="py-2 pr-3">{j.job_type}</td>
                  <td className="py-2 pr-3 font-semibold">{j.status}</td>
                  <td className="py-2 pr-3 tabular-nums">{j.progress_current}/{j.progress_total}</td>
                  <td className="py-2">
                    {['PENDING', 'RUNNING'].includes(j.status) ? (
                      <button type="button" onClick={() => cancelJob(j.job_id)} className="px-2 py-0.5 rounded border border-red-200 bg-red-50 text-red-700 text-[11px]">Cancel</button>
                    ) : '—'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
