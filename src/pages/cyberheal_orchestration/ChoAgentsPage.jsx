import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function ChoAgentsPage({ refreshSignal }) {
  const [agents, setAgents] = useState([]);
  const [err, setErr] = useState('');
  const load = useCallback(async () => {
    setErr('');
    try { setAgents((await apiFetch('/api/v3/cyberheal-orchestration/agents'))?.items || []); }
    catch (x) { setErr(x?.message || 'Failed to load canonical 14-agent registry.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);
  return (
    <div className="space-y-4">
      <div><h1 className="text-lg font-semibold text-slate-900">Canonical 14-Agent Registry &amp; Capabilities</h1><p className="text-xs text-slate-500">Reuses Phase 9.8 CYBERHEAL_14_ROLES • Duplicate &amp; shadow agent registration blocked • host_execution_allowed=false</p></div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1.5 pr-2">#</th><th className="py-1.5 pr-2">Agent ID</th><th className="py-1.5 pr-2">Stage</th><th className="py-1.5 pr-2">Authority</th><th className="py-1.5 pr-2">Input → Output</th><th className="py-1.5 pr-2">Timeout</th><th className="py-1.5 pr-2">On Failure</th></tr></thead>
          <tbody>{agents.map((a) => (<tr key={a.agent_id} className="border-b border-slate-100"><td className="py-1.5 pr-2 font-mono">{a.agent_num}</td><td className="py-1.5 pr-2 font-mono font-medium">{a.agent_id}</td><td className="py-1.5 pr-2 font-mono">{a.stage}</td><td className="py-1.5 pr-2 font-mono">{a.authority}</td><td className="py-1.5 pr-2 font-mono">{a.input_contract} → {a.output_contract}</td><td className="py-1.5 pr-2 font-mono">{a.timeout_seconds}s</td><td className="py-1.5 pr-2 font-mono">{a.failure_handling}</td></tr>))}</tbody>
        </table>
      </div>
    </div>
  );
}
