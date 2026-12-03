/**
 * 样例片段回放（只读）。
 *
 * 数据边界：`region_state_batch_5s_sample.jsonl` 只有 60 条 = 300 秒，
 * 时间跨度 2026-11-15 00:00:00 → 00:04:55（凌晨低谷，25–29 人）。
 * 全天应为 17,280 个 5s 窗口，样例覆盖率 0.35%；
 * 全天原始大表（约 3.5 GB）未随仓库分发，因此回放不代表全天客流水平。
 *
 * 播放：把 5s 窗口压缩为 200ms 播放（1×），可选 0.5× / 2×；
 * 组件卸载时清理定时器。样例人数少、多数分区长期为 0，所以额外显示
 * 「活跃分区 N / 12」并对有进出流量的分区行做高亮（见 RegionTable）。
 */
import { useEffect, useRef, useState } from 'react';
import type { SanyangBatch } from '../../../services/sanyangApi';
import './SamplePlaybackPanel.css';

/** 24h × 每 5s 一个窗口。 */
const TOTAL_WINDOWS = 17280;

/** 播放速度：0.5× → 400ms/批，1× → 200ms/批，2× → 100ms/批（默认 1×）。 */
const SPEEDS = [
  { id: '0.5', label: '0.5×', intervalMs: 400 },
  { id: '1', label: '1×', intervalMs: 200 },
  { id: '2', label: '2×', intervalMs: 100 },
] as const;
type SpeedId = typeof SPEEDS[number]['id'];

/** 全天两个高峰（来自 summary.metrics）；缺省时不写具体峰值，避免前端伪造数字。 */
export interface SanyangPlaybackPeaks {
  chrysanthemumTime: string;
  chrysanthemum: number;
  eveningTime: string;
  evening: number;
}

function clockOf(iso: string): string {
  return iso.slice(11, 19);
}

function fmtPersons(value: number): string {
  return value.toLocaleString('zh-CN');
}

/** 全片段里「同时有人活动」的分区数最大值（只统计批次里的真实人数）。 */
function maxSimultaneousActive(batches: SanyangBatch[]): number {
  return batches.reduce(
    (max, batch) => Math.max(max, batch.regions.filter(region => region.people_count_observed > 0).length),
    0,
  );
}

/** 全片段内始终 0 人的分区数（按 region_id 汇总，不做任何推测）。 */
function countAlwaysEmptyRegions(batches: SanyangBatch[]): number {
  const nonEmpty = new Map<string, number>();
  for (const batch of batches) {
    for (const region of batch.regions) {
      const previous = nonEmpty.get(region.region_id) ?? 0;
      nonEmpty.set(region.region_id, previous + (region.people_count_observed > 0 ? 1 : 0));
    }
  }
  return Array.from(nonEmpty.values()).filter(count => count === 0).length;
}

interface SamplePlaybackPanelProps {
  batches: SanyangBatch[];
  total: number;
  index: number;
  onChange: (index: number) => void;
  loading: boolean;
  error: string | null;
  /** 全天客流峰值（summary.metrics）；用于说明「回放变化小，高峰看左列曲线」。 */
  peaks?: SanyangPlaybackPeaks | null;
}

export default function SamplePlaybackPanel({
  batches,
  total,
  index,
  onChange,
  loading,
  error,
  peaks = null,
}: SamplePlaybackPanelProps) {
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState<SpeedId>('1');
  const intervalMs = SPEEDS.find(item => item.id === speed)?.intervalMs ?? 200;
  const indexRef = useRef(index);
  indexRef.current = index;

  useEffect(() => {
    if (!playing || batches.length === 0) return;
    const timer = window.setInterval(() => {
      const next = indexRef.current + 1;
      if (next >= batches.length) {
        setPlaying(false);
        return;
      }
      onChange(next);
    }, intervalMs);
    return () => window.clearInterval(timer);
  }, [playing, batches.length, onChange, intervalMs]);

  useEffect(() => {
    if (index > batches.length - 1) {
      setPlaying(false);
      if (batches.length > 0) onChange(0);
    }
  }, [batches.length, index, onChange]);

  const current = batches[index] ?? null;
  const first = batches[0] ?? null;
  const last = batches[batches.length - 1] ?? null;
  const seconds = batches.length * 5;
  const coverage = batches.length > 0 ? ((batches.length / TOTAL_WINDOWS) * 100).toFixed(2) : null;
  /** 活跃分区 = 人数 > 0 或 有进出流量（只看当前批次，不推断）。 */
  const regionCount = current?.regions.length ?? 0;
  const activeRegions = current
    ? current.regions.filter(region => region.people_count_observed > 0 || region.inflow_count > 0 || region.outflow_count > 0).length
    : 0;
  /** 全片段统计：人数区间、同时有人活动的分区上限、全程 0 人的分区数。 */
  const peopleMin = batches.length ? Math.min(...batches.map(batch => batch.total_people)) : 0;
  const peopleMax = batches.length ? Math.max(...batches.map(batch => batch.total_people)) : 0;
  const activeCeiling = maxSimultaneousActive(batches);
  const alwaysEmpty = countAlwaysEmptyRegions(batches);

  return (
    <section className="sanyang-panel sy-playback" aria-label="样例片段回放">
      <header className="sy-playback-head">
        <div><h2>样例片段回放</h2><small>region_state_batch_5s_sample.jsonl</small></div>
        <span className="sy-playback-tag">合成真值 · 5s 窗口</span>
      </header>

      {error ? <p className="sanyang-block-missing">{error}</p> : null}
      {!error && batches.length === 0 && loading ? <p className="sanyang-block-empty">正在加载样例批次…</p> : null}

      {batches.length > 0 ? (
        <>
          <dl className="sy-playback-list">
            <div>
              <dt>时间范围</dt>
              <dd>{first && last ? `${clockOf(first.timestamp_bj)} → ${clockOf(last.timestamp_bj)}（${seconds} 秒）` : '—'}</dd>
            </div>
            <div>
              <dt>批次数量</dt>
              <dd>
                {total === batches.length
                  ? `${batches.length} 条（每 5 秒一条）`
                  : `${total} 条（已加载 ${batches.length} 条，每 5 秒一条）`}
              </dd>
            </div>
            <div>
              <dt>当前批次</dt>
              <dd data-testid="sy-playback-current">
                {current ? `#${index + 1} · ${clockOf(current.timestamp_bj)}` : '—'}
              </dd>
            </div>
            <div>
              <dt>全园在园人数</dt>
              <dd data-testid="sy-playback-total">{current ? `${current.total_people} 人` : '—'}</dd>
            </div>
          </dl>

          <p className="sy-playback-active" data-testid="sy-playback-active">
            （当前批次 {current ? clockOf(current.timestamp_bj) : '—'} · 全园 {current ? `${current.total_people} 人` : '—'} · 活跃分区 {activeRegions} / {regionCount}）
          </p>

          <div className="sy-playback-controls">
            <button type="button" onClick={() => setPlaying(value => !value)} aria-pressed={playing} disabled={batches.length < 2}>
              {playing ? '暂停' : '播放'}
            </button>
            <input
              type="range"
              min={0}
              max={Math.max(0, batches.length - 1)}
              step={1}
              value={index}
              aria-label="样例批次进度"
              onChange={event => onChange(Number(event.target.value))}
            />
            <span className="sy-playback-counter">{`${index + 1} / ${batches.length}`}</span>
          </div>

          <div className="sy-playback-speed-row">
            <label className="sy-playback-speed">
              播放速度
              <select aria-label="播放速度" value={speed} onChange={event => setSpeed(event.target.value as SpeedId)}>
                {SPEEDS.map(item => <option key={item.id} value={item.id}>{item.label}</option>)}
              </select>
            </label>
            <small>1× = 每批 {SPEEDS[1].intervalMs}ms（5s 窗口压缩播放）</small>
          </div>

          <p className="sy-playback-warn">
            ⚠ 这是全天 17,280 个窗口中的 {batches.length} 个（覆盖率 {coverage}%），且属凌晨低谷时段。
            全天原始大表（约 3.5 GB）未随仓库分发，因此本回放不代表全天客流水平。
          </p>

          {/* 首帧说明：解释「播放时画面几乎不变」的原因，并指向全天曲线（峰值来自 summary.metrics）。 */}
          <p className="sy-playback-warn sy-playback-lowseason">
            ⚠ 本片段为凌晨低谷（全园 {peopleMin}–{peopleMax} 人），{batches.length} 条批次里同时有人活动的分区最多 {activeCeiling} / {regionCount} 个、
            {alwaysEmpty} 个分区全程 0 人，因此画面变化幅度小。
            <br />
            {peaks
              ? <>若需查看高峰时段，见左列「全天客流」曲线（菊花会 {peaks.chrysanthemumTime} 峰值 {fmtPersons(peaks.chrysanthemum)} 人 / 晚高峰 {peaks.eveningTime} 峰值 {fmtPersons(peaks.evening)} 人）。</>
              : <>若需查看高峰时段，见左列「全天客流」曲线（峰值统计来自 summary.metrics，当前未加载）。</>}
          </p>
        </>
      ) : null}
    </section>
  );
}
