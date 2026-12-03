import TopBar from '../../components/TopBar';
import type { TimeSegment } from '../../components/TimeSegmentSwitch';
import DutyTable from '../../components/DutyTable';
import OccupancyGrid from '../../components/OccupancyGrid';
import VerdictCard from '../../components/VerdictCard';
import ThresholdCard from '../../components/ThresholdCard';
import NetworkMap from '../command-center/components/NetworkMap';
import MapLegend, { MapModeBadge } from '../command-center/components/MapLegend';
import MapLineAnnotations from '../command-center/components/MapLineAnnotations';
import ZoneAlertOverlay from '../command-center/components/ZoneAlertOverlay';
import DemoInjectButton from './components/DemoInjectButton';
import PerceptionSourceCard from './components/PerceptionSourceCard';
import { MAP_MIN_ZOOM, degradedObservationHint, deriveOccupancyRisk, deriveZoneAlert, excludeGatePlazaRegions, latestValidObservations, mapViewportBounds, resolveRouteDisplayMode, sumLatestObservationCounts } from '../command-center/commandCenterUtils';
import safetyApi, { type SafetyScenarioSummary, type SafetyStatus, type SafetyUavSummary } from '../../services/safetyApi';
import mvpApi, { type MvpDashboard, type StaffMember } from '../../services/mvpApi';
import { useCallback, useEffect, useState, type ReactNode } from 'react';
import './LivePage.css';
import '../command-center/CommandCenterPage.css';

const segmentKey = 'skyguard-time-segment';
function readSegment(): TimeSegment {
  const value = localStorage.getItem(segmentKey);
  return value === 'active' || value === 'exit' ? value : 'entry';
}

function LiveSummary({ count, capacity, suggested, source, action }: { count: number | null; capacity: number | null; suggested: number | null; source: string; action?: ReactNode }) {
  const number = (value: number | null) => value === null ? '—' : value.toLocaleString('zh-CN');
  return <section className="live-summary" aria-label="当前场馆指标">
    <div><span>抽样估测人数</span><strong>{number(count)}{count !== null ? <small>人</small> : null}</strong><small>{source}</small></div>
    <div><span>区域容量合计</span><strong>{number(capacity)}<small>人</small></strong></div>
    <div><span>建议疏散区域</span><strong className={suggested ? 'is-warn' : ''}>{suggested ?? '—'}{suggested !== null ? <small>个</small> : null}</strong></div>
    {action ? <div className="live-summary-action">{action}</div> : null}
  </section>;
}

function LiveNotice({ notice }: { notice?: string }) {
  return <footer className="live-notice">
    {notice ?? '场景数据来自后端；场景参数为合成/估算值，未现场标定。'} · 研究原型，不用于真实应急指挥
  </footer>;
}

function LiveDataLegend() {
  const items = [
    ['后端事实', '安全状态、观测、出口和校验结果直接读取 API。'],
    ['字段缺失', '排队、duty、instruction 和无人机媒体不以空值伪造。'],
    ['研究边界', '场景参数为合成 / 估算值，未现场标定。'],
  ];
  return <section className="live-data-legend">
    <header><span>数据来源</span><h2>数据边界</h2></header>
    <div>
      {items.map(([title, detail]) => <article key={title}><strong>{title}</strong><p>{detail}</p></article>)}
    </div>
  </section>;
}

function DecisionPipeline({ status }: { status: SafetyStatus | null }) {
  const stateNames: Record<string, string> = { NORMAL: '常态运行', REROUTE: '事件重构', DEGRADED: '感知降级', REJECT: '安全拒绝' };
  const planNames: Record<string, string> = { feasible: '可行', partial: '部分可行', infeasible: '不可行' };
  const stages = [
    ['观测', status ? `${status.observations.length} 条` : '—'],
    ['风险评估', status?.risk_summary.highest ?? '—'],
    ['容量规划', planNames[status?.candidate_plan?.status ?? status?.plan?.status ?? ''] ?? '—'],
    ['独立校验', status?.validation ? status.validation.valid ? '通过' : '未通过' : '—'],
    ['四态决策', stateNames[status?.state.state ?? ''] ?? '—'],
  ];
  return <section className="live-pipeline">
    <header><div><span>安全决策引擎</span><h2>安全决策引擎</h2></div><small>GET /api/v1/safety/status</small></header>
    <ol>{stages.map(([label, value], index) => <li key={label}><i>{index + 1}</i><span>{label}</span><strong>{value}</strong></li>)}</ol>
    {!status ? <p>暂无安全状态数据</p> : <p>{status.state.headline}</p>}
  </section>;
}

function ExitOperations({ status, dashboard }: { status: SafetyStatus | null; dashboard: MvpDashboard | null }) {
  const plan = status?.plan ?? status?.candidate_plan ?? null;
  const activeOrders = dashboard?.work_orders.filter(order => !['COMPLETED', 'FAILED', 'REJECTED'].includes(order.status)) ?? [];
  return <section className="live-exit-ops">
    <header><div><span>疏散任务状态</span><h2>疏散任务状态</h2></div><small>安全方案 + 业务工单</small></header>
    <div className="live-exit-kpis"><div><span>方案状态</span><strong>{plan?.status ?? '—'}</strong></div><div><span>已分配</span><strong>{plan ? `${plan.evacuated_persons}/${plan.total_persons}` : '—'}</strong></div><div><span>活动工单</span><strong>{dashboard ? activeOrders.length : '—'}</strong></div></div>
    <h3>出口分配</h3>
    {plan?.exit_totals.length ? <ul>{plan.exit_totals.map(item => <li key={item.exit_id}><span>{item.exit_id}</span><strong>{item.persons} 人</strong></li>)}</ul> : <p className="live-empty">暂无出口分配数据</p>}
    <h3>审批中心与工单</h3>
    {activeOrders.length ? <ul>{activeOrders.slice(0, 5).map(order => <li key={order.id}><span>{order.title}</span><strong>{order.status}{order.stale ? ' · stale' : ''}</strong></li>)}</ul> : <p className="live-empty">暂无活动工单</p>}
  </section>;
}

export default function LivePage() {
  const [segment, setSegment] = useState<TimeSegment>(readSegment);
  const [status, setStatus] = useState<SafetyStatus | null>(null);
  const [scenario, setScenario] = useState<SafetyScenarioSummary | null>(null);
  const [dashboard, setDashboard] = useState<MvpDashboard | null>(null);
  const [staff, setStaff] = useState<StaffMember[]>([]);
  const [uav, setUav] = useState<SafetyUavSummary | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [mapZoom, setMapZoom] = useState(MAP_MIN_ZOOM);
  const [mapCenter, setMapCenter] = useState<{ x: number; y: number } | null>(null);
  const [selectedRegion, setSelectedRegion] = useState<string | null>(null);
  const layers = { landmarks: true, regions: true, risks: true, corridors: true, validated: true, candidate: true, incidents: true };
  const refresh = useCallback(async () => {
    // 任一接口失败不得丢弃其余成功结果；只有 status 与 dashboard 同时失败才显示全局错误。
    const [statusR, dashR, scenR, staffR, uavR] = await Promise.allSettled([
      safetyApi.status(), mvpApi.dashboard(), safetyApi.scenario(), mvpApi.staff(), safetyApi.uav(),
    ]);
    if (statusR.status === 'fulfilled') setStatus(statusR.value);
    if (dashR.status === 'fulfilled') setDashboard(dashR.value);
    if (scenR.status === 'fulfilled') setScenario(scenR.value);
    if (staffR.status === 'fulfilled') setStaff(staffR.value);
    if (uavR.status === 'fulfilled') setUav(uavR.value);
    const coreFailed = statusR.status === 'rejected' && dashR.status === 'rejected';
    setError(coreFailed
      ? ((statusR.reason as Error)?.message ?? '核心接口读取失败')
      : null);
  }, []);
  useEffect(() => {
    void refresh();
    const timer = window.setInterval(() => void refresh(), 5000);
    return () => window.clearInterval(timer);
  }, [refresh]);
  const liveStatus = dashboard?.safety ?? status;
  // 每区域只取最新一条有效观测：历史观测不得与当前加压值重复累加。
  const latestByRegion = latestValidObservations(liveStatus?.observations ?? []);
  const latestCount = sumLatestObservationCounts(liveStatus?.observations ?? []);
  // 区域口径：活动进行只看 33 个非闸口区域（滩顶主平台 / 耐水生态带 / 亲水步道各 11 个）；
  // 闸口广场归场次入口与散场路径，进场 / 散场段仍显示全部 44 个区域。
  const mapRegions = scenario?.regions ?? liveStatus?.regions ?? [];
  const activeRegions = excludeGatePlazaRegions(mapRegions);
  const activeRegionIds = new Set(activeRegions.map(region => region.id));
  const scopedRegions = segment === 'active' ? activeRegions : mapRegions;
  const scopedRisks = segment === 'active'
    ? (liveStatus?.risks ?? []).filter(risk => activeRegionIds.has(risk.regionId))
    : (liveStatus?.risks ?? []);
  const scopedObservations = segment === 'active'
    ? (liveStatus?.observations ?? []).filter(observation => activeRegionIds.has(observation.region_id))
    : (liveStatus?.observations ?? []);
  // 顶部 KPI 仍是全场馆口径（闸口广场的人也要计入），只有占用表 / 阈值面板按 33 个非闸口区域展示。
  const capacity = scenario ? mapRegions.reduce((sum, region) => sum + region.holding_capacity_persons, 0) : null;
  const suggestedRegions = latestByRegion.size && scenario ? mapRegions.filter(region => {
    const observation = latestByRegion.get(region.id);
    return observation && region.holding_capacity_persons > 0 && observation.estimated_count / region.holding_capacity_persons > 0.85;
  }).length : null;
  const latestObservedAt = [...latestByRegion.values()].reduce<string | null>((latest, observation) => !latest || Date.parse(observation.observed_at) > Date.parse(latest) ? observation.observed_at : latest, null);
  const observationSource = latestByRegion.size === 0 ? '暂无观测' : [...latestByRegion.values()].some(item => item.source === 'simulation') ? '演示数据' : `采样于 ${new Date(latestObservedAt!).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit', hour12: false })}`;
  const routeDisplayMode = resolveRouteDisplayMode(liveStatus, !error);
  const routeCount = routeDisplayMode === 'validated'
    ? liveStatus?.plan?.routes.length ?? 0
    : routeDisplayMode === 'candidate'
      ? liveStatus?.candidate_plan?.routes.length ?? 0
      : 0;
  const mapStatus = liveStatus
    ? { ...liveStatus, risks: deriveOccupancyRisk(mapRegions, liveStatus.observations, liveStatus.risks) }
    : null;
  // 地图染色原因：容量 / 密度 / 结构性三类，结构性风险只进面板不染色。
  // 必须以地图实际使用的区域（mapStatus.regions）为准，否则 scenario 与后端区域不一致时会错位。
  const zoneAlertRegions = mapStatus?.regions ?? mapRegions;
  const zoneAlerts = deriveZoneAlert(zoneAlertRegions, liveStatus?.observations ?? [], liveStatus?.risks ?? []);
  const mapBounds = mapViewportBounds(zoneAlertRegions);
  const criticalRegionIds = mapStatus?.risks
    .filter(risk => risk.level === 'critical')
    .map(risk => risk.regionId) ?? [];
  return <div className="live-page">
    <TopBar showSegments onSegmentChange={setSegment} />
    <main className="live-content">
      <LiveSummary
        count={latestCount}
        capacity={capacity}
        suggested={suggestedRegions}
        source={observationSource}
        action={<DemoInjectButton scenario={scenario} regions={scenario?.regions ?? liveStatus?.regions ?? []} status={liveStatus} onDone={refresh} />}
      />
      {error ? <p className="live-error" role="alert">当前数据读取失败：{error}；请勿将缓存或空值视为实时状态。</p> : null}
      {segment === 'active' ? <p className="live-scope-note">活动进行仅显示 {scopedRegions.length} 个非闸口区域（滩顶主平台 / 耐水生态带 / 亲水步道各 11 个）；闸口广场见「场次入口」与「散场路径」，散场仍按全部 {mapRegions.length} 个区域规划。</p> : null}
      <div className="live-entry-grid">
        {segment === 'entry' ? <>
          {/* TODO: 等后端 staff.instruction 字段；DutyTable 当前明确显示“未知”。 */}
          <DutyTable exits={liveStatus?.exits ?? []} staff={staff} regions={scenario?.regions ?? liveStatus?.regions ?? []} observations={dashboard?.safety.observations ?? []} loading={!liveStatus || !dashboard} />
          <div className="live-center-stack live-entry-stack">
            <PerceptionSourceCard scenario={scenario} status={liveStatus} uav={uav} loading={!liveStatus} />
          </div>
          <div className="live-right-stack"><VerdictCard status={liveStatus} cameras={dashboard?.cameras ?? []} segment={segment} loading={!liveStatus || !dashboard} /><DecisionPipeline status={liveStatus} /></div>
        </> : segment === 'active' ? <>
          <OccupancyGrid regions={scopedRegions} risks={scopedRisks} observations={scopedObservations} loading={!dashboard} scopeNote="仅 33 个非闸口区域" />
          <div className="live-center-stack live-active-stack">
            <PerceptionSourceCard scenario={scenario} status={liveStatus} uav={uav} loading={!liveStatus} />
            <ThresholdCard risks={scopedRisks} incidents={liveStatus?.incidents ?? []} regions={scopedRegions} observations={scopedObservations} onLocate={setSelectedRegion} />
          </div>
          <div className="live-right-stack"><VerdictCard status={liveStatus} cameras={dashboard?.cameras ?? []} segment={segment} loading={!liveStatus || !dashboard} /><DecisionPipeline status={liveStatus} /></div>
        </> : <>
          <OccupancyGrid regions={scenario?.regions ?? liveStatus?.regions ?? []} risks={dashboard?.safety.risks ?? []} observations={dashboard?.safety.observations ?? []} loading={!dashboard} />
          <div className="live-exit-center-stack">
          {liveStatus && mapStatus ? <section className="live-map-panel"><header><div><span>疏散路线图</span><h2>疏散路线图</h2></div><MapModeBadge mode={routeDisplayMode} routeCount={routeCount} /></header><MapLegend state={liveStatus.state.state} mode={routeDisplayMode} routeCount={routeCount} alerts={zoneAlerts} /><div className="cc-map-wrap"><NetworkMap map={scenario?.map} status={mapStatus} selectedRegion={selectedRegion} onSelectRegion={setSelectedRegion} allowRoutes={!error} zoom={mapZoom} setZoom={setMapZoom} center={mapCenter} setCenter={setMapCenter} showBackdrop={false} layers={layers} /><ZoneAlertOverlay alerts={zoneAlerts} regions={zoneAlertRegions} bounds={mapBounds} zoom={mapZoom} center={mapCenter} /><MapLineAnnotations state={liveStatus.state.state} mode={routeDisplayMode} routeCount={routeCount} criticalRegionIds={criticalRegionIds} /></div><div className="live-map-validation">{liveStatus.validation ? `独立校验：${liveStatus.validation.valid ? '通过' : '未通过'}` : '独立校验结果：暂无记录'} · 路线显示遵循后端安全状态 · 区域框色表示容量/密度原因，结构性风险不染色</div>{liveStatus.state.state === 'DEGRADED' ? <p className="live-map-degraded-hint" role="status">{degradedObservationHint((liveStatus.observations ?? []).length, scenario?.config.max_observation_age_seconds ?? null)}</p> : null}</section> : <section className="live-map-panel live-signal-offline">正在读取网络状态…</section>}
          </div>
          <div className="live-right-stack"><VerdictCard status={liveStatus} cameras={dashboard?.cameras ?? []} segment={segment} loading={!liveStatus || !dashboard} /><ExitOperations status={liveStatus} dashboard={dashboard} /></div>
        </>}
      </div>
      <LiveDataLegend />
      <LiveNotice notice={dashboard?.scenario.notice} />
    </main>
  </div>;
}
