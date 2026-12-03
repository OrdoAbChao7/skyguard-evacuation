/**
 * 三阳广场地图范围常量与等距投影。
 *
 * 为什么需要三组范围：
 * - `HANKOU_FULL_BOUNDS`：`hankou_full_4tier_wgs84.geojson` 的实测外包络
 *   （lon 114.294985–114.316538 / lat 30.583098–30.612714，约 2.1km × 3.3km）。
 *   这是汉口江滩**全段**，直接整幅渲染会有 4/5 的面积没有数据。
 * - `SANYANG_FULL_BOUNDS`：三阳全段，含 G07 一元门 → G12 长春门六个闸口。
 * - `SANYANG_CORE_BOUNDS`：28 台机位与 12 个分区（Z01–Z12）实际所在的核心段，
 *   机位实测分布 lon 114.300033–114.304922 / lat 30.592645–30.598279。
 *
 * 实测结论：535 个 feature 中只有 166 个与核心段 bbox 相交、223 个与三阳全段相交，
 * 其余都在江滩南北两端。因此默认按核心段渲染，视口外仍属三阳全段的要素灰化保留，
 * 并用左下角缩略条标出当前视口在全段中的位置。
 *
 * 投影为等距近似（以范围中心纬度做 cos 校正），不引入任何第三方地图库。
 */
import type { SanyangGeometry } from '../../services/sanyangApi';

export interface LonLatBounds {
  readonly lon: { readonly min: number; readonly max: number };
  readonly lat: { readonly min: number; readonly max: number };
  readonly label?: string;
}

export interface LonLatBox {
  minLon: number;
  maxLon: number;
  minLat: number;
  maxLat: number;
}

/** 经纬度 → 画布像素。 */
export type Projection = (lon: number, lat: number) => [number, number];

/** 机位与分区所在核心段（默认视图）。 */
export const SANYANG_CORE_BOUNDS: LonLatBounds = {
  lon: { min: 114.2990, max: 114.3060 },
  lat: { min: 30.5920, max: 30.5990 },
  label: '三阳核心段 · 28 机位 / 12 分区',
};

/** 三阳全段：含 G07 一元门 → G12 长春门 六个闸口。 */
export const SANYANG_FULL_BOUNDS: LonLatBounds = {
  lon: { min: 114.2990, max: 114.3075 },
  lat: { min: 30.5930, max: 30.6060 },
  label: '三阳全段 · 含 G07–G12 六个闸口',
};

/** 原始 geojson 的全段范围（用于绘制缩略定位条）。 */
export const HANKOU_FULL_BOUNDS: LonLatBounds = {
  lon: { min: 114.294985, max: 114.316538 },
  lat: { min: 30.583098, max: 30.612714 },
};

/**
 * 等距近似投影：以 `bounds` 中心纬度做 cos 校正，等比缩放到 `width × height`
 * 并居中。落在 `bounds` 之外的经纬度会返回画布外的坐标（由 SVG viewBox 裁切）。
 */
export function makeProjection(bounds: LonLatBounds, width: number, height: number): Projection {
  const midLat = (bounds.lat.min + bounds.lat.max) / 2;
  const kx = Math.cos((midLat * Math.PI) / 180);
  const lonSpan = (bounds.lon.max - bounds.lon.min) * kx;
  const latSpan = bounds.lat.max - bounds.lat.min;
  const scale = Math.min(width / lonSpan, height / latSpan);
  const offsetX = (width - lonSpan * scale) / 2;
  const offsetY = (height - latSpan * scale) / 2;
  return (lon: number, lat: number): [number, number] => [
    Number((offsetX + (lon - bounds.lon.min) * kx * scale).toFixed(2)),
    Number((offsetY + (bounds.lat.max - lat) * scale).toFixed(2)),
  ];
}

/** 按范围宽高比（含 cos 校正）推算画布高度，保证底图不被拉伸。 */
export function canvasHeight(bounds: LonLatBounds, width: number): number {
  const midLat = (bounds.lat.min + bounds.lat.max) / 2;
  const kx = Math.cos((midLat * Math.PI) / 180);
  const lonSpan = (bounds.lon.max - bounds.lon.min) * kx;
  const latSpan = bounds.lat.max - bounds.lat.min;
  return Math.max(1, Math.round((width * latSpan) / lonSpan));
}

/** 按范围宽高比（含 cos 校正）推算画布宽度，用于缩略条等固定高度的画布。 */
export function canvasWidth(bounds: LonLatBounds, height: number): number {
  const midLat = (bounds.lat.min + bounds.lat.max) / 2;
  const kx = Math.cos((midLat * Math.PI) / 180);
  const lonSpan = (bounds.lon.max - bounds.lon.min) * kx;
  const latSpan = bounds.lat.max - bounds.lat.min;
  return Math.max(1, Math.round((height * lonSpan) / latSpan));
}

/** 递归求 geometry 的经纬度外包络；无几何时返回 null。 */
export function geometryBox(geometry: SanyangGeometry | null | undefined): LonLatBox | null {
  if (!geometry) return null;
  const box: LonLatBox = { minLon: Infinity, maxLon: -Infinity, minLat: Infinity, maxLat: -Infinity };
  let seen = false;
  const walk = (coords: unknown): void => {
    if (!Array.isArray(coords)) return;
    if (typeof coords[0] === 'number' && typeof coords[1] === 'number') {
      const [lon, lat] = coords as [number, number];
      box.minLon = Math.min(box.minLon, lon);
      box.maxLon = Math.max(box.maxLon, lon);
      box.minLat = Math.min(box.minLat, lat);
      box.maxLat = Math.max(box.maxLat, lat);
      seen = true;
      return;
    }
    coords.forEach(walk);
  };
  walk((geometry as { coordinates?: unknown }).coordinates);
  return seen ? box : null;
}

/** bbox 与范围是否相交（不做精确裁剪，用于"是否落在视口内"的判断）。 */
export function boundsIntersect(box: LonLatBox, bounds: LonLatBounds): boolean {
  return box.minLon <= bounds.lon.max && box.maxLon >= bounds.lon.min
    && box.minLat <= bounds.lat.max && box.maxLat >= bounds.lat.min;
}
