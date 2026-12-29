import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function BdrSourcesReposPage({ refreshSignal }) {
  const [sources, setSources] = useState([]);
  const [repos, setRepos] = useState([]);
  const [name, setName] = useState('ResearchDocsFixture');
  const [stype, setStype] = useState('DOCUMENTS');
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const load = useCallback(async () => {
    setErr('');
    try {
      const [s, r] = await Promise.all([
        apiFetch('/api/v3/backup-recovery/sources'),
        apiFetch('/api/v3/backup-recovery/repositories'),
      ]);
      setSources(s?.items || []);
      setRepos(r?.items || []);
    } catch (x) { setErr(x?.message || 'Failed to load sources/repositories.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  const register = async () => {
    setErr(''); setMsg('');
    try {
      await apiFetch('/api/v3/backup-recovery/sources/register', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name, source_type: stype }) });
      setMsg('Registered approved disposable backup source.');
      await load();
    } catch (x) { setErr(x?.message || 'Registration failed.'); }
  };

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Backup Sources &amp; Storage Repositories</h1>
        <p className="text-xs text-slate-500">Only explicitly registered disposable fixtures are executable; external/cloud/immutable providers remain honestly UNCONFIGURED</p>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      {msg && <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-lg text-xs text-emerald-700">{msg}</div>}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex flex-wrap items-center gap-2">
        <input aria-label="Source fixture name" value={name} onChange={(e) => setName(e.target.value)} className="text-xs border border-slate-300 rounded px-2.5 py-1.5" />
        <select aria-label="Source type" value={stype} onChange={(e) => setStype(e.target.value)} className="text-xs border border-slate-300 rounded px-2.5 py-1.5 bg-white">
          <option>DOCUMENTS</option><option>APPLICATION_CONFIG</option><option>BUILD_ARTIFACTS</option><option>JSON_RECORDS</option><option>CSV_DATASETS</option><option>RESEARCH_METADATA</option>
        </select>
        <button onClick={register} className="text-xs px-3 py-1.5 rounded bg-slate-900 text-white hover:bg-slate-800">Register Disposable Source</button>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <h2 className="text-xs font-semibold text-slate-700 mb-2 uppercase">Registered Sources ({sources.length})</h2>
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">Source ID</th><th className="py-1 pr-2">Type</th><th className="py-1 pr-2">Fixture</th><th className="py-1 pr-2">Env</th><th className="py-1 pr-2">Est. Bytes</th></tr></thead>
          <tbody>{sources.map((s) => (<tr key={s.source_id} className="border-b border-slate-100"><td className="py-1.5 pr-2 font-mono font-semibold">{s.source_id}</td><td className="py-1.5 pr-2 font-mono">{s.source_type}</td><td className="py-1.5 pr-2 font-mono">{s.fixture_id}</td><td className="py-1.5 pr-2">{s.environment_type}</td><td className="py-1.5 pr-2 font-mono">{s.estimated_size}</td></tr>))}</tbody>
        </table>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <h2 className="text-xs font-semibold text-slate-700 mb-2 uppercase">Storage Repositories ({repos.length})</h2>
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">Repo ID</th><th className="py-1 pr-2">Type</th><th className="py-1 pr-2">Status</th><th className="py-1 pr-2">Storage Class</th><th className="py-1 pr-2">Immutability</th><th className="py-1 pr-2">Off-Device</th></tr></thead>
          <tbody>{repos.map((r) => (<tr key={r.repository_id} className="border-b border-slate-100"><td className="py-1.5 pr-2 font-mono font-semibold">{r.repository_id}</td><td className="py-1.5 pr-2 font-mono">{r.repository_type}</td><td className="py-1.5 pr-2 font-mono">{r.provider_status}</td><td className="py-1.5 pr-2 font-mono">{r.storage_classification}</td><td className="py-1.5 pr-2 font-mono">{r.immutability_status}</td><td className="py-1.5 pr-2 font-mono">{String(r.off_device)}</td></tr>))}</tbody>
        </table>
      </div>
    </div>
  );
}
