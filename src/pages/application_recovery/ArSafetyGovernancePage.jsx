import React from 'react';

export default function ArSafetyGovernancePage() {
  const rows = [
    ['SAFE_MODE', 'TRUE', 'Global safety boundary active'],
    ['HOST_EXECUTION_ENABLED', 'FALSE', 'POST /api/v3/application-recovery/execute-host returns HTTP 403'],
    ['POSTGRESQL_RECOVERY', 'POSTGRESQL_UNCONFIGURED', 'psql not installed; RESTORE_NOT_RUN'],
    ['LEGACY_CYBERHEAL_DB', 'PROTECTED', 'Operational cyberheal.db never targeted by recovery experiments'],
    ['AUTO_RETRAIN_ENABLED', 'FALSE', 'Manual review mandatory before supervised reuse'],
    ['PRODUCTION_PROMOTION', 'FALSE', 'Strictly RESEARCH_ONLY'],
  ];
  return (
    <div className="space-y-4">
      <div><h1 className="text-lg font-semibold text-slate-900">Application Recovery Safety &amp; Governance</h1><p className="text-xs text-slate-500">Immutable safety invariants protecting physical hosts, operational databases &amp; production builds</p></div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1.5 pr-2">Invariant</th><th className="py-1.5 pr-2">Value</th><th className="py-1.5 pr-2">Enforcement</th></tr></thead>
          <tbody>{rows.map(([k, v, n]) => (<tr key={k} className="border-b border-slate-100"><td className="py-1.5 pr-2 font-mono font-medium">{k}</td><td className="py-1.5 pr-2 font-mono">{v}</td><td className="py-1.5 pr-2 text-slate-600">{n}</td></tr>))}</tbody>
        </table>
      </div>
    </div>
  );
}
