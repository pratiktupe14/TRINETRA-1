import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function ControlledExecVerificationPage({ refreshSignal }) {
  const [wfs, setWfs] = useState([]);
  useEffect(() => { apiFetch('/api/v1/cyberheal-v2/workflows').then((r) => setWfs(r?.items || [])).catch(() => {}); }, [refreshSignal]);
  return (
    <div className="space-y-4">
      <h1 className="text-lg font-semibold text-slate-900">Controlled Execution &amp; Verification</h1>
      <p className="text-xs text-slate-500">Idempotent fixture workflow runs ({wfs.length}) • Zero physical-host mutations</p>
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-600 uppercase"><tr><th className="px-3 py-2">Workflow ID</th><th className="px-3 py-2">Scenario</th><th className="px-3 py-2">Final State</th><th className="px-3 py-2">Host Modified</th></tr></thead>
          <tbody className="divide-y divide-slate-100">
            {wfs.map((w) => (
              <tr key={w.workflow_id}><td className="px-3 py-2 font-mono">{w.workflow_id}</td><td className="px-3 py-2 font-mono">{w.scenario_id}</td><td className="px-3 py-2 font-medium">{w.final_state}</td><td className="px-3 py-2">{String(w.host_modified)}</td></tr>
            ))}
            {wfs.length === 0 && <tr><td colSpan={4} className="px-3 py-6 text-center text-slate-500">No workflow executions recorded yet.</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  );
}
