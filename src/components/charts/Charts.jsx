import React, { useState } from 'react';
import { useSettings } from '../../context/SettingsContext';
import { EmptyState } from '../ui/Primitives';
import { BarChart3 } from 'lucide-react';

const PALETTE = ['#2563eb', '#059669', '#d97706', '#dc2626', '#6366f1', '#0891b2'];

export function MultiLineChart({
  data = [],
  series = [{ key: 'value', label: 'Value', color: '#2563eb' }],
  xKey = 'label',
  height = 220,
  yDomain = null,
  emptyText = 'No series observations recorded yet',
}) {
  const { settings } = useSettings();
  const [hoverIdx, setHoverIdx] = useState(null);

  if (!data || data.length === 0) {
    return <EmptyState icon={BarChart3} title="No Time-Series Data" description={emptyText} />;
  }

  const width = 640;
  const pad = { top: 16, right: 20, bottom: 28, left: 46 };
  const plotW = width - pad.left - pad.right;
  const plotH = height - pad.top - pad.bottom;

  const allVals = data.flatMap((d) => series.map((s) => Number(d[s.key] ?? 0)));
  const minY = yDomain ? yDomain[0] : Math.min(0, ...allVals);
  const maxY = yDomain ? yDomain[1] : Math.max(1e-6, ...allVals) * 1.1;
  const spanY = Math.max(maxY - minY, 1e-6);

  const getX = (i) =>
    data.length === 1 ? pad.left + plotW / 2 : pad.left + (i / (data.length - 1)) * plotW;
  const getY = (val) => pad.top + plotH - ((Number(val) - minY) / spanY) * plotH;

  const ticks = [0, 0.25, 0.5, 0.75, 1].map((t) => minY + t * spanY);

  return (
    <div className="w-full">
      <div className="flex flex-wrap items-center justify-end gap-4 mb-2 text-xs">
        {series.map((s, idx) => (
          <div key={s.key} className="flex items-center gap-1.5 text-slate-600">
            <span
              className="w-2.5 h-2.5 rounded-full"
              style={{ backgroundColor: s.color || PALETTE[idx % PALETTE.length] }}
            />
            <span>{s.label}</span>
          </div>
        ))}
      </div>

      <div className="relative w-full">
        <svg viewBox={`0 0 ${width} ${height}`} className="w-full h-auto overflow-visible">
          {ticks.map((tv, idx) => {
            const y = getY(tv);
            return (
              <g key={idx}>
                {settings.showGridlines && (
                  <line
                    x1={pad.left}
                    y1={y}
                    x2={width - pad.right}
                    y2={y}
                    stroke="#e2e8f0"
                    strokeDasharray="3 3"
                  />
                )}
                <text
                  x={pad.left - 8}
                  y={y + 3}
                  textAnchor="end"
                  className="fill-slate-400 text-[10px] tabular-nums"
                >
                  {tv >= 100 ? tv.toFixed(0) : tv.toFixed(2)}
                </text>
              </g>
            );
          })}

          {series.map((s, sIdx) => {
            const color = s.color || PALETTE[sIdx % PALETTE.length];
            const pts = data.map((d, i) => `${getX(i)},${getY(d[s.key] ?? 0)}`).join(' ');
            const firstX = getX(0);
            const lastX = getX(data.length - 1);
            const areaPts = `${firstX},${pad.top + plotH} ${pts} ${lastX},${pad.top + plotH}`;
            return (
              <g key={s.key}>
                {series.length === 1 && (
                  <polygon points={areaPts} fill={color} fillOpacity="0.08" />
                )}
                <polyline
                  fill="none"
                  stroke={color}
                  strokeWidth="2"
                  strokeLinejoin="round"
                  strokeLinecap="round"
                  points={pts}
                  className={settings.chartAnimations ? 'transition-all duration-200' : ''}
                />
              </g>
            );
          })}

          {hoverIdx !== null && data[hoverIdx] && (
            <line
              x1={getX(hoverIdx)}
              y1={pad.top}
              x2={getX(hoverIdx)}
              y2={pad.top + plotH}
              stroke="#94a3b8"
              strokeWidth="1"
              strokeDasharray="2 2"
            />
          )}

          {data.map((d, i) => (
            <g key={i}>
              {series.map((s, sIdx) => {
                const color = s.color || PALETTE[sIdx % PALETTE.length];
                return (
                  <circle
                    key={s.key}
                    cx={getX(i)}
                    cy={getY(d[s.key] ?? 0)}
                    r={hoverIdx === i ? 4.5 : data.length <= 25 ? 2.5 : 0}
                    fill={color}
                    stroke="#ffffff"
                    strokeWidth="1.5"
                  />
                );
              })}
              <rect
                x={getX(i) - plotW / Math.max(data.length * 2, 2)}
                y={pad.top}
                width={plotW / Math.max(data.length, 1)}
                height={plotH}
                fill="transparent"
                onMouseEnter={() => setHoverIdx(i)}
                onMouseLeave={() => setHoverIdx(null)}
              />
            </g>
          ))}

          {/* X-axis edge labels */}
          <text x={pad.left} y={height - 6} className="fill-slate-400 text-[10px]">
            {String(data[0]?.[xKey] ?? '')}
          </text>
          {data.length > 1 && (
            <text
              x={width - pad.right}
              y={height - 6}
              textAnchor="end"
              className="fill-slate-400 text-[10px]"
            >
              {String(data[data.length - 1]?.[xKey] ?? '')}
            </text>
          )}
        </svg>

        {hoverIdx !== null && data[hoverIdx] && (
          <div className="mt-2 px-3 py-1.5 rounded-lg bg-slate-900 text-white text-[11px] flex flex-wrap items-center justify-between gap-3">
            <span className="font-medium">{String(data[hoverIdx][xKey] ?? `#${hoverIdx + 1}`)}</span>
            <div className="flex items-center gap-3 tabular-nums">
              {series.map((s, idx) => (
                <span key={s.key} className="flex items-center gap-1">
                  <span
                    className="w-2 h-2 rounded-full"
                    style={{ backgroundColor: s.color || PALETTE[idx % PALETTE.length] }}
                  />
                  {s.label}: <strong>{Number(data[hoverIdx][s.key] ?? 0).toFixed(3)}</strong>
                </span>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

export function VerticalBarChart({
  data = [],
  labelKey = 'label',
  valueKey = 'value',
  color = '#2563eb',
  height = 200,
  emptyText = 'No categorical data available',
}) {
  const { settings } = useSettings();
  const [hoverIdx, setHoverIdx] = useState(null);

  if (!data || data.length === 0) {
    return <EmptyState icon={BarChart3} title="No Distribution Data" description={emptyText} />;
  }

  const width = 560;
  const pad = { top: 14, right: 16, bottom: 34, left: 42 };
  const plotW = width - pad.left - pad.right;
  const plotH = height - pad.top - pad.bottom;
  const maxVal = Math.max(1e-6, ...data.map((d) => Number(d[valueKey] ?? 0))) * 1.15;
  const step = plotW / data.length;
  const barW = Math.min(44, step * 0.62);

  return (
    <svg viewBox={`0 0 ${width} ${height}`} className="w-full h-auto">
      {[0, 0.5, 1].map((t, i) => {
        const y = pad.top + plotH * (1 - t);
        const val = maxVal * t;
        return (
          <g key={i}>
            {settings.showGridlines && (
              <line x1={pad.left} y1={y} x2={width - pad.right} y2={y} stroke="#e2e8f0" strokeDasharray="3 3" />
            )}
            <text x={pad.left - 6} y={y + 3} textAnchor="end" className="fill-slate-400 text-[10px] tabular-nums">
              {val >= 10 ? val.toFixed(0) : val.toFixed(2)}
            </text>
          </g>
        );
      })}

      {data.map((d, idx) => {
        const val = Number(d[valueKey] ?? 0);
        const h = (val / maxVal) * plotH;
        const x = pad.left + idx * step + (step - barW) / 2;
        const y = pad.top + plotH - h;
        const barColor = d.color || color;
        return (
          <g
            key={idx}
            onMouseEnter={() => setHoverIdx(idx)}
            onMouseLeave={() => setHoverIdx(null)}
          >
            <rect
              x={x}
              y={y}
              width={barW}
              height={Math.max(h, 2)}
              rx="4"
              fill={barColor}
              fillOpacity={hoverIdx === idx ? 1 : 0.85}
            />
            {hoverIdx === idx && (
              <text
                x={x + barW / 2}
                y={y - 4}
                textAnchor="middle"
                className="fill-slate-900 text-[10px] font-semibold tabular-nums"
              >
                {val >= 10 ? val.toFixed(0) : val.toFixed(3)}
              </text>
            )}
            <text
              x={x + barW / 2}
              y={height - 10}
              textAnchor="middle"
              className="fill-slate-600 text-[10px]"
            >
              {String(d[labelKey]).slice(0, 14)}
            </text>
          </g>
        );
      })}
    </svg>
  );
}

export function HorizontalBarList({ items = [], maxItems = 8, valueFormatter = (v) => v.toFixed(3) }) {
  if (!items || items.length === 0) {
    return <EmptyState icon={BarChart3} title="No Drivers Recorded" description="No attribution entries found." />;
  }
  const sliced = items.slice(0, maxItems);
  const maxAbs = Math.max(1e-6, ...sliced.map((i) => Math.abs(Number(i.value || 0))));

  return (
    <div className="space-y-2.5">
      {sliced.map((item, idx) => {
        const val = Number(item.value || 0);
        const pct = Math.min(100, (Math.abs(val) / maxAbs) * 100);
        return (
          <div key={idx} className="space-y-1">
            <div className="flex items-center justify-between text-xs gap-2">
              <span className="font-mono text-slate-700 truncate">{item.label}</span>
              <span className="font-medium text-slate-900 tabular-nums shrink-0">
                {valueFormatter(val)}
              </span>
            </div>
            <div className="w-full h-2 rounded-full bg-slate-100 overflow-hidden">
              <div
                className="h-full rounded-full transition-all duration-200"
                style={{
                  width: `${Math.max(pct, 2)}%`,
                  backgroundColor: item.color || '#2563eb',
                }}
              />
            </div>
          </div>
        );
      })}
    </div>
  );
}

export function DonutBreakdown({ segments = [] }) {
  const total = segments.reduce((sum, s) => sum + Number(s.value || 0), 0);
  if (total <= 0) {
    return <EmptyState icon={BarChart3} title="Zero Observations" description="No entries recorded in this breakdown." />;
  }

  let cumulative = 0;
  const r = 42;
  const cx = 56;
  const cy = 56;
  const circ = 2 * Math.PI * r;

  return (
    <div className="flex flex-col items-center gap-4">
      <svg width="112" height="112" viewBox="0 0 112 112" className="shrink-0">
        <circle cx={cx} cy={cy} r={r} fill="none" stroke="#f1f5f9" strokeWidth="14" />
        {segments.map((seg, i) => {
          const val = Number(seg.value || 0);
          if (val <= 0) return null;
          const frac = val / total;
          const dash = frac * circ;
          const offset = -(cumulative * circ);
          cumulative += frac;
          return (
            <circle
              key={seg.label || i}
              cx={cx}
              cy={cy}
              r={r}
              fill="none"
              stroke={seg.color || PALETTE[i % PALETTE.length]}
              strokeWidth="14"
              strokeDasharray={`${dash} ${circ}`}
              strokeDashoffset={offset}
              transform={`rotate(-90 ${cx} ${cy})`}
            />
          );
        })}
        <text x={cx} y={cy + 4} textAnchor="middle" className="fill-slate-900 text-sm font-semibold tabular-nums">
          {total}
        </text>
      </svg>

      <div className="w-full space-y-1.5">
        {segments.map((seg, i) => (
          <div key={seg.label || i} className="flex items-center justify-between gap-2 text-xs">
            <div className="flex items-center gap-2 text-slate-700 min-w-0">
              <span
                className="w-2.5 h-2.5 rounded-sm shrink-0"
                style={{ backgroundColor: seg.color || PALETTE[i % PALETTE.length] }}
              />
              <span className="truncate">{seg.label}</span>
            </div>
            <span className="font-medium text-slate-900 tabular-nums whitespace-nowrap shrink-0">
              {seg.value} ({((Number(seg.value || 0) / total) * 100).toFixed(0)}%)
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}

export function MatrixHeatmap({ cells = [], valueLabel = 'Magnitude', cols = 20 }) {
  const [hovered, setHovered] = useState(null);
  if (!cells || cells.length === 0) {
    return <EmptyState icon={BarChart3} title="No Heatmap Vector" description="Run World Model inference or start replay to populate dimensions." />;
  }
  const maxVal = Math.max(1e-6, ...cells.map((c) => Math.abs(Number(c.value || 0))));

  return (
    <div className="space-y-2">
      <div
        className="grid gap-1"
        style={{ gridTemplateColumns: `repeat(${cols}, minmax(0, 1fr))` }}
      >
        {cells.map((c, idx) => {
          const norm = Math.min(1, Math.abs(Number(c.value || 0)) / maxVal);
          const bg =
            norm > 0.75
              ? 'bg-red-500'
              : norm > 0.5
              ? 'bg-amber-400'
              : norm > 0.25
              ? 'bg-blue-400'
              : norm > 0.05
              ? 'bg-blue-100'
              : 'bg-slate-100';
          return (
            <button
              key={idx}
              type="button"
              onMouseEnter={() => setHovered(c)}
              onFocus={() => setHovered(c)}
              onMouseLeave={() => setHovered(null)}
              aria-label={`${c.name}: ${c.value}`}
              className={`h-3.5 w-full rounded-[2px] ${bg} transition-transform hover:scale-125 focus:outline-none focus:ring-1 focus:ring-slate-900`}
            />
          );
        })}
      </div>
      <div className="flex items-center justify-between text-[11px] text-slate-500 min-h-[20px]">
        {hovered ? (
          <span>
            <strong className="font-mono text-slate-800">{hovered.name}</strong> (dim #{hovered.index}):{' '}
            <strong className="text-slate-900 tabular-nums">{Number(hovered.value).toFixed(4)}</strong>
          </span>
        ) : (
          <span>Hover any cell across {cells.length} dimensions to inspect {valueLabel}.</span>
        )}
        <div className="flex items-center gap-1.5">
          <span>Low</span>
          <span className="w-2.5 h-2.5 rounded-sm bg-slate-100 border border-slate-200" />
          <span className="w-2.5 h-2.5 rounded-sm bg-blue-100" />
          <span className="w-2.5 h-2.5 rounded-sm bg-blue-400" />
          <span className="w-2.5 h-2.5 rounded-sm bg-amber-400" />
          <span className="w-2.5 h-2.5 rounded-sm bg-red-500" />
          <span>High</span>
        </div>
      </div>
    </div>
  );
}
