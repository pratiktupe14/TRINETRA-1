import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function AutonomyGovernanceCentrePage({ refreshSignal }) {
  const [ov, setOv] = useState(null);
  useEffect(() => { apiFetch('/api/v1/cyberheal-v2/overview').then(setOv).catch(() => {}); }, [refreshSignal]);
  return (
    <div className="space-y-4">
      <h1 className="text-lg font-semibold text-slate-900">Autonomy &amp; Governance Centre</h1>
      <p className="text-xs text-slate-500">Active Level: {ov?.autonomy_level || 'LEVEL_2_HUMAN_APPROVED_FIXTURE'} • Level 4: DESIGN_ONLY_DISABLED</p>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm text-xs space-y-2 text-slate-700">
        <div><strong>Level 0:</strong> Observation (read-only)</div>
        <div><strong>Level 1:</strong> Advisory intelligence (no execution)</div>
        <div><strong>Level 2:</strong> Human-approved disposable fixture execution</div>
        <div><strong>Level 3:</strong> Governed laboratory workflow automation</div>
        <div className="text-amber-700"><strong>Level 4:</strong> DESIGN_ONLY_DISABLED (physical-host autonomous defence disabled)</div>
      </div>
    </div>
  );
}
