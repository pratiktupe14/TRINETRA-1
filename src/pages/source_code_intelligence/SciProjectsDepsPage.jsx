import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function SciProjectsDepsPage({ refreshSignal }) {
  const [projects, setProjects] = useState([]);
  const [deps, setDeps] = useState([]);
  const [sbom, setSbom] = useState(null);
  const [name, setName] = useState('BenignPyFixture');
  const [lang, setLang] = useState('python');
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const load = useCallback(async () => {
    setErr('');
    try {
      const [p, d] = await Promise.all([apiFetch('/api/v3/source-code-intelligence/projects'), apiFetch('/api/v3/source-code-intelligence/dependencies')]);
      setProjects(p?.items || []); setDeps(d?.items || []);
    } catch (x) { setErr(x?.message || 'Failed to load projects/deps.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  const register = async () => {
    setErr(''); setMsg('');
    try {
      const r = await apiFetch('/api/v3/source-code-intelligence/projects/register', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name, language: lang }) });
      setMsg(`Registered disposable ${lang} fixture ${r?.project?.project_id}`);
      await load();
    } catch (x) { setErr(x?.message || 'Registration failed.'); }
  };

  const viewSbom = async (pid, fmt) => {
    setErr('');
    try { setSbom(await apiFetch(`/api/v3/source-code-intelligence/sbom/${pid}?fmt=${fmt}`)); }
    catch (x) { setErr(x?.message || 'Failed to build SBOM.'); }
  };

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Projects, Dependencies &amp; SBOM Manager</h1>
        <p className="text-xs text-slate-500">Read-only manifests, deterministic deduplication, PURLs, CycloneDX 1.5 &amp; SPDX 2.3 JSON</p>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      {msg && <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-lg text-xs text-emerald-700">{msg}</div>}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex flex-wrap gap-2 items-center">
        <input aria-label="Fixture project name" value={name} onChange={(e) => setName(e.target.value)} className="text-xs border border-slate-300 rounded px-2.5 py-1.5" />
        <select aria-label="Language" value={lang} onChange={(e) => setLang(e.target.value)} className="text-xs border border-slate-300 rounded px-2.5 py-1.5 bg-white">
          <option value="python">python</option><option value="javascript">javascript</option><option value="typescript">typescript</option><option value="java">java</option><option value="c">c</option><option value="cpp">cpp</option>
        </select>
        <button onClick={register} className="text-xs px-3 py-1.5 rounded bg-slate-900 text-white">Register Fixture Project</button>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <h2 className="text-xs font-semibold text-slate-700 mb-2 uppercase">Authorized Projects ({projects.length})</h2>
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">Project ID</th><th className="py-1 pr-2">Name</th><th className="py-1 pr-2">Lang</th><th className="py-1 pr-2">Deps</th><th className="py-1 pr-2">SBOM</th></tr></thead>
          <tbody>{projects.map((p) => (
            <tr key={p.project_id} className="border-b border-slate-100">
              <td className="py-1.5 pr-2 font-mono font-semibold">{p.project_id}</td>
              <td className="py-1.5 pr-2">{p.name}</td>
              <td className="py-1.5 pr-2 font-mono">{p.language}</td>
              <td className="py-1.5 pr-2 font-mono">{p.dependency_count}</td>
              <td className="py-1.5 pr-2 flex gap-1">
                <button onClick={() => viewSbom(p.project_id, 'cyclonedx')} className="px-2 py-0.5 rounded bg-blue-600 text-white text-[11px]">CycloneDX</button>
                <button onClick={() => viewSbom(p.project_id, 'spdx')} className="px-2 py-0.5 rounded bg-slate-700 text-white text-[11px]">SPDX</button>
              </td>
            </tr>
          ))}</tbody>
        </table>
      </div>
      {deps.length > 0 && (
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
          <h2 className="text-xs font-semibold text-slate-700 mb-2 uppercase">Normalized Dependencies ({deps.length})</h2>
          <table className="w-full text-xs text-left border-collapse">
            <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">Ecosystem</th><th className="py-1 pr-2">Package</th><th className="py-1 pr-2">Version</th><th className="py-1 pr-2">Rel</th><th className="py-1 pr-2">PURL</th></tr></thead>
            <tbody>{deps.map((d, i) => (<tr key={i} className="border-b border-slate-100"><td className="py-1 pr-2 font-mono">{d.ecosystem}</td><td className="py-1 pr-2 font-mono font-semibold">{d.name}</td><td className="py-1 pr-2 font-mono">{d.version || 'unpinned'}</td><td className="py-1 pr-2 font-mono">{d.relationship}</td><td className="py-1 pr-2 font-mono text-[11px]">{d.purl}</td></tr>))}</tbody>
          </table>
        </div>
      )}
      {sbom && (
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs font-semibold text-slate-700 mb-1">SBOM Document (schema_valid={String(sbom.schema_valid)})</div>
          <pre className="text-[11px] bg-slate-50 p-3 rounded border border-slate-200 overflow-x-auto max-h-64">{JSON.stringify(sbom.document, null, 2)}</pre>
        </div>
      )}
    </div>
  );
}
