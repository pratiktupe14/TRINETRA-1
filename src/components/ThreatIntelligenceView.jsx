import React, { useState, useEffect, useCallback } from 'react';
import {
  ShieldAlert, ShieldCheck, Activity, Cpu, Database, Network, Clock,
  AlertTriangle, Search, CheckCircle, XCircle, ArrowUpRight, Lock, Eye, Filter
} from 'lucide-react';

const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

const CATEGORY_STYLES = {
  NORMAL: { bg: 'rgba(16, 185, 129, 0.1)', border: '#10b981', color: '#10b981', text: 'NORMAL' },
  OBSERVATION: { bg: 'rgba(56, 189, 248, 0.1)', border: '#38bdf8', color: '#38bdf8', text: 'OBSERVATION' },
  SUSPICIOUS: { bg: 'rgba(234, 179, 8, 0.15)', border: '#eab308', color: '#eab308', text: 'SUSPICIOUS' },
  HIGH_CONFIDENCE_THREAT: { bg: 'rgba(239, 68, 68, 0.2)', border: '#ef4444', color: '#ef4444', text: 'HIGH CONFIDENCE THREAT' },
  INSUFFICIENT_EVIDENCE: { bg: 'rgba(148, 163, 184, 0.1)', border: '#94a3b8', color: '#94a3b8', text: 'INSUFFICIENT EVIDENCE' },
};

export default function ThreatIntelligenceView() {
  const [health, setHealth] = useState(null);
  const [cases, setCases] = useState([]);
  const [selectedCase, setSelectedCase] = useState(null);
  const [targetQuery, setTargetQuery] = useState('192.168.10.15');
  const [analyzing, setAnalyzing] = useState(false);
  const [assessment, setAssessment] = useState(null);
  const [errorMsg, setErrorMsg] = useState(null);

  // Fetch engine health & cases
  const fetchHealthAndCases = useCallback(async () => {
    try {
      const hRes = await fetch(`${API_BASE}/api/v1/correlation/health`);
      if (hRes.ok) {
        setHealth(await hRes.json());
      }
      const cRes = await fetch(`${API_BASE}/api/v1/correlation/cases?limit=20`);
      if (cRes.ok) {
        const cData = await cRes.json();
        setCases(cData);
        if (cData.length > 0 && !selectedCase) {
          setSelectedCase(cData[0]);
          setAssessment(cData[0].latest_assessment);
        }
      }
    } catch (e) {
      console.error('Error fetching threat intel data:', e);
    }
  }, [selectedCase]);

  useEffect(() => {
    fetchHealthAndCases();
    const interval = setInterval(fetchHealthAndCases, 5000);
    return () => clearInterval(interval);
  }, [fetchHealthAndCases]);

  const handleAnalyze = async (e) => {
    e?.preventDefault();
    if (!targetQuery.trim()) return;
    setAnalyzing(true);
    setErrorMsg(null);
    try {
      const res = await fetch(`${API_BASE}/api/v1/correlation/analyze`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          target_ip: targetQuery.trim(),
          observable: targetQuery.trim()
        })
      });
      if (res.ok) {
        const data = await res.json();
        setAssessment(data);
        fetchHealthAndCases();
      } else {
        const err = await res.json();
        setErrorMsg(err.detail || 'Analysis request failed');
      }
    } catch (err) {
      setErrorMsg(String(err));
    } finally {
      setAnalyzing(false);
    }
  };

  const currentCat = assessment?.category || 'NORMAL';
  const catStyle = CATEGORY_STYLES[currentCat] || CATEGORY_STYLES.NORMAL;
  const signals = assessment?.signals || {};

  return (
    <div className="threat-intel-view fade-in" style={{ marginTop: '1.5rem' }}>
      {/* View Header */}
      <div style={{
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center',
        flexWrap: 'wrap',
        gap: '1rem',
        marginBottom: '1rem',
        padding: '1rem 1.25rem',
        background: 'linear-gradient(135deg, rgba(30, 41, 59, 0.7) 0%, rgba(15, 23, 42, 0.8) 100%)',
        border: '1px solid #334155',
        borderRadius: '12px'
      }}>
        <div>
          <h2 style={{ margin: 0, fontSize: '1.25rem', display: 'flex', alignItems: 'center', gap: '0.6rem', color: '#f8fafc' }}>
            <Cpu size={22} color="#38bdf8" />
            Predictive Threat Intelligence & Multi-Signal Correlation
          </h2>
          <p style={{ margin: '0.25rem 0 0', color: '#94a3b8', fontSize: '0.85rem' }}>
            SIH26153 AI-Based Network Attack Forecasting &bull; 6-Signal Corroboration Engine
          </p>
        </div>

        {/* Telemetry Counter Badges */}
        <div style={{ display: 'flex', gap: '0.75rem', flexWrap: 'wrap' }}>
          <div style={{ padding: '0.35rem 0.75rem', borderRadius: '6px', background: '#0f172a', border: '1px solid #334155', fontSize: '0.8rem' }}>
            <span style={{ color: '#94a3b8' }}>IOCs: </span>
            <strong style={{ color: '#38bdf8' }}>{health?.total_indicators || 0}</strong>
          </div>
          <div style={{ padding: '0.35rem 0.75rem', borderRadius: '6px', background: '#0f172a', border: '1px solid #334155', fontSize: '0.8rem' }}>
            <span style={{ color: '#94a3b8' }}>Assets: </span>
            <strong style={{ color: '#10b981' }}>{health?.total_assets || 0}</strong>
          </div>
          <div style={{ padding: '0.35rem 0.75rem', borderRadius: '6px', background: '#0f172a', border: '1px solid #334155', fontSize: '0.8rem' }}>
            <span style={{ color: '#94a3b8' }}>Active Cases: </span>
            <strong style={{ color: '#f59e0b' }}>{health?.total_cases || 0}</strong>
          </div>
          <div style={{ padding: '0.35rem 0.75rem', borderRadius: '6px', background: '#0f172a', border: '1px solid #334155', fontSize: '0.8rem' }}>
            <span style={{ color: '#94a3b8' }}>Window: </span>
            <strong style={{ color: '#cbd5e1' }}>{health?.correlation_window_seconds || 60}s</strong>
          </div>
        </div>
      </div>

      {/* Target Search & Query Bar */}
      <form onSubmit={handleAnalyze} style={{
        display: 'flex',
        gap: '0.75rem',
        marginBottom: '1.25rem',
        alignItems: 'center'
      }}>
        <div style={{ position: 'relative', flex: 1 }}>
          <Search size={16} color="#94a3b8" style={{ position: 'absolute', left: '12px', top: '50%', transform: 'translateY(-50%)' }} />
          <input
            type="text"
            value={targetQuery}
            onChange={(e) => setTargetQuery(e.target.value)}
            placeholder="Enter target IP, hostname, or IOC observable (e.g. 192.168.10.15, 205.174.165.73)..."
            style={{
              width: '100%',
              padding: '0.55rem 0.75rem 0.55rem 2.25rem',
              backgroundColor: '#0f172a',
              border: '1px solid #334155',
              borderRadius: '8px',
              color: '#f8fafc',
              fontSize: '0.9rem',
              outline: 'none'
            }}
          />
        </div>
        <button
          type="submit"
          disabled={analyzing}
          style={{
            padding: '0.55rem 1.25rem',
            backgroundColor: '#2563eb',
            color: '#fff',
            border: 'none',
            borderRadius: '8px',
            cursor: analyzing ? 'not-allowed' : 'pointer',
            fontWeight: 600,
            fontSize: '0.85rem',
            display: 'flex',
            alignItems: 'center',
            gap: '0.4rem',
            boxShadow: '0 4px 12px rgba(37, 99, 235, 0.3)'
          }}
        >
          {analyzing ? 'Correlating...' : 'Analyze Observable'}
        </button>
      </form>

      {errorMsg && (
        <div style={{ padding: '0.75rem 1rem', marginBottom: '1rem', borderRadius: '8px', backgroundColor: 'rgba(239, 68, 68, 0.15)', border: '1px solid #ef4444', color: '#ef4444', fontSize: '0.85rem' }}>
          {errorMsg}
        </div>
      )}

      {/* Primary Assessment Hero Card */}
      {assessment && (
        <div className="glass-panel" style={{
          padding: '1.25rem 1.5rem',
          marginBottom: '1.5rem',
          borderRadius: '12px',
          backgroundColor: catStyle.bg,
          border: `1px solid ${catStyle.border}`
        }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '1rem' }}>
            <div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', marginBottom: '0.25rem' }}>
                <span style={{
                  padding: '0.25rem 0.75rem',
                  borderRadius: '6px',
                  backgroundColor: catStyle.border,
                  color: '#ffffff',
                  fontWeight: 700,
                  fontSize: '0.85rem',
                  letterSpacing: '0.05em'
                }}>
                  {catStyle.text}
                </span>
                <span style={{ color: '#94a3b8', fontSize: '0.85rem' }}>
                  Case ID: <code>{assessment.case_id}</code> | Target: <strong>{assessment.target_ip}</strong>
                </span>
              </div>
              <p style={{ margin: '0.5rem 0 0', color: '#e2e8f0', fontSize: '0.95rem', lineHeight: '1.4' }}>
                {assessment.explanation}
              </p>
            </div>

            <div style={{ textAlign: 'right', minWidth: '180px' }}>
              <div style={{ fontSize: '0.8rem', color: '#94a3b8' }}>Composite Threat Score</div>
              <div style={{ fontSize: '1.75rem', fontWeight: 700, color: catStyle.color }}>
                {(assessment.composite_threat_score * 100).toFixed(1)}%
              </div>
              <div style={{ fontSize: '0.75rem', color: '#94a3b8' }}>
                Confidence: {(assessment.confidence * 100).toFixed(0)}%
              </div>
            </div>
          </div>

          {/* Evidence Rationale Breakdown */}
          <div style={{ marginTop: '1rem', paddingTop: '0.75rem', borderTop: '1px solid rgba(255,255,255,0.1)' }}>
            <div style={{ fontSize: '0.8rem', color: '#94a3b8', marginBottom: '0.4rem', fontWeight: 600 }}>
              EVIDENCE VERIFICATION BREAKDOWN
            </div>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem' }}>
              {assessment.corroborating_signals.map((sig, i) => (
                <span key={i} style={{
                  display: 'inline-flex', alignItems: 'center', gap: '0.3rem',
                  padding: '0.2rem 0.6rem', borderRadius: '4px',
                  backgroundColor: 'rgba(239, 68, 68, 0.15)', color: '#ef4444',
                  border: '1px solid rgba(239, 68, 68, 0.3)', fontSize: '0.75rem'
                }}>
                  <CheckCircle size={12} /> Corroborated: {sig}
                </span>
              ))}
              {assessment.contradicting_signals.map((sig, i) => (
                <span key={i} style={{
                  display: 'inline-flex', alignItems: 'center', gap: '0.3rem',
                  padding: '0.2rem 0.6rem', borderRadius: '4px',
                  backgroundColor: 'rgba(16, 185, 129, 0.15)', color: '#10b981',
                  border: '1px solid rgba(16, 185, 129, 0.3)', fontSize: '0.75rem'
                }}>
                  <ShieldCheck size={12} /> Contradiction (Benign): {sig}
                </span>
              ))}
              {assessment.missing_signals.map((sig, i) => (
                <span key={i} style={{
                  display: 'inline-flex', alignItems: 'center', gap: '0.3rem',
                  padding: '0.2rem 0.6rem', borderRadius: '4px',
                  backgroundColor: 'rgba(148, 163, 184, 0.1)', color: '#94a3b8',
                  border: '1px solid #334155', fontSize: '0.75rem'
                }}>
                  <XCircle size={12} /> Missing: {sig}
                </span>
              ))}
            </div>

            {/* Detailed Reasons Bullet List */}
            {assessment.detailed_reasons?.length > 0 && (
              <ul style={{ margin: '0.5rem 0 0', paddingLeft: '1.25rem', fontSize: '0.85rem', color: '#cbd5e1' }}>
                {assessment.detailed_reasons.map((r, i) => (
                  <li key={i}>{r}</li>
                ))}
              </ul>
            )}
          </div>
        </div>
      )}

      {/* 6 Independent Signals Grid */}
      <h3 style={{ fontSize: '1rem', color: '#cbd5e1', marginBottom: '0.75rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
        <Network size={18} color="#38bdf8" />
        Independent Signal Decomposition (6-Signal Fusion)
      </h3>

      <div style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))',
        gap: '1rem',
        marginBottom: '1.5rem'
      }}>
        {/* Signal A: World Model */}
        <SignalCard
          title="Signal A: World Model Predictive Anomaly"
          icon={Activity}
          evidence={signals.SIGNAL_A_WORLD_MODEL}
          accentColor="#38bdf8"
          tooltip="Residual across horizons k=1,3,5 (Not a calibrated probability)"
        />

        {/* Signal B: Sentinel */}
        <SignalCard
          title="Signal B: Sentinel Rule & Signature"
          icon={ShieldAlert}
          evidence={signals.SIGNAL_B_SENTINEL}
          accentColor="#ef4444"
          tooltip="Known signatures and rule-based detector outputs"
        />

        {/* Signal C: Temporal Progression */}
        <SignalCard
          title="Signal C: Temporal Progression"
          icon={Clock}
          evidence={signals.SIGNAL_C_TEMPORAL_PROGRESSION}
          accentColor="#f59e0b"
          tooltip="Multi-window persistence and acceleration trends"
        />

        {/* Signal D: Network Behaviour */}
        <SignalCard
          title="Signal D: Network Behaviour"
          icon={Network}
          evidence={signals.SIGNAL_D_NETWORK_BEHAVIOUR}
          accentColor="#8b5cf6"
          tooltip="SYN/ACK ratio, flow rate, fan-out, packet size distribution"
        />

        {/* Signal E: Threat Intelligence */}
        <SignalCard
          title="Signal E: Threat Intelligence (IOCs)"
          icon={Database}
          evidence={signals.SIGNAL_E_THREAT_INTEL}
          accentColor="#ec4899"
          tooltip="Local/offline indicator feed matches with TTL verification"
        />

        {/* Signal F: Asset Context */}
        <SignalCard
          title="Signal F: Endpoint & Asset Context"
          icon={ShieldCheck}
          evidence={signals.SIGNAL_F_ASSET_CONTEXT}
          accentColor="#10b981"
          tooltip="Criticality, role, and active maintenance window check"
        />
      </div>

      {/* Active Correlated Cases Table */}
      {cases.length > 0 && (
        <div className="glass-panel" style={{ padding: '1.25rem', borderRadius: '12px' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem' }}>
            <h4 style={{ margin: 0, fontSize: '0.95rem', color: '#f8fafc', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <Filter size={16} color="#38bdf8" />
              Active Correlated Cases ({cases.length})
            </h4>
            <span style={{ fontSize: '0.75rem', color: '#94a3b8' }}>
              Sliding Correlation Window: 60s
            </span>
          </div>

          <div style={{ overflowX: 'auto' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.85rem' }}>
              <thead>
                <tr style={{ borderBottom: '1px solid #334155', textAlign: 'left', color: '#94a3b8' }}>
                  <th style={{ padding: '0.5rem' }}>Case ID</th>
                  <th style={{ padding: '0.5rem' }}>Target IP</th>
                  <th style={{ padding: '0.5rem' }}>Category</th>
                  <th style={{ padding: '0.5rem' }}>Composite Threat</th>
                  <th style={{ padding: '0.5rem' }}>Corroborating</th>
                  <th style={{ padding: '0.5rem' }}>Action</th>
                </tr>
              </thead>
              <tbody>
                {cases.map((c) => {
                  const cat = c.latest_assessment?.category || 'NORMAL';
                  const cStyle = CATEGORY_STYLES[cat] || CATEGORY_STYLES.NORMAL;
                  return (
                    <tr
                      key={c.case_id}
                      onClick={() => {
                        setSelectedCase(c);
                        setAssessment(c.latest_assessment);
                        setTargetQuery(c.target_ip);
                      }}
                      style={{
                        borderBottom: '1px solid #1e293b',
                        cursor: 'pointer',
                        backgroundColor: selectedCase?.case_id === c.case_id ? 'rgba(56, 189, 248, 0.08)' : 'transparent',
                        transition: 'background 0.2s ease'
                      }}
                    >
                      <td style={{ padding: '0.5rem', fontFamily: 'monospace', color: '#38bdf8' }}>{c.case_id}</td>
                      <td style={{ padding: '0.5rem', fontWeight: 600 }}>{c.target_ip}</td>
                      <td style={{ padding: '0.5rem' }}>
                        <span style={{
                          padding: '0.15rem 0.5rem',
                          borderRadius: '4px',
                          backgroundColor: cStyle.bg,
                          color: cStyle.color,
                          border: `1px solid ${cStyle.border}`,
                          fontSize: '0.75rem',
                          fontWeight: 600
                        }}>
                          {cat}
                        </span>
                      </td>
                      <td style={{ padding: '0.5rem' }}>
                        {((c.latest_assessment?.composite_threat_score || 0) * 100).toFixed(1)}%
                      </td>
                      <td style={{ padding: '0.5rem', color: '#cbd5e1' }}>
                        {c.latest_assessment?.corroborating_signals?.length || 0} signals
                      </td>
                      <td style={{ padding: '0.5rem', color: '#94a3b8' }}>
                        {c.latest_assessment?.recommended_action || 'NO_ACTION'}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}

function SignalCard({ title, icon: Icon, evidence, accentColor, tooltip }) {
  if (!evidence) {
    return (
      <div className="glass-panel" style={{ padding: '1rem', borderRadius: '10px', opacity: 0.6 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: '#94a3b8', fontSize: '0.85rem' }}>
          <Icon size={16} />
          <strong>{title}</strong>
        </div>
        <p style={{ margin: '0.5rem 0 0', fontSize: '0.8rem', color: '#64748b' }}>Awaiting telemetry feed...</p>
      </div>
    );
  }

  const isAnom = evidence.is_anomalous;
  const isContradict = evidence.contradicts_threat;
  const isMissing = evidence.status === 'UNAVAILABLE' || evidence.status === 'UNKNOWN';

  let statusBadge = (
    <span style={{
      fontSize: '0.75rem', padding: '0.15rem 0.45rem', borderRadius: '4px',
      backgroundColor: 'rgba(16, 185, 129, 0.1)', color: '#10b981', border: '1px solid #10b981'
    }}>
      Quiescent
    </span>
  );

  if (isContradict) {
    statusBadge = (
      <span style={{
        fontSize: '0.75rem', padding: '0.15rem 0.45rem', borderRadius: '4px',
        backgroundColor: 'rgba(56, 189, 248, 0.1)', color: '#38bdf8', border: '1px solid #38bdf8'
      }}>
        Benign Context
      </span>
    );
  } else if (isMissing) {
    statusBadge = (
      <span style={{
        fontSize: '0.75rem', padding: '0.15rem 0.45rem', borderRadius: '4px',
        backgroundColor: 'rgba(148, 163, 184, 0.1)', color: '#94a3b8', border: '1px solid #475569'
      }}>
        {evidence.status}
      </span>
    );
  } else if (isAnom) {
    statusBadge = (
      <span style={{
        fontSize: '0.75rem', padding: '0.15rem 0.45rem', borderRadius: '4px',
        backgroundColor: 'rgba(239, 68, 68, 0.2)', color: '#ef4444', border: '1px solid #ef4444',
        fontWeight: 600
      }}>
        Anomalous ({evidence.severity})
      </span>
    );
  }

  return (
    <div className="glass-panel" style={{
      padding: '1rem',
      borderRadius: '10px',
      borderLeft: `4px solid ${isAnom ? '#ef4444' : isContradict ? '#10b981' : accentColor}`,
      background: isAnom ? 'rgba(239, 68, 68, 0.04)' : 'rgba(30, 41, 59, 0.4)'
    }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '0.5rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <Icon size={16} color={accentColor} />
          <strong style={{ fontSize: '0.85rem', color: '#f8fafc' }}>{title}</strong>
        </div>
        {statusBadge}
      </div>

      <p style={{ margin: '0.25rem 0 0.5rem', fontSize: '0.8rem', color: '#cbd5e1', lineHeight: '1.3' }}>
        {evidence.summary}
      </p>

      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: '0.75rem', color: '#94a3b8', borderTop: '1px solid #334155', paddingTop: '0.4rem', marginTop: '0.4rem' }}>
        <span>Source: <code>{evidence.provenance}</code></span>
        <span>Score: <strong>{(evidence.score * 100).toFixed(0)}%</strong> (Conf: {(evidence.confidence * 100).toFixed(0)}%)</span>
      </div>
    </div>
  );
}

