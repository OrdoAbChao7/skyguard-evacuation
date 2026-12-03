import { useEffect, useState } from 'react';
import type { RegionRisk, SafetyObservation, SafetyRegion } from '../services/safetyApi';
import './OccupancyGrid.css';

function prefersReducedMotion(): boolean {
  if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return false;
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

function occupancyLevel(ratio: number | null): number {
  if (ratio === null || ratio < 0.4) return 0;
  if (ratio < 0.75) return 1;
  if (ratio < 0.85) return 2;
  return 3;
}

export default function OccupancyGrid({ regions, risks, observations, loading, scopeNote }: { regions: SafetyRegion[]; risks: RegionRisk[]; observations: SafetyObservation[]; loading: boolean; scopeNote?: string }) {
  const [motionOk, setMotionOk] = useState(() => !prefersReducedMotion());
  useEffect(() => {
    if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return;
    const query = window.matchMedia('(prefers-reduced-motion: reduce)');
    const update = () => setMotionOk(!query.matches);
    update();
    query.addEventListener?.('change', update);
    return () => query.removeEventListener?.('change', update);
  }, []);
  const latestByRegion = new Map<string, SafetyObservation>();
  for (const observation of observations) {
    const prior = latestByRegion.get(observation.region_id);
    if (!prior || Date.parse(observation.observed_at) > Date.parse(prior.observed_at)) latestByRegion.set(observation.region_id, observation);
  }
  return <section className="occ-panel">
    <header className="occ-heading"><div><h2>分区占用率</h2></div><div className="occ-heading-meta">{scopeNote ? <span className="occ-scope-note">{scopeNote}</span> : null}<span className="occ-legend">正常 &lt;40% · 注意 40–75% · 高占用 75–85% · 建议疏散 ≥85%</span><span className="occ-motion-badge" data-motion={motionOk ? 'on' : 'reduced'}>{motionOk ? '闪烁：开' : '闪烁：静态（系统已关动画）'}</span></div></header>
    {loading ? <p className="occ-empty">正在读取分区数据…</p> : regions.length === 0 ? <p className="occ-empty">暂无区域观测数据</p> : <div className="occ-grid">
      {regions.map(region => {
        const observation = latestByRegion.get(region.id);
        const risk = risks.find(item => item.regionId === region.id);
        const count = observation?.estimated_count ?? risk?.count ?? null;
        const ratio = count === null || region.holding_capacity_persons <= 0 ? null : Math.min(100, count / region.holding_capacity_persons * 100);
        const level = occupancyLevel(ratio === null ? null : ratio / 100);
        const evacuationSuggested = ratio !== null && ratio >= 85;
        const highOccupancy = ratio !== null && ratio >= 75 && ratio < 85;
        // >85% 红框闪烁：zone-card--alert 的动画声明带 !important，才能覆盖 data-over 的旧动画。
        const cls = `occ-cell${evacuationSuggested ? ' zone-card--alert' : ''}`;
        return <article className={cls} key={region.id} data-level={level} data-over={evacuationSuggested}>
          {evacuationSuggested ? <span className="occ-alert-badge">⚠ 建议疏散</span> : highOccupancy ? <span className="occ-alert-badge is-high">⚠ 高占用</span> : null}
          <div className="occ-cell-head"><strong>{region.name}</strong><span>{ratio === null ? '暂无数据' : `${Math.round(ratio)}%`}</span></div>
          <div className="occ-meter" aria-label={ratio === null ? '占用率未知' : `占用率 ${Math.round(ratio)}%`}><i style={{ width: `${ratio ?? 0}%` }} /></div>
          <small>{count === null ? '人数未知' : `${count} / ${region.holding_capacity_persons} 人`}</small>
        </article>;
      })}
    </div>}
    <p className="occ-footnote">密度色阶依赖后端观测；估算容量不代表现场标定。</p>
  </section>;
}
