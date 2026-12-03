import { useCallback, useEffect, useMemo, useState } from 'react';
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
import SanyangMap from '../sanyang/components/SanyangMap';
import DayCurvePanel from '../sanyang/components/DayCurvePanel';
import SamplePlaybackPanel from '../sanyang/components/SamplePlaybackPanel';
import RegionTable from '../sanyang/components/RegionTable';
import { useSanyangData } from '../sanyang/useSanyangData';
import {
  MAP_MIN_ZOOM,
  degradedObservationHint,
  deriveOccupancyRisk,
  deriveZoneAlert,
  excludeGatePlazaRegions,
  latestValidObservations,
  mapViewportBounds,
  resolveRouteDisplayMode,
  sumLatestObservationCounts,
} from '../command-center/commandCenterUtils';
import safetyApi, { type SafetyScenarioSummary, type SafetyStatus, type SafetyUavSummary } from '../../services/safetyApi';
import mvpApi, { type MvpDashboard, type StaffMember } from '../../services/mvpApi';
import {
  buildLiveZoneRows,
  LiveHotspotCard,
  LiveRiskDonutCard,
  LiveTotalCard,
  LiveTrendCard,
  LiveZoneLedgerCard,
  type LiveCrowdPoint,
} from './LiveOverviewWidgets';
import './LivePage.css';
import '../command-center/CommandCenterPage.css';

const segmentKey = 'skyguard-time-segment';
function readSegment(): TimeSegment {
  const value = localStorage.getItem(segmentKey);
  return value === 'active' || value === 'exit' ? value : 'entry';
}

const STATE_LABEL: Record<string, string> = {
  NORMAL: '常态运行',
  REROUTE: '事件重构',
  DEGRADED: '感知降级',
  REJECT: '安全拒绝',
};

function DecisionPipeline({ status }: { status: SafetyStatus | null }) {
  const planNames: Record<string, string> = { feasible: '可行', partial: '部分可行', infeasible: '不可行' };
  const stages = [
    ['观测', status ? `${status.observations.length} 条` : '—'],
    ['风险评估', status?.risk_summary.highest ?? '—'],
    ['容量规划', planNames[status?.candidate_plan?.status ?? status?.plan?.status ?? ''] ?? '—'],
    ['独立校验', status?.validation ? (status.validation.valid ? '通过' : '未通过') : '—'],
    ['四态决策', STATE_LABEL[status?.state.state ?? ''] ?? '—'],
  ];
  return (
    <section className="live-pipeline">
      <header>
        <div>
          <h2>安全决策引擎</h2>
        </div>
        <small>GET /api/v1/safety/status</small>
      </header>
      <ol>
        {stages.map(([label, value], index) => (
          <li key={label}>
            <i>{index + 1}</i>
            <span>{label}</span>
            <strong>{value}</strong>
          </li>
        ))}
      </ol>
      <p>{status ? status.state.headline : '暂无安全状态数据'}</p>
    </section>
  );
}

function ExitOperations({ status, dashboard }: { status: SafetyStatus | null; dashboard: MvpDashboard | null }) {
  const plan = status?.plan ?? status?.candidate_plan ?? null;
  const activeOrders = dashboard?.work_orders.filter(order => !['COMPLETED', 'FAILED', 'REJECTED'].includes(order.status)) ?? [];
  return (
    <section className="live-exit-ops">
      <header>
        <div>
          <h2>疏散任务与工单</h2>
        </div>
        <small>安全方案 + 业务工单</small>
      </header>
      <div className="live-exit-kpis">
        <div><span>方案状态</span><strong>{plan?.status ?? '—'}</strong></div>
        <div><span>已分配</span><strong>{plan ? `${plan.evacuated_persons}/${plan.total_persons}` : '—'}</strong></div>
        <div><span>活动工单</span><strong>{dashboard ? activeOrders.length : '—'}</strong></div>
      </div>
      <h3>出口分配</h3>
      {plan?.exit_totals.length ? (
        <ul>
          {plan.exit_totals.map(item => (
            <li key={item.exit_id}><span>{item.exit_id}</span><strong>{item.persons} 人</strong></li>
          ))}
        </ul>
      ) : (
        <p className="live-empty">暂无出口分配数据</p>
      )}
      <h3>审批中心与工单</h3>
      {activeOrders.length ? (
        <ul>
          {activeOrders.slice(0, 5).map(order => (
            <li key={order.id}><span>{order.title}</span><strong>{order.status}{order.stale ? ' · stale' : ''}</strong></li>
          ))}
        </ul>
      ) : (
        <p className="live-empty">暂无活动工单</p>
      )}
    </section>
  );
}

type MapMode = 'sanyang' | 'topology';
type DetailTab = 'none' | 'ops' | 'routes' | 'sanyang_detail';

export default function LivePage() {
  const [segment, setSegment] = useState<TimeSegment>(readSegment);
  const [mapMode, setMapMode] = useState<MapMode>('sanyang');
  const [detailTab, setDetailTab] = useState<DetailTab>('none');
  const [status, setStatus] = useState<SafetyStatus | null>(null);
  const [scenario, setScenario] = useState<SafetyScenarioSummary | null>(null);
  const [dashboard, setDashboard] = useState<MvpDashboard | null>(null);
  const [staff, setStaff] = useState<StaffMember[]>([]);
  const [uav, setUav] = useState<SafetyUavSummary | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [crowdHistory, setCrowdHistory] = useState<LiveCrowdPoint[]>([]);
  const [mapZoom, setMapZoom] = useState(MAP_MIN_ZOOM);
  const [mapCenter, setMapCenter] = useState<{ x: number; y: number } | null>(null);
  const [selectedRegion, setSelectedRegion] = useState<string | null>(null);
  const [sanyangIndex, setSanyangIndex] = useState(0);

  const sanyang = useSanyangData();
  const sanyangCurrent = sanyang.batches[sanyangIndex] ?? null;

  const layers = { landmarks: true, regions: true, risks: true, corridors: true, validated: true, candidate: true, incidents: true };

  const refresh = useCallback(async () => {
    const [statusR, dashR, scenR, staffR, uavR] = await Promise.allSettled([
      safetyApi.status(),
      mvpApi.dashboard(),
      safetyApi.scenario(),
      mvpApi.staff(),
      safetyApi.uav(),
    ]);
    if (statusR.status === 'fulfilled') setStatus(statusR.value);
    if (dashR.status === 'fulfilled') setDashboard(dashR.value);
    if (scenR.status === 'fulfilled') setScenario(scenR.value);
    if (staffR.status === 'fulfilled') setStaff(staffR.value);
    if (uavR.status === 'fulfilled') setUav(uavR.value);

    const nextLive = dashR.status === 'fulfilled' ? dashR.value.safety : statusR.status === 'fulfilled' ? statusR.value : null;
    if (nextLive) {
      const nextCount = sumLatestObservationCounts(nextLive.observations ?? []);
      if (nextCount !== null) {
        const ts = nextLive.state.decided_at || new Date().toISOString();
        const label = new Date(ts).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit', hour12: false });
        setCrowdHistory(prev => {
          const last = prev[prev.length - 1];
          if (last && last.total === nextCount && last.ts === ts) return prev;
          return [...prev, { ts, label, total: nextCount }].slice(-18);
        });
      }
    }

    const coreFailed = statusR.status === 'rejected' && dashR.status === 'rejected';
    setError(coreFailed ? ((statusR.reason as Error)?.message ?? '核心接口读取失败') : null);
  }, []);

  useEffect(() => {
    void refresh();
    const timer = window.setInterval(() => void refresh(), 5000);
    return () => window.clearInterval(timer);
  }, [refresh]);

  const liveStatus = dashboard?.safety ?? status;
  const latestByRegion = latestValidObservations(liveStatus?.observations ?? []);
  const latestCount = sumLatestObservationCounts(liveStatus?.observations ?? []);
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

  const capacity = scenario ? mapRegions.reduce((sum, region) => sum + region.holding_capacity_persons, 0) : null;
  const latestObservedAt = [...latestByRegion.values()].reduce<string | null>(
    (latest, observation) => (!latest || Date.parse(observation.observed_at) > Date.parse(latest) ? observation.observed_at : latest),
    null,
  );
  const observationSource = latestByRegion.size === 0
    ? '暂无观测'
    : [...latestByRegion.values()].some(item => item.source === 'simulation')
      ? '演示数据'
      : `采样于 ${new Date(latestObservedAt!).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit', hour12: false })}`;

  const routeDisplayMode = resolveRouteDisplayMode(liveStatus, !error);
  const routeCount = routeDisplayMode === 'validated'
    ? liveStatus?.plan?.routes.length ?? 0
    : routeDisplayMode === 'candidate'
      ? liveStatus?.candidate_plan?.routes.length ?? 0
      : 0;
  const mapStatus = liveStatus
    ? { ...liveStatus, risks: deriveOccupancyRisk(mapRegions, liveStatus.observations, liveStatus.risks) }
    : null;
  const zoneAlertRegions = mapStatus?.regions ?? mapRegions;
  const zoneAlerts = deriveZoneAlert(zoneAlertRegions, liveStatus?.observations ?? [], liveStatus?.risks ?? []);
  const mapBounds = mapViewportBounds(zoneAlertRegions);
  const criticalRegionIds = mapStatus?.risks.filter(risk => risk.level === 'critical').map(risk => risk.regionId) ?? [];

  const zoneRows = useMemo(() => buildLiveZoneRows(scopedRegions, liveStatus), [scopedRegions, liveStatus]);

  const overnightPersons = useMemo(() => {
    if (sanyang.batches.length === 0) return null;
    const sum = sanyang.batches.reduce((total, batch) => total + batch.total_people, 0);
    return Math.round((sum / sanyang.batches.length) * 10) / 10;
  }, [sanyang.batches]);

  const playbackPeaks = useMemo(() => {
    const metrics = sanyang.summary?.metrics;
    if (!metrics) return null;
    return {
      chrysanthemumTime: metrics.afternoon_peak_time_bj,
      chrysanthemum: metrics.afternoon_chrysanthemum_peak,
      eveningTime: metrics.evening_peak_time_bj,
      evening: metrics.evening_all_day_peak,
    };
  }, [sanyang.summary]);

  const safetyState = liveStatus?.state.state ?? 'DEGRADED';
  const activePlan = liveStatus?.plan ?? liveStatus?.candidate_plan ?? null;
  const openExitCount = (liveStatus?.exits ?? []).filter(e => e.effective_status === 'open' && e.usable).length;

  return (
    <div className="live-page">
      <TopBar showSegments onSegmentChange={next => {
        setSegment(next);
        if (next === 'exit') setMapMode('topology');
      }} />

      <main className="live-content">
        {/* 顶栏态势条：现场标识 + 唯一安全四态徽章 + 演示注入 */}
        <section className="lv-header-bar" aria-label="现场总览状态栏">
          <div className="lv-header-left">
            <h1>现场总览</h1>
            <span className="lv-scene-pill">
              {scenario?.name ?? '武汉汉口江滩 · 三阳广场核心区'}
            </span>
            <span className={`lv-state-pill state-${safetyState.toLowerCase()}`} role="status">
              <strong>{safetyState}</strong>
              <span>{STATE_LABEL[safetyState] ?? safetyState}</span>
            </span>
          </div>
          <div className="lv-header-actions">
            <DemoInjectButton
              scenario={scenario}
              regions={mapRegions}
              status={liveStatus}
              onDone={refresh}
            />
          </div>
        </section>

        {error ? (
          <p className="live-error" role="alert">
            当前数据读取失败：{error}；请勿将缓存或空值视为实时状态。
          </p>
        ) : null}

        {/* 五区块核心首屏网格 */}
        <section className="lv-overview-grid" aria-label="现场核心态势">
          {/* 中左主列：三阳广场地图（或 44 区疏散拓扑）+ 底部双卡 */}
          <div className="lv-col-main">
            <section className="lv-card lv-map-card" aria-label="现场主地图">
              <div className="lv-card-head lv-map-head">
                <div>
                  <h3>{mapMode === 'sanyang' ? '三阳广场 · 空间底图与机位覆盖' : '44 区疏散路线拓扑'}</h3>
                  <p className="lv-sub">
                    {mapMode === 'sanyang'
                      ? '默认展示三阳核心段底图（28 机位 / 14 闸口，独立只读仿真口径，不替代 44 区安全判定）'
                      : '后端实时安全拓扑 · 路线显示严格遵循四态状态机与独立校验'}
                  </p>
                </div>
                <div className="lv-mode-switch" role="group" aria-label="切换主地图视图">
                  <button
                    type="button"
                    aria-pressed={mapMode === 'sanyang'}
                    onClick={() => setMapMode('sanyang')}
                  >
                    三阳广场底图
                  </button>
                  <button
                    type="button"
                    aria-pressed={mapMode === 'topology'}
                    onClick={() => setMapMode('topology')}
                  >
                    44 区疏散拓扑
                  </button>
                </div>
              </div>

              <div className="lv-map-stage">
                {mapMode === 'sanyang' ? (
                  <SanyangMap
                    map={sanyang.map}
                    cameras={sanyang.cameras}
                    gates={sanyang.gates}
                    batch={sanyangCurrent}
                    loading={sanyang.loading}
                    mapError={sanyang.errors.map ?? null}
                    camerasError={sanyang.errors.cameras ?? null}
                    gatesError={sanyang.errors.gates ?? null}
                  />
                ) : liveStatus && mapStatus ? (
                  <div className="lv-topology-wrap">
                    <div className="lv-topology-meta">
                      <MapModeBadge mode={routeDisplayMode} routeCount={routeCount} />
                      <MapLegend state={liveStatus.state.state} mode={routeDisplayMode} routeCount={routeCount} alerts={zoneAlerts} />
                    </div>
                    <div className="cc-map-wrap">
                      <NetworkMap
                        map={scenario?.map}
                        status={mapStatus}
                        selectedRegion={selectedRegion}
                        onSelectRegion={setSelectedRegion}
                        allowRoutes={!error}
                        zoom={mapZoom}
                        setZoom={setMapZoom}
                        center={mapCenter}
                        setCenter={setMapCenter}
                        showBackdrop={false}
                        layers={layers}
                      />
                      <ZoneAlertOverlay alerts={zoneAlerts} regions={zoneAlertRegions} bounds={mapBounds} zoom={mapZoom} center={mapCenter} />
                      <MapLineAnnotations state={liveStatus.state.state} mode={routeDisplayMode} routeCount={routeCount} criticalRegionIds={criticalRegionIds} />
                    </div>
                    {liveStatus.state.state === 'DEGRADED' ? (
                      <p className="live-map-degraded-hint">
                        {degradedObservationHint((liveStatus.observations ?? []).length, scenario?.config.max_observation_age_seconds ?? null)}
                      </p>
                    ) : null}
                  </div>
                ) : (
                  <div className="lv-empty">正在读取安全网络拓扑…</div>
                )}
              </div>
            </section>

            <div className="lv-sub-split">
              <LiveHotspotCard
                rows={zoneRows}
                selectedRegion={selectedRegion}
                onSelectRegion={id => {
                  setSelectedRegion(id);
                  setMapMode('topology');
                }}
                degraded={safetyState === 'DEGRADED'}
                sanyangBatch={sanyangCurrent}
                sanyangZones={sanyang.summary?.zones ?? null}
              />

              <section className="lv-card lv-decision-card" aria-label="安全决策与校验摘要">
                <div className="lv-card-head">
                  <h3>安全决策与出口分配</h3>
                  <button
                    type="button"
                    className="lv-link-btn"
                    onClick={() => setDetailTab(cur => (cur === 'routes' ? 'none' : 'routes'))}
                  >
                    {detailTab === 'routes' ? '收起详情' : '展开详情'}
                  </button>
                </div>
                <div className="lv-decision-top">
                  <span className={`lv-val-badge ${liveStatus?.validation?.valid ? 'is-ok' : 'is-bad'}`}>
                    {liveStatus?.validation
                      ? liveStatus.validation.valid
                        ? '独立校验通过'
                        : '独立校验未通过'
                      : '尚无校验记录'}
                  </span>
                  <span className="lv-decision-headline">
                    {liveStatus?.state.headline ?? '正在连接后端安全决策服务…'}
                  </span>
                </div>
                <dl className="lv-decision-rows">
                  <div>
                    <dt>可信观测区域</dt>
                    <dd className="tabular-nums">
                      {(liveStatus?.risks ?? []).filter(r => r.trusted).length} / {mapRegions.length} 区
                    </dd>
                  </div>
                  <div>
                    <dt>疏散分配</dt>
                    <dd className="tabular-nums">
                      {activePlan
                        ? `${activePlan.evacuated_persons} / ${activePlan.total_persons} 人`
                        : '暂无可发布方案'}
                    </dd>
                  </div>
                  <div>
                    <dt>可用闸口</dt>
                    <dd className="tabular-nums">
                      {openExitCount} / {(liveStatus?.exits ?? []).length} 处
                    </dd>
                  </div>
                  <div>
                    <dt>人工协同</dt>
                    <dd>
                      {liveStatus?.state.requires_operator_action ? '需要人工介入' : '常态值守'}
                    </dd>
                  </div>
                </dl>
              </section>
            </div>
          </div>

          {/* 中右数据列：总人数 + 总人数趋势（含最大人数线）+ 区域风险分布 */}
          <div className="lv-col-mid">
            <LiveTotalCard
              count={latestCount}
              capacity={capacity}
              source={observationSource}
              status={liveStatus}
            />
            <LiveTrendCard
              history={crowdHistory}
              maxCapacity={capacity ?? 1000}
              degraded={safetyState === 'DEGRADED'}
            />
            <LiveRiskDonutCard regions={scopedRegions} status={liveStatus} />
          </div>

          {/* 最右列：各区域人数与容量 */}
          <div className="lv-col-right">
            <LiveZoneLedgerCard
              rows={zoneRows}
              selectedRegion={selectedRegion}
              onSelectRegion={id => {
                setSelectedRegion(id);
                setMapMode('topology');
              }}
            />
          </div>
        </section>

        {/* 二级按需展开工作区（避免把次级表格、回放、工单全部堆在首屏） */}
        <section className="lv-secondary-bar" aria-label="展开详细运营模块">
          <div className="lv-secondary-tabs" role="tablist">
            <button
              type="button"
              role="tab"
              aria-selected={detailTab === 'ops'}
              className={detailTab === 'ops' ? 'is-active' : undefined}
              onClick={() => setDetailTab(cur => (cur === 'ops' ? 'none' : 'ops'))}
            >
              值守名册、感知源与阈值告警
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={detailTab === 'routes'}
              className={detailTab === 'routes' ? 'is-active' : undefined}
              onClick={() => setDetailTab(cur => (cur === 'routes' ? 'none' : 'routes'))}
            >
              安全决策引擎、占用网格与工单
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={detailTab === 'sanyang_detail'}
              className={detailTab === 'sanyang_detail' ? 'is-active' : undefined}
              onClick={() => setDetailTab(cur => (cur === 'sanyang_detail' ? 'none' : 'sanyang_detail'))}
            >
              三阳全天曲线、样例回放与 12 分区表
            </button>
          </div>
          {detailTab !== 'none' ? (
            <button type="button" className="lv-link-btn" onClick={() => setDetailTab('none')}>
              收起详细区
            </button>
          ) : (
            <span className="lv-secondary-hint">点击按需展开值守、工单或三阳全天曲线明细</span>
          )}
        </section>

        {detailTab === 'ops' ? (
          <div className="lv-detail-grid">
            <DutyTable
              exits={liveStatus?.exits ?? []}
              staff={staff}
              regions={mapRegions}
              observations={dashboard?.safety.observations ?? []}
              loading={!liveStatus || !dashboard}
            />
            <div className="lv-detail-stack">
              <PerceptionSourceCard scenario={scenario} status={liveStatus} uav={uav} loading={!liveStatus} />
              <ThresholdCard
                risks={scopedRisks}
                incidents={liveStatus?.incidents ?? []}
                regions={scopedRegions}
                observations={scopedObservations}
                onLocate={id => {
                  setSelectedRegion(id);
                  setMapMode('topology');
                }}
              />
            </div>
          </div>
        ) : null}

        {detailTab === 'routes' ? (
          <div className="lv-detail-grid">
            <OccupancyGrid
              regions={scopedRegions}
              risks={scopedRisks}
              observations={scopedObservations}
              loading={!dashboard}
              scopeNote={segment === 'active' ? '仅 33 个非闸口区域' : undefined}
            />
            <div className="lv-detail-stack">
              <VerdictCard status={liveStatus} cameras={dashboard?.cameras ?? []} segment={segment} loading={!liveStatus || !dashboard} />
              <DecisionPipeline status={liveStatus} />
              <ExitOperations status={liveStatus} dashboard={dashboard} />
            </div>
          </div>
        ) : null}

        {detailTab === 'sanyang_detail' ? (
          <div className="lv-detail-grid">
            <DayCurvePanel
              summary={sanyang.summary}
              overnightPersons={overnightPersons}
              loading={sanyang.loading}
              error={sanyang.errors.summary ?? null}
            />
            <div className="lv-detail-stack">
              <SamplePlaybackPanel
                batches={sanyang.batches}
                total={sanyang.batchTotal}
                index={sanyangIndex}
                onChange={setSanyangIndex}
                loading={sanyang.loading}
                error={sanyang.errors.batches ?? null}
                peaks={playbackPeaks}
              />
              <RegionTable
                batch={sanyangCurrent}
                zones={sanyang.summary?.zones ?? null}
                loading={sanyang.loading}
                error={sanyang.errors.batches ?? null}
              />
            </div>
          </div>
        ) : null}

        <footer className="live-notice">
          {dashboard?.scenario.notice ?? '场景数据来自后端；场景参数与三阳演示数据均为合成/估算值，未现场标定。'} · 研究原型，不用于真实应急指挥
        </footer>
      </main>
    </div>
  );
}
