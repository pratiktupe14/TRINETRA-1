import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function SciPatchStudioPage({ refreshSignal }) {
  const [projects, setProjects] = useState([]);
  const [plans, setPlans] = useState([]);
  const [projectId, setProjectId] = useState('');
  const [tplId, setTplId] = useState('TPL_NULL_HANDLING');
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const load = useCallback(async () => {
    setErr('');
    try {
      const [p, pl] = await Promise.all([apiFetch('/api/v3/source-code-intelligence/projects'), apiFetch('/api/v3/source-code-intelligence/repair-plans')]);
      const pi = p?.items || [];
      setProjects(pi);
      if (!projectId && pi.length > 0) setProjectId(pi[0].project_id);
      setPlans(pl?.items || []);
    } catch (x) { setErr(x?.message || 'Failed to load patch studio.'); }
  }, [projectId]);
  useEffect(() => { load(); }, [load, refreshSignal]);

  const propose = async () => {
    if (!projectId) { setErr('Register a fixture project first.'); return; }
    setErr(''); setMsg('');
    try {
      const r = await apiFetch('/api/v3/source-code-intelligence/repair-plans/propose', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ project_id: projectId, template_id: tplId }) });
      setMsg(`Proposed repair plan ${r?.plan_id} (ai_generated=false, awaiting Guardian review)`);
      await load();
    } catch (x) { setErr(x?.message || 'Proposal failed.'); }
  };

  const latest = plans[0];
  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Repair Plan Builder &amp; Patch Comparison Studio</h1>
        <p className="text-xs text-slate-500">Escaped side-by-side &amp; unified diff preview; zero code execution from preview; local draft only (no auto PRs)</p>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      {msg && <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-lg text-xs text-emerald-700">{msg}</div>}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex flex-wrap gap-2 items-center">
        <select aria-label="Select fixture project" value={projectId} onChange={(e) => setProjectId(e.target.value)} className="text-xs border border-slate-300 rounded px-2.5 py-1.5 bg-white">
          {projects.length === 0 && <option value="">No project registered</option>}
          {projects.map((p) => (<option key={p.project_id} value={p.project_id}>{p.project_id} ({p.name})</option>))}
        </select>
        <select aria-label="Template" value={tplId} onChange={(e) => setTplId(e.target.value)} className="text-xs border border-slate-300 rounded px-2.5 py-1.5 bg-white">
          <option value="TPL_NULL_HANDLING">TPL_NULL_HANDLING</option><option value="TPL_DEP_VERSION_UPDATE">TPL_DEP_VERSION_UPDATE</option><option value="TPL_RESOURCE_CLEANUP">TPL_RESOURCE_CLEANUP</option><option value="TPL_ERROR_HANDLING">TPL_ERROR_HANDLING</option><option value="TPL_INPUT_VALIDATION">TPL_INPUT_VALIDATION</option>
        </select>
        <button onClick={propose} className="text-xs px-3 py-1.5 rounded bg-slate-900 text-white">Generate Repair Proposal</button>
      </div>
      {latest?.preview && (
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2">
          <div className="flex flex-wrap justify-between text-xs">
            <span className="font-mono font-semibold">{latest.plan_id} · {latest.preview.file}</span>
            <span className="font-mono text-slate-600">+{latest.preview.added_lines} / -{latest.preview.removed_lines} · hash={latest.plan_hash?.slice(0, 12)}</span>
          </div>
          <pre className="text-[11px] bg-slate-50 p-3 rounded border border-slate-200 overflow-x-auto">{latest.preview.unified_diff_raw}</pre>
        </div>
      )}
    </div>
  );
}
