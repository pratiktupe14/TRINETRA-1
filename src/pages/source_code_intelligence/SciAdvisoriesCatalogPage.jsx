import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function SciAdvisoriesCatalogPage({ refreshSignal }) {
  const [advs, setAdvs] = useState([]);
  const [tpls, setTpls] = useState([]);
  const [err, setErr] = useState('');
  const load = useCallback(async () => {
    setErr('');
    try {
      const [a, t] = await Promise.all([apiFetch('/api/v3/source-code-intelligence/advisories'), apiFetch('/api/v3/source-code-intelligence/repair-catalog')]);
      setAdvs(a?.items || []); setTpls(t?.items || []);
    } catch (x) { setErr(x?.message || 'Failed to load advisories/catalog.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);
  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Advisory Evidence &amp; Deterministic Repair Catalog</h1>
        <p className="text-xs text-slate-500">Severity, exploitation likelihood &amp; urgency separated; missing fixed versions never fabricated; 0 fake AI repairs</p>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <h2 className="text-xs font-semibold text-slate-700 mb-2 uppercase">Normalized Advisory Evidence ({advs.length})</h2>
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">ID</th><th className="py-1 pr-2">Package</th><th className="py-1 pr-2">Severity</th><th className="py-1 pr-2">Exploitability</th><th className="py-1 pr-2">Fixed Ver</th><th className="py-1 pr-2">Urgency</th></tr></thead>
          <tbody>{advs.map((a) => (<tr key={a.advisory_id} className="border-b border-slate-100"><td className="py-1.5 pr-2 font-mono font-semibold">{a.advisory_id}</td><td className="py-1.5 pr-2 font-mono">{a.ecosystem}/{a.package_name}</td><td className="py-1.5 pr-2 font-mono">{a.severity_band}</td><td className="py-1.5 pr-2 font-mono">{a.exploitability_band}</td><td className="py-1.5 pr-2 font-mono">{a.fixed_version || 'NONE_VERIFIED'}</td><td className="py-1.5 pr-2 font-mono">{a.remediation_urgency}</td></tr>))}</tbody>
        </table>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <h2 className="text-xs font-semibold text-slate-700 mb-2 uppercase">Reviewed Deterministic Repair Templates ({tpls.length})</h2>
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">Template ID</th><th className="py-1 pr-2">Category</th><th className="py-1 pr-2">Title</th><th className="py-1 pr-2">Lang</th><th className="py-1 pr-2">AI Gen</th></tr></thead>
          <tbody>{tpls.map((t) => (<tr key={t.template_id} className="border-b border-slate-100"><td className="py-1.5 pr-2 font-mono font-semibold">{t.template_id}</td><td className="py-1.5 pr-2 font-mono">{t.category}</td><td className="py-1.5 pr-2">{t.title}</td><td className="py-1.5 pr-2 font-mono">{t.supported_language}</td><td className="py-1.5 pr-2 font-mono">{String(t.ai_generated)}</td></tr>))}</tbody>
        </table>
      </div>
    </div>
  );
}
