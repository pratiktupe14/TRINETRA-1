import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function CounterfactualIntelligencePage({ refreshSignal }) {
  const [actions, setActions] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        setError('');
        setActions(await apiFetch('/api/v1/action-world-model/actions'));
      } catch (e) {
        setError(e?.message || 'Failed to load action capabilities');
      } finally {
        setLoading(false);
      }
    })();
  }, [refreshSignal]);

  if (loading) return <div className="p-6 text-sm text-slate-500">Loading Counterfactual Intelligence…</div>;
  if (error) return <div className="p-6 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">{error}</div>;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Counterfactual Intelligence</h1>
        <p className="text-xs text-slate-500">Supported vs unsupported defensive action coverage • Read-only advisory comparator</p>
      </div>
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <h2 className="text-sm font-semibold text-slate-900 mb-2">Supported Fixture Actions</h2>
          <ul className="space-y-1 font-mono text-emerald-700">{(actions?.supported_fixture_actions || []).map((a) => <li key={a}>{a}</li>)}</ul>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <h2 className="text-sm font-semibold text-slate-900 mb-2">All Defined Action Types</h2>
          <ul className="space-y-1 font-mono text-slate-600">{(actions?.all_actions || []).map((a) => <li key={a}>{a}</li>)}</ul>
        </div>
      </div>
    </div>
  );
}
