/**
 * 三阳广场地图（纯手写 SVG，不引入 leaflet / d3 / 第三方图表库）。
 *
 * 渲染来源：`data/sanyang/map/hankou_full_4tier_wgs84.geojson`（535 个 feature）+
 * 28 台机位 FOV + 14 座闸口。坐标用等距投影（见 `sanyangBounds.ts`）：
 *   x = offsetX + (lon - minLon) * cos(midLat) * scale
 *   y = offsetY + (maxLat - lat) * scale
 *
 * 视口：geojson 覆盖的是汉口江滩**全段**（约 2.1km × 3.3km），而 28 台机位与
 * 12 个分区只在三阳核心段（约 470m × 640m）内。整幅渲染会有 4/5 的面积没有数据，
 * 因此默认聚焦核心段（`SANYANG_CORE_BOUNDS`），可切到三阳全段
 * （`SANYANG_FULL_BOUNDS`）；视口外要素标 `data-in-view="false"` 灰化（opacity .15），
 * 左下角缩略条标出当前视口在全段中的位置。
 *
 * 分区热力：当前 geojson 的 properties **没有 zone_id**（已实测确认），
 * 因此不在地图上凭空猜多边形，降级到右列 12 分区表用色块表示密度，
 * 并在地图下方显式说明。合成演示数据，不得表述为真实场馆测绘。
 *
 * 分区人数点位（第十八轮要求「有分区多边形才画」）：`summary.json.zones` 只有面积、没有中心坐标，
 * geojson 也没有 zone_id / 分区多边形，无依据定位 → **不画点位**，人数与流量只在右侧分区表显示。
 * 若将来底图带上 zone_id，再按多边形 bbox 中心定位绘制，不得用推测坐标。
 */
import { useMemo, useState } from 'react';
import type {
  SanyangBatch,
  SanyangCameraResponse,
  SanyangFeature,
  SanyangFeatureCollection,
  SanyangGateResponse,
} from '../../../services/sanyangApi';
import {
  HANKOU_FULL_BOUNDS,
  SANYANG_CORE_BOUNDS,
  SANYANG_FULL_BOUNDS,
  boundsIntersect,
  canvasHeight,
  canvasWidth,
  geometryBox,
  makeProjection,
  type LonLatBounds,
  type Projection,
} from '../sanyangBounds';
import './SanyangMap.css';

/** 主图画布宽度（高度按当前视口的宽高比推算）。 */
export const MAP_WIDTH = 640;
/** 缩略定位条画布高度（宽度按全段宽高比推算）。 */
const MINIMAP_HEIGHT = 80;

export type SanyangView = 'core' | 'full';

/** 视图 → 范围。 */
export function viewBoundsOf(view: SanyangView): LonLatBounds {
  return view === 'full' ? SANYANG_FULL_BOUNDS : SANYANG_CORE_BOUNDS;
}

function ringPath(ring: [number, number][], project: Projection): string {
  return ring
    .map((point, index) => {
      const [x, y] = project(point[0], point[1]);
      return `${index === 0 ? 'M' : 'L'}${x},${y}`;
    })
    .join(' ') + ' Z';
}

function polygonPath(polygon: [number, number][][], project: Projection): string {
  return polygon.map(ring => ringPath(ring, project)).join(' ');
}

function multiPolygonPath(polygons: [number, number][][][], project: Projection): string {
  return polygons.map(polygon => polygonPath(polygon, project)).join(' ');
}

function linePoints(coords: [number, number][], project: Projection): string {
  return coords.map(point => project(point[0], point[1]).join(',')).join(' ');
}

/** geojson 属性顺序：面 → 线 → 点，避免背景覆盖前景。 */
const Z_ORDER: Record<string, number> = {
  non_walkable: 0,
  plaza: 1,
  flat_corridor_area: 1,
  isolated_polygon_active: 2,
  flat_corridor_centerline: 3,
  graph_edge: 3,
  stairs: 4,
  ramp: 5,
  blocked_crossing: 6,
};

/** 依赖区块缺失时的统一文案（不填假数据）。 */
export function MissingBlock({ text }: { text: string }) {
  return <p className="sanyang-block-missing">{text}</p>;
}

interface SanyangMapProps {
  map: SanyangFeatureCollection | null;
  cameras: SanyangCameraResponse | null;
  gates: SanyangGateResponse | null;
  batch: SanyangBatch | null;
  loading: boolean;
  mapError: string | null;
  camerasError: string | null;
  gatesError: string | null;
  /**
   * 受控视图范围（嵌入 / 测试用）。不传时由面板 header 的「核心段 / 全段」开关控制，
   * 默认核心段；传值时不再渲染开关，避免两个视图来源互相覆盖。
   */
  viewBounds?: LonLatBounds;
}

const AREA_CLASSES = new Set(['non_walkable', 'plaza', 'flat_corridor_area', 'isolated_polygon_active']);
const LINE_CLASSES = new Set(['flat_corridor_centerline', 'graph_edge', 'stairs', 'ramp']);

/**
 * 该类要素是否真的会被绘制。
 * `graph_node` / `gate_exit` / `segment_exchange_section` / `outdoor_safe_anchor`
 * 与几何类型不匹配的 `isolated_polygon_active` 都不进 SVG，因此不参与"视口内"计数，
 * 否则会出现"视口内 166 个要素、页面上只画了 143 个"的口径不一致。
 */
function isRenderable(feature: SanyangFeature): boolean {
  const klass = String(feature.properties?.class ?? 'unknown');
  const type = feature.geometry?.type;
  if (!type) return false;
  if (AREA_CLASSES.has(klass)) return type === 'Polygon' || type === 'MultiPolygon';
  if (LINE_CLASSES.has(klass)) return type === 'LineString';
  if (klass === 'blocked_crossing') return type === 'Point';
  return false;
}

function renderFeature(feature: SanyangFeature, index: number, project: Projection, inView: boolean) {
  const klass = String(feature.properties?.class ?? 'unknown');
  const geometry = feature.geometry;
  if (!geometry) return null;
  const key = `${klass}-${String(feature.properties?.id ?? feature.properties?.node_id ?? index)}`;
  // 视口外要素保留渲染（提供"外面还有"的上下文），由 CSS 按 data-in-view 灰化。
  const shared = { 'data-feature-class': klass, 'data-in-view': inView ? 'true' : 'false' } as const;

  if (AREA_CLASSES.has(klass)) {
    if (geometry.type === 'Polygon') {
      return <path key={key} {...shared} d={polygonPath(geometry.coordinates, project)} />;
    }
    if (geometry.type === 'MultiPolygon') {
      return <path key={key} {...shared} d={multiPolygonPath(geometry.coordinates, project)} />;
    }
    return null;
  }

  if (LINE_CLASSES.has(klass)) {
    if (geometry.type !== 'LineString') return null;
    return <polyline key={key} {...shared} points={linePoints(geometry.coordinates, project)} />;
  }

  if (klass === 'blocked_crossing' && geometry.type === 'Point') {
    const [x, y] = project(geometry.coordinates[0], geometry.coordinates[1]);
    return <circle key={key} {...shared} cx={x} cy={y} r={3} className="sanyang-blocked" />;
  }

  return null;
}

export default function SanyangMap({
  map,
  cameras,
  gates,
  batch,
  loading,
  mapError,
  camerasError,
  gatesError,
  viewBounds,
}: SanyangMapProps) {
  const [view, setView] = useState<SanyangView>('core');
  // 受控时以 props 为准（测试 / 嵌入）；否则由「核心段 / 全段」开关决定。
  const activeBounds = viewBounds ?? viewBoundsOf(view);
  const controlled = Boolean(viewBounds);

  const mapHeight = canvasHeight(activeBounds, MAP_WIDTH);
  const project = useMemo(() => makeProjection(activeBounds, MAP_WIDTH, mapHeight), [activeBounds, mapHeight]);
  const miniWidth = canvasWidth(HANKOU_FULL_BOUNDS, MINIMAP_HEIGHT);
  const miniProject = useMemo(() => makeProjection(HANKOU_FULL_BOUNDS, miniWidth, MINIMAP_HEIGHT), [miniWidth]);

  const features = useMemo(() => map?.features ?? [], [map]);
  /** 按 class 排序并附带 bbox，排序与"是否落在视口内"一次算完。 */
  const ordered = useMemo(
    () => [...features]
      .map((feature, index) => ({ feature, index, box: geometryBox(feature.geometry) }))
      .sort((a, b) => (Z_ORDER[String(a.feature.properties?.class ?? '')] ?? 9)
        - (Z_ORDER[String(b.feature.properties?.class ?? '')] ?? 9)),
    [features],
  );
  /** 会被绘制的要素（口径与 SVG 一致，不含 graph_node / 闸口标记等辅助要素）。 */
  const drawable = useMemo(() => ordered.filter(item => isRenderable(item.feature)), [ordered]);
  /** 与当前视口 bbox 相交的绘制要素数（bbox 判定，不做精确裁剪）。 */
  const inViewCount = useMemo(
    () => drawable.filter(item => item.box && boundsIntersect(item.box, activeBounds)).length,
    [drawable, activeBounds],
  );
  /** 缩略条只画面状要素的 bbox，得到江滩条带轮廓（535 个 feature 全画没有意义）。 */
  const miniShapes = useMemo(
    () => ordered.flatMap(item => {
      if (!item.box || !AREA_CLASSES.has(String(item.feature.properties?.class ?? ''))) return [];
      const [x1, y1] = miniProject(item.box.minLon, item.box.maxLat);
      const [x2, y2] = miniProject(item.box.maxLon, item.box.minLat);
      return [{
        key: `${String(item.feature.properties?.class ?? 'area')}-${item.index}`,
        x: x1,
        y: y1,
        width: Math.max(0.4, x2 - x1),
        height: Math.max(0.4, y2 - y1),
      }];
    }),
    [ordered, miniProject],
  );
  // 当前视口框（在缩略条坐标系里）：用四角投影保证方向一致。
  const [viewX1, viewY1] = miniProject(activeBounds.lon.min, activeBounds.lat.max);
  const [viewX2, viewY2] = miniProject(activeBounds.lon.max, activeBounds.lat.min);

  // 当前包 geojson 没有 zone_id：明确记录检测结果，有则上色、无则降级（不猜多边形）。
  const hasZoneId = features.some(feature => typeof feature.properties?.zone_id === 'string');
  const cameraList = cameras?.cameras ?? [];
  const gateList = gates?.gates ?? [];
  const uav = cameraList.find(camera => camera.camera_type === 'uav_mobile') ?? null;
  const current = batch
    ? `${batch.timestamp_bj.slice(11, 19)} · 全园 ${batch.total_people} 人`
    : '无批次';

  return (
    <section className="sanyang-panel sanyang-map" aria-label="三阳广场地图">
      <header className="sanyang-map-head">
        <div>
          <h2>三阳广场地图</h2>
          <small>WGS84 · 等距投影（cos 纬度校正）· 纯 SVG（无第三方地图库）</small>
        </div>
        <div className="sanyang-map-head-side">
          <span className="sanyang-map-meta">
            {map ? `${features.length} feature` : '底图缺失'} · {cameraList.length} 机位 · {gateList.length} 闸口
          </span>
          {controlled ? null : (
            <div className="sanyang-view-switch" role="group" aria-label="地图范围">
              <button type="button" aria-pressed={view === 'core'} onClick={() => setView('core')}>核心段</button>
              <button type="button" aria-pressed={view === 'full'} onClick={() => setView('full')}>全段</button>
            </div>
          )}
        </div>
      </header>

      {mapError ? <MissingBlock text={mapError} /> : null}
      {!map && !mapError && loading ? <p className="sanyang-block-empty">正在加载三阳广场底图…</p> : null}

      {map ? (
        <div className="sanyang-map-canvas" data-view={controlled ? 'controlled' : view}>
          <svg
            viewBox={`0 0 ${MAP_WIDTH} ${mapHeight}`}
            preserveAspectRatio="xMidYMid meet"
            role="img"
            aria-label="三阳广场底图：广场面、走廊、台阶、坡道、封闭交叉、闸口与 28 台机位视角"
          >
            {ordered.map(item => renderFeature(
              item.feature,
              item.index,
              project,
              Boolean(item.box && boundsIntersect(item.box, activeBounds)),
            ))}

            {cameraList.map(camera => (
              <g key={camera.camera_id} data-camera-id={camera.camera_id}>
                <polygon
                  className="sanyang-camera-fov"
                  points={linePoints(camera.fov_polygon_wgs84, project)}
                  data-camera-fov={camera.camera_id}
                >
                  <title>{`${camera.camera_id} ${camera.name} · 虚拟机位（合成）· ${camera.effective_range_m}m`}</title>
                </polygon>
                {camera.camera_type !== 'uav_mobile' ? (
                  <circle className="sanyang-camera-dot" {...pointAttrs(camera, project)} r={1.8} />
                ) : null}
              </g>
            ))}

            {uav ? <UavMark camera={uav} project={project} /> : null}
            {gateList.map(gate => <GateMark key={gate.physical_gate_id} gate={gate} project={project} />)}
          </svg>

          <div className="sanyang-map-overlays">
            <figure className="sanyang-minimap" aria-label="全段定位缩略图">
              <svg viewBox={`0 0 ${miniWidth} ${MINIMAP_HEIGHT}`} preserveAspectRatio="xMidYMid meet" aria-hidden="true">
                {miniShapes.map(shape => (
                  <rect
                    key={shape.key}
                    className="sanyang-minimap-area"
                    x={shape.x}
                    y={shape.y}
                    width={shape.width}
                    height={shape.height}
                  />
                ))}
                <rect
                  className="sanyang-minimap-view"
                  data-minimap-view={controlled ? 'controlled' : view}
                  x={Math.min(viewX1, viewX2)}
                  y={Math.min(viewY1, viewY2)}
                  width={Math.abs(viewX2 - viewX1)}
                  height={Math.abs(viewY2 - viewY1)}
                />
              </svg>
              <figcaption>
                <span>全段 2.1km × 3.3km</span>
                <span data-minimap-label>当前视图：{activeBounds.label ?? '自定义范围'}</span>
              </figcaption>
            </figure>

            <ul className="sanyang-map-legend" aria-label="图例">
              <li><i className="is-plaza" />广场面 / 走廊面</li>
              <li><i className="is-line" />走廊中心线</li>
              <li><i className="is-stairs" />台阶</li>
              <li><i className="is-ramp" />坡道</li>
              <li><i className="is-blocked" />封闭交叉</li>
              <li><i className="is-gate" />闸口 G01–G14</li>
              <li><i className="is-fov" />机位 FOV（虚拟）</li>
              <li><i className="is-uav" />UAV-01（模拟补盲）</li>
            </ul>
          </div>
        </div>
      ) : null}

      <p className="sanyang-map-note">
        {hasZoneId
          ? '分区热力：底图 properties 含 zone_id，按当前批次密度上色。'
          : '分区热力：底图 geojson 无 zone_id 字段，已降级到右列「12 分区实时状态」按密度上色；地图不绘制推测多边形。分区人数点位同样不绘制（无分区多边形即无中心坐标，不做推测定位）。'}
        {' '}当前批次 {current}。机位 FOV 为合成视角范围，UAV-01 为模拟补盲机位（未接入真实无人机）。
        {' '}视口内 {inViewCount} / {drawable.length} 个绘制要素；视口外要素灰化，仅作上下文。
      </p>
      {camerasError ? <MissingBlock text={`机位数据缺失：${camerasError}`} /> : null}
      {gatesError ? <MissingBlock text={`闸口数据缺失：${gatesError}`} /> : null}
    </section>
  );
}

function pointAttrs(camera: { lon: number; lat: number }, project: Projection): { cx: number; cy: number } {
  const [x, y] = project(camera.lon, camera.lat);
  return { cx: x, cy: y };
}

function GateMark({ gate, project }: { gate: SanyangGateResponse['gates'][number]; project: Projection }) {
  const [x, y] = project(gate.mapped_lonlat[0], gate.mapped_lonlat[1]);
  const shortName = gate.name.split(/[（(]/)[0].trim();
  const flip = x > MAP_WIDTH - 130;
  return (
    <g data-feature-class="gate_exit" data-gate-id={gate.physical_gate_id}>
      <rect className="sanyang-gate" x={x - 4} y={y - 4} width={8} height={8} />
      <text
        className="sanyang-gate-label"
        x={x + (flip ? -9 : 9)}
        y={y + 3}
        textAnchor={flip ? 'end' : 'start'}
      >
        {`${gate.physical_gate_id} ${shortName}`}
      </text>
      <title>
        {`${gate.physical_gate_id} ${gate.name} · ${gate.status} · 人行开口 ${gate.estimated_ped_opening_m ?? '未知'} m`}
      </title>
    </g>
  );
}

function UavMark({ camera, project }: { camera: SanyangCameraResponse['cameras'][number]; project: Projection }) {
  const [x, y] = project(camera.lon, camera.lat);
  return (
    <g data-feature-class="uav" data-camera-id={camera.camera_id}>
      <polygon className="sanyang-uav" points={`${x},${y - 9} ${x + 7},${y} ${x},${y + 9} ${x - 7},${y}`} />
      <text className="sanyang-uav-label" x={x + 10} y={y + 3}>UAV</text>
      <title>{`${camera.camera_id} ${camera.name} · 模拟补盲机位（未接入真实无人机）`}</title>
    </g>
  );
}
