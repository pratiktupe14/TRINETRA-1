import React, { useCallback, useEffect, useState } from 'react';
import {
  CheckCircle2,
  Pause,
  Play,
  PlayCircle,
  RefreshCw,
  Square,
  AlertTriangle,
  FileCode2,
} from 'lucide-react';
import {
  Badge,
  Button,
  Card,
  CardHeader,
  EmptyState,
  ErrorBanner,
  KpiCard,
  NoticeBanner,
  StatusBadge,
} from '../components/ui/Primitives';
import { apiFetch, formatBytes, formatTimestamp } from '../utils/api';
import { ShadowReplaySection } from '../components/ShadowIntelligencePanels';
import { useSettings } from '../context/SettingsContext';

export default function TrafficReplayStudioPage({ onStatusSync, refreshSignal }) {
  const { settings } = useSettings();
  const [datasetsInfo, setDatasetsInfo] = useState(null);
  const [statusData, setStatusData] = useState(null);
  const [selectedPath, setSelectedPath] = useState('tests/fixtures/synthetic_trace.pcap');
  const [replaySpeed, setReplaySpeed] = useState(10.0);
  const [windowSize, setWindowSize] = useState(2);
  const [stride, setStride] = useState(1);
  const [horizons, setHorizons] = useState([1, 3, 5]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [actionMessage, setActionMessage] = useState(null);

  const loadReplayState = useCallback(async () => {
    try {
      const [dsRes, stRes] = await Promise.all([
        apiFetch('/api/v1/dashboard/datasets'),
        apiFetch('/api/v1/monitor/status'),
      ]);
      setDatasetsInfo(dsRes);
      setStatusData(stRes);
      const firstCompat = (dsRes.datasets || []).find((d) => d.replay_compatible);
      if (firstCompat) {
        setSelectedPath((prev) => prev || firstCompat.path);
      }
      setError(null);
    } catch (err) {
      setError(err);
    }
  }, []);

  useEffect(() => {
    loadReplayState();
    if (!settings.autoRefreshSeconds) return;
    const pollMs = Math.min(settings.autoRefreshSeconds, 3) * 1000;
    const id = setInterval(loadReplayState, pollMs);
    return () => clearInterval(id);
  }, [loadReplayState, settings.autoRefreshSeconds, refreshSignal]);

  const handleAction = async (action) => {
    setBusy(true);
    setError(null);
    setActionMessage(null);
    try {
      let res;
      if (action === 'start') {
        res = await apiFetch('/api/v1/monitor/start', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            mode: 'PCAP_REPLAY',
            pcap_path: selectedPath,
            replay_speed: Number(replaySpeed),
            window_size: Number(windowSize),
            stride: Number(stride),
            horizons,
          }),
        });
        setActionMessage(`Started deterministic PCAP replay on ${selectedPath}`);
      } else {
        res = await apiFetch(`/api/v1/monitor/${action}`, { method: 'POST' });
        setActionMessage(`Replay action '${action}' executed (${res.status}).`);
      }
      setStatusData(res);
      if (onStatusSync) onStatusSync();
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
      await loadReplayState();
    }
  };

  const toggleHorizon = (h) => {
    setHorizons((prev) => {
      if (prev.includes(h)) {
        return prev.length > 1 ? prev.filter((x) => x !== h) : prev;
      }
      return [...prev, h].sort((a, b) => a - b);
    });
  };

  const datasets = datasetsInfo?.datasets || [];
  const selectedDataset = datasets.find((d) => d.path === selectedPath);
  const currentState = statusData?.status || 'IDLE';
  const adapterStats = statusData?.adapter_stats || {};
  const isRunning = currentState === 'RUNNING';
  const isPaused = currentState === 'PAUSED';

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900 tracking-tight">Traffic Replay Studio</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Deterministic offline PCAP replay into RealtimeFlowAggregator, TemporalWindowEngine, and World Model Inference.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <StatusBadge status={currentState} />
          <Button variant="secondary" size="sm" onClick={loadReplayState}>
            <RefreshCw size={13} /> Refresh
          </Button>
        </div>
      </div>

      <ErrorBanner error={error} onRetry={loadReplayState} />
      {actionMessage && (
        <NoticeBanner tone="emerald" icon={CheckCircle2} title="Session Updated">
          {actionMessage}
        </NoticeBanner>
      )}

      {/* Session KPIs */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <KpiCard label="Packets Emitted" value={statusData?.total_packets_received ?? 0} subtext={`Rate: ${adapterStats.packet_rate_pps ?? 0} pps`} icon={PlayCircle} tone="blue" />
        <KpiCard label="Completed Flows" value={statusData?.completed_flows ?? 0} subtext={`Active: ${statusData?.active_flows ?? 0}`} icon={PlayCircle} tone="emerald" />
        <KpiCard label="Windows Encoded" value={statusData?.windows_processed ?? 0} subtext={`Window T=${statusData?.window_size ?? windowSize}, Stride=${statusData?.stride ?? stride}`} icon={PlayCircle} tone="slate" />
        <KpiCard label="World Model Forecasts" value={statusData?.predictions_generated ?? 0} subtext={`Bytes: ${formatBytes(adapterStats.bytes_captured)}`} icon={PlayCircle} tone="blue" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        {/* Dataset Selection & Compatibility */}
        <Card className="lg:col-span-7">
          <CardHeader
            title="Discovered Local Telemetry Datasets"
            subtitle="Verified files on disk checked for PCAP_REPLAY compatibility"
            icon={FileCode2}
          />
          {datasets.length === 0 ? (
            <EmptyState
              title="No Local Telemetry Files Discovered"
              description="Place .pcap or .csv files under tests/fixtures/ or artifacts/datasets/."
            />
          ) : (
            <div className="space-y-2">
              {datasets.map((ds) => {
                const selected = ds.path === selectedPath;
                return (
                  <button
                    key={ds.id}
                    type="button"
                    onClick={() => setSelectedPath(ds.path)}
                    className={`w-full p-3 rounded-xl border text-left transition-colors ${
                      selected
                        ? 'border-blue-500 bg-blue-50/50'
                        : 'border-slate-200 bg-white hover:bg-slate-50'
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2 flex-wrap">
                      <div>
                        <div className="flex items-center gap-2">
                          <span className="text-xs font-semibold text-slate-900">{ds.name}</span>
                          <Badge tone="neutral">{ds.format}</Badge>
                          <span className="text-[11px] text-slate-500 tabular-nums">{ds.size_human}</span>
                        </div>
                        <div className="font-mono text-[11px] text-slate-500 mt-0.5">{ds.path}</div>
                      </div>
                      <Badge tone={ds.replay_compatible ? 'emerald' : 'amber'}>
                        {ds.replay_compatible ? 'Replay Compatible' : 'Non-Replay Format'}
                      </Badge>
                    </div>
                    <div className="mt-1.5 text-[11px] text-slate-600">{ds.compatibility_note}</div>
                  </button>
                );
              })}
            </div>
          )}
        </Card>

        {/* Controls & Session Status */}
        <Card className="lg:col-span-5">
          <CardHeader
            title="Replay Controls & Configuration"
            subtitle="Manage playback pacing, window parameters, and session lifecycle"
            icon={PlayCircle}
          />
          <div className="space-y-4 text-xs">
            <div>
              <label className="block font-medium text-slate-700 mb-1">Selected PCAP Path</label>
              <input
                type="text"
                value={selectedPath}
                onChange={(e) => setSelectedPath(e.target.value)}
                className="w-full px-3 py-2 rounded-lg border border-slate-200 font-mono text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500"
              />
              {selectedDataset && !selectedDataset.replay_compatible && (
                <div className="mt-1.5 flex items-center gap-1.5 text-[11px] text-amber-700">
                  <AlertTriangle size={12} /> Selected file is {selectedDataset.format}; PCAP Replay Studio requires .pcap/.pcapng.
                </div>
              )}
            </div>

            <div className="grid grid-cols-3 gap-2.5">
              <div>
                <label className="block font-medium text-slate-700 mb-1">Speed Multiplier</label>
                <select
                  value={replaySpeed}
                  onChange={(e) => setReplaySpeed(Number(e.target.value))}
                  disabled={isRunning || isPaused}
                  className="w-full px-2.5 py-2 rounded-lg border border-slate-200 bg-white text-slate-800"
                >
                  <option value={0}>0x (Max Speed)</option>
                  <option value={1}>1x (Real-time)</option>
                  <option value={5}>5x Paced</option>
                  <option value={10}>10x Fast</option>
                </select>
              </div>
              <div>
                <label className="block font-medium text-slate-700 mb-1">Window Size T</label>
                <input
                  type="number"
                  min={1}
                  max={100}
                  value={windowSize}
                  disabled={isRunning || isPaused}
                  onChange={(e) => setWindowSize(e.target.value)}
                  className="w-full px-2.5 py-2 rounded-lg border border-slate-200 text-slate-800 tabular-nums"
                />
              </div>
              <div>
                <label className="block font-medium text-slate-700 mb-1">Stride</label>
                <input
                  type="number"
                  min={1}
                  max={50}
                  value={stride}
                  disabled={isRunning || isPaused}
                  onChange={(e) => setStride(e.target.value)}
                  className="w-full px-2.5 py-2 rounded-lg border border-slate-200 text-slate-800 tabular-nums"
                />
              </div>
            </div>

            <div>
              <label className="block font-medium text-slate-700 mb-1.5">Forecast Horizons (k)</label>
              <div className="flex items-center gap-2">
                {[1, 3, 5].map((h) => (
                  <button
                    key={h}
                    type="button"
                    disabled={isRunning || isPaused}
                    onClick={() => toggleHorizon(h)}
                    className={`px-3 py-1.5 rounded-lg border font-mono text-xs font-medium ${
                      horizons.includes(h)
                        ? 'bg-blue-600 text-white border-blue-600'
                        : 'bg-white text-slate-600 border-slate-200'
                    }`}
                  >
                    k={h}
                  </button>
                ))}
              </div>
            </div>

            {/* Playback Action Buttons */}
            <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-slate-100">
              <Button
                variant="primary"
                disabled={!statusData || busy || isRunning || isPaused || (selectedDataset && !selectedDataset.replay_compatible)}
                onClick={() => handleAction('start')}
              >
                <Play size={13} /> Start Replay
              </Button>
              {isRunning && (
                <Button variant="secondary" disabled={busy} onClick={() => handleAction('pause')}>
                  <Pause size={13} /> Pause
                </Button>
              )}
              {isPaused && (
                <Button variant="success" disabled={busy} onClick={() => handleAction('resume')}>
                  <Play size={13} /> Resume
                </Button>
              )}
              <Button
                variant="danger"
                disabled={busy || (!isRunning && !isPaused)}
                onClick={() => handleAction('stop')}
              >
                <Square size={13} /> Stop
              </Button>
            </div>

            {/* Session Info & Progress */}
            <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-slate-500">Replay Progress</span>
                <span className="font-mono font-medium text-slate-800 tabular-nums">
                  {adapterStats.elapsed_seconds ? `${adapterStats.elapsed_seconds}s elapsed` : 'Ready'}
                </span>
              </div>
              <div className="w-full h-2 rounded-full bg-slate-200 overflow-hidden">
                <div
                  className={`h-full rounded-full transition-all duration-300 ${
                    isRunning
                      ? 'bg-blue-600 w-3/4 animate-pulse'
                      : currentState === 'STOPPED' && (statusData?.total_packets_received || 0) > 0
                      ? 'bg-emerald-600 w-full'
                      : 'bg-slate-300 w-0'
                  }`}
                />
              </div>
              <div className="grid grid-cols-2 gap-2 pt-1 text-[11px] text-slate-600">
                <div>Start: <span className="font-mono">{formatTimestamp(statusData?.start_time)}</span></div>
                <div>Stop: <span className="font-mono">{formatTimestamp(statusData?.stop_time)}</span></div>
                <div>Active Mode: <span className="font-mono">{statusData?.mode || 'N/A'}</span></div>
                <div>Decode Errors: <span className="font-mono tabular-nums">{adapterStats.decode_errors ?? 0}</span></div>
              </div>
            </div>
          </div>
        </Card>
      </div>

      <ShadowReplaySection refreshSignal={refreshSignal} />
    </div>
  );
}
