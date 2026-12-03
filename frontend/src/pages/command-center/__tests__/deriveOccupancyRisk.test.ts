import { describe, expect, it } from 'vitest';
import type { RegionRisk, SafetyObservation, SafetyRegion } from '../../../services/safetyApi';
import {
  deriveOccupancyRisk,
  latestValidObservations,
  occupancyRiskLevel,
  sumLatestObservationCounts,
} from '../commandCenterUtils';

function region(id: string, capacity = 100): SafetyRegion {
  return {
    id,
    name: id,
    area_m2: 100,
    area_provenance: 'synthetic',
    geometry: { x: 0, y: 0, width: 10, height: 10 },
    holding_capacity_persons: capacity,
    enabled: true,
    camera: { camera_id: `CAM-${id}`, calibration_status: 'surveyed', calibration_version: 'v1' },
  };
}

function observation(
  regionId: string,
  count: number,
  observedAt = '2026-11-22T10:00:00.000Z',
  valid = true,
): SafetyObservation {
  return {
    id: `obs-${regionId}-${observedAt}-${count}`,
    region_id: regionId,
    observed_at: observedAt,
    estimated_count: count,
    estimated_density: 0,
    confidence: 0.9,
    source: 'simulation',
    provider: 'test',
    model_version: 'v1',
    valid,
  };
}

function risk(regionId: string, level: RegionRisk['level'] = 'unknown'): RegionRisk {
  return {
    regionId,
    level,
    count: 999,
    density: 4.2,
    confidence: 0.8,
    observedAt: '2026-11-22T10:00:00.000Z',
    ageSeconds: 1,
    trusted: true,
    signals: [],
    thresholdsSource: 'test',
  };
}

describe('deriveOccupancyRisk', () => {
  it('按 40% / 75% / 85% 四档派生，85% 为 critical', () => {
    const regions = ['R-39', 'R-40', 'R-75', 'R-85'].map(id => region(id));
    const observations = [39, 40, 75, 85].map((count, index) => observation(regions[index].id, count));
    const risks = regions.map(item => risk(item.id));
    const result = deriveOccupancyRisk(regions, observations, risks);

    expect(result.map(item => item.level)).toEqual(['normal', 'watch', 'high', 'critical']);
    expect(occupancyRiskLevel(0.399)).toBe('normal');
    expect(occupancyRiskLevel(0.40)).toBe('watch');
    expect(occupancyRiskLevel(0.749)).toBe('watch');
    expect(occupancyRiskLevel(0.75)).toBe('high');
    expect(occupancyRiskLevel(0.849)).toBe('high');
    expect(occupancyRiskLevel(0.85)).toBe('critical');
  });

  it('只替换 level，保留后端 count / density / confidence；返回新对象和数组', () => {
    const regions = [region('R-A')];
    const observations = [observation('R-A', 20)];
    const risks = [risk('R-A')];
    const result = deriveOccupancyRisk(regions, observations, risks);

    expect(result).not.toBe(risks);
    expect(result[0]).not.toBe(risks[0]);
    expect(result[0].level).toBe('normal');
    expect(result[0].count).toBe(999);
    expect(result[0].density).toBe(4.2);
    expect(result[0].confidence).toBe(0.8);
    expect(risks[0].level).toBe('unknown');
  });

  it('无观测、无区域或容量未知时保留原风险等级', () => {
    const noObservation = deriveOccupancyRisk([region('R-A')], [], [risk('R-A', 'watch')]);
    expect(noObservation[0].level).toBe('watch');

    const noRegion = deriveOccupancyRisk([], [observation('R-A', 90)], [risk('R-A', 'high')]);
    expect(noRegion[0].level).toBe('high');

    const noCapacity = deriveOccupancyRisk([region('R-A', 0)], [observation('R-A', 90)], [risk('R-A', 'normal')]);
    expect(noCapacity[0].level).toBe('normal');
  });

  it('无效的最新观测不覆盖较早的有效观测', () => {
    const regions = [region('R-A')];
    const observations = [
      observation('R-A', 90, '2026-11-22T10:00:00.000Z', true),
      observation('R-A', 10, '2026-11-22T10:05:00.000Z', false),
    ];
    const result = deriveOccupancyRisk(regions, observations, [risk('R-A')]);
    expect(result[0].level).toBe('critical');
  });
});

describe('抽样人数汇总', () => {
  it('每区域只取最新有效观测后求和，不重复累加历史观测', () => {
    const observations = [
      observation('R-A', 100, '2026-11-22T10:00:00.000Z'),
      observation('R-A', 200, '2026-11-22T10:05:00.000Z'),
      observation('R-A', 999, '2026-11-22T10:10:00.000Z', false),
      observation('R-B', 300, '2026-11-22T10:00:00.000Z'),
    ];

    expect(latestValidObservations(observations).get('R-A')?.estimated_count).toBe(200);
    expect(sumLatestObservationCounts(observations)).toBe(500);
    expect(sumLatestObservationCounts([])).toBeNull();
  });
});
