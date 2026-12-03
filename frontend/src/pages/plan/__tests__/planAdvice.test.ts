import { describe, expect, it } from 'vitest';
import type { PlanSimulationResult, SafetyScenarioSummary } from '../../../services/safetyApi';
import {
  applyMeasures,
  buildConsolidatedAdvice,
  buildSafetySuggestions,
  describeMeasures,
  matrixSortRank,
  mergeMeasures,
  type MatrixScenarioParams,
} from '../planAdvice';

function result(state: 'NORMAL' | 'REROUTE' | 'DEGRADED' | 'REJECT', codes: string[] = [], valid = true) {
  return {
    state: { state },
    validation: {
      valid,
      violations: codes.map(code => ({ code, severity: 'hard', message: code })),
    },
  } as unknown as PlanSimulationResult;
}

function scenario(exits: Array<{ id: string; name: string; status: string }>): SafetyScenarioSummary {
  return { exits } as unknown as SafetyScenarioSummary;
}

const params: MatrixScenarioParams = {
  name: '测试情景',
  disabled_exits: ['GATE_01_G01', 'GATE_02_G02'],
  closed_regions: ['R_GATE_01_PLAZA'],
};

const baseOptions = {
  scenario: scenario([
    { id: 'GATE_01_G01', name: '一号闸口', status: 'open' },
    { id: 'GATE_02_G02', name: '二号闸口', status: 'closed' },
  ]),
  params,
  horizonMinutes: 20,
};

describe('planAdvice', () => {
  it('applyMeasures 将措施折算为请求参数并移除已恢复/开放对象', () => {
    const overrides = applyMeasures(params, {
      reopened_exits: ['GATE_01_G01'],
      opened_exits: ['GATE_02_G02'],
      released_regions: ['R_GATE_01_PLAZA'],
      corridor_capacity_multiplier: 1.4,
      horizon_minutes: 30,
    });
    expect(overrides.disabled_exits).toEqual([]);
    expect(overrides.opened_exits).toEqual(['GATE_02_G02']);
    expect(overrides.closed_regions).toEqual([]);
    expect(overrides.corridor_capacity_multiplier).toBe(1.4);
    expect(overrides.horizon_minutes).toBe(30);
  });

  it('mergeMeasures 合并数组并以后应用的数值为准', () => {
    const merged = mergeMeasures(
      { reopened_exits: ['A'], horizon_minutes: 20, corridor_capacity_multiplier: 1.4 },
      { reopened_exits: ['B'], horizon_minutes: 30 },
    );
    expect(merged.reopened_exits).toEqual(['A', 'B']);
    expect(merged.horizon_minutes).toBe(30);
    expect(merged.corridor_capacity_multiplier).toBe(1.4);
    expect(describeMeasures({ reopened_exits: ['A'], corridor_capacity_multiplier: 1.4, horizon_minutes: 30 }))
      .toEqual(['恢复闸口 A', '通道容量 ×1.4', '推演时限 30 分钟']);
  });

  it('C2 违规优先建议开放 standby 闸口', () => {
    const suggestions = buildSafetySuggestions({
      ...baseOptions,
      scenario: scenario([
        { id: 'GATE_09_G09', name: '备用闸口', status: 'standby' },
      ]),
      result: result('REJECT', ['C2_EXIT_UNAVAILABLE'], false),
    });
    const open = suggestions.find(item => item.kind === 'open_exits');
    expect(open?.applicable).toBe(true);
    expect(open?.measure.opened_exits).toEqual(['GATE_09_G09']);
    expect(open?.title).toContain('standby');
  });

  it('没有 standby 时回退为恢复被模拟关闭的闸口', () => {
    const suggestions = buildSafetySuggestions({
      ...baseOptions,
      result: result('REJECT', ['closed_exit_used'], false),
    });
    const open = suggestions.find(item => item.kind === 'open_exits');
    expect(open?.applicable).toBe(true);
    expect(open?.measure.reopened_exits).toEqual(['GATE_01_G01', 'GATE_02_G02']);
  });

  it('C6 违规建议 1.4 倍通道容量，且不会重复追加', () => {
    const first = buildSafetySuggestions({
      ...baseOptions,
      result: result('REJECT', ['C6_CORRIDOR_CAPACITY'], false),
    }).find(item => item.kind === 'corridor_multiplier');
    expect(first?.applicable).toBe(true);
    expect(first?.measure.corridor_capacity_multiplier).toBe(1.4);

    const second = buildSafetySuggestions({
      ...baseOptions,
      measures: { corridor_capacity_multiplier: 1.4 },
      result: result('REJECT', ['corridor_capacity_exceeded'], false),
    }).find(item => item.kind === 'corridor_multiplier');
    expect(second?.applicable).toBe(false);
  });

  it('horizon 违规建议延长 10 分钟，并受上限约束', () => {
    const suggest = buildSafetySuggestions({
      ...baseOptions,
      result: result('REJECT', ['horizon_exceeded'], false),
    }).find(item => item.kind === 'extend_horizon');
    expect(suggest?.measure.horizon_minutes).toBe(30);

    const capped = buildSafetySuggestions({
      ...baseOptions,
      measures: { horizon_minutes: 180 },
      result: result('REJECT', ['horizon_exceeded'], false),
    }).find(item => item.kind === 'extend_horizon');
    expect(capped?.applicable).toBe(false);
  });

  it('closed_regions 非空时建议解除封控', () => {
    const release = buildSafetySuggestions({
      ...baseOptions,
      result: result('REJECT', ['unresolved_demand'], false),
    }).find(item => item.kind === 'release_regions');
    expect(release?.applicable).toBe(true);
    expect(release?.measure.released_regions).toEqual(['R_GATE_01_PLAZA']);
  });

  it('通用 unresolved_demand 同时触发三条固定规则与封控解除', () => {
    const kinds = buildSafetySuggestions({
      ...baseOptions,
      result: result('REJECT', ['unresolved_demand'], false),
    }).map(item => item.kind);
    expect(kinds).toContain('open_exits');
    expect(kinds).toContain('corridor_multiplier');
    expect(kinds).toContain('extend_horizon');
    expect(kinds).toContain('release_regions');
  });

  it('展示排序：拒绝 → 未通过校验 → 常态 → 事件重构 → 降级', () => {
    const ranks = [
      matrixSortRank(result('REJECT', [], false), null),
      matrixSortRank(result('NORMAL', ['x'], false), null),
      matrixSortRank(result('NORMAL'), null),
      matrixSortRank(result('REROUTE'), null),
      matrixSortRank(result('DEGRADED'), null),
      matrixSortRank(null, '求解失败'),
      matrixSortRank(null, null),
    ];
    expect(ranks).toEqual([0, 1, 2, 3, 4, 5, 6]);
    expect([...ranks].sort((a, b) => a - b)).toEqual(ranks);
  });

  it('综合建议：unresolved_demand + 无 standby + 有 disabled_exits 时优先恢复闸口', () => {
    const advice = buildConsolidatedAdvice({
      ...baseOptions,
      result: result('REJECT', ['unresolved_demand'], false),
    });
    expect(advice.headline).toContain('恢复');
    expect(advice.applicable).toBe(true);
    expect(advice.measure.reopened_exits).toEqual(['GATE_01_G01', 'GATE_02_G02']);
    expect(advice.measure.corridor_capacity_multiplier).toBe(1.4);
    expect(advice.measure.horizon_minutes).toBe(30);
    expect(advice.actions.length).toBeGreaterThanOrEqual(3);
    // 恢复闸口来源注脚：在情景自带 disabled_exits 上必须说明不是左侧勾选。
    expect(advice.actions.at(-1)).toBe('（注：该闸口由本情景「测试情景」关闭，非左侧勾选）');
  });

  it('综合建议：unresolved_demand + 有 standby 时优先开放备用闸口', () => {
    const advice = buildConsolidatedAdvice({
      ...baseOptions,
      scenario: scenario([
        { id: 'GATE_09_G09', name: '备用闸口', status: 'standby' },
      ]),
      result: result('REJECT', ['unresolved_demand'], false),
    });
    expect(advice.headline).toContain('备用');
    expect(advice.applicable).toBe(true);
    expect(advice.measure.opened_exits).toEqual(['GATE_09_G09']);
  });

  it('综合建议：非 REJECT 不生成可执行措施', () => {
    const advice = buildConsolidatedAdvice({
      ...baseOptions,
      result: result('NORMAL'),
    });
    expect(advice.headline).toBe('');
    expect(advice.actions).toEqual([]);
    expect(advice.applicable).toBe(false);
  });

  it('综合建议：所有 REJECT 行都有非空 headline', () => {
    const codes = [
      'unresolved_demand',
      'closed_exit_used',
      'C6_CORRIDOR_CAPACITY',
      'horizon_exceeded',
      'UNKNOWN_HARD_RULE',
    ];
    for (const code of codes) {
      const advice = buildConsolidatedAdvice({
        ...baseOptions,
        result: result('REJECT', [code], false),
      });
      expect(advice.headline.length, code).toBeGreaterThan(0);
    }
  });
});