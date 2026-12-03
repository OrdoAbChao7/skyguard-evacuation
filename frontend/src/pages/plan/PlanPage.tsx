import { useEffect, useRef, useState } from 'react';
import TopBar from '../../components/TopBar';
import NetworkMap from '../command-center/components/NetworkMap';
import { MAP_MIN_ZOOM, deriveZoneAlert, mapViewportBounds, resolveRouteDisplayMode } from '../command-center/commandCenterUtils';
import MapLegend, { MapModeBadge } from '../command-center/components/MapLegend';
import MapLineAnnotations from '../command-center/components/MapLineAnnotations';
import ZoneAlertOverlay from '../command-center/components/ZoneAlertOverlay';
import safetyApi, { type PlanSimulationResult, type SafetyScenarioSummary, type SafetyStatus } from '../../services/safetyApi';
import mvpApi, { type MultiRegionAnalysis } from '../../services/mvpApi';
import { exitGroups, exitsForGroup } from '../../constants/exitGroups';
import {
  applyMeasures,
  buildSafetySuggestions,
  hasMeasures,
  mergeMeasures,
  type SafetySuggestion,
  type ScenarioMeasures,
} from './planAdvice';
import ScenarioMatrix, { type MatrixCell } from './PlanMatrix';
import { matrixScenarios } from './planScenarios';
import './PlanPage.css';
import '../command-center/CommandCenterPage.css';

const priorityRules = [
  ['P0', '数据可信度不足', 'DEGRADED', '拒绝', true], ['P0', '容量未知或通道不可用', '硬约束', '拒绝', true],
  ['P0', '独立校验存在硬违规', 'REJECT', '拒绝', true], ['P1', '已确认事件影响当前路线', 'REROUTE', '重规划', false],
  ['P1', '出口状态或容量变化', '约束更新', '重规划', false], ['P1', '观测超过有效期', 'DEGRADED', '降级', false],
  ['P2', '区域密度达到关注阈值', '风险告警', '人工复核', false], ['P2', '预测区间不可靠', '证据门禁', '不用于决策', false],
  ['P3', '无变化且校验通过', 'NORMAL', '保持当前方案', false],
] as const;

const DEFAULT_HORIZON_MINUTES = 20;
const DEFAULT_ESTIMATED_PERSONS = '30000';

/** 情景来源：矩阵固定 8 行 + 左侧可勾选闸口 / 区域（默认折叠）。 */
const SCENARIO_SOURCE_TEXT = '8 个固定情景（见下方矩阵）+ 左侧可勾选';

/** 「生成预案」执行反馈：ok / warn（REJECT 或未勾选）/ error（请求失败）。 */
type RunFeedback = { state: 'ok' | 'warn' | 'error'; message: string };

function errorMessage(cause: unknown): string {
  const value = cause as { response?: { data?: { error?: { message?: string; detail?: string } } }; message?: string };
  return value.response?.data?.error?.detail ?? value.response?.data?.error?.message ?? value.message ?? '未知错误';
}

async function runWithLimit<T>(tasks: Array<() => Promise<T>>, limit: number): Promise<Array<T | Error>> {
  const output: Array<T | Error> = new Array(tasks.length);
  let cursor = 0;
  const worker = async () => {
    while (cursor < tasks.length) {
      const index = cursor++;
      try { output[index] = await tasks[index](); }
      catch (cause) { output[index] = cause instanceof Error ? cause : new Error(errorMessage(cause)); }
    }
  };
  await Promise.all(Array.from({ length: Math.min(limit, tasks.length) }, worker));
  return output;
}

function formatCapacity(value: number): string {
  return Math.round(value).toLocaleString('zh-CN');
}

/** 勾选情景名称（仅用于请求标签，不含未验证结论）。 */
function buildScenarioName(disabledExits: string[], closedRegions: string[]): string {
  const parts: string[] = [];
  if (disabledExits.length) parts.push(`闸口失效 ${disabledExits.length} 个`);
  if (closedRegions.length) parts.push(`区域封控 ${closedRegions.length} 个`);
  return parts.length ? `手工勾选：${parts.join(' · ')}` : '全部正常（当前基线）';
}

/** 仅按 open 出口的 capacity_per_min 求和；未知容量按 0 处理，不做推断。 */
function openExitCapacityPerMinute(
  exits: SafetyScenarioSummary['exits'],
  disabled: string[] = [],
): number {
  const disabledSet = new Set(disabled);
  return exits
    .filter(exit => exit.status === 'open' && !disabledSet.has(exit.id))
    .reduce((sum, exit) => sum + (exit.capacity_per_min ?? 0), 0);
}

function PriorityTable() {
  const [open, setOpen] = useState(false);
  const summary = 'DEGRADED（数据可信度不足）> REJECT（容量不可满足）> REROUTE（事件重构）> NORMAL';
  return (
    <section className="plan-panel plan-priority">
      <button
        type="button"
        className="plan-priority-toggle"
        aria-expanded={open}
        onClick={() => setOpen(value => !value)}
      >
        <span>决策优先级</span>
        <strong>{summary}</strong>
        <i>{open ? '收起 ▾' : '展开完整规则表 ▾'}</i>
      </button>
      {open ? (
        <>
          <div className="plan-rules-wrap">
            <table className="plan-rules">
              <thead><tr><th>级别</th><th>触发条件</th><th>状态 / 判断</th><th>处理</th></tr></thead>
              <tbody>
                {priorityRules.map(([level, condition, state, action, reject]) => (
                  <tr key={condition} data-reject={reject}>
                    <td>{level}</td><td>{condition}</td><td>{state}</td><td>{action}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="plan-footnote">未知数据不可用；规划结果须经独立校验器校验，页面不自行认证方案。</p>
        </>
      ) : null}
    </section>
  );
}

export default function PlanPage() {
  const [scenario, setScenario] = useState<SafetyScenarioSummary | null>(null);
  const [status, setStatus] = useState<SafetyStatus | null>(null);
  const [matrixCells, setMatrixCells] = useState<MatrixCell[]>([]);
  const [multiRegion, setMultiRegion] = useState<MultiRegionAnalysis | null>(null);
  const [estimatedPersons, setEstimatedPersons] = useState(DEFAULT_ESTIMATED_PERSONS);
  const [horizon, setHorizon] = useState(DEFAULT_HORIZON_MINUTES);
  const [matrixRunning, setMatrixRunning] = useState(false);
  const [matrixMeasures, setMatrixMeasures] = useState<Record<number, ScenarioMeasures>>({});
  const [expandedAdvice, setExpandedAdvice] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  // 闸口失效 / 局部区域封控勾选：默认全部收起；勾选变化 500ms 防抖自动重算（不覆盖按钮反馈），
  // 「生成预案」按钮给出四态 / 方案 / 路线数 / 耗时反馈。
  const [selectedExits, setSelectedExits] = useState<string[]>([]);
  const [selectedRegions, setSelectedRegions] = useState<string[]>([]);
  const [expanded, setExpanded] = useState<'gate' | 'region' | null>(null);
  const [simulation, setSimulation] = useState<PlanSimulationResult | null>(null);
  const [simulationRunning, setSimulationRunning] = useState(false);
  const [simulationError, setSimulationError] = useState('');
  const [busy, setBusy] = useState(false);
  const [runFeedback, setRunFeedback] = useState<RunFeedback | null>(null);
  const simulationSeq = useRef(0);
  const [mapZoom, setMapZoom] = useState(MAP_MIN_ZOOM);
  const [mapCenter, setMapCenter] = useState<{ x: number; y: number } | null>(null);
  const [selectedRegion, setSelectedRegion] = useState<string | null>(null);
  const layers = { landmarks: true, regions: true, risks: true, corridors: true, validated: true, candidate: true, incidents: true };

  const estimatedPersonsValue = Number(estimatedPersons);
  const estimatedPersonsValid = Number.isInteger(estimatedPersonsValue) && estimatedPersonsValue > 0 && estimatedPersonsValue <= 10_000_000;

  const lastMatrixRunKey = useRef(`${DEFAULT_ESTIMATED_PERSONS}|${DEFAULT_HORIZON_MINUTES}`);
  const matrixMeasuresRef = useRef(matrixMeasures);
  matrixMeasuresRef.current = matrixMeasures;
  const latestPersonsRef = useRef(estimatedPersons);
  latestPersonsRef.current = estimatedPersons;
  const latestHorizonRef = useRef(horizon);
  latestHorizonRef.current = horizon;
  const matrixRunSeq = useRef(0);

  const simulateScenario = (
    index: number,
    overrides: Record<number, ScenarioMeasures>,
    persons: number,
    horizonMinutes: number,
  ) => {
    const scenarioDef = matrixScenarios[index];
    const params = applyMeasures(scenarioDef, overrides[index] ?? {});
    const effectiveHorizon = params.horizon_minutes ?? horizonMinutes;
    return safetyApi.simulatePlan({
      disabled_exits: params.disabled_exits,
      opened_exits: params.opened_exits,
      closed_regions: params.closed_regions,
      horizon_minutes: effectiveHorizon,
      estimated_persons: persons,
      scenario_name: scenarioDef.name,
      corridor_capacity_multiplier: params.corridor_capacity_multiplier,
    });
  };


  const runMatrix = async (
    overrides: Record<number, ScenarioMeasures>,
    only: number[] | undefined,
    persons: number,
    horizonMinutes: number,
  ) => {
    if (!Number.isInteger(persons) || persons <= 0 || persons > 10_000_000) {
      setError('预计人数必须是 1–10,000,000 之间的正整数，矩阵未运行。');
      return;
    }
    const targets = only ?? matrixScenarios.map((_, index) => index);
    const seq = ++matrixRunSeq.current;
    lastMatrixRunKey.current = `${persons}|${horizonMinutes}`;
    setMatrixRunning(true);
    if (!only) setMatrixCells([]);
    try {
      const values = await runWithLimit(
        targets.map(index => () => simulateScenario(index, overrides, persons, horizonMinutes)),
        3,
      );
      setMatrixCells(previous => {
        // 新一轮求解已开始：丢弃旧响应，避免慢请求覆盖新参数的结果。
        if (seq !== matrixRunSeq.current) return previous;
        const next: MatrixCell[] = only
          ? [...previous]
          : matrixScenarios.map(() => ({ result: null, error: null }));
        targets.forEach((index, position) => {
          const value = values[position];
          next[index] = value instanceof Error
            ? { result: null, error: value.message }
            : { result: value, error: null };
        });
        return next;
      });
    } finally {
      if (seq === matrixRunSeq.current) setMatrixRunning(false);
    }
  };

  useEffect(() => {
    Promise.all([safetyApi.scenario(), safetyApi.status(), mvpApi.multiRegion()])
      .then(([nextScenario, nextStatus, analysis]) => {
        setScenario(nextScenario);
        setStatus(nextStatus);
        setMultiRegion(analysis);
        setError('');
        const initialPersons = Number(latestPersonsRef.current);
        const initialHorizon = latestHorizonRef.current;
        void runMatrix(matrixMeasuresRef.current, undefined, initialPersons, initialHorizon);
      })
      .catch(cause => setError(errorMessage(cause)))
      .finally(() => setLoading(false));
  }, []);

  // 人数/时限变化后自动重算矩阵；500ms debounce 避免边输入边发请求。
  // 首屏由上面的 Promise.all 负责，lastMatrixRunKey 防止重复运行同一组参数。
  useEffect(() => {
    if (loading || !estimatedPersonsValid) return;
    const key = `${estimatedPersons}|${horizon}`;
    if (key === lastMatrixRunKey.current) return;
    const timer = window.setTimeout(() => {
      if (key === lastMatrixRunKey.current) return;
      void runMatrix(matrixMeasuresRef.current, undefined, estimatedPersonsValue, horizon);
    }, 500);
    return () => window.clearTimeout(timer);
  }, [estimatedPersons, horizon, loading, estimatedPersonsValid]);

  /**
   * 勾选闸口 / 区域后 500ms 自动重算一次「勾选情景」（保留，省掉每次点按钮）。
   * 自动重算只更新 `simulation`（地图数据），不碰 `runFeedback`，避免按钮反馈被冲掉。
   * 未勾选任何项时清空结果，地图回落到矩阵第一行（全部正常）。
   * 请求只是只读推演（POST /plan/simulate），不写运行状态、不发布方案。
   */
  useEffect(() => {
    if (loading || !estimatedPersonsValid) {
      setSimulation(null);
      setSimulationRunning(false);
      return;
    }
    if (!selectedExits.length && !selectedRegions.length) {
      setSimulation(null);
      setSimulationError('');
      setSimulationRunning(false);
      return;
    }
    const seq = ++simulationSeq.current;
    setSimulationRunning(true);
    const timer = window.setTimeout(() => {
      safetyApi.simulatePlan({
        disabled_exits: selectedExits,
        closed_regions: selectedRegions,
        horizon_minutes: horizon,
        estimated_persons: estimatedPersonsValue,
        scenario_name: buildScenarioName(selectedExits, selectedRegions),
      })
        .then(result => {
          if (seq !== simulationSeq.current) return;
          setSimulation(result);
          setSimulationError('');
        })
        .catch((cause: unknown) => {
          if (seq !== simulationSeq.current) return;
          setSimulation(null);
          setSimulationError(errorMessage(cause));
        })
        .finally(() => {
          if (seq === simulationSeq.current) setSimulationRunning(false);
        });
    }, 500);
    return () => window.clearTimeout(timer);
  }, [selectedExits, selectedRegions, horizon, estimatedPersonsValue, estimatedPersonsValid, loading]);

  /**
   * 「生成预案」显式按钮：与自动重算走同一个只读接口，但把结果写进 `runFeedback`
   * （四态 / 方案分配 / 路线数 / 求解耗时），让用户看到「点了有反应」。
   * 权限边界不变：仍是只读推演，不发布方案、不写运行状态。
   */
  const runSelected = async () => {
    if (!estimatedPersonsValid) return;
    if (!selectedExits.length && !selectedRegions.length) {
      setRunFeedback({ state: 'warn', message: '未勾选任何闸口或区域；请先在左侧勾选，或直接查看下方矩阵的固定情景。' });
      return;
    }
    setBusy(true);
    setRunFeedback(null);
    try {
      const result = await safetyApi.simulatePlan({
        disabled_exits: selectedExits,
        closed_regions: selectedRegions,
        horizon_minutes: horizon,
        estimated_persons: estimatedPersonsValue,
        scenario_name: buildScenarioName(selectedExits, selectedRegions),
      });
      setSimulation(result);
      setSimulationError('');
      const plan = result.plan;
      setRunFeedback({
        state: result.state.state === 'REJECT' ? 'warn' : 'ok',
        message: `已生成：四态 ${result.state.state} · 方案 ${plan ? `${plan.evacuated_persons}/${plan.total_persons}` : '无'} · 路线 ${plan?.routes.length ?? 0} 条 · 耗时 ${result.solve_ms} 毫秒`,
      });
    } catch (cause) {
      setRunFeedback({ state: 'error', message: `推演失败：${errorMessage(cause)}` });
    } finally {
      setBusy(false);
    }
  };

  /** 应用一条本地措施：只重算该情景，保留其他情景结果。 */
  const applyMeasure = (index: number, measure: ScenarioMeasures) => {
    if (!estimatedPersonsValid || !hasMeasures(measure)) return;
    const next = {
      ...matrixMeasuresRef.current,
      [index]: mergeMeasures(matrixMeasuresRef.current[index] ?? {}, measure),
    };
    matrixMeasuresRef.current = next;
    setMatrixMeasures(next);
    void runMatrix(next, [index], estimatedPersonsValue, horizon);
  };

  /** 应用单条固定规则建议。 */
  const applySuggestion = (index: number, suggestion: SafetySuggestion) => {
    if (!suggestion.applicable) return;
    applyMeasure(index, suggestion.measure);
  };

  /** 应用当前所有可应用建议，并重算全部情景。 */
  const applyAllSuggestions = () => {
    const next: Record<number, ScenarioMeasures> = { ...matrixMeasures };
    let changed = false;
    matrixScenarios.forEach((params, index) => {
      const suggestions = buildSafetySuggestions({
        result: matrixCells[index]?.result ?? null,
        scenario,
        params,
        measures: next[index] ?? {},
        horizonMinutes: horizon,
      });
      for (const suggestion of suggestions) {
        if (!suggestion.applicable) continue;
        next[index] = mergeMeasures(next[index] ?? {}, suggestion.measure);
        changed = true;
      }
    });
    if (!changed) return;
    matrixMeasuresRef.current = next;
    setMatrixMeasures(next);
    void runMatrix(next, undefined, estimatedPersonsValue, horizon);
  };

  const toggleAdvice = (index: number) => {
    setExpandedAdvice(current => current === index ? null : index);
  };

  /** 勾选 / 取消一个 ID（出口或区域）。 */
  const toggle = (values: string[], value: string, update: (next: string[]) => void) => {
    update(values.includes(value) ? values.filter(item => item !== value) : [...values, value]);
  };


  const exits = scenario?.exits ?? [];
  const regions = scenario?.regions ?? [];
  const openExits = exits.filter(exit => exit.status === 'open');
  /** 参数面板右上角的勾选摘要：未勾选时显式写「未勾选任何情景」。 */
  const selectionSummary = !selectedExits.length && !selectedRegions.length
    ? '未勾选任何情景'
    : [
      selectedExits.length ? `已勾选 ${selectedExits.length} 个闸口` : '',
      selectedRegions.length ? `${selectedRegions.length} 个区域` : '',
    ].filter(Boolean).join(' · ');
  const capacityEstimate = openExitCapacityPerMinute(exits) * horizon;
  const capacityThreshold = capacityEstimate > 0
    ? Math.min(10_000_000, Math.round(capacityEstimate / 1000) * 1000 + 10_000)
    : 100_000;
  const doubledCapacity = capacityEstimate > 0
    ? Math.min(10_000_000, Math.round(capacityEstimate * 2))
    : 200_000;

  /**
   * 地图数据源：
   * - 未勾选任何闸口 / 区域 → 矩阵第一行「全部正常（当前基线）」；
   * - 已勾选 → 勾选情景的只读推演结果（500ms debounce 自动触发）。
   * 勾选情景的重算中 / 失败时回落到基线行，并在面板里显式标注。
   */
  const baselineResult = matrixCells[0]?.result ?? null;
  const baselinePlan = baselineResult?.plan ?? null;
  const selectionActive = selectedExits.length > 0 || selectedRegions.length > 0;
  const mapSource: 'selection' | 'baseline' = selectionActive && simulation ? 'selection' : 'baseline';
  const mapResult = mapSource === 'selection' ? simulation : baselineResult;
  const mapStatus = status && mapResult
    ? {
      ...status,
      state: mapResult.state,
      plan: mapResult.state.publishable ? mapResult.plan : null,
      candidate_plan: mapResult.state.publishable ? null : mapResult.plan,
      validation: mapResult.validation,
    }
    : null;
  const mapDisplayMode = resolveRouteDisplayMode(mapStatus, true);
  // 地图按「原因」染色：容量告急 / 快满 / 密度超阈；结构性风险不染色。
  const planMapRegions = status?.regions ?? [];
  const zoneAlerts = deriveZoneAlert(planMapRegions, status?.observations ?? [], status?.risks ?? []);
  const mapBounds = mapViewportBounds(planMapRegions);
  const mapRouteCount = mapDisplayMode === 'validated'
    ? mapStatus?.plan?.routes.length ?? 0
    : mapDisplayMode === 'candidate'
      ? mapStatus?.candidate_plan?.routes.length ?? 0
      : 0;
  const counts = matrixCells.reduce((acc, cell) => {
    if (cell.result?.state.state === 'REJECT') acc.rejected++;
    else if (cell.result?.state.state === 'DEGRADED') acc.degraded++;
    else if (cell.result) acc.feasible++;
    return acc;
  }, { feasible: 0, degraded: 0, rejected: 0 });
  const notFound = baselineResult?.exclusions.filter(item => item.reason === 'not_found') ?? [];
  const totalMs = matrixCells.reduce((sum, cell) => sum + (cell.result?.solve_ms ?? 0), 0);
  const stateText = baselineResult?.state.state ?? status?.state.state ?? 'unknown';

  return (
    <div className="plan-page">
      <TopBar />
      <main className="plan-content">
        <header className="plan-heading">
          <div>
            <span>P1 · 预案工作台</span>
            <h1>预案推演</h1>
            <p>{scenario?.name ?? '正在读取场景配置'} · 只读推演，不发布方案</p>
          </div>
          <strong data-state={stateText}>{baselineResult?.state.state ?? status?.state.state ?? '数据未就绪'}</strong>
        </header>
        <details className="plan-readonly-note">
          <summary>只读推演：不会改变现场状态</summary>
          <p>本页所有请求都发往 POST /api/v1/safety/plan/simulate，后端在克隆场景上求解，不写入观测库、不改变约束版本、不发布方案。推演结论不构成审批依据。</p>
        </details>
        {error ? <p className="plan-error" role="alert">读取或求解失败：{error}</p> : null}
        <div className="plan-columns">
          <section className="plan-panel plan-inputs">
            <header>
              <div><span>输入</span><h2>活动参数</h2></div>
              <small>
                {estimatedPersonsValid ? `预计 ${estimatedPersonsValue.toLocaleString('zh-CN')} 人 · ${horizon} 分钟` : `预计人数待输入 · ${horizon} 分钟`}
                {' · '}{selectionSummary}
              </small>
            </header>
            <div className="plan-field-row">
              <label className="plan-field">预计人数（必填）
                <span className="plan-field-with-echo">
                  <input
                    type="number"
                    min="1"
                    max="10000000"
                    step="1"
                    required
                    value={estimatedPersons}
                    aria-invalid={!estimatedPersonsValid}
                    onChange={event => setEstimatedPersons(event.target.value)}
                  />
                  <span className="plan-field-echo" data-valid={estimatedPersonsValid} aria-live="polite">
                    {estimatedPersonsValid ? `→ 按 ${estimatedPersonsValue.toLocaleString('zh-CN')} 人推演` : '请输入正整数'}
                  </span>
                </span>
              </label>
              <label className="plan-field">推演时限（分钟）
                <input
                  type="number"
                  min="1"
                  max="360"
                  step="1"
                  value={horizon}
                  onChange={event => setHorizon(Math.max(1, Math.min(360, Number(event.target.value) || 1)))}
                />
              </label>
            </div>
            <p className="plan-field-static"><span>情景名称</span><b>{SCENARIO_SOURCE_TEXT}</b></p>
            <p className="plan-data-note">
              {estimatedPersonsValid
                ? `预计 ${estimatedPersonsValue.toLocaleString('zh-CN')} 人按各区域在留容量比例分摊；推演时限 ${horizon} 分钟参与求解。`
                : '预计人数必须是 1–10,000,000 之间的正整数。'} 所有数值只用于只读推演。
            </p>

            {/* 闸口失效：默认折叠；勾选后 500ms 自动重算地图方案，也可点下方「生成预案」显式推演。 */}
            <section className="plan-scenario">
              <label className="plan-check">
                <input type="checkbox" checked={selectedExits.length > 0} readOnly />
                <span><b>闸口失效</b><small>选择具体出口，状态点来自当前场景</small></span>
              </label>
              <button
                className="plan-expand"
                type="button"
                aria-expanded={expanded === 'gate'}
                onClick={() => setExpanded(expanded === 'gate' ? null : 'gate')}
              >
                已选 {selectedExits.length} 个 · {expanded === 'gate' ? '收起' : '展开'}
              </button>
              {expanded === 'gate' ? (
                <div className="plan-options">
                  <div className="plan-shortcuts">
                    {exitGroups.map(group => (
                      <button
                        type="button"
                        key={group.id}
                        onClick={() => setSelectedExits([...new Set([
                          ...selectedExits,
                          ...exitsForGroup(group.id, exits.map(exit => exit.id)),
                        ])])}
                      >
                        {group.name}
                      </button>
                    ))}
                  </div>
                  <div className="plan-option-grid">
                    {exits.map(exit => (
                      <label className="plan-option" key={exit.id}>
                        <input
                          type="checkbox"
                          checked={selectedExits.includes(exit.id)}
                          onChange={() => toggle(selectedExits, exit.id, setSelectedExits)}
                        />
                        <span>{exit.name}<small>{exit.id}</small></span>
                        <i data-gate-state={exit.status}>{exit.status}</i>
                      </label>
                    ))}
                  </div>
                  <div className="plan-shortcuts">
                    <button type="button" onClick={() => setSelectedExits(exits.map(exit => exit.id))}>全选</button>
                    <button type="button" onClick={() => setSelectedExits([])}>清空</button>
                  </div>
                </div>
              ) : null}
            </section>

            {/* 局部区域封控：默认折叠，只禁用所选区域，不修改场景文件。 */}
            <section className="plan-scenario">
              <label className="plan-check">
                <input type="checkbox" checked={selectedRegions.length > 0} readOnly />
                <span><b>局部区域封控</b><small>只禁用选择区域，不修改原场景</small></span>
              </label>
              <button
                className="plan-expand"
                type="button"
                aria-expanded={expanded === 'region'}
                onClick={() => setExpanded(expanded === 'region' ? null : 'region')}
              >
                已选 {selectedRegions.length} 个 · {expanded === 'region' ? '收起' : '展开'}
              </button>
              {expanded === 'region' ? (
                <div className="plan-option-grid plan-region-options">
                  {regions.map(region => (
                    <label className="plan-option" key={region.id}>
                      <input
                        type="checkbox"
                        checked={selectedRegions.includes(region.id)}
                        onChange={() => toggle(selectedRegions, region.id, setSelectedRegions)}
                      />
                      <span>{region.name}<small>{region.id}</small></span>
                    </label>
                  ))}
                </div>
              ) : null}
            </section>

            {/* 显式「生成预案」：保留 500ms 自动重算，同时给按钮 + 四态 / 路线数 / 耗时反馈。 */}
            <section className="plan-run-bar">
              <button
                type="button"
                className="plan-run"
                disabled={busy || loading || !status || !estimatedPersonsValid}
                onClick={() => void runSelected()}
              >
                {busy ? '正在推演…' : '生成预案'}
              </button>
              {runFeedback
                ? <small className="plan-run-feedback" data-state={runFeedback.state} aria-live="polite">{runFeedback.message}</small>
                : null}
            </section>

            {/* 勾选状态说明：只读推演，自动重算，也可显式推演；不生成/发布方案。 */}
            <p className="plan-selection-note" data-selection={selectionActive ? 'active' : 'none'}>
              {selectionActive
                ? `${buildScenarioName(selectedExits, selectedRegions)} · 勾选变化后自动重算（500ms 防抖），也可点「生成预案」立即推演并查看结果。`
                : '未勾选闸口 / 区域：地图显示矩阵第一行「全部正常（当前基线）」。'}
              {simulationRunning ? ' 正在重算…' : null}
              {simulationError ? ` 重算失败：${simulationError}` : null}
            </p>
            <section className="plan-capacity-note">
              <strong>容量边界提示</strong>
              {capacityEstimate > 0 ? <>
                <p>当前 {horizon} 分钟时限下，{openExits.length} 个开放出口合计可疏散约 <b>{formatCapacity(capacityEstimate)}</b> 人；输入人数低于该值时不触发「安全拒绝」，这是正确结论，不是漏判。</p>
                <p>出口吞吐是粗算（不含通道瓶颈与逐分钟冲突），不是校验器结论。想看到拒绝？把预计人数调到 <b>{formatCapacity(capacityThreshold)}</b> 人以上，或到下方矩阵查看「某某闸口失效」行。</p>
                <div className="plan-capacity-actions">
                  <button type="button" disabled={loading} onClick={() => setEstimatedPersons(String(capacityThreshold))}>一键设为容量临界值</button>
                  <button type="button" disabled={loading} onClick={() => setEstimatedPersons(String(doubledCapacity))}>一键设为容量 2 倍（必拒绝）</button>
                </div>
              </> : <p>当前没有可用出口容量数据，无法粗算容量边界。</p>}
            </section>
          </section>


          <div className="plan-middle">
            <PriorityTable />
            {mapStatus ? (
              <section className="plan-panel plan-map">
                <header>
                  <div>
                    <span>推演方案</span>
                    <h2>{mapSource === 'selection' ? '勾选情景方案' : '基线方案（全部正常）'}</h2>
                  </div>
                  <MapModeBadge mode={mapDisplayMode} routeCount={mapRouteCount} />
                </header>
                <p className="plan-map-source" data-source={mapSource}>
                  {mapSource === 'selection'
                    ? `${simulation?.scenario_name ?? buildScenarioName(selectedExits, selectedRegions)} · 只读推演结果，未经审批`
                    : selectionActive
                      ? '勾选情景重算中或失败，暂显示基线行结果'
                      : '未勾选闸口 / 区域，显示矩阵第一行「全部正常」结果'}
                </p>
                <MapLegend state={mapStatus.state.state} mode={mapDisplayMode} routeCount={mapRouteCount} alerts={zoneAlerts} />
                <div className="cc-map-wrap">
                  <NetworkMap
                    map={scenario?.map}
                    status={mapStatus}
                    selectedRegion={selectedRegion}
                    onSelectRegion={setSelectedRegion}
                    allowRoutes
                    zoom={mapZoom}
                    setZoom={setMapZoom}
                    center={mapCenter}
                    setCenter={setMapCenter}
                    showBackdrop={false}
                    layers={layers}
                  />
                  <MapLineAnnotations state={mapStatus.state.state} mode={mapDisplayMode} routeCount={mapRouteCount} />
                  <ZoneAlertOverlay alerts={zoneAlerts} regions={planMapRegions} bounds={mapBounds} zoom={mapZoom} center={mapCenter} />
                </div>
              </section>
            ) : <section className="plan-panel plan-empty">等待矩阵首次运行（全部正常基线行）</section>}
            <ScenarioMatrix
              cells={matrixCells}
              measures={matrixMeasures}
              scenario={scenario}
              estimatedPersons={estimatedPersonsValid ? estimatedPersonsValue : null}
              horizon={horizon}
              openExitCount={openExits.length}
              running={matrixRunning}
              totalMs={totalMs}
              expandedAdvice={expandedAdvice}
              onRun={() => void runMatrix(matrixMeasuresRef.current, undefined, estimatedPersonsValue, horizon)}
              onToggleAdvice={toggleAdvice}
              onApplySuggestion={applySuggestion}
              onApplyMeasure={applyMeasure}
              onApplyAll={applyAllSuggestions}
            />
          </div>
          <aside className="plan-panel plan-conclusion">
            <header>
              <div><span>结果</span><h2>推演结论</h2></div>
              <small>{baselineResult ? `${baselineResult.solve_ms} 毫秒` : '等待矩阵'}</small>
            </header>
            <div className="plan-counts">
              <div data-kind="feasible"><span>可行</span><strong>{counts.feasible}</strong></div>
              <div data-kind="degraded"><span>降级</span><strong>{counts.degraded}</strong></div>
              <div data-kind="rejected"><span>拒绝</span><strong>{counts.rejected}</strong></div>
            </div>
            <section className="plan-result">
              <span>基线行结果</span>
              <strong>{baselineResult?.state.headline ?? '尚未生成预案'}</strong>
              <p>{baselinePlan ? `${baselinePlan.evacuated_persons}/${baselinePlan.total_persons} 人完成分配，未疏散 ${baselinePlan.unresolved_persons} 人` : '暂无后端方案结果'}</p>
              <small>{baselineResult?.validation ? `独立校验：${baselineResult.validation.valid ? '通过' : '未通过'}` : '暂无独立校验结果'}</small>
            </section>
            <section className="plan-findings">
              <h3>命中规则</h3>
              {baselineResult?.validation?.violations.length ? (
                <ul>{baselineResult.validation.violations.map((item, index) => <li key={`${item.code}-${index}`}>{item.code} · {item.message}</li>)}</ul>
              ) : <p className="plan-empty">{baselineResult ? '无校验违规项' : '暂无结果'}</p>}
            </section>
            <section className="plan-findings">
              <h3>关键发现</h3>
              {baselineResult?.state.reasons.length ? (
                <ul>{baselineResult.state.reasons.map((item, index) => <li key={`${item.code}-${index}`}>{item.message}</li>)}</ul>
              ) : <p className="plan-empty">暂无状态原因</p>}
              {notFound.length ? <p>未找到的 ID：{notFound.map(item => item.id).join('、')}</p> : null}
            </section>
            <section className="plan-findings">
              <h3>出口分配</h3>
              {baselinePlan?.exit_totals.length ? (
                <ul>{baselinePlan.exit_totals.map(item => <li key={item.exit_id}>{item.exit_id}：{item.persons} 人</li>)}</ul>
              ) : <p className="plan-empty">暂无出口分配</p>}
            </section>
          </aside>
        </div>
        <section className="plan-research">
          <article>
            <span>多区域调查</span>
            <h2>多区域协同调查</h2>
            {multiRegion?.available ? <>
              <strong>{multiRegion.decision?.recommended_action_id ?? '当前建议停止调查'}</strong>
              <p>覆盖 {multiRegion.decision?.covered_region_count ?? 0} 个区域 · {multiRegion.decision?.stop_reason ?? multiRegion.note ?? '后端未提供说明'}</p>
            </> : <p>{multiRegion?.reason ?? '暂无多区域协同调查结果'}</p>}
          </article>
        </section>
        <p className="plan-limits">已知限制：8 个固定情景由前端定义、矩阵固定展示；左侧闸口 / 区域勾选只作用于地图上的单次只读推演（500ms 防抖自动重算，或点「生成预案」显式推演），不写入场景文件、不生成或发布方案。预计人数按在留容量比例分摊；推演时限与通道容量倍率仅作用于本次只读推演，不代表实测参数或已发布方案。</p>
        <footer className="plan-disclaimer">所有结果来自只读后端推演，不写入当前运行状态，不代表方案已审批或可自动执行。</footer>
      </main>
    </div>
  );
}

