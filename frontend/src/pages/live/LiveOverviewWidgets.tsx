/**
 * 现场总览（/live）五区块核心数据组件。
 * 所有数值均来自后端 SafetyStatus / Scenario 或只读三阳演示批次，绝不编造虚构数据，
 * 也不把三阳演示数据混入 44 区安全状态判定。
 */
import type { SafetyRegion, SafetyStatus } from '../../services/safetyApi';
import type { SanyangBatch, SanyangZone } from '../../services/sanyangApi';
import { latestValidObservations } from '../command-center/commandCenterUtils';

export interface LiveCrowdPoint {
  ts: string;
  label: string;
  total: number;
}

export interface LiveZoneRow {
  region: SafetyRegion;
  count: number | null;
  capacity: number;
  occupancy: number | null;
  density: number | null;
  riskLevel: string;
  trusted: boolean;
}

const RISK_LABEL: Record<string, string> = {
  normal: '正常',
  watch: '关注',
  high: '高风险',
  critical: '极高风险',
  unknown: '未知',
};

const RISK_COLOR: Record<string, string> = {
  normal: 'var(--ok)',
  watch: 'var(--warn)',
  high: 'var(--bad)',
  critical: 'var(--bad)',
  unknown: 'var(--faint)',
};

export function buildLiveZoneRows(regions: SafetyRegion[], status: SafetyStatus | null): LiveZoneRow[] {
  const latest = latestValidObservations(status?.observations ?? []);
  const riskById = new Map((status?.risks ?? []).map(risk => [risk.regionId, risk]));
  return regions
    .map(region => {
      const obs = latest.get(region.id);
      const risk = riskById.get(region.id);
      const count = obs ? obs.estimated_count : risk?.count ?? null;
      const capacity = Math.max(1, region.holding_capacity_persons);
      const occupancy = count !== null ? count / capacity : null;
      return {
        region,
        count,
        capacity,
        occupancy,
        density: obs ? obs.estimated_density : risk?.density ?? null,
        riskLevel: risk?.level ?? 'unknown',
        trusted: risk?.trusted ?? Boolean(obs?.valid),
      };
    })
    .sort((a, b) => {
      if (a.count !== null && b.count !== null && b.count !== a.count) return b.count - a.count;
      if (a.count !== null && b.count === null) return -1;
      if (a.count === null && b.count !== null) return 1;
      return b.capacity - a.capacity;
    });
}

export function LiveHotspotCard({
  rows,
  selectedRegion,
  onSelectRegion,
  degraded,
  sanyangBatch,
  sanyangZones,
}: {
  rows: LiveZoneRow[];
  selectedRegion: string | null;
  onSelectRegion: (id: string) => void;
  degraded: boolean;
  sanyangBatch: SanyangBatch | null;
  sanyangZones: SanyangZone[] | null;
}) {
  const peak = rows[0] ?? null;
  const focused = (selectedRegion ? rows.find(item => item.region.id === selectedRegion) : null) ?? peak;
  const hasSafetyObs = Boolean(focused && focused.count !== null);

  // 当 44 区尚无观测但三阳只读批次已加载时，单独展示三阳批次最高密度分区（明确标明只读仿真口径）
  const sanyangPeak = !hasSafetyObs && sanyangBatch?.regions.length
    ? [...sanyangBatch.regions].sort((a, b) => b.people_count_estimated - a.people_count_estimated)[0]
    : null;
  const sanyangZoneMeta = sanyangPeak && sanyangZones
    ? sanyangZones.find(z => z.zone_id === sanyangPeak.region_id) ?? null
    : null;

  if (!focused && !sanyangPeak) {
    return (
      <section className="lv-card lv-hotspot" aria-label="人最多区域热力聚焦">
        <div className="lv-card-head">
          <h3>人最多区域聚焦</h3>
          <span>等待数据</span>
        </div>
        <div className="lv-empty">正在等待后端区域观测…</div>
      </section>
    );
  }

  if (sanyangPeak) {
    const density = sanyangPeak.density_persons_m2;
    const tone = density >= 0.85 ? 'high' : density >= 0.4 ? 'watch' : 'normal';
    const dotColor = tone === 'high' ? 'var(--bad)' : tone === 'watch' ? 'var(--warn)' : 'var(--ok)';
    return (
      <section className="lv-card lv-hotspot" aria-label="人最多区域热力聚焦">
        <div className="lv-card-head">
          <h3>人最多区域热力聚焦</h3>
          <span>三阳批次 · 只读仿真</span>
        </div>
        <div className={`lv-hot-stage tone-${tone}`}>
          <svg className="lv-hot-svg" viewBox="0 0 260 108" aria-hidden="true">
            <defs>
              <radialGradient id="lv-hot-glow-sy" cx="50%" cy="50%" r="50%">
                <stop offset="0%" stopColor={tone === 'high' ? '#dc2626' : tone === 'watch' ? '#f59e0b' : '#059669'} stopOpacity="0.38" />
                <stop offset="100%" stopColor="#ffffff" stopOpacity="0" />
              </radialGradient>
            </defs>
            <circle cx="204" cy="54" r="46" fill="url(#lv-hot-glow-sy)" />
            <circle cx="204" cy="54" r="20" fill="none" stroke={dotColor} strokeOpacity="0.45" strokeWidth="1.5" />
            <circle cx="204" cy="54" r="6" fill={dotColor} />
          </svg>
          <div className="lv-hot-top">
            <strong className="lv-hot-name">{sanyangZoneMeta?.zone_name ?? sanyangPeak.region_id}</strong>
            <span className="lv-chip">{sanyangPeak.region_id} · 仿真真值</span>
            <div className="lv-hot-count tabular-nums">
              <strong>{Math.round(sanyangPeak.people_count_estimated).toLocaleString('zh-CN')}</strong>
              <small>人（面积 {Math.round(sanyangPeak.walkable_area_m2).toLocaleString('zh-CN')} m²）</small>
            </div>
          </div>
          <div className="lv-hot-foot">
            <div className="lv-hot-meta tabular-nums">
              <span>密度 {density.toFixed(3)} 人/m²</span>
              <span>进 {sanyangPeak.inflow_count} / 出 {sanyangPeak.outflow_count}</span>
            </div>
            <div className="lv-bar" aria-hidden="true">
              <i style={{ width: `${Math.min(100, Math.max(8, Math.round((density / 1.0) * 100)))}%`, background: dotColor }} />
            </div>
          </div>
        </div>
      </section>
    );
  }

  const item = focused!;
  const pct = item.occupancy !== null ? Math.min(100, Math.round(item.occupancy * 1000) / 10) : null;
  const tone =
    item.riskLevel === 'critical' || item.riskLevel === 'high'
      ? 'high'
      : item.riskLevel === 'watch'
        ? 'watch'
        : item.count !== null
          ? 'normal'
          : 'unknown';

  return (
    <section className="lv-card lv-hotspot" aria-label="人最多区域热力聚焦">
      <div className="lv-card-head">
        <h3>{selectedRegion && peak && selectedRegion !== peak.region.id ? '选中区域热力' : '人最多区域热力聚焦'}</h3>
        {selectedRegion && peak && selectedRegion !== peak.region.id ? (
          <button type="button" className="lv-link-btn" onClick={() => onSelectRegion(peak.region.id)}>
            回到峰值区
          </button>
        ) : (
          <span>{item.count !== null ? '峰值自动锁定' : '等待观测'}</span>
        )}
      </div>

      <button
        type="button"
        className={`lv-hot-stage tone-${tone}`}
        onClick={() => onSelectRegion(item.region.id)}
        aria-label={`定位 ${item.region.name}`}
      >
        <svg className="lv-hot-svg" viewBox="0 0 260 108" aria-hidden="true">
          <defs>
            <radialGradient id="lv-hot-glow" cx="50%" cy="50%" r="50%">
              <stop
                offset="0%"
                stopColor={tone === 'high' ? '#dc2626' : tone === 'watch' ? '#f59e0b' : tone === 'normal' ? '#059669' : '#64748b'}
                stopOpacity={item.count !== null ? 0.42 : 0.16}
              />
              <stop offset="100%" stopColor="#ffffff" stopOpacity="0" />
            </radialGradient>
          </defs>
          <circle cx="204" cy="54" r={item.count !== null ? 48 : 34} fill="url(#lv-hot-glow)" />
          <circle
            cx="204"
            cy="54"
            r={item.count !== null ? 22 : 16}
            fill="none"
            stroke={RISK_COLOR[item.riskLevel] ?? 'var(--faint)'}
            strokeOpacity="0.45"
            strokeWidth="1.5"
            strokeDasharray={item.trusted ? undefined : '4 3'}
          />
          <circle cx="204" cy="54" r="6" fill={RISK_COLOR[item.riskLevel] ?? 'var(--faint)'} />
        </svg>

        <div className="lv-hot-top">
          <strong className="lv-hot-name">{item.region.name}</strong>
          <span className={`lv-chip risk-${item.riskLevel}`}>
            {RISK_LABEL[item.riskLevel] ?? '未知'}
            {degraded || !item.trusted ? ' · 待核实' : ''}
          </span>
          <div className="lv-hot-count tabular-nums">
            <strong className={item.count === null ? 'is-empty' : undefined}>
              {item.count !== null ? item.count.toLocaleString('zh-CN') : '待观测'}
            </strong>
            <small>/ {item.capacity.toLocaleString('zh-CN')} 人</small>
          </div>
        </div>

        <div className="lv-hot-foot">
          <div className="lv-hot-meta tabular-nums">
            <span>容量占用 {pct !== null ? `${pct}%` : '—'}</span>
            <span>密度 {item.density !== null ? `${item.density.toFixed(2)} 人/m²` : '—'}</span>
          </div>
          <div className="lv-bar" aria-hidden="true">
            <i
              style={{
                width: `${Math.max(pct ?? 0, item.count ? 4 : 0)}%`,
                background: RISK_COLOR[item.riskLevel] ?? 'var(--faint)',
              }}
            />
          </div>
        </div>
      </button>
    </section>
  );
}

export function LiveTotalCard({
  count,
  capacity,
  source,
  status,
}: {
  count: number | null;
  capacity: number | null;
  source: string;
  status: SafetyStatus | null;
}) {
  const ratio = count !== null && capacity && capacity > 0 ? Math.round((count / capacity) * 1000) / 10 : null;
  const exits = status?.exits ?? [];
  const openExits = exits.filter(e => e.effective_status === 'open' && e.usable);
  const featured = (openExits.length > 0 ? openExits : exits).slice(0, 2);

  return (
    <section className="lv-card lv-total" aria-label="现场总人数与重点闸口速率">
      <div className="lv-card-head">
        <h3>现场总人数</h3>
        <span className="tabular-nums">
          最大承载 {capacity !== null ? `${capacity.toLocaleString('zh-CN')} 人` : '—'}
        </span>
      </div>

      <div className="lv-hero-row">
        <strong className={`lv-hero-num tabular-nums${count === null ? ' is-empty' : ''}`}>
          {count !== null ? count.toLocaleString('zh-CN') : '待观测'}
        </strong>
        {count !== null ? <span className="lv-hero-unit">人</span> : null}
        {ratio !== null ? (
          <span className={`lv-cap-pill tabular-nums ${ratio >= 85 ? 'tone-bad' : ratio >= 65 ? 'tone-warn' : 'tone-ok'}`}>
            占用 {ratio}%
          </span>
        ) : null}
      </div>

      <p className="lv-hero-note">
        {status?.state.state === 'DEGRADED' ? '感知降级 · 数据可能过期或待核实' : `观测口径：${source}`}
      </p>

      <div className="lv-gate-grid">
        {featured.map(exit => {
          const perSec = exit.capacity_per_min !== null ? (exit.capacity_per_min / 60).toFixed(1) : '未知';
          return (
            <div key={exit.id} className="lv-gate-pill">
              <small title={exit.name}>{exit.name}</small>
              <strong className="tabular-nums">{perSec === '未知' ? '容量未知' : `${perSec} 人/s`}</strong>
              <span>{exit.usable ? '额定通行上限' : '当前关闭'}</span>
            </div>
          );
        })}
      </div>
    </section>
  );
}

export function LiveTrendCard({
  history,
  maxCapacity,
  degraded,
}: {
  history: LiveCrowdPoint[];
  maxCapacity: number;
  degraded: boolean;
}) {
  const width = 280;
  const height = 132;
  const pad = { top: 24, right: 10, bottom: 20, left: 54 };
  const plotW = width - pad.left - pad.right;
  const plotH = height - pad.top - pad.bottom;

  const safeCap = Math.max(maxCapacity, 100);
  const maxObs = history.reduce((m, p) => Math.max(m, p.total), 0);
  const yMax = Math.max(safeCap * 1.15, maxObs * 1.15, 100);
  const yOf = (v: number) => pad.top + plotH - (Math.min(Math.max(v, 0), yMax) / yMax) * plotH;
  const capY = yOf(safeCap);

  const coords = history.map((pt, idx) => ({
    x: history.length === 1 ? pad.left + plotW : pad.left + (idx / Math.max(1, history.length - 1)) * plotW,
    y: yOf(pt.total),
    pt,
  }));

  const linePath = coords.map((c, idx) => `${idx === 0 ? 'M' : 'L'} ${c.x.toFixed(1)} ${c.y.toFixed(1)}`).join(' ');
  const areaPath =
    coords.length > 1
      ? `${linePath} L ${coords[coords.length - 1].x.toFixed(1)} ${(pad.top + plotH).toFixed(1)} L ${coords[0].x.toFixed(1)} ${(pad.top + plotH).toFixed(1)} Z`
      : '';
  const latest = coords[coords.length - 1];

  return (
    <section className="lv-card lv-trend" aria-label="总人数趋势与最大承载线">
      <div className="lv-card-head">
        <h3>总人数趋势</h3>
        <span>{degraded ? '观测降级' : `已采 ${history.length} 帧`}</span>
      </div>
      <svg className="lv-trend-svg" viewBox={`0 0 ${width} ${height}`} role="img" aria-label={`总人数变化趋势，最大人数线 ${safeCap} 人`}>
        <line x1={pad.left} y1={pad.top + plotH} x2={width - pad.right} y2={pad.top + plotH} className="lv-axis-line" />
        <line x1={pad.left} y1={pad.top + plotH / 2} x2={width - pad.right} y2={pad.top + plotH / 2} className="lv-grid-line" />
        <line x1={pad.left} y1={capY} x2={width - pad.right} y2={capY} className="lv-cap-line" />
        <text x={width - pad.right} y={Math.max(13, capY - 6)} textAnchor="end" className="lv-cap-label">
          最大人数线 {safeCap.toLocaleString('zh-CN')}
        </text>
        <text x={pad.left - 6} y={pad.top + plotH + 3} textAnchor="end" className="lv-axis-text">0</text>
        <text x={pad.left - 6} y={capY + 3} textAnchor="end" className="lv-axis-text">
          {safeCap.toLocaleString('zh-CN')}
        </text>
        {coords.length === 0 ? (
          <text x={pad.left + plotW / 2} y={pad.top + plotH / 2 + 4} textAnchor="middle" className="lv-empty-svg">
            等待观测序列写入…
          </text>
        ) : (
          <>
            {areaPath ? <path d={areaPath} className="lv-trend-area" /> : null}
            {coords.length > 1 ? <path d={linePath} className="lv-trend-line" /> : null}
            {coords.map((c, idx) => (
              <circle key={`${c.pt.ts}-${idx}`} cx={c.x} cy={c.y} r={idx === coords.length - 1 ? 4.5 : 2.5} className={idx === coords.length - 1 ? 'lv-dot-last' : 'lv-dot'}>
                <title>{`${c.pt.label} · ${c.pt.total.toLocaleString('zh-CN')} 人`}</title>
              </circle>
            ))}
            {latest ? (
              <text x={Math.min(latest.x, width - pad.right - 2)} y={Math.max(pad.top + 10, latest.y - 8)} textAnchor="end" className="lv-latest">
                {latest.pt.total.toLocaleString('zh-CN')} 人
              </text>
            ) : null}
          </>
        )}
      </svg>
    </section>
  );
}

export function LiveRiskDonutCard({ regions, status }: { regions: SafetyRegion[]; status: SafetyStatus | null }) {
  const total = Math.max(1, regions.length);
  const counts = { normal: 0, watch: 0, high: 0, unknown: 0 };
  for (const region of regions) {
    const risk = status?.risks.find(r => r.regionId === region.id);
    if (!risk || !risk.trusted || risk.level === 'unknown') counts.unknown += 1;
    else if (risk.level === 'high' || risk.level === 'critical') counts.high += 1;
    else if (risk.level === 'watch') counts.watch += 1;
    else counts.normal += 1;
  }

  const radius = 30;
  const circ = 2 * Math.PI * radius;
  const segments = [
    { key: 'normal', label: '正常', count: counts.normal, color: 'var(--ok)' },
    { key: 'watch', label: '关注', count: counts.watch, color: 'var(--warn)' },
    { key: 'high', label: '高风险', count: counts.high, color: 'var(--bad)' },
    { key: 'unknown', label: '未知/待核实', count: counts.unknown, color: 'var(--border-strong)' },
  ];
  let offset = 0;

  return (
    <section className="lv-card lv-donut-card" aria-label="区域风险分布">
      <div className="lv-card-head">
        <h3>区域风险分布</h3>
        <span className="tabular-nums">{regions.length} 个区域</span>
      </div>
      <div className="lv-donut-wrap">
        <svg viewBox="0 0 84 84" width="78" height="78" aria-hidden="true">
          <circle cx="42" cy="42" r={radius} fill="none" stroke="var(--panel-2)" strokeWidth="11" />
          {segments.filter(s => s.count > 0).map(seg => {
            const len = (seg.count / total) * circ;
            const node = (
              <circle
                key={seg.key}
                cx="42"
                cy="42"
                r={radius}
                fill="none"
                stroke={seg.color}
                strokeWidth="11"
                strokeDasharray={`${len} ${circ}`}
                strokeDashoffset={-offset}
                transform="rotate(-90 42 42)"
              />
            );
            offset += len;
            return node;
          })}
          <text x="42" y="45" textAnchor="middle" className="lv-donut-center">
            {regions.length}
          </text>
        </svg>
        <ul className="lv-donut-legend">
          {segments.map(seg => (
            <li key={seg.key}>
              <span><i style={{ background: seg.color }} aria-hidden="true" />{seg.label}</span>
              <strong className="tabular-nums">{seg.count} 区</strong>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}

export function LiveZoneLedgerCard({
  rows,
  selectedRegion,
  onSelectRegion,
}: {
  rows: LiveZoneRow[];
  selectedRegion: string | null;
  onSelectRegion: (id: string) => void;
}) {
  return (
    <section className="lv-card lv-ledger-card" aria-label="各区域人数与容量">
      <div className="lv-card-head">
        <h3>各区域人数与容量</h3>
        <span className="tabular-nums">{rows.length} 区 · 点击定位</span>
      </div>
      <div className="lv-ledger-list">
        {rows.map((item, idx) => {
          const pct = item.occupancy !== null ? Math.min(100, Math.round(item.occupancy * 100)) : null;
          const active = item.region.id === selectedRegion;
          const isPeak = idx === 0 && item.count !== null && item.count > 0;
          return (
            <button
              key={item.region.id}
              type="button"
              className={`lv-ledger-row${active ? ' is-selected' : ''}${isPeak ? ' is-peak' : ''}`}
              aria-pressed={active}
              onClick={() => onSelectRegion(item.region.id)}
            >
              <div className="lv-ledger-top">
                <span className="lv-ledger-name">{item.region.name}</span>
                <strong className="tabular-nums">
                  {item.count !== null ? `${item.count.toLocaleString('zh-CN')} 人` : '—'}
                </strong>
              </div>
              <div className="lv-ledger-sub tabular-nums">
                <span>容量 {item.capacity.toLocaleString('zh-CN')} 人</span>
                <span>{pct !== null ? `${pct}%` : RISK_LABEL[item.riskLevel] ?? '未知'}</span>
              </div>
              <div className="lv-bar" aria-hidden="true">
                <i
                  style={{
                    width: `${Math.max(pct ?? 0, item.count ? 4 : 0)}%`,
                    background: RISK_COLOR[item.riskLevel] ?? 'var(--faint)',
                  }}
                />
              </div>
            </button>
          );
        })}
      </div>
    </section>
  );
}
