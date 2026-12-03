import type {
  RegionRisk,
  SafetyObservation,
  SafetyRegion,
  SafetyStateName,
  SafetyStatus,
} from '../../services/safetyApi';

export const STATE_LABEL: Record<SafetyStateName, string> = {
  NORMAL: '常态运行',
  REROUTE: '重规划中',
  DEGRADED: '感知降级',
  REJECT: '安全拒绝',
};

export const RISK_LABEL: Record<string, string> = {
  normal: '正常',
  watch: '关注',
  high: '高风险',
  critical: '极高风险',
  unknown: '未知',
};

export type RouteDisplayMode = 'validated' | 'candidate' | 'none';

/**
 * 路线显示模式的唯一判定入口。
 *
 * 必须与 NetworkMap 的显示规则逐字等价：
 * - 已验证路线优先，且 REJECT 态绝不显示绿色路线；
 * - 仅在没有已验证路线时回退候选方案；
 * - allowRoutes 为 false（例如读取失败）时一律不画路线。
 */
export function resolveRouteDisplayMode(
  status: SafetyStatus | null,
  allowRoutes: boolean,
): RouteDisplayMode {
  if (!status || !allowRoutes) return 'none';
  const showValidated = Boolean(status.plan)
    && status.state.state !== 'REJECT'
    && status.state.validated_route_display_allowed;
  if (showValidated) return 'validated';
  const showCandidate = Boolean(status.candidate_plan)
    && status.state.candidate_route_display_allowed;
  return showCandidate ? 'candidate' : 'none';
}

export function formatTime(iso: string | null | undefined): string {
  if (!iso) return '—';
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return '—';
  return date.toLocaleTimeString('zh-CN', { hour12: false });
}

export function formatSince(iso: string | null | undefined): string {
  if (!iso) return '无';
  const time = new Date(iso).getTime();
  if (Number.isNaN(time)) return '时间未知';
  const seconds = Math.max(0, Math.round((Date.now() - time) / 1000));
  if (seconds < 60) return `${seconds}s 前`;
  if (seconds < 3600) return `${Math.round(seconds / 60)}min 前`;
  return `${(seconds / 3600).toFixed(1)}h 前`;
}

export function textOf(form: { description: string }, text: string): string {
  return (text || form.description || '').trim();
}

export function formatAffected(affected: { region_ids: string[]; corridor_ids: string[]; exit_ids: string[] }): string {
  const parts = [
    ...affected.region_ids.map(id => `区域 ${id}`),
    ...affected.corridor_ids.map(id => `通道 ${id}`),
    ...affected.exit_ids.map(id => `出口 ${id}`),
  ];
  return parts.length > 0 ? parts.join('、') : '未识别';
}

export function affectedOf(target: string): { region_ids: string[]; corridor_ids: string[]; exit_ids: string[] } {
  const [kind, id] = target.split(':');
  if (kind === 'exit') return { region_ids: [], corridor_ids: [], exit_ids: [id] };
  if (kind === 'corridor') return { region_ids: [], corridor_ids: [id], exit_ids: [] };
  return { region_ids: [id], corridor_ids: [], exit_ids: [] };
}

/**
 * 每区域只保留最新一条有效观测。
 *
 * 汇总人数与占用率都必须走这里：同一区域的多条观测不能累加，
 * 否则一次加压写入会被历史观测重复计算。无效观测不参与判定。
 */
export function latestValidObservations(observations: SafetyObservation[]): Map<string, SafetyObservation> {
  const latest = new Map<string, SafetyObservation>();
  for (const observation of observations) {
    if (!observation.valid) continue;
    const previous = latest.get(observation.region_id);
    if (!previous || Date.parse(observation.observed_at) > Date.parse(previous.observed_at)) {
      latest.set(observation.region_id, observation);
    }
  }
  return latest;
}

/** 抽样人数：每区域取最新一条有效观测后求和；没有有效观测时返回 null。 */
export function sumLatestObservationCounts(observations: SafetyObservation[]): number | null {
  const latest = latestValidObservations(observations);
  if (latest.size === 0) return null;
  return [...latest.values()].reduce((sum, observation) => sum + observation.estimated_count, 0);
}

/** 占用率四档；与 OccupancyGrid 一致，85% 及以上视为极高风险。 */
export function occupancyRiskLevel(ratio: number): RegionRisk['level'] {
  if (ratio < 0.40) return 'normal';
  if (ratio < 0.75) return 'watch';
  if (ratio < 0.85) return 'high';
  return 'critical';
}

/**
 * 由占用率（人数 / 在留容量）派生地图风险等级。
 *
 * - 只替换 level；count / density / confidence 等字段保留后端原值；
 * - 无有效观测、无对应区域或容量未知时保留原 level；
 * - 返回新数组与新对象，不修改入参。
 */
export function deriveOccupancyRisk(
  regions: SafetyRegion[],
  observations: SafetyObservation[],
  risks: RegionRisk[],
): RegionRisk[] {
  const regionById = new Map(regions.map(region => [region.id, region]));
  const latest = latestValidObservations(observations);
  return risks.map(risk => {
    const region = regionById.get(risk.regionId);
    const observation = latest.get(risk.regionId);
    if (!region || region.holding_capacity_persons <= 0 || !observation) {
      return { ...risk };
    }
    return {
      ...risk,
      level: occupancyRiskLevel(observation.estimated_count / region.holding_capacity_persons),
    };
  });
}

export type ZoneAlertKind =
  | 'capacity_critical'
  | 'capacity_high'
  | 'capacity_elevated'
  | 'capacity_attention'
  | 'density_threshold'
  | 'structural_only'
  | 'none';

export interface ZoneAlert {
  regionId: string;
  kind: ZoneAlertKind;
  /** 占用率（0–1，不截断；267% 即 2.67），无容量或无观测为 null。 */
  occupancyRatio: number | null;
  /** 密度（人/㎡），无观测为 null。 */
  density: number | null;
  /** 来自后端 signals 的结构性原因码。 */
  structuralSignals: string[];
  /** 人类可读的触发原因。 */
  reasons: string[];
}

/** 结构性风险原因码：与人数无关，地图不染色，只在面板文字里说明。 */
const STRUCTURAL_SIGNAL_TEXT: Record<string, string> = {
  no_local_exit: '该区域无本地出口，需借道通行（结构性风险，与人数无关）',
  area_not_measured: '区域面积为估算值（结构性风险）',
  untrusted: '观测置信度不足（结构性风险）',
};

/** 默认密度阈值（人/㎡）：只用于地图黄框与面板「密度超阈」分组，不是后端安全阈值。 */
export const DEFAULT_DENSITY_THRESHOLD = 0.5;
/**
 * 占用率分档阈值（人数 / holding_capacity_persons）。
 *
 * 本场景所有区域面积均为估算值（area_provenance: estimated），
 * 密度（人/㎡）不可靠；占用率直接基于在留容量，是更稳定的判据。
 *
 * 分档设计对应五档演示：
 *   25%–50%  → attention（黄框）    C 档可见
 *   50%–75%  → elevated （橙框虚线）需自定义加压
 *   75%–85%  → high     （橙框实线）B/C 档中段区域外的加压可见
 *   ≥85%     → critical （红框闪烁）E 档及局部过载可见
 */
export const CAPACITY_ATTENTION_RATIO = 0.25;
export const CAPACITY_ELEVATED_RATIO = 0.50;
export const CAPACITY_HIGH_RATIO = 0.75;
export const CAPACITY_CRITICAL_RATIO = 0.85;

/** 展示用数字：最多两位小数，去掉多余的 0。 */
function formatThresholdNumber(value: number): string {
  return String(Number(value.toFixed(2)));
}

/** 容量类告警的统一文案：占用率 + 人数 / 容量 + 该档说明。 */
function capacityReason(
  occupancyRatio: number,
  count: number,
  capacity: number,
  note: string,
): string {
  return `占用率 ${Math.round(occupancyRatio * 100)}%（${count.toLocaleString('zh-CN')} / ${capacity.toLocaleString('zh-CN')} 人）· ${note}`;
}

/**
 * 由区域观测 + 场景容量 + 后端风险信号，派生地图染色与面板分组所需的数据。
 *
 * 判定顺序（严格按优先级）：
 *  1. 每区域取最新一条 valid 观测；无观测 → none（不染色）；
 *  2. 占用率 ≥85% → capacity_critical；≥75% → capacity_high；
 *     ≥50% → capacity_elevated；≥25% → capacity_attention；
 *  3. 密度 ≥ densityThreshold（默认 0.5）→ density_threshold；
 *  4. risk.signals 含 no_local_exit / area_not_measured / untrusted → structural_only（不染色）；
 *  5. 其余 → none。
 *
 * 关键点：后端 risk.level 是「密度 + 结构性风险」的混合判定，不能直接当地图染色依据，
 * 否则会把「无本地出口但只有 0.04 人/㎡」的区域染红，与「人多」混淆。
 *
 * 占用率优先级高于密度：本场景面积全部是估算值（area_provenance: estimated），
 * 密度（人/㎡）不可靠，占用率才是可解释的判据。
 */
export function deriveZoneAlert(
  regions: SafetyRegion[],
  observations: SafetyObservation[],
  risks: RegionRisk[],
  thresholds?: { densityThreshold?: number },
): ZoneAlert[] {
  const densityThreshold = thresholds?.densityThreshold ?? DEFAULT_DENSITY_THRESHOLD;
  const latest = latestValidObservations(observations);
  const regionById = new Map(regions.map(region => [region.id, region]));
  const riskById = new Map(risks.map(risk => [risk.regionId, risk]));
  const regionIds = [...regionById.keys()];
  for (const risk of risks) {
    if (!regionById.has(risk.regionId)) regionIds.push(risk.regionId);
  }

  return regionIds.map(regionId => {
    const region = regionById.get(regionId);
    const observation = latest.get(regionId);
    const risk = riskById.get(regionId);
    const structuralSignals = (risk?.signals ?? [])
      .map(signal => signal.code)
      .filter(code => code in STRUCTURAL_SIGNAL_TEXT);
    const base = {
      regionId,
      occupancyRatio: null as number | null,
      density: null as number | null,
      structuralSignals,
      reasons: [] as string[],
    };

    if (!observation) return { ...base, kind: 'none' as ZoneAlertKind };

    const capacity = region?.holding_capacity_persons ?? null;
    const count = observation.estimated_count;
    const density = observation.estimated_density ?? risk?.density ?? null;
    const occupancyRatio = capacity !== null && capacity > 0 ? count / capacity : null;
    const withNumbers = { ...base, occupancyRatio, density };

    if (occupancyRatio !== null && occupancyRatio >= CAPACITY_CRITICAL_RATIO) {
      return {
        ...withNumbers,
        kind: 'capacity_critical' as ZoneAlertKind,
        reasons: [capacityReason(occupancyRatio, count, capacity!, '已超过在留容量，需立即疏散')],
      };
    }
    if (occupancyRatio !== null && occupancyRatio >= CAPACITY_HIGH_RATIO) {
      return {
        ...withNumbers,
        kind: 'capacity_high' as ZoneAlertKind,
        reasons: [capacityReason(occupancyRatio, count, capacity!, '接近在留容量上限')],
      };
    }
    if (occupancyRatio !== null && occupancyRatio >= CAPACITY_ELEVATED_RATIO) {
      return {
        ...withNumbers,
        kind: 'capacity_elevated' as ZoneAlertKind,
        reasons: [capacityReason(occupancyRatio, count, capacity!, '超过半容量')],
      };
    }
    if (occupancyRatio !== null && occupancyRatio >= CAPACITY_ATTENTION_RATIO) {
      return {
        ...withNumbers,
        kind: 'capacity_attention' as ZoneAlertKind,
        reasons: [capacityReason(occupancyRatio, count, capacity!, '已占四分之一容量')],
      };
    }
    if (density !== null && density >= densityThreshold) {
      return {
        ...withNumbers,
        kind: 'density_threshold' as ZoneAlertKind,
        reasons: [`密度 ${formatThresholdNumber(density)} 人/㎡ 超过阈值 ${formatThresholdNumber(densityThreshold)} 人/㎡`],
      };
    }
    if (structuralSignals.length > 0) {
      return {
        ...withNumbers,
        kind: 'structural_only' as ZoneAlertKind,
        reasons: structuralSignals.map(code => STRUCTURAL_SIGNAL_TEXT[code]),
      };
    }
    return { ...withNumbers, kind: 'none' as ZoneAlertKind };
  });
}

/**
 * 闸口广场区域（`_PLAZA` 后缀）归到场次入口，活动进行页可按需过滤。
 * 散场时人往闸口走，闸口广场必须保留在疏散图上。
 */
export function isGatePlazaRegion(regionId: string): boolean {
  return /_PLAZA$/i.test(regionId);
}

/** 非闸口区域 = 滩顶主平台 + 耐水生态带 + 亲水步道（各 11 个，共 33 个）。 */
export function excludeGatePlazaRegions<T extends { id: string }>(regions: T[]): T[] {
  return regions.filter(region => !isGatePlazaRegion(region.id));
}

/**
 * 地图 viewBox 的外框尺寸。
 *
 * 必须与 `NetworkMap.tsx` 内的 bounds 计算逐字一致（区域最大右下角 + 40），
 * 否则 ZoneAlertOverlay 覆盖层会与主地图错位；缩放/平移由调用方共享同一 zoom/center。
 */
export function mapViewportBounds(regions: SafetyRegion[]): { width: number; height: number } {
  let maxX = 0;
  let maxY = 0;
  for (const region of regions) {
    maxX = Math.max(maxX, region.geometry.x + region.geometry.width);
    maxY = Math.max(maxY, region.geometry.y + region.geometry.height);
  }
  return { width: maxX + 40, height: maxY + 40 };
}

export const MAP_MIN_ZOOM = 1;
export const MAP_MAX_ZOOM = 3;
export const MAP_ZOOM_STEP = 0.25;
export const MAP_WHEEL_FACTOR = 1.25;
export const MAP_FOCUS_ZOOM = 1.5;
export const MAP_DRAG_CLICK_THRESHOLD_PX = 4;

export function centreOf(region: SafetyRegion): { x: number; y: number } {
  return { x: region.geometry.x + region.geometry.width / 2, y: region.geometry.y + region.geometry.height / 2 };
}

/**
 * 感知降级（DEGRADED）时地图下方的可操作提示。
 *
 * 有观测 → 说明是「过期」，并给出恢复手段（保持新鲜每 45 秒重放）；
 * 无观测 → 说明是「从未注入」。有效期逐字取自场景配置 `max_observation_age_seconds`，
 * 前端不得改写这一设计属性。
 */
export function degradedObservationHint(observationCount: number, maxAgeSeconds: number | null): string {
  if (observationCount > 0) {
    return `观测有效期 ${maxAgeSeconds ?? '—'} 秒。若需要持续演示，请打开页面右上角「注入演示数据」并点击「保持新鲜」（每 45 秒自动重放）。`;
  }
  return '当前没有任何观测。请先在页面右上角「注入演示数据」中点击任一档位。';
}
