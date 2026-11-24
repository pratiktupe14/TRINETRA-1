import React, { useState, useEffect, useCallback, useRef } from 'react';
import { 
  Activity, GitBranch, Crosshair, ShieldCheck, FileText, 
  AlertTriangle, ShieldAlert, Play, RefreshCw, Cpu, CheckCircle2, Zap,
  Check, X, Radio, Eye, Layers, Lock
} from 'lucide-react';
import AgentCard from './components/AgentCard';
import LogConsole from './components/LogConsole';
import ThreatIntelligenceView from './components/ThreatIntelligenceView';
import './index.css';

const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";
const WS_BASE = API_BASE.replace(/^http/, 'ws');

const PIPELINE_STEPS = [
  { id: 'commander', name: 'Commander', desc: 'Central Orchestration', icon: Layers, color: '#38bdf8' },
  { id: 'diagnosis', name: 'Diagnosis', desc: 'Telemetry & Anomaly', icon: Activity, color: '#06b6d4' },
  { id: 'causor', name: 'Causor', desc: 'Root-Cause Analysis', icon: GitBranch, color: '#3b82f6' },
  { id: 'planner', name: 'Planner', desc: 'Remediation & Rollback', icon: Crosshair, color: '#8b5cf6' },
  { id: 'guardian', name: 'Guardian', desc: 'Safety & Policy Gate', icon: ShieldCheck, color: '#10b981' },
  { id: 'approval', name: 'Approval Gate', desc: 'Human-in-the-Loop', icon: Lock, color: '#eab308' },
  { id: 'executor', name: 'Executor', desc: 'Safe-Mode Action', icon: Zap, color: '#f59e0b' },
  { id: 'verifier', name: 'Verifier', desc: 'Evidence-Based Verify', icon: CheckCircle2, color: '#06b6d4' },
  { id: 'final_status', name: 'Final Status', desc: 'Terminal Outcome', icon: AlertTriangle, color: '#6366f1' },
  { id: 'scribe', name: 'Scribe', desc: 'Audit & Blockchain', icon: FileText, color: '#a855f7' },
  { id: 'rlm', name: 'RLM Agent', desc: 'Reflective Learning', icon: Cpu, color: '#ec4899' },
];

function App() {
  const [backendOnline, setBackendOnline] = useState(false);
  const [wsConnected, setWsConnected] = useState(false);
  const [monitorStatus, setMonitorStatus] = useState('IDLE');
  
  // Real Data States
  const [activeStep, setActiveStep] = useState(1);
  const [incident, setIncident] = useState(null);
  const [pendingApprovals, setPendingApprovals] = useState([]);
  const [anomalies, setAnomalies] = useState([]);
  const [rootCauses, setRootCauses] = useState([]);
  const [actions, setActions] = useState([]);
  const [executionResults, setExecutionResults] = useState([]);
  const [verificationReport, setVerificationReport] = useState(null);
  const [logs, setLogs] = useState([]);
  const [recentPrediction, setRecentPrediction] = useState(null);
  
  // UI Action States
  const [activeTab, setActiveTab] = useState('threat_intel');
  const [isProcessing, setIsProcessing] = useState(false);
  const [approvalNote, setApprovalNote] = useState('');
  const [rejectionReason, setRejectionReason] = useState('');
  const [selectedApprovalId, setSelectedApprovalId] = useState(null);

  const wsRef = useRef(null);

  const addLog = useCallback((module, message, level = 'INFO') => {
    setLogs(prev => [
      ...prev,
      {
        time: new Date().toLocaleTimeString(),
        level,
        module,
        message
      }
    ]);
  }, []);

  // 1. Initial Health and Incident Fetch
  const refreshIncidentsAndApprovals = useCallback(async () => {
    try {
      // Fetch latest incidents
      const incRes = await fetch(`${API_BASE}/api/v1/incidents?limit=10`);
      if (incRes.ok) {
        const incData = await incRes.json();
        if (incData.length > 0) {
          const latest = incData[0];
          setIncident(latest);
          setAnomalies(latest.anomalies || []);
          setRootCauses(latest.root_causes || []);
          setActions(latest.remediation_plan || []);
          setExecutionResults(latest.execution_results || []);
          setVerificationReport(latest.verification_report || null);
          if (latest.logs && latest.logs.length > 0) {
            setLogs(latest.logs.map(l => ({
              time: new Date(l.timestamp * 1000).toLocaleTimeString(),
              level: 'INFO',
              module: l.agent,
              message: l.message
            })));
          }
        }
      }

      // Fetch pending approvals
      const appRes = await fetch(`${API_BASE}/api/v1/approvals/pending`);
      if (appRes.ok) {
        const appData = await appRes.json();
        setPendingApprovals(appData);
      }

      // Fetch monitor status
      const monRes = await fetch(`${API_BASE}/api/v1/monitor/status`);
      if (monRes.ok) {
        const monData = await monRes.json();
        setMonitorStatus(monData.status || 'IDLE');
      }

      setBackendOnline(true);
    } catch (e) {
      setBackendOnline(false);
    }
  }, []);

  useEffect(() => {
    refreshIncidentsAndApprovals();
    const interval = setInterval(refreshIncidentsAndApprovals, 5000);
    return () => clearInterval(interval);
  }, [refreshIncidentsAndApprovals]);

  // 2. Real-Time WebSocket Connection to /api/v1/monitor/ws
  useEffect(() => {
    let ws = null;
    let reconnectTimeout = null;

    const connectWs = () => {
      try {
        ws = new WebSocket(`${WS_BASE}/api/v1/monitor/ws`);
        wsRef.current = ws;

        ws.onopen = () => {
          setWsConnected(true);
          addLog('WebSocket', 'Connected to TRINETRA Live Network Streaming Feed', 'INFO');
        };

        ws.onmessage = (event) => {
          try {
            const msg = JSON.parse(event.data);
            const { event_type, data, severity } = msg;

            if (event_type === 'CLIENT_CONNECTED') {
              addLog('Streaming', data.message || 'Client connected', 'INFO');
            } else if (event_type === 'MONITORING_STARTED') {
              setMonitorStatus('RUNNING');
              addLog('Capture', `Continuous monitoring started (Mode: ${data.mode})`, 'INFO');
            } else if (event_type === 'MONITORING_STOPPED') {
              setMonitorStatus('STOPPED');
              addLog('Capture', `Monitoring stopped. Packets: ${data.packets_received}`, 'INFO');
            } else if (event_type === 'PREDICTION_GENERATED') {
              setRecentPrediction(data);
              setActiveStep(2);
              const topHorizon = data.forecast_horizons?.[0];
              const stage = topHorizon?.attack_stage?.stage || 'NORMAL';
              const risk = topHorizon?.risk_estimate?.risk_score || 0.0;
              addLog('PredictiveEngine', `Forecast generated: Stage=${stage}, Risk=${risk.toFixed(3)}`, 'INFO');
            } else if (event_type === 'TRIGGER_DECISION') {
              const dec = data.decision;
              addLog('TriggerGate', `Trigger Gate decision: ${dec}`, dec === 'AUTO_TRIGGER' ? 'WARN' : 'INFO');
              refreshIncidentsAndApprovals();
            } else if (event_type === 'RISK_LEVEL_CHANGED') {
              addLog('RiskEstimator', `Risk escalation detected: ${data.previous_risk} -> ${data.new_risk}`, 'WARN');
            } else if (event_type === 'ATTACK_STAGE_CHANGED') {
              addLog('StageMapper', `Attack stage shifted: ${data.previous_stage} -> ${data.new_stage}`, 'WARN');
            }
          } catch (err) {
            console.error('Error parsing WS message:', err);
          }
        };

        ws.onerror = () => {
          setWsConnected(false);
        };

        ws.onclose = () => {
          setWsConnected(false);
          reconnectTimeout = setTimeout(connectWs, 3000);
        };
      } catch (err) {
        setWsConnected(false);
        reconnectTimeout = setTimeout(connectWs, 3000);
      }
    };

    connectWs();

    return () => {
      if (ws) ws.close();
      if (reconnectTimeout) clearTimeout(reconnectTimeout);
    };
  }, [addLog, refreshIncidentsAndApprovals]);

  // 3. Human Approval Actions
  const handleApprove = async (approvalId, planHash) => {
    setIsProcessing(true);
    try {
      const res = await fetch(`${API_BASE}/api/v1/approvals/${approvalId}/approve`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          operator_id: 'SOC_Lead_Operator',
          submitted_plan_hash: planHash,
          note: approvalNote || 'Authorized via TRINETRA Operations Dashboard'
        })
      });

      if (res.ok) {
        addLog('ApprovalGate', `Remediation plan authorized for ${approvalId}. Dispatched to ExecutorAgent.`, 'INFO');
        setApprovalNote('');
        setSelectedApprovalId(null);
        setActiveStep(7);
        await refreshIncidentsAndApprovals();
      } else {
        const err = await res.json();
        addLog('ApprovalGate', `Approval rejected: ${err.detail}`, 'WARN');
      }
    } catch (e) {
      addLog('ApprovalGate', `Approval request failed: ${e}`, 'ERROR');
    } finally {
      setIsProcessing(false);
    }
  };

  const handleReject = async (approvalId) => {
    if (!rejectionReason.trim()) {
      alert('Please provide a rejection reason for the audit trail.');
      return;
    }
    setIsProcessing(true);
    try {
      const res = await fetch(`${API_BASE}/api/v1/approvals/${approvalId}/reject`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          operator_id: 'SOC_Lead_Operator',
          reason: rejectionReason
        })
      });

      if (res.ok) {
        addLog('ApprovalGate', `Remediation plan rejected for ${approvalId}. Feedback routed to RLM.`, 'WARN');
        setRejectionReason('');
        setSelectedApprovalId(null);
        await refreshIncidentsAndApprovals();
      } else {
        const err = await res.json();
        addLog('ApprovalGate', `Rejection failed: ${err.detail}`, 'WARN');
      }
    } catch (e) {
      addLog('ApprovalGate', `Rejection request error: ${e}`, 'ERROR');
    } finally {
      setIsProcessing(false);
    }
  };

  // 4. Start / Stop Live Capture
  const handleToggleMonitoring = async () => {
    setIsProcessing(true);
    try {
      if (monitorStatus === 'RUNNING') {
        const res = await fetch(`${API_BASE}/api/v1/monitor/stop`, { method: 'POST' });
        if (res.ok) {
          setMonitorStatus('STOPPED');
          addLog('Capture', 'Monitoring session stopped by operator.', 'INFO');
        }
      } else {
        // Start replay trace
        const res = await fetch(`${API_BASE}/api/v1/monitor/start`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            mode: 'PCAP_REPLAY',
            pcap_path: 'tests/fixtures/synthetic_trace.pcap',
            replay_speed: 10.0,
            window_size: 2,
            stride: 1,
            horizons: [1, 3]
          })
        });
        if (res.ok) {
          setMonitorStatus('RUNNING');
          addLog('Capture', 'Started PCAP telemetry stream (synthetic_trace.pcap)', 'INFO');
        } else {
          const err = await res.json();
          addLog('Capture', `Failed to start stream: ${err.detail}`, 'WARN');
        }
      }
    } catch (e) {
      addLog('Capture', `Monitoring request error: ${e}`, 'ERROR');
    } finally {
      setIsProcessing(false);
      await refreshIncidentsAndApprovals();
    }
  };

  return (
    <div className="app-container">
      {/* Top Bar with System Health Indicator */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem', flexWrap: 'wrap', gap: '0.75rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <div style={{
              width: '10px', height: '10px', borderRadius: '50%',
              backgroundColor: backendOnline ? '#10b981' : '#ef4444',
              boxShadow: backendOnline ? '0 0 10px #10b981' : 'none'
            }} />
            <span style={{ fontSize: '0.85rem', color: '#94a3b8' }}>
              Backend: <strong>{backendOnline ? 'Online (8000)' : 'Offline'}</strong>
            </span>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <div style={{
              width: '10px', height: '10px', borderRadius: '50%',
              backgroundColor: wsConnected ? '#38bdf8' : '#64748b',
              boxShadow: wsConnected ? '0 0 10px #38bdf8' : 'none'
            }} />
            <span style={{ fontSize: '0.85rem', color: '#94a3b8' }}>
              WebSocket Feed: <strong>{wsConnected ? 'Streaming' : 'Disconnected'}</strong>
            </span>
          </div>

          <span style={{
            fontSize: '0.75rem',
            padding: '0.2rem 0.6rem',
            borderRadius: '4px',
            backgroundColor: '#1e293b',
            color: '#10b981',
            border: '1px solid #334155'
          }}>
            SAFE_MODE=True
          </span>
        </div>

        {/* Action Controls */}
        <div style={{ display: 'flex', gap: '0.75rem' }}>
          <button 
            onClick={handleToggleMonitoring}
            disabled={isProcessing}
            style={{
              padding: '0.5rem 1.25rem',
              backgroundColor: monitorStatus === 'RUNNING' ? '#ef4444' : '#10b981',
              color: '#ffffff',
              border: 'none',
              borderRadius: '8px',
              cursor: isProcessing ? 'not-allowed' : 'pointer',
              fontWeight: 600,
              fontSize: '0.9rem',
              display: 'flex',
              alignItems: 'center',
              gap: '0.5rem',
              boxShadow: '0 4px 12px rgba(16, 185, 129, 0.3)',
              transition: 'all 0.2s ease'
            }}
          >
            {isProcessing ? <RefreshCw className="animate-spin" size={16} /> : monitorStatus === 'RUNNING' ? <X size={16} /> : <Play size={16} />}
            {monitorStatus === 'RUNNING' ? 'Stop Stream' : 'Start Replay Stream'}
          </button>
        </div>
      </div>

      <div className="header slide-up">
        <h1>TRINETRA Operations Dashboard</h1>
        <p>Predictive Threat Forecasting & Human-in-the-Loop Incident Response</p>
      </div>

      {/* Navigation Tabs */}
      <div style={{ display: 'flex', gap: '0.75rem', marginBottom: '1.25rem', borderBottom: '1px solid #334155', paddingBottom: '0.5rem' }}>
        <button
          onClick={() => setActiveTab('threat_intel')}
          style={{
            padding: '0.5rem 1.1rem',
            backgroundColor: activeTab === 'threat_intel' ? '#2563eb' : 'transparent',
            color: activeTab === 'threat_intel' ? '#ffffff' : '#94a3b8',
            border: activeTab === 'threat_intel' ? 'none' : '1px solid #334155',
            borderRadius: '6px',
            cursor: 'pointer',
            fontWeight: 600,
            fontSize: '0.85rem',
            display: 'flex',
            alignItems: 'center',
            gap: '0.4rem',
            boxShadow: activeTab === 'threat_intel' ? '0 4px 12px rgba(37, 99, 235, 0.3)' : 'none',
            transition: 'all 0.2s ease'
          }}
        >
          <Cpu size={16} /> Multi-Signal Threat Intelligence (Phase 3.0)
        </button>

        <button
          onClick={() => setActiveTab('pipeline')}
          style={{
            padding: '0.5rem 1.1rem',
            backgroundColor: activeTab === 'pipeline' ? '#2563eb' : 'transparent',
            color: activeTab === 'pipeline' ? '#ffffff' : '#94a3b8',
            border: activeTab === 'pipeline' ? 'none' : '1px solid #334155',
            borderRadius: '6px',
            cursor: 'pointer',
            fontWeight: 600,
            fontSize: '0.85rem',
            display: 'flex',
            alignItems: 'center',
            gap: '0.4rem',
            boxShadow: activeTab === 'pipeline' ? '0 4px 12px rgba(37, 99, 235, 0.3)' : 'none',
            transition: 'all 0.2s ease'
          }}
        >
          <Layers size={16} /> Incident Pipeline & CyberHeal
        </button>
      </div>

      {/* View Content */}
      {activeTab === 'threat_intel' && (
        <ThreatIntelligenceView />
      )}

      {activeTab === 'pipeline' && (
        <>
      {/* Predictive Forecast Alert Banner */}
      {recentPrediction && (
        <div className="fade-in glass-panel" style={{ 
          padding: '1rem 1.5rem', 
          marginBottom: '1rem', 
          borderLeft: '4px solid #f59e0b',
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          flexWrap: 'wrap',
          gap: '1rem'
        }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <Radio size={18} color="#f59e0b" className="animate-pulse" />
              <strong style={{ color: '#f59e0b' }}>LIVE PREDICTIVE TELEMETRY</strong>
            </div>
            <p style={{ margin: '0.25rem 0 0', color: '#cbd5e1', fontSize: '0.9rem' }}>
              Predicted Stage: <strong style={{ color: '#38bdf8' }}>{recentPrediction.forecast_horizons?.[0]?.attack_stage?.stage}</strong> | 
              Risk Score: <strong>{(recentPrediction.trajectory_summary?.aggregate_risk || 0).toFixed(3)}</strong> | 
              Trigger Gate: <strong style={{ color: recentPrediction.trigger_decision?.decision === 'AUTO_TRIGGER' ? '#ef4444' : '#f59e0b' }}>
                {recentPrediction.trigger_decision?.decision}
              </strong>
            </p>
          </div>
          <span style={{ fontSize: '0.8rem', color: '#94a3b8' }}>
            Horizon k=1..3 | State Delta Attribution Active
          </span>
        </div>
      )}

      {/* Human-in-the-Loop Pending Approvals Queue */}
      {pendingApprovals.length > 0 && (
        <div className="fade-in glass-panel" style={{
          padding: '1.25rem',
          marginBottom: '1.5rem',
          border: '1px solid #eab308',
          background: 'rgba(234, 179, 8, 0.05)'
        }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem' }}>
            <h3 style={{ margin: 0, color: '#eab308', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <Lock size={18} /> Human-in-the-Loop Authorization Required ({pendingApprovals.length})
            </h3>
            <span style={{ fontSize: '0.8rem', color: '#94a3b8' }}>
              Guardian Policy: Plan Hash Cryptographically Bound
            </span>
          </div>

          {pendingApprovals.map(approval => (
            <div key={approval.id} style={{
              backgroundColor: '#1e293b',
              padding: '1rem',
              borderRadius: '8px',
              marginBottom: '0.75rem',
              border: '1px solid #334155'
            }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '0.5rem' }}>
                <div>
                  <strong>Approval Request: {approval.id}</strong> (Incident: <code>{approval.incident_id}</code>)
                  <p style={{ margin: '0.25rem 0', fontSize: '0.85rem', color: '#cbd5e1' }}>
                    Target: <code>{approval.target_ip}</code> | Predicted Stage: <strong style={{ color: '#f59e0b' }}>{approval.predicted_stage}</strong> | Risk Score: <strong>{approval.risk_score.toFixed(3)}</strong>
                  </p>
                  <p style={{ margin: '0.25rem 0', fontSize: '0.8rem', color: '#94a3b8' }}>
                    Proposed Plan: {approval.proposed_actions?.map((act, i) => (
                      <span key={i} style={{ color: '#38bdf8', marginRight: '0.5rem' }}>
                        [{act.action} &rarr; {act.target}]
                      </span>
                    ))}
                  </p>
                  <p style={{ margin: '0.25rem 0', fontSize: '0.75rem', color: '#64748b' }}>
                    Plan Hash: <code>{approval.plan_hash?.substring(0, 16)}...</code> | TTL: {Math.max(0, Math.round(approval.expires_at - (Date.now() / 1000)))}s remaining
                  </p>
                </div>

                <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
                  <button
                    onClick={() => handleApprove(approval.id, approval.plan_hash)}
                    disabled={isProcessing}
                    style={{
                      padding: '0.4rem 0.9rem',
                      backgroundColor: '#10b981',
                      color: '#ffffff',
                      border: 'none',
                      borderRadius: '6px',
                      cursor: 'pointer',
                      fontWeight: 600,
                      fontSize: '0.85rem',
                      display: 'flex',
                      alignItems: 'center',
                      gap: '0.3rem'
                    }}
                  >
                    <Check size={14} /> Approve Plan
                  </button>

                  <button
                    onClick={() => setSelectedApprovalId(selectedApprovalId === approval.id ? null : approval.id)}
                    style={{
                      padding: '0.4rem 0.9rem',
                      backgroundColor: '#ef4444',
                      color: '#ffffff',
                      border: 'none',
                      borderRadius: '6px',
                      cursor: 'pointer',
                      fontWeight: 600,
                      fontSize: '0.85rem',
                      display: 'flex',
                      alignItems: 'center',
                      gap: '0.3rem'
                    }}
                  >
                    <X size={14} /> Reject
                  </button>
                </div>
              </div>

              {selectedApprovalId === approval.id && (
                <div style={{ marginTop: '0.75rem', paddingTop: '0.75rem', borderTop: '1px solid #334155' }}>
                  <input
                    type="text"
                    placeholder="Enter reason for rejecting proposed plan..."
                    value={rejectionReason}
                    onChange={(e) => setRejectionReason(e.target.value)}
                    style={{
                      width: '70%',
                      padding: '0.4rem 0.6rem',
                      backgroundColor: '#0f172a',
                      border: '1px solid #475569',
                      borderRadius: '4px',
                      color: '#fff',
                      fontSize: '0.85rem',
                      marginRight: '0.5rem'
                    }}
                  />
                  <button
                    onClick={() => handleReject(approval.id)}
                    disabled={isProcessing}
                    style={{
                      padding: '0.4rem 0.8rem',
                      backgroundColor: '#b91c1c',
                      color: '#fff',
                      border: 'none',
                      borderRadius: '4px',
                      cursor: 'pointer',
                      fontSize: '0.85rem'
                    }}
                  >
                    Confirm Rejection
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {/* Incident Header Panel */}
      <div className="incident-panel fade-in glass-panel">
        <div className="incident-info">
          <ShieldAlert size={34} color={incident?.severity === 'CRITICAL' ? '#ef4444' : '#3b82f6'} />
          <div style={{ marginLeft: '1rem' }}>
            <h2 style={{ margin: 0, fontSize: '1.4rem' }}>{incident?.title || "Quiescent Network Monitoring..."}</h2>
            <p style={{ margin: '0.25rem 0 0', color: '#94a3b8', fontSize: '0.9rem' }}>
              Incident ID: <code>{incident?.id || "N/A"}</code> | Target IP: <code>{incident?.target_ip || "192.168.1.100"}</code> | Type: <strong>{incident?.incident_type || "PREDICTIVE"}</strong>
            </p>
          </div>
        </div>
        <div className="incident-status">
          <span className={`badge ${incident?.status?.toLowerCase() || 'standby'}`}>
            {incident?.status || "STANDBY"}
          </span>
        </div>
      </div>

      {/* Agents Pipeline Grid */}
      <div className="pipeline-grid fade-in" style={{ 
        display: 'grid', 
        gridTemplateColumns: 'repeat(auto-fit, minmax(130px, 1fr))', 
        gap: '0.75rem',
        animationDelay: '0.2s', 
        marginTop: '1.5rem' 
      }}>
        {PIPELINE_STEPS.map((step, index) => {
          const stepNum = index + 1;
          const isActive = activeStep === stepNum;
          const isCompleted = activeStep > stepNum;
          
          return (
            <AgentCard 
              key={step.id}
              name={step.name}
              description={step.desc}
              icon={step.icon}
              color={step.color}
              isActive={isActive}
              isCompleted={isCompleted}
            />
          );
        })}
      </div>

      {/* Telemetry, RCA, Execution & Verification Data Panels */}
      <div className="data-panels fade-in" style={{ 
        display: 'grid', 
        gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', 
        gap: '1rem',
        animationDelay: '0.4s', 
        marginTop: '1.5rem' 
      }}>
        <div className="data-card glass-panel">
          <h3><Activity size={18} color="#06b6d4" /> Detected Anomalies</h3>
          <ul>
            {anomalies.map((a, i) => (
              <li key={i}><strong>{a.metric}</strong> on <code>{a.source}</code> ({a.value})</li>
            ))}
            {anomalies.length === 0 && <li className="empty">No active anomaly triggers</li>}
          </ul>
        </div>
        
        <div className="data-card glass-panel">
          <h3><GitBranch size={18} color="#3b82f6" /> Root Cause Analysis (RCA)</h3>
          <ul>
            {rootCauses.map((rc, i) => (
              <li key={i}><strong>{rc.service}</strong>: {rc.description}</li>
            ))}
            {rootCauses.length === 0 && <li className="empty">Dependency graph quiescent...</li>}
          </ul>
        </div>

        <div className="data-card glass-panel">
          <h3><Crosshair size={18} color="#8b5cf6" /> Proposed Remediation Plan</h3>
          <ul>
            {actions.map((act, i) => (
              <li key={i} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <span><strong>{act.action}</strong> &rarr; <code>{act.target}</code></span>
                <span className={`status-sm ${act.status?.toLowerCase() || 'pending'}`}>{act.status || 'PENDING'}</span>
              </li>
            ))}
            {actions.length === 0 && <li className="empty">No remediation plan queued</li>}
          </ul>
        </div>

        <div className="data-card glass-panel">
          <h3><CheckCircle2 size={18} color="#10b981" /> Verification & Evidence Report</h3>
          {verificationReport ? (
            <div style={{ fontSize: '0.85rem', color: '#cbd5e1' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.5rem' }}>
                <span>Status:</span>
                <strong style={{ color: verificationReport.verification_passed ? '#10b981' : '#ef4444' }}>
                  {verificationReport.status}
                </strong>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.5rem' }}>
                <span>Threat Reduction Ratio (TRR):</span>
                <strong>{(verificationReport.threat_reduction_ratio * 100).toFixed(1)}%</strong>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.5rem' }}>
                <span>Residual Risk:</span>
                <strong>{verificationReport.residual_risk?.toFixed(3)}</strong>
              </div>
              <p style={{ margin: '0.5rem 0 0', fontSize: '0.8rem', color: '#94a3b8' }}>
                {verificationReport.verification_reasons?.[0]}
              </p>
            </div>
          ) : (
            <p className="empty">Awaiting post-execution evidence...</p>
          )}
        </div>
      </div>
      </>
      )}

      {/* Terminal / Live Communications Console */}
      <div className="glass-panel terminal-wrapper fade-in" style={{ animationDelay: '0.6s', marginTop: '1.5rem' }}>
        <h3 style={{ margin: '0 0 1rem 0', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <div style={{ width: '10px', height: '10px', borderRadius: '50%', background: '#10b981', animation: 'pulseGlow 2s infinite' }} />
          Live Agent Communications & Self-Healing Trace Log
        </h3>
        <LogConsole logs={logs} />
      </div>
    </div>
  );
}

export default App;
