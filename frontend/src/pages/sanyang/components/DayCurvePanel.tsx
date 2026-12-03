/**
 * 全天客流曲线（纯手写 SVG，不引用第三方图表库）。
 *
 * 数据只来自 `data/sanyang/crowd-sim/summary.json`：
 *  - 6 个统计数字来自 `metrics`；
 *  - 两个 1Hz 切片窗口来自 `peak_1hz_slices`。
 *
 * 重要边界：全天 24h 原始大表（约 3.5 GB）未随仓库分发，summary.json 只保存
 * 关键统计点，因此曲线是「关键点连接」而不是逐 5 秒采样序列。
 * 早高峰 / 午低谷的精确时刻 summary.json 未记录，取生成脚本的节律参数
 * （build_sanyang_crowd_sim.py 的 07.1h / 12.25h）反推，并在界面标注。
 * 0 点 / 24 点端点使用 00:00–00:04 样例均值作凌晨参考，不代表 24:00 实测。
 */
import type { ReactNode } from 'react';
import type { SanyangSummary } from '../../../services/sanyangApi';
import './DayCurvePanel.css';

const CHART = { width: 560, height: 250, left: 46, right: 14, top: 18, bottom: 32 } as const;

function fmt(value: number): string {
  return value.toLocaleString('zh-CN');
}

function hourToX(hour: number): number {
  const plotWidth = CHART.width - CHART.left - CHART.right;
  return CHART.left + (Math.min(24, Math.max(0, hour)) / 24) * plotWidth;
}

function valueToY(value: number, yMax: number): number {
  const plotHeight = CHART.height - CHART.top - CHART.bottom;
  return CHART.top + plotHeight * (1 - Math.min(yMax, Math.max(0, value)) / yMax);
}

function hhmmToHour(text: string): number {
  const [hours, minutes] = text.split(':').map(Number);
  return (Number.isFinite(hours) ? hours : 0) + (Number.isFinite(minutes) ? minutes : 0) / 60;
}

/** 从 `2026-11-15T15:30:00+08:00 ~ ...T15:45:00+08:00` 取窗口起止小时。 */
function windowHours(text: string): [number, number] | null {
  const matches = [...text.matchAll(/T(\d{2}):(\d{2})/g)];
  if (matches.length < 2) return null;
  const toHour = (match: RegExpMatchArray) => Number(match[1]) + Number(match[2]) / 60;
  return [toHour(matches[0]), toHour(matches[1])];
}

interface DayCurvePanelProps {
  summary: SanyangSummary | null;
  /** 凌晨样例（00:00–00:04）的在园人数均值；仅作 0 点 / 24 点端点参考。 */
  overnightPersons: number | null;
  loading: boolean;
  error: string | null;
}

function shell(children: ReactNode) {
  return (
    <section className="sanyang-panel sy-daycurve" aria-label="全天客流曲线">
      {children}
    </section>
  );
}

export default function DayCurvePanel({ summary, overnightPersons, loading, error }: DayCurvePanelProps) {
  if (!summary) {
    return shell(
      <>
        <header className="sy-daycurve-head">
          <div><h2>全天客流 · 金秋菊花会</h2><small>summary.json</small></div>
        </header>
        {error
          ? <p className="sanyang-block-missing">{error}</p>
          : loading ? <p className="sanyang-block-empty">正在加载全天统计…</p> : null}
      </>,
    );
  }

  const metrics = summary.metrics;
  const slices = summary.peak_1hz_slices;
  const rows: Array<[string, string]> = [
    ['独立行人总数', fmt(metrics.total_unique_persons)],
    ['晨练早高峰', fmt(metrics.morning_peak)],
    ['午间低谷', fmt(metrics.lunch_valley_min)],
    ['菊花会下午高峰', `${fmt(metrics.afternoon_chrysanthemum_peak)}（${metrics.afternoon_peak_time_bj}）`],
    ['晚饭后全天最高峰', `${fmt(metrics.evening_all_day_peak)}（${metrics.evening_peak_time_bj}）`],
    ['轨迹行数（30s）', fmt(metrics.trajectories_24h_30s_rows)],
  ];

  const points = [
    { key: 'morning', label: '晨练早高峰', hour: 7.1, time: '约 07:06', value: metrics.morning_peak },
    { key: 'lunch', label: '午间低谷', hour: 12.25, time: '约 12:15', value: metrics.lunch_valley_min },
    { key: 'afternoon', label: '菊花会下午高峰', hour: hhmmToHour(metrics.afternoon_peak_time_bj), time: metrics.afternoon_peak_time_bj, value: metrics.afternoon_chrysanthemum_peak },
    { key: 'evening', label: '晚饭后全天最高峰', hour: hhmmToHour(metrics.evening_peak_time_bj), time: metrics.evening_peak_time_bj, value: metrics.evening_all_day_peak },
  ].sort((a, b) => a.hour - b.hour);

  const yMax = Math.max(1000, Math.ceil(Math.max(...points.map(point => point.value), overnightPersons ?? 0) / 1000) * 1000);
  const knownPath = points
    .map((point, index) => `${index === 0 ? 'M' : 'L'}${hourToX(point.hour).toFixed(1)},${valueToY(point.value, yMax).toFixed(1)}`)
    .join(' ');

  const bands = (['chrysanthemum', 'evening'] as const)
    .map(key => ({ key, slice: slices[key], hours: windowHours(slices[key].window_bj) }))
    .filter((band): band is { key: 'chrysanthemum' | 'evening'; slice: typeof slices.chrysanthemum; hours: [number, number] } => band.hours !== null);

  return shell(
    <>
      <header className="sy-daycurve-head">
        <div>
          <h2>全天客流 · {summary.sim_date_bj} 金秋菊花会</h2>
          <small>summary.json 统计关键点 · 独立演示场景</small>
        </div>
        <span className="sy-daycurve-tag">合成模拟 · seed {summary.seed}</span>
      </header>

      <dl className="sy-daycurve-stats">
        {rows.map(([label, value]) => (
          <div key={label}><dt>{label}</dt><dd>{value}</dd></div>
        ))}
      </dl>

      <svg
        className="sy-daycurve-chart"
        viewBox={`0 0 ${CHART.width} ${CHART.height}`}
        role="img"
        aria-label="2026-11-15 全天客流关键点曲线：早高峰、午低谷、菊花会下午高峰、晚饭后全天最高峰"
      >
        {bands.map(band => {
          const [start, end] = band.hours;
          const x = hourToX(start);
          const width = Math.max(2, hourToX(end) - x);
          return (
            <rect
              key={band.key}
              className={`sy-daycurve-band is-${band.key}`}
              data-band={band.key}
              x={x}
              y={CHART.top}
              width={width}
              height={CHART.height - CHART.top - CHART.bottom}
            >
              <title>{`${band.slice.label} 1Hz 切片 · ${fmt(band.slice.unique_persons)} 人`}</title>
            </rect>
          );
        })}

        {[0, 2000, 4000, 6000, 8000].filter(tick => tick <= yMax).map(tick => (
          <g key={tick}>
            <line className="sy-daycurve-grid" x1={CHART.left} x2={CHART.width - CHART.right} y1={valueToY(tick, yMax)} y2={valueToY(tick, yMax)} />
            <text className="sy-daycurve-tick" x={CHART.left - 6} y={valueToY(tick, yMax) + 3} textAnchor="end">{fmt(tick)}</text>
          </g>
        ))}
        {[0, 4, 8, 12, 16, 20, 24].map(hour => (
          <text key={hour} className="sy-daycurve-tick" x={hourToX(hour)} y={CHART.height - CHART.bottom + 14} textAnchor="middle">
            {`${String(hour).padStart(2, '0')}:00`}
          </text>
        ))}

        {overnightPersons !== null ? (
          <>
            <polyline
              className="sy-daycurve-line is-overnight"
              points={`${hourToX(0)},${valueToY(overnightPersons, yMax)} ${hourToX(points[0].hour)},${valueToY(points[0].value, yMax)}`}
            />
            <polyline
              className="sy-daycurve-line is-overnight"
              points={`${hourToX(points[points.length - 1].hour)},${valueToY(points[points.length - 1].value, yMax)} ${hourToX(24)},${valueToY(overnightPersons, yMax)}`}
            />
          </>
        ) : null}

        <path className="sy-daycurve-line" d={knownPath} />

        {points.map(point => {
          const x = hourToX(point.hour);
          const y = valueToY(point.value, yMax);
          const anchor = point.hour > 18 ? 'end' : 'middle';
          return (
            <g key={point.key} data-point={point.key}>
              <circle className="sy-daycurve-point" cx={x} cy={y} r={3.5}>
                <title>{`${point.label} · ${point.time} · ${fmt(point.value)} 人`}</title>
              </circle>
              <text className="sy-daycurve-label" x={point.hour > 18 ? x - 6 : x} y={y - 8} textAnchor={anchor}>
                {`${point.label} ${fmt(point.value)}（${point.time}）`}
              </text>
            </g>
          );
        })}
      </svg>

      <ul className="sy-daycurve-bands">
        {bands.map(band => (
          <li key={band.key} data-band={band.key}>
            <i />{band.slice.label} 1Hz 切片 · {fmt(band.slice.unique_persons)} 人
          </li>
        ))}
      </ul>

      <p className="sy-daycurve-note">
        ⚠ 曲线为 summary.json 的统计关键点连接，不是逐 5 秒采样序列；全天原始大表未随仓库分发。
        早高峰 07:06 / 午低谷 12:15 为生成脚本节律参数（07.1h / 12.25h）反推，summary 未记录这两个时刻；
        0 点 / 24 点端点取 00:00–00:04 样例均值，仅作凌晨参考。
      </p>
    </>,
  );
}

