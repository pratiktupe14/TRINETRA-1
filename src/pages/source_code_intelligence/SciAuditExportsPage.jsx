import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function SciAuditExportsPage({ refreshSignal }) {
  const [audit, setAudit] = useState([]);
  const [fmts, setFmts] = useState(null);
  const [err, setErr] = useState('');
  const load = useCallback(async () => {
    setErr('');
    try {
      const [a, f] = await Promise.all([apiFetch('/api/v3/source-code-intelligence/audit'), apiFetch('/api/v3/source-code-intelligence/export-formats')]);
      setAudit(a?.items || []); setFmts(f || null);
    } catch (x) { setErr(x?.message || 'Failed to load audit log.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);
  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">SCI Audit Trail &amp; Specialized Exports</h1>
        <p className="text-xs text-slate-500">Auth-gated exports: 9 standard formats + Markdown report, unified diff, CycloneDX JSON &amp; SPDX JSON</p>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      {fmts && (
        <div className="bg-white rounded-xl border border-slate-200 p-3 shadow-sm text-xs font-mono text-slate-700">
          Specialized: {(fmts.specialized || []).join(', ')} · Standard: {Object.keys(fmts.formats || fmts).filter((k) => k !== 'specialized').join(', ')}
        </div>
      )}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">ID</th><th className="py-1 pr-2">Action</th><th className="py-1 pr-2">Actor</th><th className="py-1 pr-2">Summary</th><th className="py-1 pr-2">Timestamp</th></tr></thead>
          <tbody>{audit.map((a) => (<tr key={a.audit_id} className="border-b border-slate-100"><td className="py-1.5 pr-2 font-mono">{a.audit_id}</td><td className="py-1.5 pr-2 font-mono font-semibold">{a.action_type}</td><td className="py-1.5 pr-2 font-mono">{a.actor}</td><td className="py-1.5 pr-2">{a.summary}</td><td className="py-1.5 pr-2 font-mono text-[11px]">{a.created_at}</td></tr>))}</tbody>
        </table>
      </div>
    </div>
  );
}
