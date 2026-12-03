/**
 * 演示注入按钮（默认折叠）。
 *
 * 复用三个已有安全写接口：
 *  - `POST /api/v1/safety/incidents/clear`（`safetyApi.clearIncidents`）
 *  - `POST /api/v1/safety/observations/reset`（`safetyApi.resetObservations`）
 *  - `POST /api/v1/safety/observations/simulate`（`safetyApi.simulate`）
 *
 * 两个独立的残留会污染演示结果：
 *  1. 已确认事件（如历史演示遗留的出口关闭）会缩小可用路网，四态至少停在 REROUTE，
 *     容量不足时直接 REJECT —— 必须清除；
 *  2. ObservationStore 保留历史，反复注入不同 provider 会触发 conflicting_observations，
 *     让整机保持 DEGRADED 并跳过规划 —— 必须清空。
 *
 * 因此每次演示注入按四步串行：
 *  1. 清除事件：清空事件库并重算，事件不再影响路线与四态；
 *  2. reset：清空观测历史，消除跨 provider 冲突；
 *  3. 铺底：把场景 `simulation_baseline` 的全部区域原样写入；
 *  4. 加压：把档位预设的多个区域 / 手选的 1 个区域改成容量 × 占用率。
 *
 * 「保持新鲜」只重放最近一次观测（reset=false），不清事件也不清观测，避免周期性抹掉
 * 操作员真实登记的事件。
 */
import { useEffect, useMemo, useRef, useState } from 'react';
import safetyApi, {
  type SafetyIncident,
  type SafetyRegion,
  type SafetyScenarioSummary,
  type SafetyStatus,
} from '../../../services/safetyApi';
import { sumLatestObservationCounts } from '../../command-center/commandCenterUtils';
import { DEMO_PRESETS, type DemoPreset } from '../demoPresets';
import './DemoInjectButton.css';

interface DemoInjectButtonProps {
  scenario: SafetyScenarioSummary | null;
  regions: SafetyRegion[];
  /** 当前安全状态（用于提示残留事件）；读不到时按「无事件」处理，不阻塞注入。 */
  status?: SafetyStatus | null;
  onDone?: () => void | Promise<void>;
}

type ObservationMap = Record<string, { count: number; confidence: number }>;

interface PresetActual {
  state: string;
  persons: number | null;
  routes: number;
  validatedRoutes: number;
  candidateRoutes: number;
  validationValid: boolean | null;
  violationCodes: string[];
}

interface PresetOutcome {
  preset: DemoPreset;
  actual: PresetActual;
  /** 按 expected.routeDisplay 取到的路线数：已校验取 plan，候选取 candidate_plan。 */
  actualRoutes: number;
  stateMatches: boolean;
  personsMatch: boolean;
  routesMatch: boolean;
  validationMatches: boolean;
  matches: boolean;
}

const RATES = [10, 15, 20, 25, 30, 40, 50, 70, 80, 85, 100];
const PRESET_STEPS = [0, 1, 2, 3, 4];
const BASELINE_PRESET = DEMO_PRESETS[0];
const KEEP_FRESH_INTERVAL_MS = 45_000;
const STATE_TEXT: Record<string, string> = {
  NORMAL: '常态运行',
  REROUTE: '重规划中',
  DEGRADED: '感知降级',
  REJECT: '安全拒绝',
};

function buildPresetPayload(preset: DemoPreset, baseline: ObservationMap, regions: SafetyRegion[]): ObservationMap {
  const payload: ObservationMap = { ...baseline };
  for (const item of preset.surges) {
    const region = regions.find(candidate => candidate.id === item.region_id);
    if (!region || region.holding_capacity_persons <= 0) continue;
    payload[item.region_id] = {
      count: Math.round(region.holding_capacity_persons * item.ratio),
      confidence: 0.93,
    };
  }
  return payload;
}

function actualOf(status: SafetyStatus): PresetActual {
  const activePlan = status.plan ?? status.candidate_plan ?? null;
  return {
    state: status.state.state,
    persons: sumLatestObservationCounts(status.observations ?? []) ?? activePlan?.total_persons ?? null,
    routes: activePlan?.routes.length ?? 0,
    validatedRoutes: status.plan?.routes.length ?? 0,
    candidateRoutes: status.candidate_plan?.routes.length ?? 0,
    validationValid: status.validation?.valid ?? null,
    violationCodes: status.validation?.violations
      .filter(violation => violation.severity === 'hard')
      .map(violation => violation.code) ?? [],
  };
}

/**
 * 活跃事件文案：优先用事件描述，缺失时退回事件 ID。
 * 只读取后端 `/status` 已有字段，不在前端推断事件影响面。
 */
function activeIncidentText(status: SafetyStatus | null | undefined): string[] {
  const ids = status?.state.active_incident_ids ?? [];
  if (ids.length === 0) return [];
  const known = new Map<string, SafetyIncident>((status?.incidents ?? []).map(item => [item.id, item]));
  return ids.map(id => {
    const description = known.get(id)?.description;
    return description ? `${description}（${id}）` : id;
  });
}

/** 对照预期：四态 / 人数 / 路线 / 校验逐项比较，全部一致才算 matches。 */
function comparePreset(preset: DemoPreset, actual: PresetActual): PresetOutcome {
  const actualRoutes = preset.expected.routeDisplay === 'candidate' ? actual.candidateRoutes : actual.validatedRoutes;
  const stateMatches = actual.state === preset.expected.state;
  const personsMatch = actual.persons !== null
    && Math.abs(actual.persons - preset.expected.approxPersons) <= Math.max(1, Math.round(preset.expected.approxPersons * 0.01));
  // 路线数允许 ±5%（最低 ±2 条）：规划器可能因同一需求的多解产生几条差；四态必须严格相等。
  const routesMatch = Math.abs(actualRoutes - preset.expected.approxRoutes)
    <= Math.max(2, Math.round(preset.expected.approxRoutes * 0.05));
  const validationMatches = actual.validationValid !== null && actual.validationValid === preset.expected.validationPass;
  return {
    preset,
    actual,
    actualRoutes,
    stateMatches,
    personsMatch,
    routesMatch,
    validationMatches,
    matches: stateMatches && personsMatch && routesMatch && validationMatches,
  };
}

/** 一行式预期说明（避免 JSX 断行把空格吃掉，保证展示文案与测试一致）。 */
function expectedText(preset: DemoPreset): string {
  const { state, approxPersons, approxRoutes, validationPass, routeDisplay } = preset.expected;
  return `预期：${state} · 约 ${approxPersons.toLocaleString('zh-CN')} 人 · ${approxRoutes} 条路线 · 校验${validationPass ? '通过' : '未通过'} · ${routeDisplay === 'candidate' ? '黄色候选线' : '绿色实线'}`;
}

/** 校验行文案：无记录 / 通过 / 未通过 + 硬违规代码（不因缺失而静默判为通过）。 */
function validationText(actual: PresetActual): string {
  if (actual.validationValid === null) return '暂无记录';
  if (actual.validationValid) return '通过';
  return `未通过${actual.violationCodes.length > 0 ? ` · ${actual.violationCodes.join(' / ')}` : ''}`;
}

function formatCount(value: number | null): string {
  return value === null ? '—' : value.toLocaleString('zh-CN');
}

/** localStorage 在非浏览器环境下可能不存在，统一做存在性判断。 */
function safeStorage(): Storage | null {
  return typeof localStorage === 'undefined' ? null : localStorage;
}

/** 错误文案是否与登录态相关（401 的两种分支）：决定是否给「前往登录 →」入口。 */
function isLoginRelatedError(target: string | null): target is string {
  return target !== null && /登录已过期|未登录/.test(target);
}

/**
 * 把写接口失败翻译成中文可执行说明。
 *
 * 关键：后端 401 响应体是 `{"error":{"code":"UNAUTHORIZED"}}`，**没有 message 字段**，
 * 旧实现因此原样返回 axios 的 `Request failed with status code 401`，操作员会误以为是系统故障。
 * token 有效期 24 小时（`auth.ts: expiresIn: '24h'`），演示前隔夜登录必然遇到这种情况。
 * 401 同时清除失效凭证，避免后续请求继续携带坏 token（safetyApi 拦截器同样处理，这里兜底）。
 */
function errorMessageOf(cause: unknown): string {
  const response = (cause as {
    response?: {
      status?: number;
      data?: { error?: { code?: string; message?: string; detail?: string } };
    };
  })?.response;

  if (response?.status === 401) {
    const storage = safeStorage();
    // 关键：safetyApi 的响应拦截器在 401 时会先清掉 token，因此必须优先看**请求时是否携带过**
    // Authorization —— 带过说明「登录过期」，没带过才是「未登录」。只看 localStorage 会误判。
    const sentHeaders = (cause as { config?: { headers?: Record<string, unknown> } })?.config?.headers;
    const hadToken = Boolean(sentHeaders?.Authorization ?? sentHeaders?.authorization)
      || Boolean(storage?.getItem('admin_token'));
    storage?.removeItem('admin_token');
    storage?.removeItem('admin_username');
    return hadToken
      ? '登录已过期（有效期 24 小时）。请点击右上角「登录」重新登录后再注入。'
      : '未登录。请先点击右上角「登录」，使用 admin 账号登录后再注入。';
  }
  if (response?.status === 403) {
    return '当前账号没有执行注入的权限。';
  }
  if (response?.status === 404) {
    return '接口不存在：后端可能未重启，或版本与前端不匹配。请重启后端（npm run dev）后重试。';
  }
  if (response?.status && response.status >= 500) {
    return `后端错误（HTTP ${response.status}）：${response.data?.error?.detail ?? '请查看后端日志'}`;
  }

  const detail = response?.data?.error?.detail;
  const responseMessage = response?.data?.error?.message;
  if (detail) return `注入失败：${detail}`;
  if (responseMessage) return `注入失败：${responseMessage}`;

  const message = (cause as Error)?.message;
  return message && message.length > 0 ? `注入失败：${message}` : '注入失败：未知错误';
}

function feedbackOf(state: string, routes: number, candidateRoutes: number): string {
  if (state === 'NORMAL' && routes > 0) {
    return `✔ 已生成 ${routes} 条路线，散场时段可看到绿色实线`;
  }
  if (state === 'REJECT') {
    return candidateRoutes > 0
      ? `⚠ 安全拒绝：不发布方案，但已生成 ${candidateRoutes} 条候选路线（黄橙虚线）供比较。`
      : '⚠ 安全拒绝：系统不发布任何路线（避免误导）。请调低人数或减少关闭的出口。';
  }
  if (state === 'DEGRADED') {
    return '⚠ 感知降级：有区域缺少观测或观测已过期，系统跳过规划。请重新铺底。';
  }
  return `四态 ${state} · 路线 ${routes} 条`;
}

export default function DemoInjectButton({ scenario, regions, status, onDone }: DemoInjectButtonProps) {
  const [open, setOpen] = useState(false);
  const [regionId, setRegionId] = useState('');
  const [rate, setRate] = useState(85);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<{ state: string; routes: number } | null>(null);
  const [presetId, setPresetId] = useState(BASELINE_PRESET.id);
  const [presetOutcome, setPresetOutcome] = useState<PresetOutcome | null>(null);
  const [keepFresh, setKeepFresh] = useState(false);
  /** 「保持新鲜」已重放的次数：只统计定时器触发的重放，不把手动注入算进来。 */
  const [keepFreshCount, setKeepFreshCount] = useState(0);

  const busyRef = useRef(false);
  const timerRef = useRef<number | null>(null);
  const lastPayloadRef = useRef<ObservationMap | null>(null);

  const candidates = useMemo(
    () => regions.filter(region => region.enabled && region.holding_capacity_persons > 0),
    [regions],
  );

  /** 残留的已确认事件：会关闭出口并让四态停在 REROUTE/REJECT，面板顶部必须告警。 */
  const activeIncidents = useMemo(() => activeIncidentText(status), [status]);

  useEffect(() => {
    if (candidates.some(region => region.id === regionId)) return;
    setRegionId(candidates[0]?.id ?? '');
  }, [candidates, regionId]);

  const baseline = scenario?.simulation_baseline ?? null;
  const baselineCount = baseline ? Object.keys(baseline).length : 0;
  const hasBaseline = baselineCount > 0;
  const maxAge = scenario?.config.max_observation_age_seconds ?? null;
  const selectedRegion = candidates.find(region => region.id === regionId) ?? null;
  const selectedPreset = DEMO_PRESETS.find(preset => preset.id === presetId) ?? null;
  const targetCount = selectedRegion
    ? Math.round((selectedRegion.holding_capacity_persons * rate) / 100)
    : null;

  /** 选择梯度档位；同时把「自定义」区块的目标区域/占用率同步成该档第一个加压项。 */
  const choosePreset = (value: string) => {
    setPresetId(value);
    setPresetOutcome(null);
    const preset = DEMO_PRESETS.find(item => item.id === value) ?? null;
    const firstSurge = preset?.surges[0];
    if (firstSurge) {
      setRegionId(firstSurge.region_id);
      setRate(Math.round(firstSurge.ratio * 100));
    }
  };

  /** 自定义区块只影响手选注入，不改变梯度档位与已有的档位对照结果。 */
  const chooseRegion = (value: string) => {
    setRegionId(value);
  };

  const chooseRate = (value: number) => {
    setRate(value);
  };

  const baselineRef = useRef<ObservationMap | null>(baseline);
  useEffect(() => {
    baselineRef.current = baseline;
  }, [baseline]);

  useEffect(() => () => {
    if (timerRef.current !== null) window.clearInterval(timerRef.current);
    timerRef.current = null;
  }, []);

  const runInjection = async (
    payloads: Array<{ payload: ObservationMap; label: string }>,
    options: { preset?: DemoPreset; reset?: boolean } = {},
  ) => {
    if (busyRef.current || payloads.length === 0) return;
    busyRef.current = true;
    setBusy(true);
    setError(null);
    try {
      const shouldReset = options.reset !== false;
      let clearedCount = 0;
      if (shouldReset) {
        // ① 残留的已确认事件会关闭出口并改变四态判定，必须先清掉，否则结果与预期对不上。
        clearedCount = (await safetyApi.clearIncidents()).cleared;
        // ② 清空观测历史，避免 conflicting_observations 与旧值干扰。
        await safetyApi.resetObservations();
      }
      for (const item of payloads) {
        await safetyApi.simulate(item.payload);
      }
      const nextStatus = await safetyApi.status();
      const actual = actualOf(nextStatus);
      setResult({ state: actual.state, routes: actual.routes });
      setPresetOutcome(options.preset ? comparePreset(options.preset, actual) : null);
      const labels = [
        ...(shouldReset ? ['清除残留事件', '清除观测历史'] : []),
        ...payloads.map(item => item.label),
      ];
      const clearedNote = clearedCount > 0 ? `（已清除 ${clearedCount} 条残留事件）` : '';
      setMessage(`${labels.join(' · ')} · ${feedbackOf(actual.state, actual.routes, actual.candidateRoutes)}${clearedNote}`);
      lastPayloadRef.current = payloads[payloads.length - 1].payload;
      try {
        await Promise.resolve(onDone?.());
      } catch {
        // 父级刷新失败不应被误报成注入失败；下一次轮询仍会重新读取后端状态。
      }
    } catch (cause) {
      // 写失败（401 / 403 / 5xx）：旧的四态结果与「与预期一致」对照必须清掉，
      // 否则上一次成功注入的文案会盖住失败，看起来像系统仍在正常跑。
      // 区域染色**不在这里清空**：它只能由后端观测驱动，清空必须走 onDone → LivePage.refresh 重算。
      setError(errorMessageOf(cause));
      setResult(null);
      setPresetOutcome(null);
      setMessage('');
      try {
        await Promise.resolve(onDone?.());
      } catch {
        // 父级刷新失败不应被误报成注入失败；下一次轮询仍会重新读取后端状态。
      }
    } finally {
      busyRef.current = false;
      setBusy(false);
    }
  };

  const applyPressure = async () => {
    if (!baseline || !hasBaseline) {
      setError('场景未提供 simulation_baseline，无法铺底');
      return;
    }
    if (!selectedRegion || targetCount === null) {
      setError('请选择可注入的目标区域');
      return;
    }
    const pressurePayload: ObservationMap = {
      ...baseline,
      [selectedRegion.id]: { count: targetCount, confidence: 0.9 },
    };
    await runInjection([
      { payload: baseline, label: `铺底 ${baselineCount} 个区域` },
      {
        payload: pressurePayload,
        label: `加压 ${selectedRegion.id} → ${targetCount} 人（${rate}% 容量）`,
      },
    ]);
  };

  /** 三步串行（reset → 铺底 → 加压）注入某一档，结束后按 expected 对照实测结果。 */
  const applyPreset = async (preset: DemoPreset | null) => {
    if (!baseline || !hasBaseline) {
      setError('场景未提供 simulation_baseline，无法铺底');
      return;
    }
    if (!preset) {
      setError('请选择演示档位');
      return;
    }
    const payloads: Array<{ payload: ObservationMap; label: string }> = [
      { payload: baseline, label: `铺底 ${baselineCount} 个区域` },
    ];
    if (preset.surges.length > 0) {
      payloads.push({
        payload: buildPresetPayload(preset, baseline, regions),
        label: `${preset.label}：${preset.surges.length} 个区域加压`,
      });
    }
    await runInjection(payloads, { preset });
  };

  /** 恢复基线 = 应用 A 档（不加压，只铺底），并保留 A 档对照结果。 */
  const restoreBaseline = async () => {
    setPresetId(BASELINE_PRESET.id);
    await applyPreset(BASELINE_PRESET);
  };

  const startKeepFresh = () => {
    if (timerRef.current !== null) return;
    const payload = lastPayloadRef.current ?? baselineRef.current;
    if (!payload || Object.keys(payload).length === 0) {
      setError('场景未提供 simulation_baseline，无法保持新鲜');
      return;
    }
    setKeepFresh(true);
    setKeepFreshCount(0);
    void runInjection([{ payload, label: '保持新鲜：重放最近一次演示观测' }], { reset: false });
    timerRef.current = window.setInterval(() => {
      if (busyRef.current) return;
      const next = lastPayloadRef.current ?? baselineRef.current;
      if (!next || Object.keys(next).length === 0) return;
      setKeepFreshCount(count => count + 1);
      void runInjection([{ payload: next, label: '保持新鲜：重放最近一次演示观测' }], { reset: false });
    }, KEEP_FRESH_INTERVAL_MS);
  };

  const stopKeepFresh = () => {
    if (timerRef.current !== null) window.clearInterval(timerRef.current);
    timerRef.current = null;
    setKeepFresh(false);
    setKeepFreshCount(0);
  };

  const clearObservations = async () => {
    if (busyRef.current) return;
    stopKeepFresh();
    busyRef.current = true;
    setBusy(true);
    setError(null);
    try {
      await safetyApi.resetObservations();
      const nextStatus = await safetyApi.status();
      const actual = actualOf(nextStatus);
      setResult({ state: actual.state, routes: actual.routes });
      setPresetOutcome(null);
      lastPayloadRef.current = null;
      setMessage('✔ 已清空观测历史：系统回到 DEGRADED（无观测），铺底后可恢复常态。');
      try {
        await Promise.resolve(onDone?.());
      } catch {
        // 父级刷新失败不应被误报成清除失败；下一次轮询仍会重新读取后端状态。
      }
    } catch (cause) {
      setError(errorMessageOf(cause));
      setResult(null);
      setPresetOutcome(null);
      setMessage('');
    } finally {
      busyRef.current = false;
      setBusy(false);
    }
  };

  return (
    <div className="demo-inject">
      <button
        type="button"
        className="demo-inject-toggle"
        aria-expanded={open}
        onClick={() => setOpen(current => !current)}
      >
        {open ? '注入演示数据 ▴' : '注入演示数据 ▾'}
      </button>

      {open ? (
        <section className="demo-inject-panel" aria-label="注入演示数据（密度驱动路线测试）">
          <header>
            <strong>注入演示数据（密度驱动路线测试）</strong>
            <button
              type="button"
              className="demo-inject-close"
              aria-label="收起演示注入面板"
              onClick={() => setOpen(false)}
            >
              ×
            </button>
          </header>

          {activeIncidents.length > 0 ? (
            <p className="demo-inject-incident-alert" role="alert">
              ⚠ 检测到 {activeIncidents.length} 条活跃事件（{activeIncidents.join('、')}），会影响四态判定与路线显示。
              点击「按此档注入」会自动清除（仅用于演示复位）。
            </p>
          ) : null}

          <div className="demo-preset-group" role="group" aria-label="压力梯度">
            <span className="demo-preset-group-title">压力梯度（A 常态 → E 过载）</span>
            <div className="demo-preset-grid">
              {DEMO_PRESETS.map(preset => {
                const selected = preset.id === selectedPreset?.id;
                return (
                  <button
                    key={preset.id}
                    type="button"
                    className="demo-preset-block"
                    aria-pressed={selected}
                    data-level={preset.level}
                    data-selected={selected ? 'true' : 'false'}
                    disabled={busy}
                    onClick={() => choosePreset(preset.id)}
                  >
                    <span className="demo-preset-label">
                      {preset.label}
                      {preset.id === 'C_high' ? <span className="demo-preset-key">主线</span> : null}
                    </span>
                    <span className="demo-preset-bar" aria-hidden="true">
                      {PRESET_STEPS.map(step => <i key={step} data-on={step <= preset.level ? 'true' : 'false'} />)}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>

          {selectedPreset ? (
            <div className="demo-preset-detail">
              <p className="demo-preset-desc">{selectedPreset.description}</p>
              <p className="demo-preset-expected" data-testid="demo-preset-expected">
                {expectedText(selectedPreset)}
              </p>
            </div>
          ) : null}

          <div className="demo-inject-actions demo-inject-actions-main">
            <button type="button" onClick={() => void applyPreset(selectedPreset)} disabled={busy || !hasBaseline || !selectedPreset}>
              按此档注入
            </button>
            <button type="button" onClick={() => void restoreBaseline()} disabled={busy || !hasBaseline}>
              恢复基线（A 档）
            </button>
            <button
              type="button"
              onClick={() => void clearObservations()}
              disabled={busy}
              title="清空观测历史，消除不同 provider 的冲突；系统会回到 DEGRADED，铺底后恢复。"
              aria-describedby="demo-inject-clear-note"
            >
              清除全部观测
            </button>
          </div>
          <p id="demo-inject-clear-note" className="demo-inject-clear-note">
            清除只清空观测历史（不清事件）并重算；无观测时显示 DEGRADED 属正常，铺底后恢复常态。
          </p>

          <div className="demo-inject-custom">
            <span className="demo-inject-custom-title">自定义加压（在 A 档基础上）</span>
            <div className="demo-inject-fields">
              <label>
                <span>目标区域</span>
                <select
                  aria-label="目标区域"
                  value={regionId}
                  onChange={event => chooseRegion(event.target.value)}
                  disabled={busy || candidates.length === 0}
                >
                  {candidates.length === 0 ? <option value="">暂无可注入区域</option> : null}
                  {candidates.map(region => (
                    <option key={region.id} value={region.id}>
                      {region.name} · 容量 {region.holding_capacity_persons.toLocaleString('zh-CN')} 人
                    </option>
                  ))}
                </select>
              </label>

              <label>
                <span>目标占用率</span>
                <select
                  aria-label="目标占用率"
                  value={rate}
                  onChange={event => chooseRate(Number(event.target.value))}
                  disabled={busy}
                >
                  {RATES.map(value => <option key={value} value={value}>{value}%</option>)}
                </select>
              </label>
            </div>
            <div className="demo-inject-actions">
              <button type="button" onClick={() => void applyPressure()} disabled={busy || !hasBaseline || !selectedRegion}>
                应用自定义
              </button>
              <small>
                自定义：{selectedRegion && targetCount !== null
                  ? `${selectedRegion.id} → ${targetCount.toLocaleString('zh-CN')} 人（${rate}% 容量）`
                  : '请选择目标区域'}
              </small>
            </div>
          </div>

          <div className="demo-inject-steps">
            <p>① 清除残留事件：调用 /incidents/clear，已确认事件会关闭出口并改变四态</p>
            <p>② 清空历史：调用 /observations/reset，消除不同 provider 的冲突</p>
            <p>
              {hasBaseline
                ? `③ 铺底：${baselineCount} 个区域按 simulation_baseline 注入`
                : '③ 铺底：场景未提供 simulation_baseline，无法铺底'}
            </p>
            <p>
              {selectedPreset
                ? selectedPreset.surges.length > 0
                  ? `④ 加压：${selectedPreset.surges.length} 个区域 → ${Math.round(selectedPreset.surges[0].ratio * 100)}% 容量`
                  : '④ 加压：无（仅铺底）'
                : '④ 加压：请选择梯度档位'}
            </p>
            <p>⑤ 结果：四态 {result?.state ?? '—'} · 路线 {result ? result.routes : '—'} 条</p>
            {selectedPreset ? (
              <p>⑥ {expectedText(selectedPreset)}</p>
            ) : null}
          </div>

          {presetOutcome ? (
            <section className="demo-inject-result" data-match={presetOutcome.matches ? 'true' : 'false'} aria-label="档位实测结果">
              <header>
                <strong>{presetOutcome.preset.label} · 实测结果</strong>
                <span>{presetOutcome.matches ? '与预期一致' : '与预期不同'}</span>
              </header>
              <dl className="demo-inject-compare">
                <div data-match={presetOutcome.stateMatches ? 'true' : 'false'}>
                  <dt>四态</dt>
                  <dd>{STATE_TEXT[presetOutcome.actual.state] ?? presetOutcome.actual.state}</dd>
                  <dd>预期 {STATE_TEXT[presetOutcome.preset.expected.state] ?? presetOutcome.preset.expected.state}</dd>
                  <dd className="demo-inject-compare-flag" aria-label={presetOutcome.stateMatches ? '符合预期' : '与预期不符'}>
                    {presetOutcome.stateMatches ? '✓' : '⚠'}
                  </dd>
                </div>
                <div data-match={presetOutcome.personsMatch ? 'true' : 'false'}>
                  <dt>人数</dt>
                  <dd>{formatCount(presetOutcome.actual.persons)}</dd>
                  <dd>预期 约 {presetOutcome.preset.expected.approxPersons.toLocaleString('zh-CN')}</dd>
                  <dd className="demo-inject-compare-flag" aria-label={presetOutcome.personsMatch ? '符合预期' : '与预期不符'}>
                    {presetOutcome.personsMatch ? '✓' : '⚠'}
                  </dd>
                </div>
                <div data-match={presetOutcome.routesMatch ? 'true' : 'false'}>
                  <dt>路线</dt>
                  <dd>
                    {presetOutcome.actualRoutes} 条
                    {presetOutcome.preset.expected.routeDisplay === 'candidate' ? '（候选，未发布）' : ''}
                  </dd>
                  <dd>预期 {presetOutcome.preset.expected.approxRoutes} 条</dd>
                  <dd className="demo-inject-compare-flag" aria-label={presetOutcome.routesMatch ? '符合预期' : '与预期不符'}>
                    {presetOutcome.routesMatch ? '✓' : '⚠'}
                  </dd>
                </div>
                <div data-match={presetOutcome.validationMatches ? 'true' : 'false'}>
                  <dt>校验</dt>
                  <dd>{validationText(presetOutcome.actual)}</dd>
                  <dd>预期 {presetOutcome.preset.expected.validationPass ? '通过' : '未通过'}</dd>
                  <dd className="demo-inject-compare-flag" aria-label={presetOutcome.validationMatches ? '符合预期' : '与预期不符'}>
                    {presetOutcome.validationMatches ? '✓' : '⚠'}
                  </dd>
                </div>
              </dl>
              {!presetOutcome.matches ? (
                <p className="demo-inject-result-warning">⚠ 与预期不同（可能因观测过期或区域 ID 不匹配）</p>
              ) : null}
            </section>
          ) : null}

          {busy ? <p className="demo-inject-busy" role="status">正在写入演示观测并重算…</p> : null}
          {message ? <p className="demo-inject-message" role="status">{message}</p> : null}
          {error ? (
            <p className="demo-inject-error" role="alert">
              {error}
              {isLoginRelatedError(error) ? (
                <a className="demo-inject-login-link" href="/login">前往登录 →</a>
              ) : null}
            </p>
          ) : null}

          <p className="demo-inject-warning">
            ⚠ 观测有效期 {maxAge ?? '—'} 秒，超时自动回到「感知降级」。
            需要长时间演示请点「保持新鲜（每 45 秒重放）」。
          </p>

          <div className="demo-inject-keep">
            <button type="button" onClick={startKeepFresh} disabled={busy || keepFresh || !hasBaseline}>
              保持新鲜
            </button>
            <button type="button" onClick={stopKeepFresh} disabled={!keepFresh}>
              停止
            </button>
            <span data-running={keepFresh ? 'true' : 'false'}>
              {keepFresh
                ? `当前状态：运行中 · 每 45 秒重放 · 已重放 ${keepFreshCount} 次`
                : '当前状态：未启用'}
            </span>
          </div>

          <p className="demo-inject-note">
            演示观测 source=simulation，不构成现场测量结果。保持新鲜只重放最近一次成功注入
            （含加压值），既不清事件也不清观测，不会伪造视频接入或航次。
          </p>
        </section>
      ) : null}
    </div>
  );
}