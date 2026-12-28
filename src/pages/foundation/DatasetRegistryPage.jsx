import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch, formatBytes } from '../../utils/api';

function statusBadge(st) {
  const s = String(st || '').toUpperCase();
  if (s === 'VERIFIED' || s === 'AVAILABLE') return 'bg-emerald-50 text-emerald-700 border-emerald-200';
  if (s === 'PARTIALLY_VERIFIED' || s === 'UNCONFIRMED_DOWNLOAD' || s === 'EXTERNAL_REFERENCE') return 'bg-amber-50 text-amber-800 border-amber-200';
  if (s === 'MISSING' || s === 'CORRUPTED') return 'bg-red-50 text-red-700 border-red-200';
  return 'bg-slate-100 text-slate-600 border-slate-200';
}

export default function DatasetRegistryPage({ refreshSignal }) {
  const [summary, setSummary] = useState(null);
  const [data, setData] = useState({ items: [], total: 0, page: 1, total_pages: 1 });
  const [search, setSearch] = useState('');
  const [category, setCategory] = useState('');
  const [status, setStatus] = useState('');
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState(null);
  const [actionMsg, setActionMsg] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const qs = new URLSearchParams({ page: String(page), page_size: '15' });
      if (search.trim()) qs.set('search', search.trim());
      if (category) qs.set('category', category);
      if (status) qs.set('status', status);
      const [sum, list] = await Promise.all([
        apiFetch('/api/v3/foundation/datasets/summary'),
        apiFetch(`/api/v3/foundation/datasets?${qs.toString()}`),
      ]);
      setSummary(sum);
      setData(list);
    } catch (err) {
      setError(err?.message || 'Failed to load dataset registry.');
    } finally {
      setLoading(false);
    }
  }, [page, search, category, status]);

  useEffect(() => {
    load();
  }, [load, refreshSignal]);

  const handleRefreshJob = async () => {
    setActionMsg('');
    try {
      const job = await apiFetch('/api/v3/foundation/datasets/refresh', { method: 'POST' });
      setActionMsg(`Started bounded refresh job ${job.job_id} (${job.status}).`);
      setTimeout(load, 800);
    } catch (err) {
      setActionMsg(err?.message || 'Refresh requires operator authorization.');
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Dataset Registry</h1>
          <p className="text-xs text-slate-500">
            Reconciled read-only registry • Recognized: {summary?.recognized_datasets ?? 0} • Verified: {summary?.verified_datasets ?? 0} • Knowledge Bases: {summary?.knowledge_sources ?? 0}
          </p>
        </div>
        <button type="button" onClick={handleRefreshJob} className="px-3 py-1.5 rounded-lg bg-blue-600 text-white text-xs font-medium hover:bg-blue-700">
          Refresh Registry (Auth)
        </button>
      </div>

      {actionMsg && (
        <div className="px-3 py-2 rounded-lg bg-blue-50 border border-blue-200 text-xs text-blue-800">{actionMsg}</div>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
        <input
          type="text"
          value={search}
          onChange={(e) => { setPage(1); setSearch(e.target.value); }}
          placeholder="Search dataset id, name, notes..."
          className="px-3 py-2 rounded-lg border border-slate-200 bg-white text-xs focus:outline-none focus:ring-2 focus:ring-blue-500/25"
        />
        <select
          value={category}
          onChange={(e) => { setPage(1); setCategory(e.target.value); }}
          className="px-3 py-2 rounded-lg border border-slate-200 bg-white text-xs"
        >
          <option value="">All Categories</option>
          <option value="NETWORK_SECURITY">Network Security</option>
          <option value="IDENTITY_SECURITY">Identity Security</option>
          <option value="SYSTEM_INTELLIGENCE">System Intelligence</option>
          <option value="CODE_SECURITY">Code Security</option>
          <option value="VULNERABILITY_INTELLIGENCE">Vulnerability Intelligence</option>
          <option value="THREAT_INTELLIGENCE">Threat Intelligence</option>
          <option value="DETECTION_RULES">Detection Rules</option>
          <option value="DEFENSIVE_INTERVENTION">Defensive Intervention</option>
          <option value="RECOVERY_OUTCOME">Recovery Outcome</option>
        </select>
        <select
          value={status}
          onChange={(e) => { setPage(1); setStatus(e.target.value); }}
          className="px-3 py-2 rounded-lg border border-slate-200 bg-white text-xs"
        >
          <option value="">All Availability States</option>
          <option value="VERIFIED">VERIFIED</option>
          <option value="PARTIALLY_VERIFIED">PARTIALLY_VERIFIED</option>
          <option value="MISSING">MISSING</option>
          <option value="UNCONFIRMED_DOWNLOAD">UNCONFIRMED_DOWNLOAD</option>
          <option value="EXTERNAL_REFERENCE">EXTERNAL_REFERENCE</option>
          <option value="PLANNED_NOT_GENERATED">PLANNED_NOT_GENERATED</option>
        </select>
      </div>

      {error ? (
        <div className="p-4 bg-red-50 border border-red-200 rounded-xl text-xs text-red-700">{error}</div>
      ) : (
        <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="text-left text-slate-500 border-b border-slate-200 bg-slate-50/60">
                <th className="py-2.5 px-3">Dataset</th>
                <th className="py-2.5 px-3">Category</th>
                <th className="py-2.5 px-3">Class</th>
                <th className="py-2.5 px-3">Size</th>
                <th className="py-2.5 px-3">Status</th>
                <th className="py-2.5 px-3">ML Eligible</th>
              </tr>
            </thead>
            <tbody>
              {loading && data.items.length === 0 ? (
                <tr><td colSpan={6} className="py-6 text-center text-slate-500">Loading datasets...</td></tr>
              ) : data.items.length === 0 ? (
                <tr><td colSpan={6} className="py-6 text-center text-slate-500">No datasets match the selected filters.</td></tr>
              ) : (
                data.items.map((row) => (
                  <tr
                    key={row.dataset_id}
                    onClick={() => setSelected(row)}
                    className="border-b border-slate-100 hover:bg-slate-50 cursor-pointer"
                  >
                    <td className="py-2 px-3">
                      <div className="font-medium text-slate-900">{row.display_name}</div>
                      <div className="text-[11px] text-slate-500 font-mono">{row.dataset_id}</div>
                    </td>
                    <td className="py-2 px-3 text-slate-600">{row.category}</td>
                    <td className="py-2 px-3 text-slate-600">{row.classification}</td>
                    <td className="py-2 px-3 tabular-nums text-slate-600">
                      {row.compressed_size_bytes != null && row.compressed_size_bytes > 0 ? formatBytes(row.compressed_size_bytes) : '—'}
                    </td>
                    <td className="py-2 px-3">
                      <span className={`px-2 py-0.5 rounded-full border text-[10px] font-semibold ${statusBadge(row.availability_status)}`}>
                        {row.availability_status}
                      </span>
                    </td>
                    <td className="py-2 px-3 text-slate-600">{row.training_eligible ? 'YES' : 'NO'}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
          <div className="flex items-center justify-between px-3 py-2 bg-slate-50/50 border-t border-slate-100 text-xs text-slate-600">
            <span>Showing page {data.page} of {data.total_pages} ({data.total} total)</span>
            <div className="flex gap-2">
              <button type="button" disabled={page <= 1} onClick={() => setPage((p) => Math.max(1, p - 1))} className="px-2.5 py-1 rounded border border-slate-200 bg-white disabled:opacity-40">Prev</button>
              <button type="button" disabled={page >= data.total_pages} onClick={() => setPage((p) => p + 1)} className="px-2.5 py-1 rounded border border-slate-200 bg-white disabled:opacity-40">Next</button>
            </div>
          </div>
        </div>
      )}

      {selected && (
        <div className="bg-white rounded-xl border border-blue-200 p-4 shadow-sm space-y-2">
          <div className="flex items-start justify-between gap-2">
            <div>
              <div className="text-sm font-semibold text-slate-900">{selected.display_name}</div>
              <div className="text-xs text-slate-500 font-mono">{selected.relative_path || 'No local path'}</div>
            </div>
            <button type="button" onClick={() => setSelected(null)} className="px-2 py-1 rounded text-xs text-slate-500 hover:bg-slate-100">Close</button>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2 text-xs">
            <div><span className="text-slate-500">Format:</span> {selected.format}</div>
            <div><span className="text-slate-500">License:</span> {selected.license_status}</div>
            <div><span className="text-slate-500">Commercial:</span> {selected.commercial_use_status}</div>
            <div><span className="text-slate-500">Label Quality:</span> {selected.label_quality}</div>
          </div>
          {selected.limitations && (
            <div className="text-xs text-amber-800 bg-amber-50 border border-amber-200 rounded-lg p-2.5">
              <strong>Limitations:</strong> {selected.limitations}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
