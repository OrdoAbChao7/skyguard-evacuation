/**
 * 预案推演的「安全建议」与展示排序（纯前端本地规则）。
 *
 * 约定：
 * - 本模块只根据后端返回的违规项、场景出口状态与当前请求参数生成建议，
 *   不新增后端端点，也不把建议表述为已验证方案；
 * - 建议只能被写入下一次只读推演请求，必须重新求解并重新校验；
 * - 固定规则三条：开放备用闸口、单向管制折算容量、延长疏散时限；
 *   另有场景相关措施：解除区域封控；
 * - 未标定参数（1.4 倍通道容量、+10 分钟时限）只用于情景对比。
 */
import type { PlanSimulationResult, SafetyScenarioSummary, SafetyViolation } from '../../services/safetyApi';

export interface MatrixScenarioParams {
  name: string;
  disabled_exits: string[];
  closed_regions: string[];
}

/** 前端应用到下一次只读推演的本地措施集合。 */
export interface ScenarioMeasures {
  /** 从 disabled_exits 中移除（恢复被模拟关闭的闸口）。 */
  reopened_exits?: string[];
  /** 写入 opened_exits（临时开放备用/已关闭闸口）。 */
  opened_exits?: string[];
  /** 写入 corridor_capacity_multiplier（单向管制折算）。 */
  corridor_capacity_multiplier?: number;
  /** 写入 horizon_minutes（延长疏散时限）。 */
  horizon_minutes?: number;
  /** 从 closed_regions 中移除（解除区域封控）。 */
  released_regions?: string[];
}

export type SuggestionKind = 'open_exits' | 'corridor_multiplier' | 'extend_horizon' | 'release_regions';

export interface SafetySuggestion {
  id: string;
  kind: SuggestionKind;
  title: string;
  detail: string;
  measure: ScenarioMeasures;
  /** false 表示当前状态下无法继续应用（已应用或缺少可操作对象）。 */
  applicable: boolean;
}

export interface SimulateOverrides {
  disabled_exits: string[];
  opened_exits: string[];
  closed_regions: string[];
  corridor_capacity_multiplier?: number;
  horizon_minutes?: number;
}

/** 建议措施的未标定参数集中在此，便于审阅。 */
export const CORRIDOR_MULTIPLIER = 1.4;
export const HORIZON_EXTENSION_MINUTES = 10;
export const MAX_SUGGESTED_HORIZON_MINUTES = 180;

const EXIT_UNAVAILABLE_CODES = [
  /^C2_/i,
  /exit_unavailable/i,
  /closed_exit/i,
  /unknown_exit/i,
  /exit_capacity/i,
  /unresolved_demand/i,
];

// 后端校验器把“容量/时间窗不足”统一报告为 `unresolved_demand`，无法从中区分
// 出口不足、通道瓶颈还是时限过短。因此该通用码同时触发三条固定建议，
// 由用户选择并重算后再由独立校验器给出新的结论。
const CORRIDOR_CAPACITY_CODES = [/^C6_/i, /corridor_capacity/i, /unresolved_demand/i];
const HORIZON_CODES = [/horizon/i, /unresolved_demand/i];

function matchesAny(code: string, patterns: RegExp[]): boolean {
  return patterns.some(pattern => pattern.test(code));
}

function hasCode(violations: SafetyViolation[], patterns: RegExp[]): boolean {
  return violations.some(violation => matchesAny(violation.code, patterns));
}

function union(base: string[] | undefined, patch: string[] | undefined): string[] | undefined {
  if (!base?.length && !patch?.length) return undefined;
  return [...new Set([...(base ?? []), ...(patch ?? [])])];
}

/** 合并两类措施：数组取并集，数值以后应用的为准。 */
export function mergeMeasures(base: ScenarioMeasures = {}, patch: ScenarioMeasures = {}): ScenarioMeasures {
  return {
    reopened_exits: union(base.reopened_exits, patch.reopened_exits),
    opened_exits: union(base.opened_exits, patch.opened_exits),
    released_regions: union(base.released_regions, patch.released_regions),
    corridor_capacity_multiplier: patch.corridor_capacity_multiplier ?? base.corridor_capacity_multiplier,
    horizon_minutes: patch.horizon_minutes ?? base.horizon_minutes,
  };
}

/** 把措施折算为请求参数；被恢复/开放的出口不再保留在 disabled_exits 中。 */
export function applyMeasures(params: MatrixScenarioParams, measures: ScenarioMeasures = {}): SimulateOverrides {
  const reopened = new Set(measures.reopened_exits ?? []);
  const opened = new Set(measures.opened_exits ?? []);
  const released = new Set(measures.released_regions ?? []);
  return {
    disabled_exits: params.disabled_exits.filter(id => !reopened.has(id) && !opened.has(id)),
    opened_exits: [...opened],
    closed_regions: params.closed_regions.filter(id => !released.has(id)),
    corridor_capacity_multiplier: measures.corridor_capacity_multiplier,
    horizon_minutes: measures.horizon_minutes,
  };
}

/** 是否包含至少一项可执行的本地措施。 */
export function hasMeasures(measures: ScenarioMeasures = {}): boolean {
  return Boolean(
    measures.reopened_exits?.length
    || measures.opened_exits?.length
    || measures.released_regions?.length
    || measures.corridor_capacity_multiplier
    || measures.horizon_minutes,
  );
}

/** 人类可读的「本次已应用措施」，用于矩阵行内透明展示。 */
export function describeMeasures(measures: ScenarioMeasures = {}): string[] {
  const labels: string[] = [];
  if (measures.reopened_exits?.length) labels.push(`恢复闸口 ${measures.reopened_exits.join('、')}`);
  if (measures.opened_exits?.length) labels.push(`开放闸口 ${measures.opened_exits.join('、')}`);
  if (measures.corridor_capacity_multiplier) labels.push(`通道容量 ×${measures.corridor_capacity_multiplier}`);
  if (measures.horizon_minutes) labels.push(`推演时限 ${measures.horizon_minutes} 分钟`);
  if (measures.released_regions?.length) labels.push(`解除封控 ${measures.released_regions.join('、')}`);
  return labels;
}

export interface BuildSuggestionsInput {
  result: PlanSimulationResult | null;
  scenario: SafetyScenarioSummary | null;
  params: MatrixScenarioParams;
  measures?: ScenarioMeasures;
  horizonMinutes: number;
}

/**
 * 生成该情景的安全建议。
 *
 * - 违规码同时兼容后端的 snake_case 码（如 `closed_exit_used`）与流程文档里的 C2/C6 编号；
 * - 只有存在 `standby` 闸口时才会建议“开放备用闸口”；没有 standby 时回退为
 *   “恢复被本次推演关闭的闸口”，两者都没有则显示不可应用；
 * - 解除封控不依赖违规码，只要当前情景仍有 closed_regions 就提示。
 */
export function buildSafetySuggestions(input: BuildSuggestionsInput): SafetySuggestion[] {
  const violations = input.result?.validation?.violations ?? [];
  const measures = input.measures ?? {};
  const suggestions: SafetySuggestion[] = [];

  if (hasCode(violations, EXIT_UNAVAILABLE_CODES)) {
    const opened = new Set(measures.opened_exits ?? []);
    const standbyAll = (input.scenario?.exits ?? []).filter(exit => exit.status === 'standby');
    const standby = standbyAll.filter(exit => !opened.has(exit.id));
    if (standby.length > 0) {
      suggestions.push({
        id: 'open_standby_exits',
        kind: 'open_exits',
        title: `开放 standby 闸口（${standby.length} 个）`,
        detail: `${standby.map(exit => exit.name).join('、')}；本次推演按 open 状态参与求解，不代表现场已开放。`,
        measure: { opened_exits: standby.map(exit => exit.id) },
        applicable: true,
      });
    } else {
      const reopened = new Set(measures.reopened_exits ?? []);
      const disabled = input.params.disabled_exits.filter(id => !reopened.has(id));
      if (disabled.length > 0) {
        suggestions.push({
          id: 'reopen_disabled_exits',
          kind: 'open_exits',
          title: `恢复被模拟关闭的闸口（${disabled.length} 个）`,
          detail: `${disabled.join('、')}；从本次推演的 disabled_exits 中移除后重算。`,
          measure: { reopened_exits: disabled },
          applicable: true,
        });
      } else {
        suggestions.push({
          id: 'open_standby_exits',
          kind: 'open_exits',
          title: '开放备用闸口',
          detail: standbyAll.length > 0
            ? 'standby 闸口已在本次推演中开放；若仍被拒绝，需改用其他措施。'
            : '当前场景没有 standby 状态的闸口，也没有被本次推演关闭的闸口可恢复。',
          measure: {},
          applicable: false,
        });
      }
    }
  }

  if (hasCode(violations, CORRIDOR_CAPACITY_CODES)) {
    const current = measures.corridor_capacity_multiplier ?? 1;
    if (current >= CORRIDOR_MULTIPLIER) {
      suggestions.push({
        id: 'corridor_multiplier',
        kind: 'corridor_multiplier',
        title: '单向管制折算已应用',
        detail: `当前推演已按 ${current}× 通道容量计算；继续提高倍率需要另行论证，不由前端自动追加。`,
        measure: {},
        applicable: false,
      });
    } else {
      suggestions.push({
        id: 'corridor_multiplier',
        kind: 'corridor_multiplier',
        title: `改单向管制：通道容量 ×${CORRIDOR_MULTIPLIER}`,
        detail: '仅对本次只读推演的通道容量做倍率折算；该倍率是未标定启发式，不是现场测量结果。',
        measure: { corridor_capacity_multiplier: CORRIDOR_MULTIPLIER },
        applicable: true,
      });
    }
  }

  if (hasCode(violations, HORIZON_CODES)) {
    const currentHorizon = measures.horizon_minutes ?? input.horizonMinutes;
    const nextHorizon = Math.min(currentHorizon + HORIZON_EXTENSION_MINUTES, MAX_SUGGESTED_HORIZON_MINUTES);
    if (nextHorizon > currentHorizon) {
      suggestions.push({
        id: 'extend_horizon',
        kind: 'extend_horizon',
        title: `延长疏散时限至 ${nextHorizon} 分钟`,
        detail: `当前 ${currentHorizon} 分钟；延长后必须重算并由独立校验器重新检查逐分钟容量。`,
        measure: { horizon_minutes: nextHorizon },
        applicable: true,
      });
    } else {
      suggestions.push({
        id: 'extend_horizon',
        kind: 'extend_horizon',
        title: '延长疏散时限',
        detail: `已达到前端建议上限 ${MAX_SUGGESTED_HORIZON_MINUTES} 分钟，不再自动延长。`,
        measure: {},
        applicable: false,
      });
    }
  }

  const released = new Set(measures.released_regions ?? []);
  const remainingRegions = input.params.closed_regions.filter(id => !released.has(id));
  if (remainingRegions.length > 0) {
    suggestions.push({
      id: 'release_regions',
      kind: 'release_regions',
      title: `解除区域封控（${remainingRegions.length} 个）`,
      detail: `${remainingRegions.join('、')}；从本次推演的 closed_regions 中移除后重算。`,
      measure: { released_regions: remainingRegions },
      applicable: true,
    });
  }

  return suggestions;
}

/** 矩阵「建议」列的一条综合建议。 */
export interface ConsolidatedAdvice {
  /** 一句话结论，直接显示在矩阵建议列。 */
  headline: string;
  /** 具体措施清单，按优先级排序。 */
  actions: string[];
  /** 折算成下一次只读推演请求的本地措施。 */
  measure: ScenarioMeasures;
  /** 是否存在可执行措施。 */
  applicable: boolean;
}

function exitLabel(id: string, scenario: SafetyScenarioSummary | null): string {
  return scenario?.exits?.find(exit => exit.id === id)?.name ?? id;
}

function regionLabel(id: string, scenario: SafetyScenarioSummary | null): string {
  return scenario?.regions?.find(region => region.id === id)?.name ?? id;
}

function unresolvedRegionIds(input: BuildSuggestionsInput): string[] {
  const ids = new Set<string>();
  for (const item of input.result?.plan?.unresolved ?? []) ids.add(item.region_id);
  for (const violation of input.result?.validation?.violations ?? []) {
    if (violation.region_id) ids.add(violation.region_id);
  }
  return [...ids];
}

/**
 * 生成 REJECT 行的一条综合建议。
 *
 * 这里只生成下一次只读推演可用的本地措施，不代替独立校验器；
 * 拒绝原因目前统一为 `unresolved_demand` 时，无法区分出口、通道还是时限瓶颈，
 * 因此按「出口 → 通道 → 时限 → 区域」顺序同时给出可选项，由用户应用后重算。
 */
export function buildConsolidatedAdvice(input: BuildSuggestionsInput): ConsolidatedAdvice {
  const state = input.result?.state.state;
  if (state !== 'REJECT') {
    return { headline: '', actions: [], measure: {}, applicable: false };
  }

  const violations = input.result?.validation?.violations ?? [];
  const measures = input.measures ?? {};
  const unresolvedDemand = hasCode(violations, [/unresolved_demand/i]);
  const exitRelated = hasCode(violations, EXIT_UNAVAILABLE_CODES);
  const opened = new Set(measures.opened_exits ?? []);
  const reopened = new Set(measures.reopened_exits ?? []);
  const standby = (input.scenario?.exits ?? [])
    .filter(exit => exit.status === 'standby' && !opened.has(exit.id));
  const disabled = input.params.disabled_exits.filter(id => !reopened.has(id));
  const remainingRegions = input.params.closed_regions.filter(
    id => !(measures.released_regions ?? []).includes(id),
  );
  const regionIds = unresolvedRegionIds(input);
  const regionSuffix = regionIds.length
    ? `（缺口区域：${regionIds.slice(0, 2).map(id => regionLabel(id, input.scenario)).join('、')}${regionIds.length > 2 ? ` 等 ${regionIds.length} 个` : ''}）`
    : '';

  let headline: string;
  let exitAction: string;
  let measure: ScenarioMeasures = {};

  if (exitRelated) {
    if (standby.length > 0) {
      const standbyCapacity = standby.reduce((sum, exit) => sum + (exit.capacity_per_min ?? 0), 0);
      headline = standbyCapacity > 0
        ? `开放备用闸口，可补足约 ${standbyCapacity} 人/分钟`
        : '开放备用闸口，补足出口吞吐';
      exitAction = `① 出口层：开放 ${standby.map(exit => exit.name).join('、')}${standbyCapacity > 0 ? `（场景容量合计 ${standbyCapacity} 人/分钟）` : '（容量未知，按场景数据参与推演）'}`;
      measure = { opened_exits: standby.map(exit => exit.id) };
    } else if (disabled.length > 0) {
      const labels = disabled.slice(0, 2).map(id => exitLabel(id, input.scenario)).join('、');
      headline = `恢复被关闭的闸口 ${labels}${disabled.length > 2 ? ` 等 ${disabled.length} 个` : ''}`;
      exitAction = `① 出口层：恢复 ${disabled.map(id => exitLabel(id, input.scenario)).join('、')}`;
      measure = { reopened_exits: disabled };
    } else {
      headline = '优先提高出口吞吐，其次延长时限';
      exitAction = '① 出口层：增开或恢复可用闸口，提升出口吞吐';
    }
  } else {
    headline = '存在硬违规，需先处置违规项';
    exitAction = '① 出口层：检查出口状态与容量配置';
  }

  const actions = [exitAction];
  const corridorApplicable = unresolvedDemand || hasCode(violations, CORRIDOR_CAPACITY_CODES);
  if (corridorApplicable) {
    const current = measures.corridor_capacity_multiplier ?? 1;
    actions.push(`② 通道层：按单向管制把通道容量 ×${CORRIDOR_MULTIPLIER}（未标定启发式）`);
    if (current < CORRIDOR_MULTIPLIER) {
      measure = mergeMeasures(measure, { corridor_capacity_multiplier: CORRIDOR_MULTIPLIER });
    }
  }

  const horizonApplicable = unresolvedDemand || hasCode(violations, HORIZON_CODES);
  if (horizonApplicable) {
    const currentHorizon = measures.horizon_minutes ?? input.horizonMinutes;
    const nextHorizon = Math.min(currentHorizon + HORIZON_EXTENSION_MINUTES, MAX_SUGGESTED_HORIZON_MINUTES);
    actions.push(nextHorizon > currentHorizon
      ? `③ 时限层：延长至 ${nextHorizon} 分钟`
      : `③ 时限层：已达前端建议上限 ${MAX_SUGGESTED_HORIZON_MINUTES} 分钟`);
    if (nextHorizon > currentHorizon) {
      measure = mergeMeasures(measure, { horizon_minutes: nextHorizon });
    }
  }

  if (remainingRegions.length > 0) {
    actions.push(`④ 区域层：解除封控 ${remainingRegions.map(id => regionLabel(id, input.scenario)).join('、')}`);
    measure = mergeMeasures(measure, { released_regions: remainingRegions });
  }

  // 「恢复被关闭的闸口」针对的是情景自带的 disabled_exits，不是用户勾选；
  // 追加来源注脚，避免被误读成"用户自己关掉了这些闸口"。
  if (disabled.length > 0 && input.params.name) {
    actions.push(`（注：该闸口由本情景「${input.params.name}」关闭，非左侧勾选）`);
  }

  return {
    headline: `${headline}${regionSuffix}`,
    actions,
    measure,
    applicable: hasMeasures(measure),
  };
}

/**
 * 展示排序（不是四态判定优先级）：
 * 安全拒绝 → 未通过校验 → 常态运行 → 事件重构 → 感知降级 → 求解失败 → 未运行。
 */
export function matrixSortRank(result: PlanSimulationResult | null, error: string | null): number {
  if (!result) return error ? 5 : 6;
  if (result.state.state === 'REJECT') return 0;
  if (result.validation && !result.validation.valid) return 1;
  if (result.state.state === 'NORMAL') return 2;
  if (result.state.state === 'REROUTE') return 3;
  return 4; // DEGRADED
}

export const MATRIX_ORDER_NOTE =
  '矩阵仅按展示优先级排序（安全拒绝 → 未通过校验 → 常态运行 → 事件重构），不改变四态判定优先级（DEGRADED > REJECT > REROUTE > NORMAL）。';