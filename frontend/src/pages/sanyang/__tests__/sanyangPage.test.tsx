/**
 * 三阳广场演示组件渲染测试。
 *
 * 夹具说明：用例中的分区名 / 闸口名 / 面积 / 密度 / metrics 数字均取自
 * `data/sanyang/` 实际数据包（535 feature / 28 机位 / 14 闸口 / 12 分区），
 * 但只保留渲染所需的最小要素，避免把 2.2 MB 原始数据打进前端测试包。
 * 真实数据包的端到端渲染（535 feature / 28 FOV / 14 闸口 / 60 批次）由
 * `npm run build` + Playwright 页面核验和后端 sanyang-api 契约测试覆盖。
 */
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { useState } from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import SanyangPage from '../SanyangPage';
import DayCurvePanel from '../components/DayCurvePanel';
import RegionTable from '../components/RegionTable';
import SamplePlaybackPanel from '../components/SamplePlaybackPanel';
import SanyangMap, { MAP_WIDTH, viewBoundsOf } from '../components/SanyangMap';
import {
  HANKOU_FULL_BOUNDS,
  SANYANG_CORE_BOUNDS,
  SANYANG_FULL_BOUNDS,
  boundsIntersect,
  canvasHeight,
  geometryBox,
  makeProjection,
} from '../sanyangBounds';
import type {
  SanyangBatch,
  SanyangCamera,
  SanyangCameraResponse,
  SanyangFeature,
  SanyangFeatureCollection,
  SanyangGate,
  SanyangGateResponse,
  SanyangLonLat,
  SanyangRegionState,
  SanyangSummary,
} from '../../../services/sanyangApi';

const BOUNDS = { minLon: 114.294985, maxLon: 114.316538, minLat: 30.583098, maxLat: 30.612714 };

function box(lon: number, lat: number, size = 0.0006): SanyangLonLat[][] {
  return [[[lon, lat], [lon + size, lat], [lon + size, lat + size], [lon, lat + size], [lon, lat]]];
}

function feature(klass: string, geometry: SanyangFeature['geometry'], extra: Record<string, unknown> = {}): SanyangFeature {
  return { type: 'Feature', geometry, properties: { class: klass, ...extra } };
}

const mapFixture: SanyangFeatureCollection = {
  type: 'FeatureCollection',
  features: [
    feature('non_walkable', { type: 'Polygon', coordinates: box(BOUNDS.minLon, BOUNDS.minLat, 0.02) }),
    feature('plaza', { type: 'Polygon', coordinates: box(114.3020, 30.5980) }, { label: '三阳广场中心主展区' }),
    feature('flat_corridor_area', { type: 'Polygon', coordinates: box(114.3000, 30.5950) }),
    feature('flat_corridor_centerline', { type: 'LineString', coordinates: [[114.2960, 30.5840], [114.3100, 30.6100]] }),
    feature('graph_edge', { type: 'LineString', coordinates: [[114.2970, 30.5850], [114.3090, 30.6090]] }),
    feature('stairs', { type: 'LineString', coordinates: [[114.2960, 30.5840], [114.2965, 30.5845]] }),
    feature('ramp', { type: 'LineString', coordinates: [[114.2966, 30.5846], [114.2970, 30.5850]] }),
    feature('blocked_crossing', { type: 'Point', coordinates: [114.2971, 30.5875] }),
  ],
};

function camera(id: string, lon: number, lat: number, type = 'fixed_bullet'): SanyangCamera {
  return {
    camera_id: id,
    name: `${id} 测试机位`,
    camera_type: type,
    mount_type: type === 'uav_mobile' ? 'uav' : 'gate_pillar',
    is_simulated: true,
    elevation_tier_m: 28.8,
    mount_height_m: 5,
    lon,
    lat,
    x_local: 0,
    y_local: 0,
    yaw_deg_true_north: 90,
    pitch_deg: -22,
    hfov_deg: 62,
    effective_range_m: 45,
    water_level_linked: false,
    primary_zones: ['测试'],
    note: '合成夹具',
    fov_polygon_wgs84: [[lon, lat], [lon + 0.0004, lat + 0.0002], [lon + 0.0001, lat + 0.0005]],
  };
}

const camerasFixture: SanyangCameraResponse = {
  total_cameras: 28,
  cameras: [
    ...Array.from({ length: 27 }, (_, index) => camera(
      `CAM-${String(index + 1).padStart(2, '0')}`,
      BOUNDS.minLon + 0.001 + index * 0.0006,
      BOUNDS.minLat + 0.002 + index * 0.0008,
    )),
    camera('UAV-01', 114.304288, 30.597362, 'uav_mobile'),
  ],
};

/** 闸口名称与顺序取自 teammate_gate_alignment.json（G01→G14）。 */
const GATE_NAMES = [
  '江汉门 (南门/武汉关方向)', '临江门 (天津路闸口)', '兰陵门 (兰陵路闸口)', '洞庭门 (黎黄陂路闸口)',
  '大智门 (42+335, 6m)', '粤汉码头闸口', '一元门 (一元路口)', '防洪纪念碑闸口 (二曜路方向)',
  '三阳门 (三阳路闸口)', '四唯门 (四唯路口)', '五福门 (五福路闸口)', '长春门 (张自忠路闸口)',
  '永清门 (芦沟桥路闸口)', '黄浦门 (麻阳街/黄浦大街)',
] as const;

const gatesFixture: SanyangGateResponse = {
  schema_version: 'hankou_gate_alignment_v1.1_confirmed',
  authority_policy: '物理自南向北序 G01-G14 为唯一主基准',
  physical_order_south_to_north: GATE_NAMES.map((_, index) => `G${String(index + 1).padStart(2, '0')}`),
  gates: GATE_NAMES.map((name, index): SanyangGate => ({
    physical_gate_id: `G${String(index + 1).padStart(2, '0')}`,
    teammate_segment_id: null,
    name,
    official_pile: null,
    official_structural_width_m: 10,
    estimated_ped_opening_m: 10,
    status: 'open',
    mapped_lonlat: [BOUNDS.minLon + 0.0008 + index * 0.0011, BOUNDS.minLat + 0.0008 + index * 0.0021],
  })),
};


/** 12 分区定义与 metrics 取自 summary.json（面积 / 名称 / 数字均为实际值）。 */
const summaryFixture: SanyangSummary = {
  scene_id: 'hankou_sanyang_chrysanthemum_24h',
  sim_date_bj: '2026-11-15',
  seed: 20261115,
  crs_metric: 'EPSG:32650',
  crs_geographic: 'WGS84',
  total_walkable_area_m2: 77964,
  total_walkable_area_m2_excluding_lowest_tier: 66496,
  lowest_tier_provenance: {
    zone_id: 'Z12_RIVER_WALK_23M',
    declared_elevation_m: 23,
    source_elevation_m: 16,
    status: 'unverified_16m_vs_23m',
    policy: 'seasonal',
    included: true,
    walkable_area_m2: 11468,
    vertical_links: ['RW-LINK-S', 'RW-LINK-M', 'RW-LINK-N'],
    note: '现场尚未核实 16.0m/23.0m 两个标高',
  },
  zones: [
    { zone_id: 'Z01_G09_GATE', zone_name: '三阳门闸口区', elevation_m: 31, walkable_area_m2: 268 },
    { zone_id: 'Z02_G08_GATE', zone_name: '防洪纪念碑闸口区', elevation_m: 31, walkable_area_m2: 100 },
    { zone_id: 'Z03_G07_GATE', zone_name: '一元门闸口区', elevation_m: 31, walkable_area_m2: 744 },
    { zone_id: 'Z04_SANYANG_ENTRY_PLAZA', zone_name: '三阳门入口大道与北广场', elevation_m: 28.8, walkable_area_m2: 9200 },
    { zone_id: 'Z05_CHRYSANTHEMUM_MAIN', zone_name: '三阳广场中心主展区(菊花会核心)', elevation_m: 28.8, walkable_area_m2: 12544 },
    { zone_id: 'Z06_MONUMENT_GARDEN', zone_name: '防洪纪念碑林荫游园区', elevation_m: 28.8, walkable_area_m2: 10936 },
    { zone_id: 'Z07_YIYUAN_PLAZA', zone_name: '一元门南广场', elevation_m: 28.8, walkable_area_m2: 6452 },
    { zone_id: 'Z08_GREENWAY_CORRIDOR', zone_name: '一级平台沿江绿道主干', elevation_m: 28.8, walkable_area_m2: 6772 },
    { zone_id: 'Z09_TIER2_NORTH_PLAZA', zone_name: '二级平台三阳亲水大平台', elevation_m: 25, walkable_area_m2: 8092 },
    { zone_id: 'Z10_TIER2_PROMENADE', zone_name: '二级平台中段沿江步道', elevation_m: 25, walkable_area_m2: 4988 },
    { zone_id: 'Z11_TIER2_SOUTH_PLAZA', zone_name: '二级平台一元门观景台', elevation_m: 25, walkable_area_m2: 6400 },
    { zone_id: 'Z12_RIVER_WALK_23M', zone_name: '三级滨江亲水步道(RIVER_WALK)', elevation_m: 23, walkable_area_m2: 11468 },
  ],
  cameras_count: 28,
  metrics: {
    total_unique_persons: 73005,
    morning_peak: 1203,
    lunch_valley_min: 82,
    afternoon_chrysanthemum_peak: 4923,
    afternoon_peak_time_bj: '15:52',
    evening_all_day_peak: 8083,
    evening_peak_time_bj: '20:12',
    trajectories_24h_30s_rows: 4566516,
  },
  peak_1hz_slices: {
    chrysanthemum: {
      label: '菊花会下午高峰',
      window_bj: '2026-11-15T15:30:00+08:00 ~ 2026-11-15T15:45:00+08:00',
      unique_persons: 6579,
      trajectory_rows_1hz: 4216476,
      camera_track_rows_1hz: 1765645,
    },
    evening: {
      label: '晚饭后全天最高峰',
      window_bj: '2026-11-15T19:30:00+08:00 ~ 2026-11-15T19:45:00+08:00',
      unique_persons: 9612,
      trajectory_rows_1hz: 6228074,
      camera_track_rows_1hz: 2603536,
    },
  },
};

function regionState(regionId: string, area: number, density: number, inflow = 0, outflow = 0): SanyangRegionState {
  return {
    region_id: regionId,
    walkable_area_m2: area,
    people_count_observed: Math.round(area * density),
    people_count_estimated: Math.round(area * density),
    density_persons_m2: density,
    inflow_count: inflow,
    outflow_count: outflow,
    mean_speed_mps: density > 0 ? 0.65 : 0,
    mean_velocity_xy_mps: [0, 0],
    valid_track_count: Math.round(area * density),
    observation_status: 'synthetic_ground_truth',
    quality: 'ok',
  };
}

/** 样例文件里连续三个 5s 窗口的真实时间戳（UTC = 北京时间 - 8h）。 */
const BATCH_TIMES_BJ = [
  '2026-11-15T00:00:55+08:00',
  '2026-11-15T00:01:00+08:00',
  '2026-11-15T00:01:05+08:00',
] as const;
const BATCH_TIMES_UTC = ['2026-11-14T16:00:55Z', '2026-11-14T16:01:00Z', '2026-11-14T16:01:05Z'] as const;

/** 三个批次：覆盖 12 分区，时间戳与样例文件一致的 5s 窗口格式。 */
const batchesFixture: SanyangBatch[] = [0, 1, 2].map(index => ({
  schema_version: '0.1',
  scene_id: 'hankou_sanyang_chrysanthemum_24h',
  camera_id: 'FUSED_28CAMS_GT',
  timestamp_utc: BATCH_TIMES_UTC[index],
  timestamp_bj: BATCH_TIMES_BJ[index],
  window_seconds: 5,
  total_people: 27 + index,
  regions: summaryFixture.zones.map(zone => regionState(zone.zone_id, zone.walkable_area_m2, index === 0 ? 0.022 : 0)),
}));

describe('SanyangMap 底图 / 机位 / 闸口', () => {
  it('makeProjection 把实测全段 bounds 的四角映射到画布四角（含 cos 纬度校正）', () => {
    const height = canvasHeight(HANKOU_FULL_BOUNDS, MAP_WIDTH);
    const project = makeProjection(HANKOU_FULL_BOUNDS, MAP_WIDTH, height);
    const [x0, y0] = project(HANKOU_FULL_BOUNDS.lon.min, HANKOU_FULL_BOUNDS.lat.max);
    const [x1, y1] = project(HANKOU_FULL_BOUNDS.lon.max, HANKOU_FULL_BOUNDS.lat.min);
    // 画布高度取整会带来不足 1px 的居中偏移，用 toBeCloseTo(数字, 0) 允许 ±0.5px。
    expect(x0).toBeCloseTo(0, 0);
    expect(y0).toBeCloseTo(0, 0);
    expect(x1).toBeCloseTo(MAP_WIDTH, 0);
    expect(y1).toBeCloseTo(height, 0);
    // 纬度越高（越北）y 越小；经度越大 x 越大。
    const [xSmall, yNorth] = project(HANKOU_FULL_BOUNDS.lon.min + 0.001, HANKOU_FULL_BOUNDS.lat.max - 0.001);
    const [xLarge, ySouth] = project(HANKOU_FULL_BOUNDS.lon.min + 0.002, HANKOU_FULL_BOUNDS.lat.max - 0.002);
    expect(xSmall).toBeLessThan(xLarge);
    expect(yNorth).toBeLessThan(ySouth);
    expect(height).toBeGreaterThan(400);
  });

  it('核心段 / 全段 / 全段原图三组范围覆盖机位与 G07–G12 闸口', () => {
    // 机位实测分布 lon 114.300033–114.304922 / lat 30.592645–30.598279。
    const cameraBox = { minLon: 114.300033, maxLon: 114.304922, minLat: 30.592645, maxLat: 30.598279 };
    expect(boundsIntersect(cameraBox, SANYANG_CORE_BOUNDS)).toBe(true);
    expect(boundsIntersect(cameraBox, SANYANG_FULL_BOUNDS)).toBe(true);
    // G07 一元门 30.594004 / G12 长春门 30.605325 落在三阳全段内，但 G12 在核心段外。
    expect(boundsIntersect({ minLon: 114.3066, maxLon: 114.3067, minLat: 30.6052, maxLat: 30.6054 }, SANYANG_FULL_BOUNDS)).toBe(true);
    expect(boundsIntersect({ minLon: 114.3066, maxLon: 114.3067, minLat: 30.6052, maxLat: 30.6054 }, SANYANG_CORE_BOUNDS)).toBe(false);
    // 全段范围是汉口全段的真子集。
    expect(SANYANG_FULL_BOUNDS.lon.min).toBeGreaterThan(HANKOU_FULL_BOUNDS.lon.min);
    expect(SANYANG_FULL_BOUNDS.lat.max).toBeLessThan(HANKOU_FULL_BOUNDS.lat.max);
    expect(viewBoundsOf('core')).toBe(SANYANG_CORE_BOUNDS);
    expect(viewBoundsOf('full')).toBe(SANYANG_FULL_BOUNDS);
  });

  it('按 class 渲染面 / 线 / 点，并叠加 28 个机位 FOV、14 座闸口与 UAV 补盲标记', () => {
    const { container } = render(
      <SanyangMap
        map={mapFixture}
        cameras={camerasFixture}
        gates={gatesFixture}
        batch={batchesFixture[0]}
        loading={false}
        mapError={null}
        camerasError={null}
        gatesError={null}
      />,
    );

    expect(container.querySelectorAll('[data-feature-class="non_walkable"]')).toHaveLength(1);
    expect(container.querySelectorAll('[data-feature-class="plaza"]')).toHaveLength(1);
    expect(container.querySelectorAll('[data-feature-class="flat_corridor_centerline"]')).toHaveLength(1);
    expect(container.querySelectorAll('[data-feature-class="stairs"]')).toHaveLength(1);
    expect(container.querySelectorAll('[data-feature-class="ramp"]')).toHaveLength(1);
    expect(container.querySelectorAll('[data-feature-class="blocked_crossing"]')).toHaveLength(1);
    expect(container.querySelectorAll('[data-camera-fov]')).toHaveLength(28);
    expect(container.querySelectorAll('[data-gate-id]')).toHaveLength(14);
    expect(container.querySelectorAll('[data-feature-class="uav"]')).toHaveLength(1);
    expect(container.querySelector('[data-gate-id="G14"]')).toBeTruthy();

    expect(screen.getByText('8 feature · 28 机位 · 14 闸口')).toBeInTheDocument();
    expect(screen.getByText(/当前批次 00:00:55 · 全园 27 人/)).toBeInTheDocument();
    expect(screen.getByRole('img', { name: /三阳广场底图/ })).toBeInTheDocument();
  });

  it('geojson 无 zone_id 时降级到区域表上色，不在地图上猜多边形', () => {
    render(
      <SanyangMap map={mapFixture} cameras={null} gates={null} batch={null} loading={false} mapError={null} camerasError={null} gatesError={null} />,
    );
    expect(screen.getByText(/已降级到右列「12 分区实时状态」按密度上色；地图不绘制推测多边形/)).toBeInTheDocument();
    expect(screen.getByText(/UAV-01 为模拟补盲机位（未接入真实无人机）/)).toBeInTheDocument();
  });

  it('geojson 含 zone_id 时改为按当前批次密度上色', () => {
    const withZone: SanyangFeatureCollection = {
      type: 'FeatureCollection',
      features: [feature('plaza', { type: 'Polygon', coordinates: box(114.3020, 30.5980) }, { zone_id: 'Z05_CHRYSANTHEMUM_MAIN' })],
    };
    render(
      <SanyangMap map={withZone} cameras={null} gates={null} batch={batchesFixture[0]} loading={false} mapError={null} camerasError={null} gatesError={null} />,
    );
    expect(screen.getByText(/底图 properties 含 zone_id，按当前批次密度上色/)).toBeInTheDocument();
  });

  it('默认聚焦核心段：视口内要素正常渲染，视口外要素灰化并给出计数', () => {
    const { container } = render(
      <SanyangMap map={mapFixture} cameras={null} gates={null} batch={null} loading={false} mapError={null} camerasError={null} gatesError={null} />,
    );
    // 8 个夹具要素里 5 个与核心段 bbox 相交（non_walkable / plaza / corridor_area / centerline / graph_edge）。
    expect(container.querySelectorAll('[data-in-view="true"]')).toHaveLength(5);
    expect(container.querySelectorAll('[data-in-view="false"]')).toHaveLength(3);
    expect(screen.getByText(/视口内 5 \/ 8 个绘制要素；视口外要素灰化，仅作上下文/)).toBeInTheDocument();
    const svg = container.querySelector('.sanyang-map-canvas svg');
    expect(svg?.getAttribute('viewBox')).toBe(`0 0 ${MAP_WIDTH} ${canvasHeight(SANYANG_CORE_BOUNDS, MAP_WIDTH)}`);
  });

  it('切到「全段」后 viewBox 与缩略框随之变化，aria-pressed 反映当前视图', () => {
    // 两个广场面：一个只在核心段内，一个只在核心段外但属三阳全段（G11 五福门一带）。
    const twoZones: SanyangFeatureCollection = {
      type: 'FeatureCollection',
      features: [
        feature('plaza', { type: 'Polygon', coordinates: box(114.3020, 30.5980) }),
        feature('plaza', { type: 'Polygon', coordinates: box(114.3040, 30.6010) }),
      ],
    };
    const { container } = render(
      <SanyangMap map={twoZones} cameras={null} gates={null} batch={null} loading={false} mapError={null} camerasError={null} gatesError={null} />,
    );
    const coreButton = screen.getByRole('button', { name: '核心段' });
    const fullButton = screen.getByRole('button', { name: '全段' });
    expect(coreButton).toHaveAttribute('aria-pressed', 'true');
    expect(fullButton).toHaveAttribute('aria-pressed', 'false');
    expect(container.querySelector('[data-minimap-view]')).toHaveAttribute('data-minimap-view', 'core');
    expect(screen.getByText(/当前视图：三阳核心段 · 28 机位 \/ 12 分区/)).toBeInTheDocument();
    expect(container.querySelectorAll('[data-in-view="true"]')).toHaveLength(1);

    fireEvent.click(fullButton);

    expect(coreButton).toHaveAttribute('aria-pressed', 'false');
    expect(fullButton).toHaveAttribute('aria-pressed', 'true');
    const svg = container.querySelector('.sanyang-map-canvas svg');
    expect(svg?.getAttribute('viewBox')).toBe(`0 0 ${MAP_WIDTH} ${canvasHeight(SANYANG_FULL_BOUNDS, MAP_WIDTH)}`);
    expect(container.querySelector('.sanyang-map-canvas')).toHaveAttribute('data-view', 'full');
    expect(container.querySelector('[data-minimap-view]')).toHaveAttribute('data-minimap-view', 'full');
    expect(screen.getByText(/当前视图：三阳全段 · 含 G07–G12 六个闸口/)).toBeInTheDocument();
    // 全段视口更大：第二个广场面进入视口。
    expect(container.querySelectorAll('[data-in-view="true"]')).toHaveLength(2);
  });

  it('缩略定位条画出全段轮廓与当前视口框，并标注全段尺寸', () => {
    const { container } = render(
      <SanyangMap map={mapFixture} cameras={null} gates={null} batch={null} loading={false} mapError={null} camerasError={null} gatesError={null} />,
    );
    const minimap = screen.getByLabelText('全段定位缩略图');
    expect(minimap.tagName.toLowerCase()).toBe('figure');
    expect(container.querySelectorAll('.sanyang-minimap-area').length).toBeGreaterThan(0);
    expect(screen.getByText('全段 2.1km × 3.3km')).toBeInTheDocument();
    const viewRect = minimap.querySelector('[data-minimap-view]');
    expect(Number(viewRect?.getAttribute('width'))).toBeGreaterThan(0);
    expect(Number(viewRect?.getAttribute('height'))).toBeGreaterThan(0);
  });

  it('缺少机位 / 闸口时逐块说明缺口，不影响底图', () => {
    const { container } = render(
      <SanyangMap map={mapFixture} cameras={null} gates={null} batch={null} loading={false} mapError={null}
        camerasError="数据未提供（GET /api/v1/sanyang/cameras 返回 404）"
        gatesError="数据未提供（GET /api/v1/sanyang/gates 返回 404）"
      />,
    );
    expect(screen.getByText('机位数据缺失：数据未提供（GET /api/v1/sanyang/cameras 返回 404）')).toBeInTheDocument();
    expect(screen.getByText('闸口数据缺失：数据未提供（GET /api/v1/sanyang/gates 返回 404）')).toBeInTheDocument();
    expect(container.querySelector('[data-feature-class="plaza"]')).toBeTruthy();
    expect(screen.queryByRole('img', { name: /三阳广场底图/ })).not.toBeNull();
  });

  it('底图加载中显示加载提示，可列出默认值而不伪造统计数据', () => {
    render(
      <SanyangMap map={null} cameras={null} gates={null} batch={null} loading mapError={null} camerasError={null} gatesError={null} />,
    );
    expect(screen.getByText('正在加载三阳广场底图…')).toBeInTheDocument();
    expect(screen.queryByRole('img', { name: /三阳广场底图/ })).toBeNull();
  });
});

describe('DayCurvePanel 全天客流', () => {
  it('展示 summary.metrics 的六个关键统计与两个 1Hz 切片带', () => {
    const { container } = render(
      <DayCurvePanel summary={summaryFixture} overnightPersons={27.5} loading={false} error={null} />,
    );

    expect(screen.getByRole('heading', { name: /全天客流 · 2026-11-15 金秋菊花会/ })).toBeInTheDocument();
    expect(screen.getByText('合成模拟 · seed 20261115')).toBeInTheDocument();
    expect(screen.getByText('73,005')).toBeInTheDocument();
    expect(screen.getByText('4,923（15:52）')).toBeInTheDocument();
    expect(screen.getByText('8,083（20:12）')).toBeInTheDocument();
    expect(screen.getByText('4,566,516')).toBeInTheDocument();

    expect(container.querySelectorAll('rect[data-band]')).toHaveLength(2);
    expect(container.querySelectorAll('[data-point]')).toHaveLength(4);
    expect(container.querySelectorAll('polyline.is-overnight')).toHaveLength(2);
    expect(screen.getByRole('img', { name: /全天客流关键点曲线/ })).toBeInTheDocument();
    expect(screen.getByText(/曲线为 summary.json 的统计关键点连接，不是逐 5 秒采样序列/)).toBeInTheDocument();
    expect(screen.getByText(/早高峰 07:06 \/ 午低谷 12:15 为生成脚本节律参数/)).toBeInTheDocument();
  });

  it('没有凌晨样例时不画 0 点 / 24 点参考线段', () => {
    const { container } = render(
      <DayCurvePanel summary={summaryFixture} overnightPersons={null} loading={false} error={null} />,
    );
    expect(container.querySelectorAll('polyline.is-overnight')).toHaveLength(0);
    expect(container.querySelectorAll('rect[data-band]')).toHaveLength(2);
  });

  it('summary 缺失时只显示缺口文案，不编造曲线', () => {
    const { container } = render(
      <DayCurvePanel summary={null} overnightPersons={null} loading={false} error="数据未提供（GET /api/v1/sanyang/summary 返回 404）" />,
    );
    expect(screen.getByText('数据未提供（GET /api/v1/sanyang/summary 返回 404）')).toBeInTheDocument();
    expect(container.querySelector('svg')).toBeNull();
    expect(screen.queryByText('73,005')).toBeNull();
  });
});


describe('RegionTable 12 分区状态', () => {
  const mixedBatch: SanyangBatch = {
    ...batchesFixture[1],
    total_people: 1521,
    regions: [
      regionState('Z05_CHRYSANTHEMUM_MAIN', 12544, 0.9, 21, 4),
      regionState('Z01_G09_GATE', 268, 0.5, 5, 3),
      regionState('Z03_G07_GATE', 744, 0.76),
      regionState('Z12_RIVER_WALK_23M', 11468, 0.2, 0, 2),
      regionState('Z99_UNKNOWN', 100, 0.3),
    ],
  };

  it('按密度降序排列并用四档色阶标注，缺失面积表时如实显示', () => {
    const { container } = render(
      <RegionTable batch={mixedBatch} zones={summaryFixture.zones} loading={false} error={null} />,
    );

    const rows = Array.from(container.querySelectorAll('tbody tr')) as HTMLElement[];
    expect(rows.map(row => row.dataset.regionId)).toEqual([
      'Z05_CHRYSANTHEMUM_MAIN',
      'Z03_G07_GATE',
      'Z01_G09_GATE',
      'Z99_UNKNOWN',
      'Z12_RIVER_WALK_23M',
    ]);
    expect(rows.map(row => row.dataset.level)).toEqual(['3', '2', '1', '0', '0']);
    expect(screen.getByText('建议疏散')).toBeInTheDocument();
    expect(screen.getByText('高')).toBeInTheDocument();
    expect(screen.getByText('注意')).toBeInTheDocument();
    expect(screen.getByText('分区定义缺失')).toBeInTheDocument();
    expect(screen.getAllByText('synthetic_ground_truth').length).toBe(5);
    expect(screen.getByText(/合计 5 区 · 在园 1521 人 · 窗口 5s/)).toBeInTheDocument();
  });

  it('脚注声明 Z12 两个标高未核实、全部密度为仿真真值', () => {
    render(<RegionTable batch={mixedBatch} zones={summaryFixture.zones} loading={false} error={null} />);
    expect(screen.getByText(/Z12_RIVER_WALK_23M 标高 16.0m \/ 23.0m 未现场核实（unverified_16m_vs_23m）；全部密度均为仿真真值。/)).toBeInTheDocument();
    expect(screen.getByText(/列宽不足时可横向滚动表格查看「数据性质」列/)).toBeInTheDocument();
  });

  it('批次缺失时区分加载中与无数据，不填充假行', () => {
    const { rerender } = render(<RegionTable batch={null} zones={null} loading error={null} />);
    expect(screen.getByText('正在加载分区状态…')).toBeInTheDocument();
    rerender(<RegionTable batch={null} zones={null} loading={false} error={null} />);
    expect(screen.getByText('暂无批次数据')).toBeInTheDocument();
    expect(screen.queryAllByRole('row')).toHaveLength(0);
  });

  it('当前批次有进出流量的行标 data-changing 并显示 ↑进 ↓出，无流量仍写 进/出', () => {
    const { container } = render(
      <RegionTable batch={mixedBatch} zones={summaryFixture.zones} loading={false} error={null} />,
    );
    const rows = Array.from(container.querySelectorAll('tbody tr')) as HTMLElement[];
    // 顺序同密度降序：Z05(21/4) → Z03(0/0) → Z01(5/3) → Z99(0/0) → Z12(0/2)。
    expect(rows.map(row => row.dataset.regionId)).toEqual([
      'Z05_CHRYSANTHEMUM_MAIN',
      'Z03_G07_GATE',
      'Z01_G09_GATE',
      'Z99_UNKNOWN',
      'Z12_RIVER_WALK_23M',
    ]);
    expect(rows.map(row => row.dataset.changing)).toEqual(['true', 'false', 'true', 'false', 'true']);
    expect(container.querySelectorAll('.sy-region-delta')).toHaveLength(3);
    expect(screen.getByText('↑21 ↓4')).toBeInTheDocument();
    expect(screen.getByText('↑5 ↓3')).toBeInTheDocument();
    // 只有流出、没有流入也要标出来（Z12 出 2 人）。
    expect(screen.getByText('↑0 ↓2')).toBeInTheDocument();
    // 无进出流量保持「进/出」写法，不加箭头。
    expect(screen.getAllByText('0/0')).toHaveLength(2);
  });
});

describe('SamplePlaybackPanel 样例回放', () => {
  it('显示当前批次、全园人数、样例覆盖率与真实窗口总量', () => {
    render(
      <SamplePlaybackPanel batches={batchesFixture} total={17280} index={1} onChange={() => {}} loading={false} error={null} />,
    );
    expect(screen.getByTestId('sy-playback-current')).toHaveTextContent('#2 · 00:01:00');
    expect(screen.getByTestId('sy-playback-total')).toHaveTextContent('28 人');
    expect(screen.getByText(/17280 条（已加载 3 条，每 5 秒一条）/)).toBeInTheDocument();
    expect(screen.getByText(/这是全天 17,280 个窗口中的 3 个（覆盖率 0.02%），且属凌晨低谷时段/)).toBeInTheDocument();
  });

  it('拖动进度条回调索引，不自行改写数据', () => {
    const onChange = vi.fn();
    render(
      <SamplePlaybackPanel batches={batchesFixture} total={batchesFixture.length} index={0} onChange={onChange} loading={false} error={null} />,
    );
    fireEvent.change(screen.getByRole('slider', { name: '样例批次进度' }), { target: { value: '2' } });
    expect(onChange).toHaveBeenCalledWith(2);
    expect(screen.getByTestId('sy-playback-current')).toHaveTextContent('#1 · 00:00:55');
  });

  it('播放默认每 200ms 推进一批（1×），到末尾自动停止', () => {
    vi.useFakeTimers();
    function Harness() {
      const [index, setIndex] = useState(0);
      return (
        <SamplePlaybackPanel batches={batchesFixture} total={batchesFixture.length} index={index} onChange={setIndex} loading={false} error={null} />
      );
    }
    render(<Harness />);
    fireEvent.click(screen.getByRole('button', { name: '播放' }));
    act(() => { vi.advanceTimersByTime(200); });
    expect(screen.getByTestId('sy-playback-current')).toHaveTextContent('#2 · 00:01:00');
    act(() => { vi.advanceTimersByTime(200); });
    expect(screen.getByTestId('sy-playback-current')).toHaveTextContent('#3 · 00:01:05');
    expect(screen.getByRole('button', { name: '暂停' })).toBeInTheDocument();
    act(() => { vi.advanceTimersByTime(200); });
    expect(screen.getByRole('button', { name: '播放' })).toBeInTheDocument();
    expect(screen.getByTestId('sy-playback-current')).toHaveTextContent('#3 · 00:01:05');
    vi.useRealTimers();
  });

  it('速度选择改变每批间隔：默认 1×（200ms），0.5× → 400ms，2× → 100ms', () => {
    vi.useFakeTimers();
    function Harness() {
      const [index, setIndex] = useState(0);
      return (
        <SamplePlaybackPanel batches={batchesFixture} total={batchesFixture.length} index={index} onChange={setIndex} loading={false} error={null} />
      );
    }
    const { container } = render(<Harness />);
    const select = screen.getByRole('combobox', { name: '播放速度' });
    // 默认 1×，并且把「1× = 200ms」写在面板上。
    expect(container.querySelector<HTMLSelectElement>('.sy-playback-speed select')?.value).toBe('1');
    expect(screen.getByText(/1× = 每批 200ms/)).toBeInTheDocument();

    fireEvent.change(select, { target: { value: '0.5' } });
    fireEvent.click(screen.getByRole('button', { name: '播放' }));
    act(() => { vi.advanceTimersByTime(200); });
    expect(screen.getByTestId('sy-playback-current')).toHaveTextContent('#1 · 00:00:55');
    act(() => { vi.advanceTimersByTime(200); });
    expect(screen.getByTestId('sy-playback-current')).toHaveTextContent('#2 · 00:01:00');

    fireEvent.click(screen.getByRole('button', { name: '暂停' }));
    fireEvent.change(screen.getByRole('slider', { name: '样例批次进度' }), { target: { value: '0' } });
    fireEvent.change(select, { target: { value: '2' } });
    fireEvent.click(screen.getByRole('button', { name: '播放' }));
    act(() => { vi.advanceTimersByTime(100); });
    expect(screen.getByTestId('sy-playback-current')).toHaveTextContent('#2 · 00:01:00');
    vi.useRealTimers();
  });

  it('显示当前批次活跃分区数，并只在有进出流量时标 ↑↓', () => {
    const activeBatch: SanyangBatch = {
      ...batchesFixture[1],
      total_people: 1521,
      regions: [
        regionState('Z05_CHRYSANTHEMUM_MAIN', 12544, 0.9, 21, 4),
        regionState('Z03_G07_GATE', 744, 0.76),
        regionState('Z11_TIER2_SOUTH_PLAZA', 6400, 0, 2, 0),
        regionState('Z12_RIVER_WALK_23M', 11468, 0.2),
        regionState('Z06_MONUMENT_GARDEN', 10936, 0),
      ],
    };
    const nextBatch: SanyangBatch = { ...activeBatch, total_people: 1590 };
    render(
      <SamplePlaybackPanel batches={[activeBatch, nextBatch]} total={2} index={0} onChange={() => {}} loading={false} error={null} />,
    );
    // 活跃分区 = 人数 > 0 或 有进出流量（Z11 人数 0 但有 2 人流入）。
    expect(screen.getByTestId('sy-playback-active')).toHaveTextContent('活跃分区 4 / 5');
    // 首帧说明：人数区间、同时有人活动的上限、全程 0 人的分区数都来自批次本身
    // （Z11 与 Z06 人数恒为 0 → 2 个分区全程 0 人；Z03/Z05/Z12 有人 → 上限 3）。
    expect(screen.getByText(/本片段为凌晨低谷（全园 1521–1590 人）/)).toBeInTheDocument();
    expect(screen.getByText(/同时有人活动的分区最多 3 \/ 5 个、2 个分区全程 0 人/)).toBeInTheDocument();
    // 未传 peaks 时不写死峰值数字。
    expect(screen.getByText(/峰值统计来自 summary\.metrics，当前未加载/)).toBeInTheDocument();
  });

  it('首帧说明用后端 summary.metrics 的峰值指向全天曲线', () => {
    render(
      <SamplePlaybackPanel
        batches={batchesFixture}
        total={batchesFixture.length}
        index={0}
        onChange={() => {}}
        loading={false}
        error={null}
        peaks={{ chrysanthemumTime: '15:52', chrysanthemum: 4923, eveningTime: '20:12', evening: 8083 }}
      />,
    );
    expect(screen.getByText(/全园 27–29 人/)).toBeInTheDocument();
    expect(screen.getByText(/菊花会 15:52 峰值 4,923 人 \/ 晚高峰 20:12 峰值 8,083 人/)).toBeInTheDocument();
  });
});

const apiMocks = vi.hoisted(() => ({
  summary: vi.fn(),
  cameras: vi.fn(),
  gates: vi.fn(),
  map: vi.fn(),
  batches: vi.fn(),
}));

vi.mock('../../../services/sanyangApi', () => ({ default: apiMocks }));


describe('SanyangPage 只读演示页', () => {
  beforeEach(() => {
    apiMocks.summary.mockResolvedValue(summaryFixture);
    apiMocks.cameras.mockResolvedValue(camerasFixture);
    apiMocks.gates.mockResolvedValue(gatesFixture);
    apiMocks.map.mockResolvedValue(mapFixture);
    apiMocks.batches.mockResolvedValue({ total: 60, from: 0, limit: 60, returned: 3, next_from: 3, batches: batchesFixture });
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it('页面明确标注合成模拟与独立场景边界，并接入导航', async () => {
    render(<MemoryRouter><SanyangPage /></MemoryRouter>);

    expect(screen.getByRole('heading', { name: /三阳广场 · 仿真演示场景/ })).toBeInTheDocument();
    expect(screen.getByText('独立演示场景 · 合成数据')).toBeInTheDocument();
    expect(screen.getByRole('note')).toHaveTextContent(/合成模拟，非真实摄录/);
    expect(screen.getByText(/28 台机位均为虚拟机位，UAV-01 未接入真实无人机/)).toBeInTheDocument();
    expect(screen.getByRole('link', { name: '三阳广场' })).toHaveAttribute('href', '/sanyang');
  });

  it('只从后端接口取数：地图、闸口、机位、回放与分区表同时渲染', async () => {
    const { container } = render(<MemoryRouter><SanyangPage /></MemoryRouter>);

    expect(await screen.findByText('8 feature · 28 机位 · 14 闸口')).toBeInTheDocument();
    expect(screen.getByTestId('sy-playback-total')).toHaveTextContent('27 人');
    expect(container.querySelectorAll('tbody tr')).toHaveLength(12);
    expect(container.querySelector('[data-region-id="Z05_CHRYSANTHEMUM_MAIN"]')).toBeTruthy();
    expect(screen.getByText(/本页为独立演示场景：编号与口径（12 分区 \/ 14 闸口 \/ 28 机位）不同于现有 safety 基线/)).toBeInTheDocument();
    expect(apiMocks.batches).toHaveBeenCalledWith(60);
  });

  it('拖动进度条切换当前批次后，分区表与地图批次信息同步更新', async () => {
    const { container } = render(<MemoryRouter><SanyangPage /></MemoryRouter>);
    await screen.findByText('8 feature · 28 机位 · 14 闸口');

    fireEvent.change(screen.getByRole('slider', { name: '样例批次进度' }), { target: { value: '2' } });
    await waitFor(() => expect(screen.getByTestId('sy-playback-current')).toHaveTextContent('#3 · 00:01:05'));
    expect(screen.getByTestId('sy-playback-total')).toHaveTextContent('29 人');
    // 地图脚注与回放面板各有一处批次信息，按容器分别断言（避免「当前批次 …」重复匹配）。
    expect(container.querySelector('.sanyang-map-note')?.textContent)
      .toMatch(/当前批次 00:01:05 · 全园 29 人/);
    expect(screen.getByTestId('sy-playback-active')).toHaveTextContent(/当前批次 00:01:05 · 全园 29 人 · 活跃分区/);
  });

  it('回放面板用后端 summary.metrics 的峰值指向全天曲线（不在前端写死）', async () => {
    render(<MemoryRouter><SanyangPage /></MemoryRouter>);
    await screen.findByText('8 feature · 28 机位 · 14 闸口');
    expect(screen.getByText(/菊花会 15:52 峰值 4,923 人 \/ 晚高峰 20:12 峰值 8,083 人/)).toBeInTheDocument();
  });

  it('summary 缺失时回放面板不写死峰值，只指向全天曲线', async () => {
    apiMocks.summary.mockRejectedValueOnce({ response: { status: 404 } });
    render(<MemoryRouter><SanyangPage /></MemoryRouter>);
    expect(await screen.findByText(/数据未提供（GET \/api\/v1\/sanyang\/summary 返回 404）/)).toBeInTheDocument();
    expect(screen.getByText(/峰值统计来自 summary\.metrics，当前未加载/)).toBeInTheDocument();
  });

  it('单个接口缺失只影响对应区块，不用假数据兜底', async () => {
    apiMocks.cameras.mockRejectedValueOnce({ response: { status: 404 } });
    render(<MemoryRouter><SanyangPage /></MemoryRouter>);

    expect(await screen.findByText('机位数据缺失：数据未提供（GET /api/v1/sanyang/cameras 返回 404）')).toBeInTheDocument();
    expect(await screen.findByText('8 feature · 0 机位 · 14 闸口')).toBeInTheDocument();
    expect(screen.getByText(/地图不绘制推测多边形/)).toBeInTheDocument();
    expect(screen.getByTestId('sy-playback-total')).toHaveTextContent('27 人');
  });

  it('重新加载按钮重新请求全部只读接口', async () => {
    render(<MemoryRouter><SanyangPage /></MemoryRouter>);
    await screen.findByText('8 feature · 28 机位 · 14 闸口');
    expect(apiMocks.summary).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole('button', { name: '重新加载数据' }));
    await waitFor(() => expect(apiMocks.summary).toHaveBeenCalledTimes(2));
    expect(apiMocks.map).toHaveBeenCalledTimes(2);
    expect(apiMocks.batches).toHaveBeenCalledTimes(2);
  });
});

