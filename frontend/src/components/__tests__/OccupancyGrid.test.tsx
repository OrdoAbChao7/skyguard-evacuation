import { render } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import OccupancyGrid from '../OccupancyGrid';
import type { SafetyObservation, SafetyRegion } from '../../services/safetyApi';

function region(id: string, name: string, capacity: number): SafetyRegion {
  return {
    id,
    name,
    area_m2: 100,
    area_provenance: 'synthetic',
    geometry: { x: 0, y: 0, width: 10, height: 10 },
    holding_capacity_persons: capacity,
    enabled: true,
    camera: { camera_id: 'CAM-1', calibration_status: 'surveyed', calibration_version: 'v1' },
  };
}

function observation(regionId: string, count: number): SafetyObservation {
  return {
    id: `obs-${regionId}`,
    region_id: regionId,
    observed_at: '2026-11-22T10:00:00.000Z',
    estimated_count: count,
    estimated_density: 0,
    confidence: 0.9,
    source: 'simulation',
    provider: 'test',
    model_version: 'v1',
    valid: true,
  };
}

describe('OccupancyGrid 红框告警', () => {
  it('在占用率大于等于 85% 时添加 zone-card--alert', () => {
    const { container } = render(<OccupancyGrid
      regions={[region('R-90', '九成区', 100), region('R-85', '八成五区', 100), region('R-80', '八成区', 100)]}
      risks={[]}
      observations={[observation('R-90', 90), observation('R-85', 85), observation('R-80', 80)]}
      loading={false}
    />);
    const cards = container.querySelectorAll('article.occ-cell');
    expect(cards).toHaveLength(3);
    expect(cards[0]).toHaveClass('zone-card--alert');
    expect(cards[0]).toHaveAttribute('data-over', 'true');
    expect(cards[1]).toHaveClass('zone-card--alert');
    expect(cards[1]).toHaveAttribute('data-over', 'true');
    expect(cards[2]).not.toHaveClass('zone-card--alert');
    expect(container.querySelector('.occ-motion-badge')).toHaveTextContent('闪烁：开');
  });

describe('OccupancyGrid 范围说明', () => {
  it('传入 scopeNote 时在表头显示，未传时不渲染', () => {
    const first = render(<OccupancyGrid
      regions={[region('R-1', '一区', 100)]}
      risks={[]}
      observations={[observation('R-1', 10)]}
      loading={false}
      scopeNote="仅 33 个非闸口区域"
    />);
    expect(first.container.querySelector('.occ-scope-note')).toHaveTextContent('仅 33 个非闸口区域');
    first.unmount();
  });

  it('未传 scopeNote 时不渲染表头说明', () => {
    const { container } = render(<OccupancyGrid regions={[region('R-1', '一区', 100)]} risks={[]} observations={[]} loading={false} />);
    expect(container.querySelector('.occ-scope-note')).toBeNull();
  });
});

});