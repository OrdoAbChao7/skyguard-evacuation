import { describe, expect, it } from 'vitest';
import type { RegionRisk, SafetyObservation, SafetyRegion } from '../../../services/safetyApi';
import {
  degradedObservationHint,
  deriveZoneAlert,
  excludeGatePlazaRegions,
  isGatePlazaRegion,
  mapViewportBounds,
} from '../commandCenterUtils';

function region(id: string, capacity = 100, area = 100): SafetyRegion {
  return {
    id,
    name: id,
    area_m2: area,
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
  density: number,
  observedAt = '2026-11-27T10:00:00.000Z',
  valid = true,
): SafetyObservation {
  return {
    id: `obs-${regionId}-${observedAt}-${count}`,
    region_id: regionId,
    observed_at: observedAt,
    estimated_count: count,
    estimated_density: density,
    confidence: 0.9,
    source: 'simulation',
    provider: 'test',
    model_version: 'v1',
    valid,
  };
}

function risk(
  regionId: string,
  level: RegionRisk['level'] = 'unknown',
  signals: Array<{ code: string; message: string }> = [],
  density: number | null = null,
): RegionRisk {
  return {
    regionId,
    level,
    count: null,
    density,
    confidence: 0.9,
    observedAt: '2026-11-27T10:00:00.000Z',
    ageSeconds: 1,
    trusted: true,
    signals,
    thresholdsSource: 'test',
  };
}

describe('deriveZoneAlert 按原因派生', () => {
  it('85% / 90% 占用率为 capacity_critical，80% 为 capacity_high', () => {
    const regions = [region('R-85'), region('R-90'), region('R-80')];
    const observations = [observation('R-85', 85, 0.1), observation('R-90', 90, 0.1), observation('R-80', 80, 0.1)];
    const alerts = deriveZoneAlert(regions, observations, []);

    expect(alerts.map(alert => alert.kind)).toEqual(['capacity_critical', 'capacity_critical', 'capacity_high']);
    expect(alerts[1].occupancyRatio).toBeCloseTo(0.9);
    expect(alerts[1].reasons[0]).toContain('占用率 90%');
    expect(alerts[2].reasons[0]).toContain('占用率 80%');
  });

  it('容量未满但密度 ≥0.5 人/㎡ 为 density_threshold，并给出阈值原因', () => {
    const alerts = deriveZoneAlert([region('R-D')], [observation('R-D', 10, 0.62)], []);
    expect(alerts[0].kind).toBe('density_threshold');
    expect(alerts[0].reasons[0]).toBe('密度 0.62 人/㎡ 超过阈值 0.5 人/㎡');
  });

  it('密度阈值可覆盖；低于阈值且无结构性信号为 none', () => {
    const alerts = deriveZoneAlert([region('R-D')], [observation('R-D', 10, 0.6)], [], { densityThreshold: 0.8 });
    expect(alerts[0].kind).toBe('none');
  });

  it('后端 level=high 但只有结构性信号时不染色，只做 structural_only 说明', () => {
    // 真实数据：R_S01_L1_CREST 密度 0.04 却被后端判为 high，原因是 no_local_exit。
    const alerts = deriveZoneAlert(
      [region('R_S01_L1_CREST', 20000, 50000)],
      [observation('R_S01_L1_CREST', 2000, 0.04)],
      [risk('R_S01_L1_CREST', 'high', [{ code: 'no_local_exit', message: '该区域没有本地出口' }])],
    );
    expect(alerts[0].kind).toBe('structural_only');
    expect(alerts[0].reasons).toEqual(['该区域无本地出口，需借道通行（结构性风险，与人数无关）']);
    expect(alerts[0].density).toBeCloseTo(0.04);
    expect(alerts[0].occupancyRatio).toBeCloseTo(0.1);
  });
});


describe('deriveZoneAlert 边界与优先级', () => {
  it('容量/密度已触发时优先返回容量/密度原因，结构性信号只保留在 structuralSignals', () => {
    const alerts = deriveZoneAlert(
      [region('R-MIX')],
      [observation('R-MIX', 90, 0.2)],
      [risk('R-MIX', 'critical', [{ code: 'no_local_exit', message: '无出口' }])],
    );
    expect(alerts[0].kind).toBe('capacity_critical');
    expect(alerts[0].structuralSignals).toEqual(['no_local_exit']);
    expect(alerts[0].reasons[0]).toContain('占用率 90%');
  });

  it('未识别的 signal code 不触发结构性风险（避免把新后端信号误标为结构问题）', () => {
    const alerts = deriveZoneAlert(
      [region('R-NEW')],
      [observation('R-NEW', 10, 0.1)],
      [risk('R-NEW', 'high', [{ code: 'future_signal', message: '新信号' }])],
    );
    expect(alerts[0].kind).toBe('none');
    expect(alerts[0].structuralSignals).toEqual([]);
  });

  it('无观测 / 观测无效时不染色；更晚的无效观测不覆盖有效观测', () => {
    const noObservation = deriveZoneAlert([region('R-A')], [], [risk('R-A', 'critical')]);
    expect(noObservation[0].kind).toBe('none');
    expect(noObservation[0].occupancyRatio).toBeNull();

    const invalidLatest = deriveZoneAlert(
      [region('R-B')],
      [
        observation('R-B', 90, 0.1, '2026-11-27T10:00:00.000Z', true),
        observation('R-B', 1, 0.01, '2026-11-27T10:05:00.000Z', false),
      ],
      [],
    );
    expect(invalidLatest[0].kind).toBe('capacity_critical');
  });

  it('无容量时占用率为 null，仅按密度判定；占用率超过 100% 不截断', () => {
    const noCapacity = deriveZoneAlert([region('R-0', 0)], [observation('R-0', 50, 0.9)], []);
    expect(noCapacity[0].occupancyRatio).toBeNull();
    expect(noCapacity[0].kind).toBe('density_threshold');

    const overload = deriveZoneAlert([region('R-OV', 6750)], [observation('R-OV', 18000, 1.2)], []);
    expect(overload[0].occupancyRatio).toBeCloseTo(18000 / 6750);
    expect(overload[0].reasons[0]).toContain('267%');
  });

  it('观测密度优先于后端 risk.density：后端 high 不把 0.04 抬成 0.7', () => {
    const alerts = deriveZoneAlert(
      [region('R-F')],
      [observation('R-F', 10, 0.04)],
      [risk('R-F', 'high', [], 0.7)],
    );
    expect(alerts[0].kind).toBe('none');
    expect(alerts[0].density).toBeCloseTo(0.04);
  });

  it('区域顺序稳定，多出的风险区域追加为 none', () => {
    const alerts = deriveZoneAlert([region('R-1'), region('R-2')], [], [risk('R-3')]);
    expect(alerts.map(alert => alert.regionId)).toEqual(['R-1', 'R-2', 'R-3']);
    expect(alerts.every(alert => alert.kind === 'none')).toBe(true);
  });
});

describe('占用率四级分档（第二十二轮）', () => {
  it('attention 下界 25% 即为 capacity_attention，并给出四分之一容量原因', () => {
    const alerts = deriveZoneAlert([region('R-A25', 100)], [observation('R-A25', 25, 0.05)], []);
    expect(alerts[0].kind).toBe('capacity_attention');
    expect(alerts[0].occupancyRatio).toBeCloseTo(0.25);
    expect(alerts[0].reasons[0]).toContain('占用率 25%');
    expect(alerts[0].reasons[0]).toContain('已占四分之一容量');
  });

  it('attention 上界 49% 仍为 capacity_attention，50% 升为 capacity_elevated', () => {
    const alerts = deriveZoneAlert(
      [region('R-A49', 100), region('R-E50', 100)],
      [observation('R-A49', 49, 0.05), observation('R-E50', 50, 0.05)],
      [],
    );
    expect(alerts.map(alert => alert.kind)).toEqual(['capacity_attention', 'capacity_elevated']);
  });

  it('elevated 中段 60% 为 capacity_elevated，并说明超过半容量', () => {
    const alerts = deriveZoneAlert([region('R-E60', 100)], [observation('R-E60', 60, 0.05)], []);
    expect(alerts[0].kind).toBe('capacity_elevated');
    expect(alerts[0].reasons[0]).toContain('超过半容量');
  });

  it('elevated→high 边界 74% 仍为 capacity_elevated，75% 升为 capacity_high', () => {
    const alerts = deriveZoneAlert(
      [region('R-E74', 100), region('R-H75', 100)],
      [observation('R-E74', 74, 0.05), observation('R-H75', 75, 0.05)],
      [],
    );
    expect(alerts.map(alert => alert.kind)).toEqual(['capacity_elevated', 'capacity_high']);
    expect(alerts[1].reasons[0]).toContain('接近在留容量上限');
  });

  it('占用率优先于密度：25% 以上即使密度超阈也按占用率染色', () => {
    const alerts = deriveZoneAlert([region('R-30', 100)], [observation('R-30', 30, 0.9)], []);
    expect(alerts[0].kind).toBe('capacity_attention');
  });
});

describe('闸口过滤与地图外框', () => {
  it('只排除 _PLAZA 闸口广场，保留滩顶 / 生态带 / 步道', () => {
    const ids = ['R_GATE_01_PLAZA', 'R_S01_L1_CREST', 'R_E01_L1_BELT', 'R_W01_L1_WALK'];
    const regions = ids.map(id => ({ id }));
    expect(isGatePlazaRegion('R_GATE_12_PLAZA')).toBe(true);
    expect(isGatePlazaRegion('R_S01_L1_CREST')).toBe(false);
    expect(excludeGatePlazaRegions(regions).map(region => region.id)).toEqual(ids.slice(1));
  });

  it('真实场景口径：44 个区域中 11 个闸口广场，非闸口为 33 个', () => {
    const gates = Array.from({ length: 11 }, (_, index) => `R_GATE_${String(index + 1).padStart(2, '0')}_PLAZA`);
    const layers = ['CREST', 'BELT', 'WALK'].flatMap(suffix => Array.from({ length: 11 }, (_, index) => `R_${suffix[0]}${String(index + 1).padStart(2, '0')}_L1_${suffix}`));
    const regions = [...gates, ...layers].map(id => ({ id }));
    expect(regions).toHaveLength(44);
    expect(excludeGatePlazaRegions(regions)).toHaveLength(33);
  });

  it('外框与 NetworkMap 一致：区域最大右下角 + 40', () => {
    const regions: SafetyRegion[] = [
      { ...region('A'), geometry: { x: 0, y: 0, width: 100, height: 50 } },
      { ...region('B'), geometry: { x: 120, y: 30, width: 80, height: 90 } },
    ];
    expect(mapViewportBounds(regions)).toEqual({ width: 240, height: 160 });
    expect(mapViewportBounds([])).toEqual({ width: 40, height: 40 });
  });
});

/**
 * 感知降级提示：必须区分「观测过期」与「从未注入」，
 * 且有效期逐字来自场景配置（90 秒是设计属性，前端不得改写）。
 */
describe('degradedObservationHint', () => {
  it('有观测（已过期）：说明有效期并给出「保持新鲜」恢复手段', () => {
    expect(degradedObservationHint(44, 90)).toBe(
      '观测有效期 90 秒。若需要持续演示，请打开页面右上角「注入演示数据」并点击「保持新鲜」（每 45 秒自动重放）。',
    );
  });

  it('无观测：提示先去「注入演示数据」点任一档位', () => {
    expect(degradedObservationHint(0, 90)).toBe(
      '当前没有任何观测。请先在页面右上角「注入演示数据」中点击任一档位。',
    );
  });

  it('场景未给出有效期时显示占位符，不臆造数字', () => {
    expect(degradedObservationHint(3, null)).toContain('观测有效期 — 秒');
  });
});
