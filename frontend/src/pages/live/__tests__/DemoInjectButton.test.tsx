import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import DemoInjectButton from '../components/DemoInjectButton';
import { ALL_REGION_IDS } from '../demoPresets';
import type { SafetyRegion, SafetyScenarioSummary, SafetyStatus } from '../../../services/safetyApi';

const mocks = vi.hoisted(() => ({
  clearIncidents: vi.fn(),
  resetObservations: vi.fn(),
  simulate: vi.fn(),
  status: vi.fn(),
}));

vi.mock('../../../services/safetyApi', () => ({
  default: {
    clearIncidents: mocks.clearIncidents,
    resetObservations: mocks.resetObservations,
    simulate: mocks.simulate,
    status: mocks.status,
  },
}));

const baseline = {
  R_A: { count: 500, confidence: 0.9 },
  R_B: { count: 300, confidence: 0.9 },
};

const scenario = {
  config: { max_observation_age_seconds: 90 },
  simulation_baseline: baseline,
} as unknown as SafetyScenarioSummary;

const regions = [
  { id: 'R_A', name: 'A 区', enabled: true, holding_capacity_persons: 6750 },
  { id: 'R_B', name: 'B 区', enabled: true, holding_capacity_persons: 1000 },
  { id: 'R_S04_L1_CREST', name: 'S04 滩顶', enabled: true, holding_capacity_persons: 28800 },
  { id: 'R_S05_L1_CREST', name: 'S05 滩顶', enabled: true, holding_capacity_persons: 38400 },
  { id: 'R_S06_L1_CREST', name: 'S06 滩顶', enabled: true, holding_capacity_persons: 28800 },
  { id: 'R_S07_L1_CREST', name: 'S07 滩顶', enabled: true, holding_capacity_persons: 52000 },
  { id: 'R_S08_L1_CREST', name: 'S08 滩顶', enabled: true, holding_capacity_persons: 28800 },
] as unknown as SafetyRegion[];

/** 构造 /safety/status：含观测总数与校验结果，避免把缺失静默当成通过。 */
function statusFor(
  state: string,
  routes: number | null,
  options: { persons?: number; valid?: boolean } = {},
): SafetyStatus {
  const persons = options.persons ?? 22100;
  return {
    state: { state },
    plan: routes === null ? null : {
      routes: Array.from({ length: routes }, (_, index) => ({ route_id: `r${index}` })),
    },
    candidate_plan: null,
    observations: persons > 0 ? [{
      id: 'obs-sum',
      region_id: 'R_A',
      observed_at: '2026-11-29T10:00:00.000Z',
      estimated_count: persons,
      estimated_density: 0,
      confidence: 0.93,
      source: 'simulation',
      provider: 'test',
      model_version: 'v1',
      valid: true,
    }] : [],
    validation: { valid: options.valid ?? true, violations: [] },
  } as unknown as SafetyStatus;
}

function openPanel() {
  fireEvent.click(screen.getByRole('button', { name: '注入演示数据 ▾' }));
}

/** 五档梯度档块的稳定选择器（可访问名 = 档位标签 + 主线标记）。 */
function presetBlock(label: string) {
  return screen.getByRole('button', { name: new RegExp(`^${label}`) });
}

function renderButton(onDone = vi.fn(), status: SafetyStatus | null = null) {
  render(<DemoInjectButton scenario={scenario} regions={regions} status={status} onDone={onDone} />);
  return onDone;
}

describe('DemoInjectButton 五档梯度注入', () => {
  beforeEach(() => {
    mocks.clearIncidents.mockReset();
    mocks.resetObservations.mockReset();
    mocks.simulate.mockReset();
    mocks.status.mockReset();
    mocks.clearIncidents.mockResolvedValue({
      cleared: 0,
      active_after: 0,
      state: 'DEGRADED',
      reason: '已清除全部事件记录；系统重新计算，事件不再影响路线与四态判定。',
    });
    mocks.resetObservations.mockResolvedValue({
      reset: true,
      observation_version: 0,
      state: 'DEGRADED',
      reason: '观测历史已清空',
    });
    mocks.simulate.mockResolvedValue({});
    mocks.status.mockResolvedValue(statusFor('NORMAL', 84));
  });

  it('默认折叠；展开后显示五档压力梯度、A 档默认选中、预期说明、自定义区块与四步流程', () => {
    renderButton();
    expect(screen.getByRole('button', { name: '注入演示数据 ▾' })).toBeInTheDocument();
    expect(screen.queryByLabelText('目标区域')).not.toBeInTheDocument();

    openPanel();
    expect(presetBlock('A · 常态')).toHaveAttribute('data-selected', 'true');
    expect(presetBlock('B · 轻微聚集')).toHaveAttribute('data-level', '1');
    expect(presetBlock('C · 局部高危')).toHaveAttribute('data-level', '2');
    expect(presetBlock('D · 容量告急')).toHaveAttribute('data-level', '3');
    expect(presetBlock('E · 全域过载')).toHaveAttribute('data-level', '4');
    expect(screen.getByText('主线')).toBeInTheDocument();
    expect(screen.getByTestId('demo-preset-expected'))
      .toHaveTextContent('预期：NORMAL · 约 22,100 人 · 84 条路线 · 校验通过 · 绿色实线');

    expect(screen.getByLabelText('目标区域')).toHaveValue('R_A');
    expect(screen.getByText('A 区 · 容量 6,750 人')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: '按此档注入' })).toBeEnabled();
    expect(screen.getByRole('button', { name: '恢复基线（A 档）' })).toBeEnabled();
    expect(screen.getByRole('button', { name: '应用自定义' })).toBeEnabled();
    expect(screen.getByRole('button', { name: '清除全部观测' })).toBeEnabled();
    expect(screen.getByText('清除只清空观测历史（不清事件）并重算；无观测时显示 DEGRADED 属正常，铺底后恢复常态。')).toBeInTheDocument();
    expect(screen.getByText('① 清除残留事件：调用 /incidents/clear，已确认事件会关闭出口并改变四态')).toBeInTheDocument();
    expect(screen.getByText('② 清空历史：调用 /observations/reset，消除不同 provider 的冲突')).toBeInTheDocument();
    expect(screen.getByText('③ 铺底：2 个区域按 simulation_baseline 注入')).toBeInTheDocument();
    expect(screen.getByText('④ 加压：无（仅铺底）')).toBeInTheDocument();
    expect(screen.getByText('⑤ 结果：四态 — · 路线 — 条')).toBeInTheDocument();
  });

  it('恢复基线（A 档）：清事件 → 清观测 → baseline，串行调用并回读真实四态与路线数', async () => {
    const onDone = renderButton();
    openPanel();
    fireEvent.click(screen.getByRole('button', { name: '恢复基线（A 档）' }));

    await waitFor(() => expect(mocks.simulate).toHaveBeenCalledTimes(1));
    expect(mocks.clearIncidents).toHaveBeenCalledTimes(1);
    expect(mocks.resetObservations).toHaveBeenCalledTimes(1);
    expect(mocks.clearIncidents.mock.invocationCallOrder[0])
      .toBeLessThan(mocks.resetObservations.mock.invocationCallOrder[0]);
    expect(mocks.resetObservations.mock.invocationCallOrder[0])
      .toBeLessThan(mocks.simulate.mock.invocationCallOrder[0]);
    expect(mocks.simulate).toHaveBeenCalledWith(baseline);
    await waitFor(() => expect(onDone).toHaveBeenCalledTimes(1));
    expect(mocks.status).toHaveBeenCalledTimes(1);
    expect(screen.getByText('⑤ 结果：四态 NORMAL · 路线 84 条')).toBeInTheDocument();
    expect(screen.getByText(/✔ 已生成 84 条路线，散场时段可看到绿色实线/)).toBeInTheDocument();
    expect(screen.getByText('与预期一致')).toBeInTheDocument();
    expect(screen.getAllByText('✓')).toHaveLength(4);
  });

  it('清除残留事件：面板顶部警示活跃事件，反馈写入「已清除 N 条残留事件」', async () => {
    mocks.clearIncidents.mockResolvedValueOnce({
      cleared: 1,
      active_after: 0,
      state: 'DEGRADED',
      reason: '已清除全部事件记录；系统重新计算，事件不再影响路线与四态判定。',
    });
    const polluted = {
      ...statusFor('REROUTE', 85),
      state: {
        state: 'REROUTE',
        active_incident_ids: ['INC-demo-1'],
      },
      incidents: [{
        id: 'INC-demo-1',
        type: 'corridor_closure',
        description: '江汉门与洞庭门出口临时关闭（控制台演示）',
        status: 'confirmed',
        severity: 'high',
        affected: { region_ids: [], corridor_ids: [], exit_ids: [] },
        source: 'operator',
        reported_by: 'admin',
        reported_at: '2026-11-29T10:00:00.000Z',
      }],
    } as unknown as SafetyStatus;

    renderButton(vi.fn(), polluted);
    openPanel();
    expect(screen.getByRole('alert'))
      .toHaveTextContent('⚠ 检测到 1 条活跃事件（江汉门与洞庭门出口临时关闭（控制台演示）（INC-demo-1）），会影响四态判定与路线显示。');

    fireEvent.click(screen.getByRole('button', { name: '恢复基线（A 档）' }));
    await waitFor(() => expect(mocks.simulate).toHaveBeenCalledTimes(1));
    await waitFor(() => expect(screen.getByText(/（已清除 1 条残留事件）/)).toBeInTheDocument());
    expect(screen.getAllByText('✓')).toHaveLength(4);
  });

  it('路线数容差 ±5%（最低 ±2 条）：184 条候选与预期 185 条视为一致', async () => {
    mocks.status.mockResolvedValueOnce({
      ...statusFor('REJECT', null, { persons: 87320, valid: false }),
      candidate_plan: { routes: Array.from({ length: 184 }, (_, index) => ({ route_id: `r${index}` })) },
    } as unknown as SafetyStatus);

    renderButton();
    openPanel();
    fireEvent.click(presetBlock('D · 容量告急'));
    fireEvent.click(screen.getByRole('button', { name: '按此档注入' }));

    await waitFor(() => expect(screen.getByText('与预期一致')).toBeInTheDocument());
    expect(screen.getByText('184 条（候选，未发布）')).toBeInTheDocument();
    expect(screen.getAllByText('✓')).toHaveLength(4);
  });

  it('应用自定义：两次串行调用，第二次是 baseline 全量加目标区域覆盖值', async () => {
    const onDone = renderButton();
    openPanel();
    fireEvent.click(screen.getByRole('button', { name: '应用自定义' }));

    await waitFor(() => expect(mocks.simulate).toHaveBeenCalledTimes(2));
    expect(mocks.resetObservations).toHaveBeenCalledTimes(1);
    expect(mocks.simulate.mock.calls[0][0]).toEqual(baseline);
    const pressurePayload = mocks.simulate.mock.calls[1][0];
    expect(pressurePayload.R_A).toEqual({ count: 5738, confidence: 0.9 });
    expect(pressurePayload.R_B).toEqual(baseline.R_B);
    expect(Object.keys(pressurePayload)).toHaveLength(2);
    await waitFor(() => expect(onDone).toHaveBeenCalledTimes(1));
  });

  it('C · 局部高危（主线）：自动同步自定义区块为 S04 25%，串行写基线 + 5 个滩顶平台', async () => {
    mocks.status.mockResolvedValueOnce({
      state: { state: 'NORMAL' },
      plan: { routes: Array.from({ length: 204 }, (_, index) => ({ route_id: `r${index}` })) },
      candidate_plan: null,
      observations: [{
        id: 'obs-sum',
        region_id: 'R_S04_L1_CREST',
        observed_at: '2026-11-22T10:00:00.000Z',
        estimated_count: 60800,
        estimated_density: 0,
        confidence: 0.93,
        source: 'simulation',
        provider: 'test',
        model_version: 'v1',
        valid: true,
      }],
      validation: { valid: true, violations: [] },
    } as unknown as SafetyStatus);

    renderButton();
    openPanel();
    fireEvent.click(presetBlock('C · 局部高危'));

    expect(screen.getByLabelText('目标区域')).toHaveValue('R_S04_L1_CREST');
    expect(screen.getByLabelText('目标占用率')).toHaveValue('25');
    expect(screen.getByTestId('demo-preset-expected'))
      .toHaveTextContent('预期：NORMAL · 约 60,800 人 · 204 条路线 · 校验通过 · 绿色实线');
    fireEvent.click(screen.getByRole('button', { name: '按此档注入' }));

    await waitFor(() => expect(mocks.simulate).toHaveBeenCalledTimes(2));
    expect(mocks.clearIncidents).toHaveBeenCalledTimes(1);
    expect(mocks.resetObservations).toHaveBeenCalledTimes(1);
    expect(mocks.simulate.mock.calls[0][0]).toEqual(baseline);
    const payload = mocks.simulate.mock.calls[1][0];
    expect(payload.R_S04_L1_CREST).toEqual({ count: 7200, confidence: 0.93 });
    expect(payload.R_S05_L1_CREST).toEqual({ count: 9600, confidence: 0.93 });
    expect(payload.R_S06_L1_CREST).toEqual({ count: 7200, confidence: 0.93 });
    expect(payload.R_S07_L1_CREST).toEqual({ count: 13000, confidence: 0.93 });
    expect(payload.R_S08_L1_CREST).toEqual({ count: 7200, confidence: 0.93 });
    expect(Object.keys(payload)).toHaveLength(7);

    await waitFor(() => expect(screen.getByText('与预期一致')).toBeInTheDocument());
    expect(screen.getByText('60,800')).toBeInTheDocument();
    expect(screen.getByText('204 条')).toBeInTheDocument();
    expect(screen.getAllByText('✓')).toHaveLength(4);
  });

  it('D · 容量告急：REJECT 用候选路线数并显示校验未通过与预期对照', async () => {
    const candidateRoutes = Array.from({ length: 185 }, (_, index) => ({ route_id: `r${index}` }));
    mocks.status.mockResolvedValueOnce({
      state: { state: 'REJECT' },
      plan: null,
      candidate_plan: { routes: candidateRoutes },
      observations: [{
        id: 'obs-sum',
        region_id: 'R_S04_L1_CREST',
        observed_at: '2026-11-22T10:00:00.000Z',
        estimated_count: 87320,
        estimated_density: 0,
        confidence: 0.93,
        source: 'simulation',
        provider: 'test',
        model_version: 'v1',
        valid: true,
      }],
      validation: { valid: false, violations: [{ code: 'unresolved_demand', severity: 'hard', message: '未疏散' }] },
    } as unknown as SafetyStatus);

    renderButton();
    openPanel();
    fireEvent.click(presetBlock('D · 容量告急'));
    expect(screen.getByLabelText('目标占用率')).toHaveValue('40');
    expect(screen.getByTestId('demo-preset-expected'))
      .toHaveTextContent('预期：REJECT · 约 87,320 人 · 185 条路线 · 校验未通过 · 黄色候选线');
    fireEvent.click(screen.getByRole('button', { name: '按此档注入' }));

    await waitFor(() => expect(mocks.simulate).toHaveBeenCalledTimes(2));
    expect(mocks.clearIncidents).toHaveBeenCalledTimes(1);
    expect(mocks.resetObservations).toHaveBeenCalledTimes(1);
    await waitFor(() => expect(screen.getByText('与预期一致')).toBeInTheDocument());
    expect(screen.getByText(/185 条（候选，未发布）/)).toBeInTheDocument();
    expect(screen.getByText('预期 安全拒绝')).toBeInTheDocument();
    expect(screen.getByText('预期 185 条')).toBeInTheDocument();
    expect(screen.getByText('预期 未通过')).toBeInTheDocument();
    expect(screen.getByText('未通过 · unresolved_demand')).toBeInTheDocument();
    expect(screen.getByText('87,320')).toBeInTheDocument();
    expect(screen.getAllByText('✓')).toHaveLength(4);
  });

  it('E · 全域过载：一次加压全部 44 个场景区域（80% 容量）', async () => {
    const fullRegions = ALL_REGION_IDS.map(id => ({
      id,
      name: id,
      enabled: true,
      holding_capacity_persons: 1000,
    })) as unknown as SafetyRegion[];

    render(<DemoInjectButton scenario={scenario} regions={fullRegions} />);
    openPanel();
    fireEvent.click(presetBlock('E · 全域过载'));
    expect(screen.getByLabelText('目标占用率')).toHaveValue('80');
    fireEvent.click(screen.getByRole('button', { name: '按此档注入' }));

    await waitFor(() => expect(mocks.simulate).toHaveBeenCalledTimes(2));
    const payload = mocks.simulate.mock.calls[1][0];
    const surged = Object.entries(payload).filter(([id]) => ALL_REGION_IDS.includes(id));
    expect(surged).toHaveLength(44);
    for (const [, value] of surged) expect(value).toEqual({ count: 800, confidence: 0.93 });
  });

  it('档位结果与预期不符时逐行标 ⚠ 并显示黄色提示', async () => {
    mocks.status.mockResolvedValueOnce({
      state: { state: 'REJECT' },
      plan: null,
      candidate_plan: { routes: Array.from({ length: 100 }, (_, index) => ({ route_id: `r${index}` })) },
      observations: [{
        id: 'obs-sum',
        region_id: 'R_S04_L1_CREST',
        observed_at: '2026-11-22T10:00:00.000Z',
        estimated_count: 50000,
        estimated_density: 0,
        confidence: 0.93,
        source: 'simulation',
        provider: 'test',
        model_version: 'v1',
        valid: true,
      }],
      validation: { valid: false, violations: [] },
    } as unknown as SafetyStatus);

    renderButton();
    openPanel();
    fireEvent.click(presetBlock('D · 容量告急'));
    fireEvent.click(screen.getByRole('button', { name: '按此档注入' }));

    await waitFor(() => expect(screen.getByText('⚠ 与预期不同（可能因观测过期或区域 ID 不匹配）')).toBeInTheDocument());
    expect(screen.getByText('与预期不同')).toBeInTheDocument();
    expect(screen.getAllByText('⚠')).toHaveLength(2);
    expect(screen.getAllByText('✓')).toHaveLength(2);
  });

  it('清除全部观测：调用 reset，回读 DEGRADED 并提示铺底后恢复', async () => {
    mocks.status.mockResolvedValueOnce(statusFor('DEGRADED', null));
    const onDone = renderButton();
    openPanel();
    fireEvent.click(screen.getByRole('button', { name: '清除全部观测' }));

    await waitFor(() => expect(mocks.resetObservations).toHaveBeenCalledTimes(1));
    expect(mocks.simulate).not.toHaveBeenCalled();
    expect(mocks.clearIncidents).not.toHaveBeenCalled();
    expect(mocks.status).toHaveBeenCalledTimes(1);
    await waitFor(() => expect(onDone).toHaveBeenCalledTimes(1));
    expect(screen.getByText('⑤ 结果：四态 DEGRADED · 路线 0 条')).toBeInTheDocument();
    expect(screen.getByText(/✔ 已清空观测历史：系统回到 DEGRADED（无观测），铺底后可恢复常态。/)).toBeInTheDocument();
  });

});

/**
 * 第二十三轮：写接口失败的说明 + 「保持新鲜」状态可见。
 *
 * 现场问题：token 24h 过期后四步注入全部 401，后端响应体只有 `error.code`、没有 `message`，
 * 旧实现把 axios 的英文串原样显示，操作员以为是系统故障。这里锁定中文说明与恢复入口。
 */
describe('DemoInjectButton 写失败说明与观察过期提示', () => {
  beforeEach(() => {
    mocks.clearIncidents.mockReset();
    mocks.resetObservations.mockReset();
    mocks.simulate.mockReset();
    mocks.status.mockReset();
    mocks.clearIncidents.mockResolvedValue({
      cleared: 0,
      active_after: 0,
      state: 'DEGRADED',
      reason: '已清除全部事件记录；系统重新计算，事件不再影响路线与四态判定。',
    });
    mocks.resetObservations.mockResolvedValue({
      reset: true,
      observation_version: 0,
      state: 'DEGRADED',
      reason: '观测历史已清空',
    });
    mocks.status.mockResolvedValue(statusFor('NORMAL', 84));
    localStorage.clear();
  });

  it('未登录 + 401：中文说明「未登录」并给出「前往登录 →」跳转', async () => {
    mocks.simulate.mockRejectedValueOnce({ response: { status: 401, data: { error: { code: 'UNAUTHORIZED' } } } });
    renderButton();
    openPanel();
    fireEvent.click(screen.getByRole('button', { name: '按此档注入' }));

    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('未登录。请先点击右上角「登录」，使用 admin 账号登录后再注入。');
    expect(screen.getByRole('link', { name: '前往登录 →' })).toHaveAttribute('href', '/login');
    // 401 之后不得残留上一次成功注入的文案。
    expect(screen.queryByText(/✔ 已生成/)).not.toBeInTheDocument();
  });

  it('token 已过期（401）：说明 24 小时有效期，并清除 admin_token / admin_username', async () => {
    localStorage.setItem('admin_token', 'expired-token');
    localStorage.setItem('admin_username', 'admin');
    mocks.simulate.mockRejectedValueOnce({
      response: { status: 401, data: { error: { code: 'UNAUTHORIZED' } } },
      config: { headers: { Authorization: 'Bearer expired-token' } },
    });
    renderButton();
    openPanel();
    fireEvent.click(screen.getByRole('button', { name: '按此档注入' }));

    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('登录已过期（有效期 24 小时）。请点击右上角「登录」重新登录后再注入。');
    expect(localStorage.getItem('admin_token')).toBeNull();
    expect(localStorage.getItem('admin_username')).toBeNull();
  });

  it('safetyApi 拦截器已先清掉 localStorage：仍凭请求携带过 Authorization 判定为「登录过期」', async () => {
    mocks.simulate.mockRejectedValueOnce({
      response: { status: 401, data: { error: { code: 'UNAUTHORIZED' } } },
      config: { headers: { Authorization: 'Bearer expired-token' } },
    });
    renderButton();
    openPanel();
    fireEvent.click(screen.getByRole('button', { name: '按此档注入' }));

    expect(await screen.findByRole('alert'))
      .toHaveTextContent('登录已过期（有效期 24 小时）。请点击右上角「登录」重新登录后再注入。');
    expect(screen.getByRole('link', { name: '前往登录 →' })).toBeInTheDocument();
  });

  it('403：说明账号无注入权限，且不出现登录跳转（不是登录态问题）', async () => {
    mocks.simulate.mockRejectedValueOnce({ response: { status: 403, data: { error: { code: 'FORBIDDEN' } } } });
    renderButton();
    openPanel();
    fireEvent.click(screen.getByRole('button', { name: '按此档注入' }));

    expect(await screen.findByRole('alert')).toHaveTextContent('当前账号没有执行注入的权限。');
    expect(screen.queryByRole('link', { name: '前往登录 →' })).not.toBeInTheDocument();
  });

  it('5xx：显示 HTTP 状态码与后端 detail，不再显示 axios 英文串', async () => {
    mocks.simulate.mockRejectedValueOnce({
      response: { status: 502, data: { error: { code: 'INTERNAL', detail: 'scenario store unavailable' } } },
    });
    renderButton();
    openPanel();
    fireEvent.click(screen.getByRole('button', { name: '按此档注入' }));

    expect(await screen.findByRole('alert')).toHaveTextContent('后端错误（HTTP 502）：scenario store unavailable');
  });

  it('注入失败后清掉旧四态结果与预期对照，并触发 onDone 让后端重算染色', async () => {
    const onDone = renderButton();
    openPanel();
    fireEvent.click(screen.getByRole('button', { name: '恢复基线（A 档）' }));
    await waitFor(() => expect(screen.getByText('与预期一致')).toBeInTheDocument());
    expect(screen.getByText('⑤ 结果：四态 NORMAL · 路线 84 条')).toBeInTheDocument();
    expect(onDone).toHaveBeenCalledTimes(1);

    mocks.simulate.mockRejectedValueOnce({ response: { status: 401, data: { error: { code: 'UNAUTHORIZED' } } } });
    fireEvent.click(screen.getByRole('button', { name: '恢复基线（A 档）' }));

    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent('未登录。请先点击右上角「登录」'));
    expect(screen.queryByText('与预期一致')).not.toBeInTheDocument();
    expect(screen.queryByText('⑤ 结果：四态 NORMAL · 路线 84 条')).not.toBeInTheDocument();
    expect(screen.queryByText(/✔ 已生成 84 条路线/)).not.toBeInTheDocument();
    await waitFor(() => expect(onDone).toHaveBeenCalledTimes(2));
  });

  it('保持新鲜：状态文字显示「运行中 · 已重放 N 次」，60 秒后 N=1，停止后复位', async () => {
    vi.useFakeTimers();
    try {
      renderButton();
      openPanel();
      expect(screen.getByText('当前状态：未启用')).toBeInTheDocument();

      fireEvent.click(screen.getByRole('button', { name: '保持新鲜' }));
      await act(async () => {
        await vi.advanceTimersByTimeAsync(0);
      });
      expect(screen.getByText('当前状态：运行中 · 每 45 秒重放 · 已重放 0 次')).toBeInTheDocument();

      await act(async () => {
        await vi.advanceTimersByTimeAsync(60_000);
      });
      expect(screen.getByText('当前状态：运行中 · 每 45 秒重放 · 已重放 1 次')).toBeInTheDocument();

      fireEvent.click(screen.getByRole('button', { name: '停止' }));
      expect(screen.getByText('当前状态：未启用')).toBeInTheDocument();
    } finally {
      vi.useRealTimers();
    }
  });
});