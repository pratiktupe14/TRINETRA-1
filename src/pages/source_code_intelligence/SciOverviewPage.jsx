import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function SciOverviewPage({ refreshSignal }) {
  const [data, setData] = useState(null);
  const [langs, setLangs] = useState([]);
  const [err, setErr] = useState('');
  const load = useCallback(async () => {
    setErr('');
    try {
      const [o, l] = await Promise.all([apiFetch('/api/v3/source-code-intelligence/overview'), apiFetch('/api/v3/source-code-intelligence/languages')]);
      setData(o); setLangs(l?.items || []);
    } catch (x) { setErr(x?.message || 'Failed to load SCI overview.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);
  const m = data?.metrics || {};
  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Source Code Intelligence &amp; Governed Repair</h1>
        <p className="text-xs text-slate-500">Phase 9.14 · 6-language metadata inventory, SBOM, deterministic templates &amp; Guardian fixture repair (TRINETRA self-repo protected)</p>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        {[
          ['SC01–SC40 Passed', `${m.passed ?? '-'} / ${m.total_scenarios ?? 40}`],
          ['Eligible Fixture Repairs', m.eligible_fixture_repairs ?? '-'],
          ['Verified Rollbacks', m.verified_rollbacks ?? '-'],
          ['Policy Rejections', m.policy_rejections_correct ?? '-'],
          ['SQLite Integrity', data?.db_integrity || '-'],
          ['Languages Supported', data?.languages_supported ?? 6],
          ['Deterministic Templates', data?.repair_templates_count ?? 10],
          ['Prod Patching', 'DISABLED'],
        ].map(([k, v]) => (
          <div key={k} className="bg-white rounded-xl border border-slate-200 p-3 shadow-sm">
            <div className="text-[11px] text-slate-500">{k}</div>
            <div className="text-lg font-semibold font-mono text-slate-900 mt-0.5">{v}</div>
          </div>
        ))}
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <h2 className="text-xs font-semibold text-slate-800 uppercase tracking-wide mb-2">Language &amp; Runtime Compatibility Matrix</h2>
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">Language</th><th className="py-1 pr-2">Manifests</th><th className="py-1 pr-2">Lockfiles</th><th className="py-1 pr-2">Parser</th><th className="py-1 pr-2">Runtime Exec</th></tr></thead>
          <tbody>{langs.map((l) => (<tr key={l.language} className="border-b border-slate-100"><td className="py-1.5 pr-2 font-mono font-semibold">{l.language}</td><td className="py-1.5 pr-2 font-mono">{l.manifests.join(', ')}</td><td className="py-1.5 pr-2 font-mono">{l.lockfiles.join(', ')}</td><td className="py-1.5 pr-2 font-mono">{l.parser_status}</td><td className="py-1.5 pr-2 font-mono">{l.runtime_execution}</td></tr>))}</tbody>
        </table>
      </div>
    </div>
  );
}
