/**
 * 预案推演页：闸口失效 / 局部区域封控勾选区（第十七轮恢复）+「生成预案」按钮（第十八轮恢复）。
 *
 * 覆盖：默认收起、展开后列出场景出口、勾选后 500ms 自动重算、地图数据源从基线行切到勾选情景、
 * 清空后回落基线；「生成预案」按钮给出四态 / 方案 / 路线数 / 耗时反馈，未勾选时给 warn 提示。
 * 后端只读推演为 mock，不涉及真实求解；本文件不验证规划 / 校验正确性。
 */
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { MemoryRouter } from 'react-router-dom'
import PlanPage from '../PlanPage';
import type { PlanSimulationResult, SafetyScenarioSummary, SafetyStatus } from '../../../services/safetyApi';

const mocks = vi.hoisted(() => ({
  scenario: vi.fn(),
  status: vi.fn(),
  simulatePlan: vi.fn(),
}));
const mvpMocks = vi.hoisted(() => ({
  multiRegion: vi.fn(),
}));

vi.mock('../../../services/safetyApi', () => ({ default: mocks }));
vi.mock('../../../services/mvpApi', () => ({ default: mvpMocks }));

const REGIONS = [
  { id: 'R_GATE_01_PLAZA', name: '一号门闸口广场' },
  { id: 'R_S01_L1_CREST', name: '江堤一级平台' },
  { id: 'R_S02_L1_CREST', name: '江堤二级平台' },
].map(region => ({
  ...region,
  area_m2: 900,
  area_provenance: 'estimated',
  geometry: { x: 100, y: 100, width: 200, height: 120 },
  holding_capacity_persons: 500,
  enabled: true,
  camera: { camera_id: 'CAM-01', calibration_status: 'uncalibrated', calibration_version: 'v0' },
}));

const SCENARIO = {
  scenario_id: 'hankou-mvp',
  name: '汉口江滩测试场景',
  version: '1.0.0',
  description: '夹具',
  notice: '夹具',
  config: { horizon_minutes: 20, max_observation_age_seconds: 90, min_confidence: 0.6 },
  regions: REGIONS,
  corridors: [],
  exits: [
    { id: 'GATE_01_G01', name: '一号闸口', region_id: 'R_GATE_01_PLAZA', capacity_per_min: 900, status: 'open' },
    { id: 'GATE_02_G02', name: '二号闸口', region_id: 'R_GATE_01_PLAZA', capacity_per_min: 800, status: 'open' },
    { id: 'GATE_03_G03', name: '三号闸口', region_id: 'R_GATE_01_PLAZA', capacity_per_min: 0, status: 'closed' },
  ],
  demo_scenarios: [],
} as unknown as SafetyScenarioSummary;

const STATUS = {
  state: {
    state: 'NORMAL',
    headline: '常态运行 · 方案已通过独立校验',
    reasons: [],
    publishable: true,
    validated_route_display_allowed: true,
    candidate_route_display_allowed: false,
    requires_operator_action: false,
    last_valid_observation_at: '2026-11-27T10:00:00.000Z',
    active_incident_ids: [],
    decided_at: '2026-11-27T10:00:00.000Z',
  },
  state_entered_at: '2026-11-27T10:00:00.000Z',
  versions: { scenario: '1.0.0', constraint: 0, observation: 1 },
  plan: null,
  candidate_plan: null,
  validation: null,
  last_valid_plan: null,
  risks: [],
  risk_summary: { highest: 'normal', counts: {} },
  incidents: [],
  observations: [],
  regions: REGIONS,
  corridors: [],
  exits: [],
  scenario: { id: 'hankou-mvp', name: '汉口江滩测试场景', version: '1.0.0', notice: '夹具', horizon_minutes: 20 },
  inference_health: { healthy: true },
  last_valid_observation_at: '2026-11-27T10:00:00.000Z',
} as unknown as SafetyStatus;

function simResult(disabledExits: string[], closedRegions: string[] = []): PlanSimulationResult {
  const hasSelection = disabledExits.length > 0 || closedRegions.length > 0;
  // 勾选情景给出一份「部分疏散」夹具方案（不含校验结论），用于断言按钮反馈里的数字。
  const plan = hasSelection
    ? {
      plan_id: 'PLAN-SIM-1',
      created_at: '2026-11-27T10:00:05.000Z',
      scenario_version: '1.0.0',
      constraint_version: 0,
      observation_version: 1,
      horizon_minutes: 20,
      status: 'partial' as const,
      routes: [
        { route_id: 'ROUTE-1', from_region_id: 'R_GATE_01_PLAZA', exit_id: 'GATE_02_G02', persons: 12000, depart_minute: 0, arrive_minute: 15, steps: [] },
        { route_id: 'ROUTE-2', from_region_id: 'R_S01_L1_CREST', exit_id: 'GATE_02_G02', persons: 8400, depart_minute: 1, arrive_minute: 18, steps: [] },
      ],
      unresolved: [{ region_id: 'R_S02_L1_CREST', persons: 600, reason: 'no_route' }],
      exit_totals: [{ exit_id: 'GATE_02_G02', persons: 20400 }],
      corridor_totals: [],
      demand_by_region: [
        { region_id: 'R_GATE_01_PLAZA', persons: 12000 },
        { region_id: 'R_S01_L1_CREST', persons: 8400 },
      ],
      total_persons: 21000,
      evacuated_persons: 20400,
      unresolved_persons: 600,
      planner: { algorithm: 'fixture', model: 'fixture', notes: [] },
    }
    : null;
  return {
    simulation_id: `SIM-${disabledExits.length}-${closedRegions.length}`,
    scenario_name: hasSelection ? '手工勾选：闸口失效 2 个' : '全部正常（当前基线）',
    applied: {
      disabled_exits: disabledExits,
      opened_exits: [],
      closed_regions: closedRegions,
      horizon_minutes: 20,
      estimated_persons: 30000,
      corridor_capacity_multiplier: null,
    },
    state: {
      state: hasSelection ? 'REROUTE' : 'NORMAL',
      headline: hasSelection ? '事件重构 · 已切换备用出口' : '常态运行',
      reasons: [],
      publishable: !hasSelection,
      validated_route_display_allowed: !hasSelection,
      candidate_route_display_allowed: hasSelection,
      requires_operator_action: false,
      last_valid_observation_at: '2026-11-27T10:00:00.000Z',
      active_incident_ids: [],
      decided_at: '2026-11-27T10:00:00.000Z',
    },
    plan,
    validation: null,
    exclusions: [],
    solve_ms: 5,
  };
}

describe('PlanPage 闸口 / 区域勾选（只读推演）', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mocks.scenario.mockResolvedValue(SCENARIO);
    mocks.status.mockResolvedValue(STATUS);
    mocks.simulatePlan.mockImplementation((body: { disabled_exits?: string[]; closed_regions?: string[] }) =>
      Promise.resolve(simResult(body.disabled_exits ?? [], body.closed_regions ?? [])));
    mvpMocks.multiRegion.mockResolvedValue({ available: false, reason: '夹具未提供' });
  });

  it('两个勾选区默认收起，未勾选时地图显示矩阵第一行', async () => {
    const { container } = render(<MemoryRouter><PlanPage /></MemoryRouter>);
    expect(await screen.findByText('基线方案（全部正常）')).toBeInTheDocument();
    expect(screen.getByText('未勾选闸口 / 区域：地图显示矩阵第一行「全部正常（当前基线）」。')).toBeInTheDocument();
    // 右上角勾选摘要：未勾选时显式说明。
    expect(screen.getByText(/预计 30,000 人 · 20 分钟 · 未勾选任何情景/)).toBeInTheDocument();
    // 默认收起：选项网格与出口 ID 都不渲染。
    expect(container.querySelectorAll('.plan-option').length).toBe(0);
    expect(screen.queryByText('GATE_01_G01')).toBeNull();
    expect(screen.getAllByRole('button', { name: /已选 0 个 · 展开/ }).length).toBe(2);
  });

  it('展开闸口后列出当前场景出口并标注状态，「生成预案」按钮位于参数面板底部', async () => {
    const { container } = render(<MemoryRouter><PlanPage /></MemoryRouter>);
    await screen.findByText('基线方案（全部正常）');
    fireEvent.click(screen.getAllByRole('button', { name: /已选 0 个 · 展开/ })[0]);
    expect(container.querySelectorAll('.plan-option').length).toBe(3);
    expect(screen.getByText('GATE_01_G01')).toBeInTheDocument();
    expect(container.querySelector('[data-gate-state="closed"]')?.textContent).toBe('closed');
    const runButton = screen.getByRole('button', { name: '生成预案' });
    expect(runButton).toBeInTheDocument();
    expect(runButton).toBeEnabled();
    // 按钮在「局部区域封控」之后、勾选状态说明之前（参数面板底部）。
    const runBar = container.querySelector('.plan-run-bar');
    expect(runBar?.closest('.plan-inputs') ?? null).toBe(container.querySelector('.plan-inputs'));
  });

  it('勾选 2 个闸口后点「生成预案」：反馈含四态 / 方案 / 路线数 / 耗时', async () => {
    const { container } = render(<MemoryRouter><PlanPage /></MemoryRouter>);
    await screen.findByText('基线方案（全部正常）');
    fireEvent.click(screen.getAllByRole('button', { name: /已选 0 个 · 展开/ })[0]);
    const checkboxes = container.querySelectorAll<HTMLInputElement>('.plan-option input');
    fireEvent.click(checkboxes[0]);
    fireEvent.click(checkboxes[1]);
    expect(screen.getByText(/预计 30,000 人 · 20 分钟 · 已勾选 2 个闸口/)).toBeInTheDocument();

    // 明确点按钮（而不是等 500ms 防抖），反馈只由按钮写入。
    fireEvent.click(screen.getByRole('button', { name: '生成预案' }));
    await waitFor(
      () => expect(container.querySelector('.plan-run-feedback')?.getAttribute('data-state')).toBe('ok'),
      { timeout: 3000 },
    );
    expect(container.querySelector('.plan-run-feedback')?.textContent)
      .toBe('已生成：四态 REROUTE · 方案 20400/21000 · 路线 2 条 · 耗时 5 毫秒');
    expect(mocks.simulatePlan.mock.calls.at(-1)?.[0]).toMatchObject({
      disabled_exits: ['GATE_01_G01', 'GATE_02_G02'],
      closed_regions: [],
      estimated_persons: 30000,
      horizon_minutes: 20,
    });
  });

  it('未勾选时点「生成预案」：只给 warn 提示，不发请求也不报错', async () => {
    const { container } = render(<MemoryRouter><PlanPage /></MemoryRouter>);
    await screen.findByText('基线方案（全部正常）');
    const before = mocks.simulatePlan.mock.calls.length;
    fireEvent.click(screen.getByRole('button', { name: '生成预案' }));
    await waitFor(
      () => expect(container.querySelector('.plan-run-feedback')?.getAttribute('data-state')).toBe('warn'),
      { timeout: 3000 },
    );
    expect(screen.getByText('未勾选任何闸口或区域；请先在左侧勾选，或直接查看下方矩阵的固定情景。')).toBeInTheDocument();
    // 只发首屏矩阵请求，不追加勾选情景请求。
    expect(mocks.simulatePlan.mock.calls.length).toBe(before);
    expect(container.querySelector('.plan-error')).toBeNull();
  });

  it('勾选 2 个闸口后 500ms 自动重算，地图切到勾选情景', async () => {
    const { container } = render(<MemoryRouter><PlanPage /></MemoryRouter>);
    await screen.findByText('基线方案（全部正常）');
    fireEvent.click(screen.getAllByRole('button', { name: /已选 0 个 · 展开/ })[0]);
    const checkboxes = container.querySelectorAll<HTMLInputElement>('.plan-option input');
    fireEvent.click(checkboxes[0]);
    fireEvent.click(checkboxes[1]);

    await waitFor(() => {
      const calls = mocks.simulatePlan.mock.calls
        .map(call => call[0] as { scenario_name?: string })
        .filter(body => body.scenario_name?.startsWith('手工勾选'));
      expect(calls.length).toBeGreaterThan(0);
    }, { timeout: 3000 });

    // 矩阵固定情景里也有 2 个闸口的行（G02+G09），必须按 scenario_name 区分手工勾选。
    const selectionCall = mocks.simulatePlan.mock.calls
      .map(call => call[0] as { disabled_exits?: string[]; scenario_name?: string; closed_regions?: string[] })
      .find(body => body.scenario_name?.startsWith('手工勾选'));
    expect(selectionCall?.disabled_exits).toEqual(['GATE_01_G01', 'GATE_02_G02']);
    expect(selectionCall?.closed_regions).toEqual([]);
    expect(selectionCall?.scenario_name).toBe('手工勾选：闸口失效 2 个');

    await waitFor(() => expect(screen.getByText('勾选情景方案')).toBeInTheDocument(), { timeout: 3000 });
    expect(screen.getByText(/手工勾选：闸口失效 2 个 · 只读推演结果，未经审批/)).toBeInTheDocument();
  });

  it('清空勾选后地图回落到基线行', async () => {
    const { container } = render(<MemoryRouter><PlanPage /></MemoryRouter>);
    await screen.findByText('基线方案（全部正常）');
    fireEvent.click(screen.getAllByRole('button', { name: /已选 0 个 · 展开/ })[0]);
    fireEvent.click(container.querySelectorAll<HTMLInputElement>('.plan-option input')[0]);
    await waitFor(() => expect(screen.getByText('勾选情景方案')).toBeInTheDocument(), { timeout: 3000 });

    fireEvent.click(screen.getByRole('button', { name: '清空' }));
    await waitFor(() => expect(screen.getByText('基线方案（全部正常）')).toBeInTheDocument(), { timeout: 3000 });
    expect(screen.getByText('未勾选闸口 / 区域：地图显示矩阵第一行「全部正常（当前基线）」。')).toBeInTheDocument();
  });

  it('局部区域封控展开后列出场景区域，勾选后作为 closed_regions 提交', async () => {
    const { container } = render(<MemoryRouter><PlanPage /></MemoryRouter>);
    await screen.findByText('基线方案（全部正常）');
    fireEvent.click(screen.getAllByRole('button', { name: /已选 0 个 · 展开/ })[1]);
    expect(container.querySelectorAll('.plan-option').length).toBe(3);
    fireEvent.click(container.querySelectorAll<HTMLInputElement>('.plan-option input')[0]);

    await waitFor(() => {
      const call = mocks.simulatePlan.mock.calls
        .map(item => item[0] as { closed_regions?: string[]; scenario_name?: string })
        .find(body => body.scenario_name?.startsWith('手工勾选'));
      expect(call?.closed_regions).toEqual(['R_GATE_01_PLAZA']);
    }, { timeout: 3000 });
  });
});
