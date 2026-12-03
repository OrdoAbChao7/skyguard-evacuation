import type { SafetyRegion } from '../../../services/safetyApi';
import type { ZoneAlert, ZoneAlertKind } from '../commandCenterUtils';
import './ZoneAlertOverlay.css';

interface ZoneAlertOverlayProps {
  alerts: ZoneAlert[];
  regions: SafetyRegion[];
  bounds: { width: number; height: number };
  zoom: number;
  center: { x: number; y: number } | null;
}

/** 告警种类 → 地图 CSS 类名后缀；`null` 表示不绘制（structural_only / none）。 */
const classOf = (kind: ZoneAlertKind): string | null => {
  switch (kind) {
    case 'capacity_critical': return 'capacity-critical';
    case 'capacity_high': return 'capacity-high';
    case 'capacity_elevated': return 'capacity-elevated';
    case 'capacity_attention': return 'capacity-attention';
    case 'density_threshold': return 'density-threshold';
    default: return null; // structural_only / none 不绘制
  }
};

/**
 * 区域告警染色覆盖层。
 *
 * 关键约束：
 *  - **不得改动 NetworkMap.tsx 的 JSX**，因此用同尺寸、同 viewBox 的外层 SVG 叠在主地图上；
 *  - bounds 与 viewBox 的计算必须与 NetworkMap.tsx:108-116 / :174 保持同步，
 *    否则覆盖层会与主地图错位（缩放、拖拽后尤其明显）；
 *  - `pointer-events: none` 且 `aria-hidden`：不拦截地图拖拽 / 缩放 / 点选；
 *  - `structural_only` 与 `none` 一律不绘制：结构性风险与人数无关，染红会被误读成「人多」。
 */
export default function ZoneAlertOverlay({ alerts, regions, bounds, zoom, center }: ZoneAlertOverlayProps) {
  const viewBox = `${(center?.x ?? bounds.width / 2) - bounds.width / zoom / 2} ${(center?.y ?? bounds.height / 2) - bounds.height / zoom / 2} ${bounds.width / zoom} ${bounds.height / zoom}`;
  const regionById = new Map(regions.map(region => [region.id, region]));
  const painted = alerts.filter(alert => classOf(alert.kind) !== null);
  return (
    <svg className="zone-alert-overlay" viewBox={viewBox} pointerEvents="none" aria-hidden="true">
      {painted.map(alert => {
        const region = regionById.get(alert.regionId);
        if (!region) return null;
        const cls = classOf(alert.kind);
        if (cls === null) return null;
        return (
          <rect
            key={alert.regionId}
            x={region.geometry.x}
            y={region.geometry.y}
            width={region.geometry.width}
            height={region.geometry.height}
            className={`map-region zone-${cls}`}
          />
        );
      })}
    </svg>
  );
}
