import { Fragment } from 'react';
import type { PlanSimulationResult, SafetyScenarioSummary } from '../../services/safetyApi';
import {
  buildConsolidatedAdvice,
  buildSafetySuggestions,
  describeMeasures,
  MATRIX_ORDER_NOTE,
  matrixSortRank,
  type SafetySuggestion,
  type ScenarioMeasures,
} from './planAdvice';
import { matrixScenarios } from './planScenarios';

export type MatrixCell = { result: PlanSimulationResult | null; error: string | null };

interface ScenarioMatrixProps {
  cells: MatrixCell[];
  measures: Record<number, ScenarioMeasures>;
  scenario: SafetyScenarioSummary | null;
  estimatedPersons: number | null;
  horizon: number;
  openExitCount: number;
  running: boolean;
  totalMs: number;
  expandedAdvice: number | null;
  onRun: () => void;
  onToggleAdvice: (index: number) => void;
  onApplySuggestion: (index: number, suggestion: SafetySuggestion) => void;
  onApplyMeasure: (index: number, measure: ScenarioMeasures) => void;
  onApplyAll: () => void;
}

export default function ScenarioMatrix(props: ScenarioMatrixProps) {
  const { cells, measures, scenario, estimatedPersons, horizon, openExitCount, running, totalMs, expandedAdvice } = props;
  const stateNames: Record<string, string> = { NORMAL: '常态运行', REROUTE: '事件重构', DEGRADED: '感知降级', REJECT: '安全拒绝' };
  // 排序只影响展示顺序；四态判定优先级仍由后端固定为 DEGRADED > REJECT > REROUTE > NORMAL。
  const order = matrixScenarios
    .map((_, index) => index)
    .sort((a, b) => {
      const delta = matrixSortRank(cells[a]?.result ?? null, cells[a]?.error ?? null)
        - matrixSortRank(cells[b]?.result ?? null, cells[b]?.error ?? null);
      return delta !== 0 ? delta : a - b;
    });
  const suggestionsFor = (index: number) => buildSafetySuggestions({
    result: cells[index]?.result ?? null,
    scenario,
    params: matrixScenarios[index],
    measures: measures[index] ?? {},
    horizonMinutes: horizon,
  });
  const measuresFor = (index: number) => describeMeasures(measures[index] ?? {});
  const consolidatedFor = (index: number) => buildConsolidatedAdvice({
    result: cells[index]?.result ?? null,
    scenario,
    params: matrixScenarios[index],
    measures: measures[index] ?? {},
    horizonMinutes: horizon,
  });
  const hasApplicableSuggestions = order.some(index => suggestionsFor(index).some(item => item.applicable));
  const completed = cells.filter(cell => cell.result || cell.error).length;
  const solvedCount = cells.filter(cell => cell.result).length;
  // 本轮后端口径全部来自后端 applied 回显；不根据输入值自行推断。
  const firstApplied = cells.find(cell => cell.result?.applied)?.result?.applied ?? null;

  return (
    <section className="plan-panel plan-matrix">
      <header>
        <div><span>情景矩阵</span><h2>8 个情景 · 对应当前活动参数的后端实时推演</h2><small className="plan-matrix-param">{estimatedPersons === null ? '人数待输入' : `按 ${estimatedPersons.toLocaleString('zh-CN')} 人 · 时限 ${horizon} 分钟推演`}</small></div>
        <button type="button" onClick={props.onRun} disabled={running}>{running ? '求解中…' : '重新运行'}</button>
      </header>
      <p className="plan-matrix-scope">
        本表 {matrixScenarios.length} 行全部基于你当前填写的<strong>预计人数 {estimatedPersons === null ? '待输入' : `${estimatedPersons.toLocaleString('zh-CN')} 人`}、推演时限 {horizon} 分钟</strong>，
        再叠加「关闭某些出口 / 封控某些区域」的假设。只有「全部正常」一行与左侧勾选完全一致；
        其余 {matrixScenarios.length - 1} 行是“如果这些闸口也失效会怎样”的预演，不是你当前已经发生的事故。
      </p>
      <div className="plan-matrix-wrap">
        <table>
          <thead><tr><th>情景</th><th>四态</th><th>方案</th><th>独立校验</th><th>耗时</th><th>建议</th></tr></thead>
          <tbody>
            {order.map(index => {
              const scenarioDef = matrixScenarios[index];
              const cell = cells[index];
              const isRejected = cell?.result?.state.state === 'REJECT';
              const expanded = expandedAdvice === index;
              const suggestions = suggestionsFor(index);
              const consolidated = isRejected ? consolidatedFor(index) : null;
              return (
                <Fragment key={scenarioDef.name}>
                  <tr data-state={cell?.result?.state.state ?? 'PENDING'}>
                    <td>
                      {scenarioDef.name}
                      {measuresFor(index).length ? <small className="plan-cell-measure">已应用：{measuresFor(index).join(' · ')}</small> : null}
                    </td>
                    <td data-state={cell?.result?.state.state}>{stateNames[cell?.result?.state.state ?? ''] ?? '—'}</td>
                    <td>
                      {cell?.result?.plan ? (
                        <span
                          className="plan-cell-plan"
                          title={estimatedPersons !== null && cell.result.plan.total_persons !== estimatedPersons
                            ? `后端按 ${cell.result.plan.total_persons.toLocaleString('zh-CN')} 人求解，与输入 ${estimatedPersons.toLocaleString('zh-CN')} 人不一致`
                            : undefined}
                        >
                          {cell.result.plan.evacuated_persons}/{cell.result.plan.total_persons}
                        </span>
                      ) : '—'}
                      {estimatedPersons !== null && cell?.result?.plan && cell.result.plan.total_persons !== estimatedPersons
                        ? <small className="plan-cell-plan-diff">后端口径 {cell.result.plan.total_persons.toLocaleString('zh-CN')} 人</small>
                        : null}
                    </td>
                    <td>{cell?.result?.validation ? cell.result.validation.valid ? '通过' : `未通过（${cell.result.validation.violations.length}）` : '—'}</td>
                    <td>
                      {cell?.result ? `${cell.result.solve_ms} 毫秒` : '—'}
                      {cell?.error ? <small className="plan-cell-error">⚠ 求解失败：{cell.error}</small> : null}
                    </td>
                    <td className="plan-advice-cell">
                      {isRejected ? (
                        <div className="plan-advice-inline">
                          <strong className="plan-advice-headline" title={consolidated?.headline || undefined}>
                            {consolidated?.headline ?? '需人工复核'}
                          </strong>
                          <div className="plan-advice-inline-actions">
                            <button
                              type="button"
                              className="plan-advice-apply"
                              disabled={running || !consolidated?.applicable}
                              onClick={() => { if (consolidated) props.onApplyMeasure(index, consolidated.measure); }}
                            >
                              {consolidated?.applicable ? '应用并重选' : '无可执行措施'}
                            </button>
                            <button className="plan-advice-toggle" type="button" onClick={() => props.onToggleAdvice(index)}>
                              {expanded ? '收起详情' : '查看建议'}
                            </button>
                          </div>
                        </div>
                      ) : '—'}
                    </td>
                  </tr>
                  {isRejected && expanded ? (
                    <tr className="plan-advice-row">
                      <td colSpan={6}>
                        <ScenarioAdvice
                          cell={cell}
                          suggestions={suggestions}
                          actions={consolidated?.actions ?? []}
                          running={running}
                          hasApplicableSuggestions={hasApplicableSuggestions}
                          onApplySuggestion={suggestion => props.onApplySuggestion(index, suggestion)}
                          onApplyAll={props.onApplyAll}
                        />
                      </td>
                    </tr>
                  ) : null}
                </Fragment>
              );
            })}
          </tbody>
        </table>
      </div>
      {firstApplied ? (
        <p className="plan-matrix-applied">
          本轮后端口径：估算 {firstApplied.estimated_persons === null ? '未提供' : `${firstApplied.estimated_persons.toLocaleString('zh-CN')} 人`}
          {' · '}时限 {firstApplied.horizon_minutes ?? horizon} 分钟
          {' · '}场景开放出口 {openExitCount} 个
          {' · '}求解 {solvedCount} 次 / 合计 {totalMs} 毫秒
        </p>
      ) : null}
      <p className="plan-footnote">{running ? '最多 3 个情景并发求解…' : completed ? `全部完成 · 求解耗时合计 ${totalMs} 毫秒` : '尚未运行情景矩阵'}</p>
      <p className="plan-footnote">{MATRIX_ORDER_NOTE}</p>
    </section>
  );
}

interface ScenarioAdviceProps {
  cell: MatrixCell;
  suggestions: SafetySuggestion[];
  /** buildConsolidatedAdvice 的措施顺序，含情景来源注脚。 */
  actions: string[];
  running: boolean;
  hasApplicableSuggestions: boolean;
  onApplySuggestion: (suggestion: SafetySuggestion) => void;
  onApplyAll: () => void;
}

/** 拒绝行的建议面板：违规原因 + 固定规则建议 + 全部应用。 */
function ScenarioAdvice(props: ScenarioAdviceProps) {
  const violations = props.cell.result?.validation?.violations ?? [];
  return (
    <div className="plan-advice">
      <div className="plan-advice-block">
        <h3>拒绝原因</h3>
        {violations.length ? (
          <ul>{violations.map((item, index) => (
            <li key={`${item.code}-${index}`}><code>{item.code}</code> · {item.message}</li>
          ))}</ul>
        ) : <p className="plan-empty">后端未返回校验违规项。</p>}
      </div>
      {props.actions.length ? (
        <div className="plan-advice-block">
          <h3>综合措施顺序</h3>
          {props.actions.map(action => <p key={action}>{action}</p>)}
        </div>
      ) : null}
      <div className="plan-advice-block">
        <h3>安全建议（固定规则）</h3>
        {props.suggestions.length ? (
          <ul>{props.suggestions.map(suggestion => (
            <li key={suggestion.id}>
              <div>
                <strong>{suggestion.title}</strong>
                <small>{suggestion.detail}</small>
              </div>
              <button
                type="button"
                className="plan-advice-apply"
                disabled={props.running || !suggestion.applicable}
                onClick={() => props.onApplySuggestion(suggestion)}
              >
                {suggestion.applicable ? '应用此建议' : '不可应用'}
              </button>
            </li>
          ))}</ul>
        ) : <p className="plan-empty">当前违规没有可自动应用的本地措施。</p>}
      </div>
      <button
        type="button"
        className="plan-advice-all"
        disabled={props.running || !props.hasApplicableSuggestions}
        onClick={props.onApplyAll}
      >
        应用全部建议并重算（全部情景）
      </button>
      <p className="plan-footnote">建议仅是只读推演的本地措施，必须重算并由独立校验器重新校验，不代表方案已批准。</p>
    </div>
  );
}