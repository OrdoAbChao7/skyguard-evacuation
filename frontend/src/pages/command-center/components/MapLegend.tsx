import { useState } from 'react';
import type { SafetyStateName } from '../../../services/safetyApi';
import type { RouteDisplayMode, ZoneAlert, ZoneAlertKind } from '../commandCenterUtils';
import './MapLegend.css';

interface MapLegendProps {
  state: SafetyStateName;
  mode: RouteDisplayMode;
  routeCount: number;
  /**
   * 当前地图染色告警（可选）：未展开时只在徽章里显示最高等级，
   * 例如「⚠ 2 个区域 ≥85%」，避免折叠状态看不到风险。
   */
  alerts?: ZoneAlert[];
}

export function mapModeBadgeText(mode: RouteDisplayMode, routeCount: number): string {
  if (mode === 'validated') return `✔ 已校验路线 · ${routeCount} 条`;
  if (mode === 'candidate') return `⚠ 候选方案 · ${routeCount} 条（未通过校验）`;
  return '⛔ 拒绝态 · 不绘制路线';
}

/** 面板标题上的模式徽章，与地图图例共用同一判定结果。 */
export function MapModeBadge({ mode, routeCount }: { mode: RouteDisplayMode; routeCount: number }) {
  return <span className="map-mode-badge" data-mode={mode}>{mapModeBadgeText(mode, routeCount)}</span>;
}

/** 折叠态的最高等级摘要：只报当前最严重的一档，避免一行塞满四档计数。 */
export function mapAlertBadgeText(alerts: ZoneAlert[]): string | null {
  const counts: Record<ZoneAlertKind, number> = {
    capacity_critical: 0,
    capacity_high: 0,
    capacity_elevated: 0,
    capacity_attention: 0,
    density_threshold: 0,
    structural_only: 0,
    none: 0,
  };
  for (const alert of alerts) counts[alert.kind]++;
  if (counts.capacity_critical > 0) return `⚠ ${counts.capacity_critical} 个区域 ≥85%`;
  if (counts.capacity_high > 0) return `⚠ ${counts.capacity_high} 个区域 ≥75%`;
  if (counts.capacity_elevated > 0) return `▲ ${counts.capacity_elevated} 个区域 ≥50%`;
  if (counts.capacity_attention > 0) return `• ${counts.capacity_attention} 个区域 ≥25%`;
  if (counts.density_threshold > 0) return `• ${counts.density_threshold} 个区域密度超阈`;
  return null;
}

type LegendShape = 'line' | 'arrow' | 'incident' | 'label' | 'frame' | 'frame-high' | 'frame-elevated' | 'frame-attention' | 'frame-density';

const LEGEND_ITEMS: Array<{ label: string; shape: LegendShape; className: string }> = [
  { label: '已通过独立校验的疏散路线', shape: 'line', className: 'map-legend-validated' },
  { label: '候选方案，未通过独立校验', shape: 'line', className: 'map-legend-candidate' },
  { label: '普通通道，无流量压力', shape: 'line', className: 'map-legend-corridor' },
  { label: '当前方案占用的通道', shape: 'line', className: 'map-legend-corridor-active' },
  { label: '被事件封闭的通道', shape: 'line', className: 'map-legend-corridor-closed' },
  { label: '通道状态未知', shape: 'line', className: 'map-legend-corridor-unknown' },
  { label: '已确认/已上报事件', shape: 'incident', className: 'map-legend-incident' },
  { label: '人员流动方向 / 该出口分配人数', shape: 'arrow', className: 'map-legend-arrow' },
  { label: '关注（占用率 25–50%）', shape: 'frame-attention', className: 'map-legend-zone-attention' },
  { label: '上升（占用率 50–75%）', shape: 'frame-elevated', className: 'map-legend-zone-elevated' },
  { label: '快满（占用率 75–85%）', shape: 'frame-high', className: 'map-legend-zone-high' },
  { label: '容量告急（占用率 ≥85%）', shape: 'frame', className: 'map-legend-zone-critical' },
  { label: '密度超阈（≥0.5 人/㎡）', shape: 'frame-density', className: 'map-legend-zone-density' },
];

function LegendMark({ shape, className }: { shape: LegendShape; className: string }) {
  if (shape === 'arrow') {
    return <svg viewBox="0 0 36 12" aria-hidden="true"><path d="M2 6 H29 M24 2 L29 6 L24 10" className={className} /></svg>;
  }
  if (shape === 'incident') {
    return <svg viewBox="0 0 36 12" aria-hidden="true"><circle cx="18" cy="6" r="4" className={className} /></svg>;
  }
  if (shape === 'frame' || shape === 'frame-high' || shape === 'frame-elevated' || shape === 'frame-attention' || shape === 'frame-density') {
    return <svg viewBox="0 0 36 12" aria-hidden="true"><rect x="4" y="2" width="28" height="8" className={className} /></svg>;
  }
  return <svg viewBox="0 0 36 12" aria-hidden="true"><line x1="2" y1="6" x2="34" y2="6" className={className} /></svg>;
}

/**
 * 地图图例：默认折叠为一行，避免挤占地图高度。
 * 13 类图元全部用内联 SVG 复刻，含义与 NetworkMap / ZoneAlertOverlay 的 CSS 类保持一致。
 * 区域框四级（黄虚线 → 橙虚线 → 橙实线 → 红闪烁）与占用率分档一一对应。
 * 结构性风险不染色，只用文字说明，避免被误读成「人多」。
 */
export default function MapLegend({ state, mode, routeCount, alerts = [] }: MapLegendProps) {
  const [open, setOpen] = useState(false);
  const alertBadge = mapAlertBadgeText(alerts);
  return <section className="map-legend" data-state={state}>
    <button
      type="button"
      className="map-legend-toggle"
      aria-expanded={open}
      aria-label={open ? '收起地图图例' : '展开地图图例'}
      onClick={() => setOpen(value => !value)}
    >
      <span className="map-legend-title">图例</span>
      <MapModeBadge mode={mode} routeCount={routeCount} />
      {!open && alertBadge ? <span className="map-legend-alert">{alertBadge}</span> : null}
      <span className="map-legend-action">{open ? '收起' : '展开'}</span>
    </button>
    {open ? <ul className="map-legend-grid">
      {LEGEND_ITEMS.map(item => <li className="map-legend-item" key={item.label}>
        <LegendMark shape={item.shape} className={item.className} />
        <span>{item.label}</span>
      </li>)}
    </ul> : null}
    {open ? <p className="map-legend-note">结构性风险（无本地出口 / 面积估算 / 观测不可信）：灰色文字说明，不染色</p> : null}
  </section>;
}