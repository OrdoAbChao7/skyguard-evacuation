/**
 * 感知数据源状态卡（只读）。
 *
 * 只展示后端真实字段：
 *  - 无人机可用数来自 `uav.units[].status`；
 *  - 最近有效观测按 `status.last_valid_observation_at` 与场景上限实时计算；
 *  - 接入方式展示真实写入端点。
 *
 * 疏散路线由区域人数观测驱动，不依赖视频帧；不再展示视频/无人机视频占位行。
 */
import { useEffect, useState } from 'react';
import type {
  SafetyScenarioSummary,
  SafetyStatus,
  SafetyUavSummary,
} from '../../../services/safetyApi';
import './PerceptionSourceCard.css';

interface PerceptionSourceCardProps {
  scenario: SafetyScenarioSummary | null;
  status: SafetyStatus | null;
  uav: SafetyUavSummary | null;
  loading?: boolean;
}

type ObservationTone = 'muted' | 'ok' | 'bad';

function observationFreshness(
  lastValidAt: string | null,
  maxAge: number | null,
): { text: string; tone: ObservationTone } {
  if (!lastValidAt) return { text: '无记录', tone: 'muted' };
  const observedAt = Date.parse(lastValidAt);
  if (!Number.isFinite(observedAt)) return { text: '记录时间无法解析', tone: 'muted' };
  const ageSeconds = Math.max(0, Math.floor((Date.now() - observedAt) / 1000));
  if (maxAge === null) return { text: `${ageSeconds} 秒前`, tone: 'muted' };
  if (ageSeconds <= maxAge) {
    return {
      text: `${ageSeconds} 秒前 · ✔ 在有效期内（剩余 ${maxAge - ageSeconds} 秒 / 上限 ${maxAge} 秒）`,
      tone: 'ok',
    };
  }
  return {
    text: `${ageSeconds} 秒前 · ⚠ 已过期 ${ageSeconds - maxAge} 秒（上限 ${maxAge} 秒）`,
    tone: 'bad',
  };
}

export default function PerceptionSourceCard({
  scenario,
  status,
  uav,
  loading = false,
}: PerceptionSourceCardProps) {
  // 父级 5 秒轮询不足以让“最近有效观测”逐秒变化；卡片本地每秒重算一次时间差。
  const [, setTick] = useState(0);
  useEffect(() => {
    const timer = window.setInterval(() => setTick(current => current + 1), 1000);
    return () => window.clearInterval(timer);
  }, []);

  const maxAge = scenario?.config.max_observation_age_seconds ?? null;
  const lastValidAt = status?.last_valid_observation_at
    ?? status?.state.last_valid_observation_at
    ?? null;
  const freshness = observationFreshness(lastValidAt, maxAge);
  const availableUav = uav
    ? uav.units.filter(unit => unit.status === 'available').length
    : null;
  const uavText = availableUav === null
    ? '无记录'
    : `${availableUav} 架可用 · 事件驱动 · 无在执行航次`;
  const sourceLabels: Record<string, string> = {
    simulation: '演示基线 / 手动注入',
    recorded_video: '录制视频回放',
    live_video: '实时视频',
  };
  const sources = [...new Set(
    (status?.observations ?? [])
      .filter(observation => observation.valid)
      .map(observation => observation.source),
  )];
  const sourceText = sources.length > 0
    ? sources.map(source => sourceLabels[source] ?? source).join(' / ')
    : '暂无观测（等待演示注入）';

  return <section className="perception-source-card" aria-label="感知数据源状态">
    <header>
      <div><h2>感知数据源</h2></div>
      <small>{loading ? '正在读取' : '只读'}</small>
    </header>

    <dl className="perception-source-list">
      <div><dt>无人机</dt><dd>{uavText}</dd></div>
    </dl>

    <div className="perception-source-dependency">
      <div><span>路线是否依赖视频？</span><strong className="is-ok">否（路线由区域人数观测驱动）</strong></div>
      <p>疏散路线由「区域人数观测」驱动，不依赖视频帧。</p>
    </div>

    <dl className="perception-source-list">
      <div><dt>当前数据来源</dt><dd>{sourceText}</dd></div>
      <div>
        <dt>最近有效观测</dt>
        <dd className={`is-${freshness.tone}`}>{freshness.text}</dd>
      </div>
      <div>
        <dt>接入方式</dt>
        <dd className="perception-source-url">POST /api/v1/safety/observations</dd>
      </div>
    </dl>

    <p className="perception-source-note">每轮写入区域人数即可，前端自动联动，无需改页面。</p>
  </section>;
}