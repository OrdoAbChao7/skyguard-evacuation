import { render } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import ZoneAlertOverlay from '../components/ZoneAlertOverlay';
import type { ZoneAlert } from '../commandCenterUtils';
import type { SafetyRegion } from '../../../services/safetyApi';

function region(id: string, geometry = { x: 0, y: 0, width: 10, height: 10 }): SafetyRegion {
  return {
    id,
    name: id,
    area_m2: 100,
    area_provenance: 'synthetic',
    geometry,
    holding_capacity_persons: 100,
    enabled: true,
    camera: { camera_id: `CAM-${id}`, calibration_status: 'surveyed', calibration_version: 'v1' },
  };
}

function alert(regionId: string, kind: ZoneAlert['kind']): ZoneAlert {
  return { regionId, kind, occupancyRatio: null, density: null, structuralSignals: [], reasons: [] };
}

describe('ZoneAlertOverlay', () => {
  it('只绘制容量告急 / 快满 / 密度超阈，结构性风险与正常不绘制', () => {
    const regions = [region('R-C'), region('R-H'), region('R-D'), region('R-S'), region('R-N')];
    const { container } = render(<ZoneAlertOverlay
      alerts={[alert('R-C', 'capacity_critical'), alert('R-H', 'capacity_high'), alert('R-D', 'density_threshold'), alert('R-S', 'structural_only'), alert('R-N', 'none')]}
      regions={regions}
      bounds={{ width: 100, height: 100 }}
      zoom={1}
      center={null}
    />);
    const rects = container.querySelectorAll('rect');
    expect(rects).toHaveLength(3);
    expect(rects[0]).toHaveClass('map-region', 'zone-capacity-critical');
    expect(rects[1]).toHaveClass('map-region', 'zone-capacity-high');
    expect(rects[2]).toHaveClass('map-region', 'zone-density-threshold');
  });

  it('四级占用率框都会被绘制：attention 黄框、elevated 橙框也可见', () => {
    const regions = [region('R-A'), region('R-E'), region('R-H'), region('R-C'), region('R-S'), region('R-N')];
    const { container } = render(<ZoneAlertOverlay
      alerts={[
        alert('R-A', 'capacity_attention'),
        alert('R-E', 'capacity_elevated'),
        alert('R-H', 'capacity_high'),
        alert('R-C', 'capacity_critical'),
        alert('R-S', 'structural_only'),
        alert('R-N', 'none'),
      ]}
      regions={regions}
      bounds={{ width: 100, height: 100 }}
      zoom={1}
      center={null}
    />);
    const rects = container.querySelectorAll('rect');
    expect(rects).toHaveLength(4);
    expect(rects[0]).toHaveClass('map-region', 'zone-capacity-attention');
    expect(rects[1]).toHaveClass('map-region', 'zone-capacity-elevated');
    expect(rects[2]).toHaveClass('map-region', 'zone-capacity-high');
    expect(rects[3]).toHaveClass('map-region', 'zone-capacity-critical');
  });

  it('viewBox 与主地图一致：未平移时以 bounds 中心为准，并按 zoom 收缩', () => {
    const { container } = render(<ZoneAlertOverlay
      alerts={[]}
      regions={[region('R-A')]}
      bounds={{ width: 200, height: 100 }}
      zoom={2}
      center={null}
    />);
    const svg = container.querySelector('svg')!;
    expect(svg).toHaveAttribute('viewBox', '50 25 100 50');
    expect(svg).toHaveAttribute('aria-hidden', 'true');
    expect(svg).toHaveAttribute('pointer-events', 'none');
  });

  it('平移后使用共享 center；缺失区域几何的告警跳过，不抛错', () => {
    const { container } = render(<ZoneAlertOverlay
      alerts={[alert('R-MISSING', 'capacity_critical'), alert('R-A', 'density_threshold')]}
      regions={[region('R-A', { x: 20, y: 30, width: 40, height: 50 })]}
      bounds={{ width: 200, height: 100 }}
      zoom={1}
      center={{ x: 120, y: 60 }}
    />);
    expect(container.querySelector('svg')).toHaveAttribute('viewBox', '20 10 200 100');
    const rect = container.querySelector('rect')!;
    expect(rect).toHaveAttribute('x', '20');
    expect(rect).toHaveAttribute('y', '30');
    expect(rect).toHaveAttribute('width', '40');
    expect(rect).toHaveAttribute('height', '50');
  });
});
