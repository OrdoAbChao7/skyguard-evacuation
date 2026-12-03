import { useState, type ReactNode } from 'react';
import type { RegionRisk, SafetyIncident, SafetyObservation, SafetyRegion } from '../services/safetyApi';
import { deriveZoneAlert, type ZoneAlert, type ZoneAlertKind } from '../pages/command-center/commandCenterUtils';
import './ThresholdCard.css';

type Disposition = '已执行' | '忽略' | '已上报';
type GroupKey = 'capacity' | 'density' | 'structural';
type AlertLevel = 'normal' | 'watch' | 'high' | 'critical' | 'unknown' | 'elevated' | 'attention';

const GROUP_LIMIT = 4;

const KIND_LABEL: Record<ZoneAlertKind, string> = {
  capacity_critical: '容量告急',
  capacity_high: '容量偏高',
  capacity_elevated: '容量上升',
  capacity_attention: '容量关注',
  density_threshold: '密度超阈',
  structural_only: '结构性风险',
  none: '正常',
};

/** 徽章颜色沿用风险五档 + 四级占用率：告急=critical，高=high，上升=elevated，关注=attention。 */
const KIND_LEVEL: Record<ZoneAlertKind, AlertLevel> = {
  capacity_critical: 'critical',
  capacity_high: 'high',
  capacity_elevated: 'elevated',
  capacity_attention: 'attention',
  density_threshold: 'watch',
  structural_only: 'unknown',
  none: 'normal',
};

/** 容量组内排序：先按占用率档位（告急 → 偏高 → 上升 → 关注），同档再按占用率降序。 */
const CAPACITY_RANK: Record<string, number> = {
  capacity_critical: 0,
  capacity_high: 1,
  capacity_elevated: 2,
  capacity_attention: 3,
};

function isCapacityAlert(kind: ZoneAlertKind): boolean {
  return kind === 'capacity_critical'
    || kind === 'capacity_high'
    || kind === 'capacity_elevated'
    || kind === 'capacity_attention';
}

export interface ThresholdCardProps {
  risks: RegionRisk[];
  incidents: SafetyIncident[];
  regions?: SafetyRegion[];
  observations?: SafetyObservation[];
  onLocate?: (regionId: string) => void;
}

interface AlertGroupProps {
  index: string;
  title: string;
  note: string;
  emptyText: string;
  alerts: ZoneAlert[];
  expanded: boolean;
  collapsedByDefault?: boolean;
  onToggle: () => void;
  renderRow: (alert: ZoneAlert) => ReactNode;
}

function AlertGroup({ index, title, note, emptyText, alerts, expanded, collapsedByDefault = false, onToggle, renderRow }: AlertGroupProps) {
  const visible = expanded ? alerts : collapsedByDefault ? [] : alerts.slice(0, GROUP_LIMIT);
  const more = alerts.length > GROUP_LIMIT;
  const toggleLabel = collapsedByDefault
    ? expanded ? '收起结构性风险' : `展开 ${alerts.length} 条结构性风险`
    : expanded ? `收起（仅显示前 ${GROUP_LIMIT} 条）` : `展开全部 ${alerts.length} 条`;
  return <section className="thr-group">
    <h3 className="thr-group-title">{index} {title}<small>{note}</small></h3>
    {alerts.length === 0 ? <p className="thr-empty thr-group-empty">{emptyText}</p> : visible.map(renderRow)}
    {more || (collapsedByDefault && alerts.length > 0) ? (
      <button type="button" className="thr-more" aria-expanded={expanded} onClick={onToggle}>
        {toggleLabel}
      </button>
    ) : null}
  </section>;
}

export default function ThresholdCard({ risks, incidents, regions = [], observations = [], onLocate }: ThresholdCardProps) {
  const [marked, setMarked] = useState<Record<string, Disposition>>({});
  const [expanded, setExpanded] = useState<Record<GroupKey, boolean>>({ capacity: false, density: false, structural: false });

  // 染色 / 分组的唯一入口：后端 risk.level 是「密度 + 结构性风险」的混合判定，不能直接当「人多」用。
  const alerts = deriveZoneAlert(regions, observations, risks);
  const regionById = new Map(regions.map(region => [region.id, region]));
  const riskById = new Map(risks.map(risk => [risk.regionId, risk]));
  const capacityAlerts = alerts
    .filter(alert => isCapacityAlert(alert.kind))
    .sort((a, b) => CAPACITY_RANK[a.kind] - CAPACITY_RANK[b.kind]
      || (b.occupancyRatio ?? -1) - (a.occupancyRatio ?? -1));
  const densityAlerts = alerts
    .filter(alert => alert.kind === 'density_threshold')
    .sort((a, b) => (b.density ?? -1) - (a.density ?? -1));
  const structuralAlerts = alerts
    .filter(alert => alert.kind === 'structural_only')
    .sort((a, b) => a.regionId.localeCompare(b.regionId));

  const toggle = (key: GroupKey) => setExpanded(current => ({ ...current, [key]: !current[key] }));
  const mark = (regionId: string, disposition: Disposition) => setMarked(current => ({ ...current, [regionId]: disposition }));

  const renderRow = (alert: ZoneAlert) => {
    const region = regionById.get(alert.regionId);
    const risk = riskById.get(alert.regionId);
    return <article className="thr-item" data-kind={alert.kind} key={alert.regionId}>
      <div className="thr-item-title">
        <strong>{region?.name ?? alert.regionId}<span className="thr-region-id">{alert.regionId}</span></strong>
        <span data-level={KIND_LEVEL[alert.kind]}>{KIND_LABEL[alert.kind]}</span>
      </div>
      <p className="thr-reason"><b>高风险原因：</b>{alert.reasons.join('；')}</p>
      <small>
        {alert.density === null ? '密度未知' : `密度 ${alert.density.toFixed(4)} 人/㎡`} ·{' '}
        {alert.occupancyRatio === null ? '占用率未知' : `占用率 ${Math.round(alert.occupancyRatio * 100)}%`} ·{' '}
        置信度 {risk?.confidence ?? '未知'} · {risk?.trusted ? '可信观测' : '不可作为可信依据'}
      </small>
      <div className="thr-actions">
        <button type="button" aria-pressed={marked[alert.regionId] === '已执行'} onClick={() => mark(alert.regionId, '已执行')}>已执行</button>
        <button type="button" aria-pressed={marked[alert.regionId] === '忽略'} onClick={() => mark(alert.regionId, '忽略')}>忽略</button>
        <button type="button" aria-pressed={marked[alert.regionId] === '已上报'} onClick={() => mark(alert.regionId, '已上报')}>上报</button>
        {onLocate ? <button type="button" className="thr-locate" onClick={() => onLocate(alert.regionId)}>在地图定位</button> : null}
      </div>
      {marked[alert.regionId] ? <small className="thr-local-note">本页临时标记：{marked[alert.regionId]}（未提交后端）</small> : null}
    </article>;
  };

  const noAlert = alerts.every(alert => alert.kind === 'none');
  const capacityCounts = {
    critical: alerts.filter(alert => alert.kind === 'capacity_critical').length,
    high: alerts.filter(alert => alert.kind === 'capacity_high').length,
    elevated: alerts.filter(alert => alert.kind === 'capacity_elevated').length,
    attention: alerts.filter(alert => alert.kind === 'capacity_attention').length,
  };
  return <section className="thr-panel">
    <header className="thr-heading">
      <div><h2>风险触发</h2></div>
      <span>
        需疏散 {capacityCounts.critical} · 高 {capacityCounts.high} · 上升 {capacityCounts.elevated} · 关注 {capacityCounts.attention} · 结构 {structuralAlerts.length}
      </span>
    </header>
    <AlertGroup
      index="①" title="容量占用（按占用率分级）" note="人数占区域在留容量的比例，需要及时分流"
      emptyText="无区域容量告警（≥25%）" alerts={capacityAlerts}
      expanded={expanded.capacity} onToggle={() => toggle('capacity')} renderRow={renderRow}
    />
    <AlertGroup
      index="②" title="密度超阈（≥0.5 人/㎡）" note="单位面积人数超过关注阈值，存在踩踏风险"
      emptyText="无区域密度超阈" alerts={densityAlerts}
      expanded={expanded.density} onToggle={() => toggle('density')} renderRow={renderRow}
    />
    <AlertGroup
      index="③" title="结构性风险" note="与人数无关：无本地出口 / 面积未实测 / 观测不可信"
      emptyText="无结构性风险" alerts={structuralAlerts} collapsedByDefault
      expanded={expanded.structural} onToggle={() => toggle('structural')} renderRow={renderRow}
    />
    {incidents.map(incident => <article className="thr-item thr-incident-item" key={incident.id}>
      <div className="thr-item-title"><strong>{incident.type} · {incident.severity}</strong><span>{incident.status}</span></div>
      <p>{incident.description}</p>
      <small>{incident.reported_by} · {new Date(incident.reported_at).toLocaleString('zh-CN')}</small>
    </article>)}
    {noAlert && incidents.length === 0 ? <p className="thr-empty">暂无阈值告警</p> : null}
    <p className="thr-disclaimer">处理标记仅保存在当前页面状态，不是现场执行反馈或审计记录。</p>
  </section>;
}


