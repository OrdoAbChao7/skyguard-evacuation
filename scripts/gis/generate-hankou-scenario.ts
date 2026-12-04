/**
 * 武汉汉口江滩 (Hankou Marshland) 真实地理拓扑生成管线
 *
 * 功能说明：
 * 1. 采用测地锚点网格 (Geodesic Anchor Mesh) 建模汉口江滩一期与二期 (江汉门至长江二桥，全长约 3.6 km)；
 * 2. 真实坐标基准：CGCS2000 3度分带第38带 (EPSG:4547, 中央经线 114°E) 高斯-克吕格平面投影；
 * 3. 沿江流向旋转调平：自西南 (江汉门) 向东北 (长江二桥/黄浦门) 逆时针/顺时针调平主轴 (约 45°~50°)；
 * 4. 示意坐标归一化：映射至大屏前端 SVG 画布空间 [0, 2400] x [0, 600]，四层纵向梯级高程清晰可见；
 * 5. 四层竖向防洪空间建模：
 *    - Level 3: 吴淞高程 16.0m (常年亲水平台 / 石滩踏步)
 *    - Level 2: 吴淞高程 25.0m (耐水生态林带平台)
 *    - Level 1: 吴淞高程 28.8m (滩顶大平台 / 主观江大道)
 *    - Top Dyke: 吴淞高程 31.0m (防洪大堤堤顶 / 闸口集散门区，连接沿江大道)
 * 6. 垂直交通折减：楼梯/踏步通行能力较平地通道折减 40% (按 GB 50016 与 Fruin 规范，由 80人/(m·min) 折减至 48人/(m·min))；
 * 7. 严守安全红线：保留 1 条状态为 "unknown" 且容量为 null 的临江未标定通道，以满足四态安全判定；
 * 8. 严格溯源标记：geometry_provenance="estimated", source="geodesic_anchor_mesh_v1",
 *    capacity_provenance="estimated", status_source="standard_formula_inferred", verified=false。
 */

import fs from 'node:fs';
import path from 'node:path';
import {
  SafetyScenarioSchema,
  type SafetyScenario,
  type Region,
  type Corridor,
  type SafetyExit,
  type StaffMember,
  type DemoScenario,
} from '../../backend/src/services/safety/types';
import { validateScenarioReferences } from '../../backend/src/services/safety/scenario';

// ---------------------------------------------------------------------------
// 1. 测地与投影数学模型 (CGCS2000 EPSG:4547 + 沿江轴向旋转)
// ---------------------------------------------------------------------------

export interface Wgs84Coord {
  lat: number;
  lon: number;
}

export interface ProjectedCoord {
  northing: number; // X (米)
  easting: number;  // Y (米)
}

/**
 * CGCS2000 高斯-克吕格投影 (中央经线 114°E，3度分带第38带，EPSG:4547)
 */
export function projectToCGCS2000(coord: Wgs84Coord, centralLon = 114.0): ProjectedCoord {
  const a = 6378137.0; // CGCS2000 长半轴
  const f = 1 / 298.257222101; // 扁率
  const e2 = 2 * f - f * f; // 第一偏心率平方
  const ep2 = e2 / (1 - e2); // 第二偏心率平方

  const rad = Math.PI / 180;
  const B = coord.lat * rad;
  const L = coord.lon * rad;
  const L0 = centralLon * rad;
  const l = L - L0;

  const sinB = Math.sin(B);
  const cosB = Math.cos(B);
  const tanB = Math.tan(B);

  const N = a / Math.sqrt(1 - e2 * sinB * sinB);
  const T = tanB * tanB;
  const C = ep2 * cosB * cosB;
  const A = l * cosB;

  // 赤道至纬度 B 的子午线弧长 M
  const M = a * (
    (1 - e2 / 4 - 3 * e2 * e2 / 64 - 5 * e2 * e2 * e2 / 256) * B
    - (3 * e2 / 8 + 3 * e2 * e2 / 32 + 45 * e2 * e2 * e2 / 1024) * Math.sin(2 * B)
    + (15 * e2 * e2 / 256 + 45 * e2 * e2 * e2 / 1024) * Math.sin(4 * B)
    - (35 * e2 * e2 * e2 / 3072) * Math.sin(6 * B)
  );

  const northing = M + N * tanB * (
    A * A / 2
    + (5 - T + 9 * C + 4 * C * C) * (A ** 4) / 24
    + (61 - 58 * T + T * T + 600 * C - 330 * ep2) * (A ** 6) / 720
  );

  const easting = 500000 + N * (
    A
    + (1 - T + C) * (A ** 3) / 6
    + (5 - 18 * T + T * T + 72 * C - 58 * ep2) * (A ** 5) / 120
  );

  return { northing, easting };
}

/**
 * 沿江流向旋转转换：以江汉门为原点，将东北走向的江岸调平至水平轴 +X
 */
export interface RiverAxisCoord {
  s_along: number; // 沿江轴向距离（米）
  d_cross: number; // 垂直江岸距离（米，向陆地防洪堤为正）
}

export function transformToRiverAxis(
  p: ProjectedCoord,
  origin: ProjectedCoord,
  angleRad: number,
): RiverAxisCoord {
  const dx = p.easting - origin.easting;
  const dy = p.northing - origin.northing;
  // 顺时针旋转 angleRad，使沿江方向对准 +X
  const s_along = dx * Math.sin(angleRad) + dy * Math.cos(angleRad);
  const d_cross = dx * Math.cos(angleRad) - dy * Math.sin(angleRad);
  return { s_along, d_cross };
}

// ---------------------------------------------------------------------------
// 2. 11 座防洪闸门测地锚点真实参数 (武汉市水务局与公开测绘数据)
// ---------------------------------------------------------------------------

export interface GateAnchor {
  id: string;
  gateIndex: number; // 1 ~ 11
  name: string;
  crossStreet: string;
  wgs84: Wgs84Coord;
  widthMeters: number;
  elevationMeters: number; // 闸槛/堤顶吴淞高程
  accessibility: 'stairs' | 'ramp' | 'dual';
  importance: 'S' | 'SS' | 'A' | 'B';
  description: string;
}

export const HANKOU_GATES: GateAnchor[] = [
  {
    id: 'G01',
    gateIndex: 1,
    name: '江汉门 (武汉关门)',
    crossStreet: '江汉路 / 沿江大道（江汉关前）',
    wgs84: { lat: 30.57910, lon: 114.29240 },
    widthMeters: 10.5,
    elevationMeters: 31.0,
    accessibility: 'dual',
    importance: 'S',
    description: '城市地标起点，紧邻江汉路步行街与码头，跨年/节假日人流最集中瓶颈。',
  },
  {
    id: 'G02',
    gateIndex: 2,
    name: '华清门',
    crossStreet: '华清街 / 沿江大道',
    wgs84: { lat: 30.58150, lon: 114.29520 },
    widthMeters: 4.8,
    elevationMeters: 31.0,
    accessibility: 'stairs',
    importance: 'B',
    description: '历史风貌区次要行人闸口。',
  },
  {
    id: 'G03',
    gateIndex: 3,
    name: '兰陵门',
    crossStreet: '兰陵路 / 沿江大道',
    wgs84: { lat: 30.58360, lon: 114.29780 },
    widthMeters: 6.2,
    elevationMeters: 31.0,
    accessibility: 'dual',
    importance: 'A',
    description: '连接租界美食街区，夜间休闲人流聚集口。',
  },
  {
    id: 'G04',
    gateIndex: 4,
    name: '洞庭门 (黎黄陂门)',
    crossStreet: '黎黄陂路 / 沿江大道',
    wgs84: { lat: 30.58570, lon: 114.30050 },
    widthMeters: 8.0,
    elevationMeters: 31.0,
    accessibility: 'ramp',
    importance: 'A',
    description: '连通黎黄陂路慢享街区，主游客进出通道。',
  },
  {
    id: 'G05',
    gateIndex: 5,
    name: '粤汉码头闸口',
    crossStreet: '车站路 / 沿江大道',
    wgs84: { lat: 30.58780, lon: 114.30340 },
    widthMeters: 12.0,
    elevationMeters: 31.0,
    accessibility: 'ramp',
    importance: 'S',
    description: '知音号游轮与客运码头集散口，一期工程终点，具备应急车辆进出能力。',
  },
  {
    id: 'G06',
    gateIndex: 6,
    name: '一元门',
    crossStreet: '一元路 / 沿江大道',
    wgs84: { lat: 30.59040, lon: 114.30720 },
    widthMeters: 6.5,
    elevationMeters: 31.0,
    accessibility: 'dual',
    importance: 'B',
    description: '二期工程起点，连通市委一元路片区。',
  },
  {
    id: 'G07',
    gateIndex: 7,
    name: '三阳门',
    crossStreet: '三阳路 / 沿江大道',
    wgs84: { lat: 30.59350, lon: 114.31150 },
    widthMeters: 18.0,
    elevationMeters: 31.0,
    accessibility: 'ramp',
    importance: 'SS',
    description: '江滩中央三阳集散广场枢纽，最大通行能力与车辆应急枢纽。',
  },
  {
    id: 'G08',
    gateIndex: 8,
    name: '五福门',
    crossStreet: '五福路 / 沿江大道',
    wgs84: { lat: 30.59610, lon: 114.31520 },
    widthMeters: 5.5,
    elevationMeters: 31.0,
    accessibility: 'stairs',
    importance: 'B',
    description: '居民社区型进出闸口。',
  },
  {
    id: 'G09',
    gateIndex: 9,
    name: '四唯门',
    crossStreet: '四唯路 / 沿江大道',
    wgs84: { lat: 30.59830, lon: 114.31870 },
    widthMeters: 5.0,
    elevationMeters: 31.0,
    accessibility: 'stairs',
    importance: 'B',
    description: '四唯路生活圈进出闸口。',
  },
  {
    id: 'G10',
    gateIndex: 10,
    name: '永清门',
    crossStreet: '芦沟桥路 / 沿江大道',
    wgs84: { lat: 30.60060, lon: 114.32250 },
    widthMeters: 14.0,
    elevationMeters: 31.0,
    accessibility: 'ramp',
    importance: 'S',
    description: '直通武汉天地高品质商圈，节假日青年及家庭客流大。',
  },
  {
    id: 'G11',
    gateIndex: 11,
    name: '黄浦门',
    crossStreet: '黄浦大街 / 武汉长江二桥下',
    wgs84: { lat: 30.60240, lon: 114.32580 },
    widthMeters: 10.0,
    elevationMeters: 31.0,
    accessibility: 'dual',
    importance: 'A',
    description: '二桥桥下交通枢纽，连通二桥公交接驳站与8号线黄浦路站。',
  },
];

// ---------------------------------------------------------------------------
// 3. 场景生成器主类
// ---------------------------------------------------------------------------

export class HankouScenarioGenerator {
  private originProjected: ProjectedCoord;
  private endpointProjected: ProjectedCoord;
  private riverAngleRad: number;
  private totalLengthMeters: number;

  constructor() {
    this.originProjected = projectToCGCS2000(HANKOU_GATES[0].wgs84);
    this.endpointProjected = projectToCGCS2000(HANKOU_GATES[HANKOU_GATES.length - 1].wgs84);

    const de = this.endpointProjected.easting - this.originProjected.easting;
    const dn = this.endpointProjected.northing - this.originProjected.northing;
    this.riverAngleRad = Math.atan2(de, dn); // 约 51°
    this.totalLengthMeters = Math.hypot(de, dn);
  }

  /**
   * 将沿江距离 s (0 ~ totalLengthMeters) 映射到大屏 SVG X 轴 [70, 2270]
   */
  private mapCanvasX(sMeters: number): number {
    const leftMargin = 80;
    const rightMargin = 2260;
    const ratio = Math.max(0, Math.min(1, sMeters / this.totalLengthMeters));
    return Math.round(leftMargin + ratio * (rightMargin - leftMargin));
  }

  public generate(): SafetyScenario {
    const regions: Region[] = [];
    const corridors: Corridor[] = [];
    const exits: SafetyExit[] = [];
    const staff: StaffMember[] = [];

    // 计算各闸口沿江距离
    const gateLocations = HANKOU_GATES.map((g) => {
      const proj = projectToCGCS2000(g.wgs84);
      const axis = transformToRiverAxis(proj, this.originProjected, this.riverAngleRad);
      const canvasX = this.mapCanvasX(axis.s_along);
      return { gate: g, axis, canvasX };
    });

    const nowIso = '2026-11-10T00:00:00.000Z';

    // -----------------------------------------------------------------------
    // 3.1 生成 44 个区域 (11 个分段 x 4 个竖向梯级)
    // -----------------------------------------------------------------------
    // Tier 0: 防洪大堤堤顶闸口区 (31.0m, Y: 55~115)
    // Tier 1: 滩顶大平台 / 主观江大道 (28.8m, Y: 185~275)
    // Tier 2: 耐水生态平台 / 林带 (25.0m, Y: 335~410)
    // Tier 3: 常年亲水平台 / 石滩阶梯 (16.0m, Y: 470~535)

    for (let i = 0; i < gateLocations.length; i++) {
      const idxStr = String(i + 1).padStart(2, '0');
      const { gate, canvasX } = gateLocations[i];

      // Sanyang Plaza (i=6) is the largest hub
      const isSanyangHub = i === 6;
      const isJianghanHub = i === 0;
      const isYuehanHub = i === 4;
      const isTiandiHub = i === 9;

      // 1. Tier 0: 堤顶闸门广场 (31.0m)
      const gatePlazaId = `R_GATE_${idxStr}_PLAZA`;
      const gatePlazaWidth = 120;
      const gatePlazaHeight = 60;
      const gatePlazaArea = isSanyangHub ? 6500 : isJianghanHub ? 4500 : isTiandiHub ? 5000 : 3200;
      regions.push({
        id: gatePlazaId,
        name: `${gate.name}集散门区 (31.0m)`,
        area_m2: gatePlazaArea,
        area_provenance: 'estimated',
        geometry: {
          x: canvasX - gatePlazaWidth / 2,
          y: 55,
          width: gatePlazaWidth,
          height: gatePlazaHeight,
        },
        geometry_provenance: 'estimated',
        holding_capacity_persons: Math.round(gatePlazaArea * 1.5),
        enabled: true,
        camera: {
          camera_id: `CAM-GATE-${idxStr}`,
          calibration_status: 'calibrated',
          calibration_version: 'hk-cam-v1.0',
          status: 'online',
        },
        source: 'geodesic_anchor_mesh_v1',
        verified: false,
      });

      // 出口挂载在堤顶闸门广场上
      const exitId = `GATE_${idxStr}_${gate.id}`;
      // 比流量 80 人/(m·min)
      const exitCapPerMin = Math.round(gate.widthMeters * 80);
      exits.push({
        id: exitId,
        name: `${gate.name}疏散闸口`,
        region_id: gatePlazaId,
        status: 'open',
        capacity_per_min: exitCapPerMin,
        capacity_provenance: 'estimated',
        status_source: 'standard_formula_inferred',
        verified: false,
        updated_at: nowIso,
      });

      // 现场安防与疏导人员
      staff.push({
        id: `STAFF_GATE_${idxStr}`,
        name: `${gate.name}巡检员`,
        role: 'crowd_control',
        region_id: gatePlazaId,
        status: 'available',
        skills: ['gate_control', 'crowd_divert'],
        access_code: `CODE_G${idxStr}`,
        source: 'hankou_marshland_staff_roster',
        verified: false,
      });

      // 2. Tier 1: 滩顶大平台 (28.8m)
      const l1Id = `R_S${idxStr}_L1_CREST`;
      const l1Width = 160;
      const l1Height = 90;
      const l1Area = isSanyangHub ? 65000 : isJianghanHub ? 45000 : isYuehanHub ? 48000 : isTiandiHub ? 52000 : 36000;
      regions.push({
        id: l1Id,
        name: `${gate.name.split(' ')[0]}滩顶主平台 (28.8m)`,
        area_m2: l1Area,
        area_provenance: 'estimated',
        geometry: {
          x: canvasX - l1Width / 2,
          y: 185,
          width: l1Width,
          height: l1Height,
        },
        geometry_provenance: 'estimated',
        holding_capacity_persons: Math.round(l1Area * 0.8),
        enabled: true,
        camera: {
          camera_id: `CAM-S${idxStr}-L1`,
          calibration_status: 'calibrated',
          calibration_version: 'hk-cam-v1.0',
          status: 'online',
        },
        source: 'geodesic_anchor_mesh_v1',
        verified: false,
      });

      // 3. Tier 2: 耐水生态平台 (25.0m)
      const l2Id = `R_S${idxStr}_L2_ECO`;
      const l2Width = 150;
      const l2Height = 75;
      const l2Area = isSanyangHub ? 18000 : 12000;
      regions.push({
        id: l2Id,
        name: `${gate.name.split(' ')[0]}耐水生态带 (25.0m)`,
        area_m2: l2Area,
        area_provenance: 'estimated',
        geometry: {
          x: canvasX - l2Width / 2,
          y: 335,
          width: l2Width,
          height: l2Height,
        },
        geometry_provenance: 'estimated',
        holding_capacity_persons: Math.round(l2Area * 0.6),
        enabled: true,
        camera: {
          camera_id: `CAM-S${idxStr}-L2`,
          calibration_status: 'estimated',
          calibration_version: 'hk-cam-v1.0',
          status: 'online',
        },
        source: 'geodesic_anchor_mesh_v1',
        verified: false,
      });

      // 4. Tier 3: 常年亲水平台 (16.0m)
      const l3Id = `R_S${idxStr}_L3_RIVER`;
      const l3Width = 140;
      const l3Height = 65;
      const l3Area = isSanyangHub ? 12000 : 8000;
      regions.push({
        id: l3Id,
        name: `${gate.name.split(' ')[0]}亲水步道 (16.0m)`,
        area_m2: l3Area,
        area_provenance: 'estimated',
        geometry: {
          x: canvasX - l3Width / 2,
          y: 470,
          width: l3Width,
          height: l3Height,
        },
        geometry_provenance: 'estimated',
        holding_capacity_persons: Math.round(l3Area * 0.5),
        enabled: true,
        camera: {
          camera_id: `CAM-S${idxStr}-L3`,
          calibration_status: 'estimated',
          calibration_version: 'hk-cam-v1.0',
          status: 'online',
        },
        source: 'geodesic_anchor_mesh_v1',
        verified: false,
      });
    }

    // -----------------------------------------------------------------------
    // 3.2 生成通道 Corridors
    // -----------------------------------------------------------------------

    // A. 竖向爬升通道 (Stairs / Vertical Connections) — 40% 容量折减
    // 比流量由平地 80 人/(m·min) 折减为 48 人/(m·min)
    for (let i = 0; i < gateLocations.length; i++) {
      const idxStr = String(i + 1).padStart(2, '0');
      const isSanyang = i === 6;
      const isJianghan = i === 0;
      const isYuehan = i === 4;
      const isTiandi = i === 9;

      // 1. L3 -> L2 (16m -> 25m, 9m 高差楼梯，折减40%)
      const stairL3Width = isSanyang ? 10.0 : 6.0;
      const capL3L2 = Math.round(stairL3Width * 48); // 40% 折减
      corridors.push({
        id: `C_S${idxStr}_L3_L2`,
        name: `S${idxStr}亲水平台至生态带踏步 (高差9m, 折减40%)`,
        from_region_id: `R_S${idxStr}_L3_RIVER`,
        to_region_id: `R_S${idxStr}_L2_ECO`,
        status: 'open',
        direction: 'both',
        capacity_per_min: capL3L2,
        capacity_provenance: 'estimated',
        traversal_seconds: 50, // 楼梯步速 0.6 m/s
        status_source: 'standard_formula_inferred',
        verified: false,
        updated_at: nowIso,
      });

      // 2. L2 -> L1 (25m -> 28.8m, 3.8m 高差楼梯，折减40%)
      const stairL2Width = isSanyang ? 14.0 : isJianghan ? 10.0 : 8.0;
      const capL2L1 = Math.round(stairL2Width * 48); // 40% 折减
      corridors.push({
        id: `C_S${idxStr}_L2_L1`,
        name: `S${idxStr}生态带至滩顶平台阶梯 (高差3.8m, 折减40%)`,
        from_region_id: `R_S${idxStr}_L2_ECO`,
        to_region_id: `R_S${idxStr}_L1_CREST`,
        status: 'open',
        direction: 'both',
        capacity_per_min: capL2L1,
        capacity_provenance: 'estimated',
        traversal_seconds: 35,
        status_source: 'standard_formula_inferred',
        verified: false,
        updated_at: nowIso,
      });

      // 3. L1 -> Gate Plaza (28.8m -> 31m 堤顶，楼梯/缓坡)
      // 三阳门/粤汉码头/永清门为宽缓坡，折减较轻(20%)；普通门为标准梯道(折减40%)
      const isWideRamp = isSanyang || isYuehan || isTiandi;
      const rampWidth = isSanyang ? 16.0 : isYuehan ? 12.0 : isTiandi ? 12.0 : 7.0;
      const capL1Gate = Math.round(rampWidth * (isWideRamp ? 64 : 48));
      corridors.push({
        id: `C_S${idxStr}_L1_GATE`,
        name: `S${idxStr}滩顶平台至${gateLocations[i].gate.name}集散坡梯`,
        from_region_id: `R_S${idxStr}_L1_CREST`,
        to_region_id: `R_GATE_${idxStr}_PLAZA`,
        status: 'open',
        direction: 'both',
        capacity_per_min: capL1Gate,
        capacity_provenance: 'estimated',
        traversal_seconds: 30,
        status_source: 'standard_formula_inferred',
        verified: false,
        updated_at: nowIso,
      });
    }

    // B. 沿江横向平地通道 (Longitudinal Corridors between adjacent sections)
    for (let i = 0; i < gateLocations.length - 1; i++) {
      const idxFrom = String(i + 1).padStart(2, '0');
      const idxTo = String(i + 2).padStart(2, '0');

      // 1. Tier 0 堤顶步道 (沿江大道内侧堤顶通道，宽 8m，平地 80人/(m·min))
      corridors.push({
        id: `C_DYKE_${idxFrom}_${idxTo}`,
        name: `堤顶步道 ${idxFrom}—${idxTo}`,
        from_region_id: `R_GATE_${idxFrom}_PLAZA`,
        to_region_id: `R_GATE_${idxTo}_PLAZA`,
        status: 'open',
        direction: 'both',
        capacity_per_min: 640,
        capacity_provenance: 'estimated',
        traversal_seconds: 120, // 平地 ~2分钟
        status_source: 'standard_formula_inferred',
        verified: false,
        updated_at: nowIso,
      });

      // 2. Tier 1 滩顶大平台主大道 (中央观江林荫大道，宽 14m，通行力极高)
      corridors.push({
        id: `C_L1_${idxFrom}_${idxTo}`,
        name: `滩顶主大道 ${idxFrom}—${idxTo}`,
        from_region_id: `R_S${idxFrom}_L1_CREST`,
        to_region_id: `R_S${idxTo}_L1_CREST`,
        status: 'open',
        direction: 'both',
        capacity_per_min: 1120,
        capacity_provenance: 'estimated',
        traversal_seconds: 120,
        status_source: 'standard_formula_inferred',
        verified: false,
        updated_at: nowIso,
      });

      // 3. Tier 2 耐水生态步道 (慢行林下道，宽 7m)
      corridors.push({
        id: `C_L2_${idxFrom}_${idxTo}`,
        name: `生态林道 ${idxFrom}—${idxTo}`,
        from_region_id: `R_S${idxFrom}_L2_ECO`,
        to_region_id: `R_S${idxTo}_L2_ECO`,
        status: 'open',
        direction: 'both',
        capacity_per_min: 560,
        capacity_provenance: 'estimated',
        traversal_seconds: 150,
        status_source: 'standard_formula_inferred',
        verified: false,
        updated_at: nowIso,
      });

      // 4. Tier 3 亲水步道 (石滩近水道，宽 6m)
      corridors.push({
        id: `C_L3_${idxFrom}_${idxTo}`,
        name: `亲水步道 ${idxFrom}—${idxTo}`,
        from_region_id: `R_S${idxFrom}_L3_RIVER`,
        to_region_id: `R_S${idxTo}_L3_RIVER`,
        status: 'open',
        direction: 'both',
        capacity_per_min: 480,
        capacity_provenance: 'estimated',
        traversal_seconds: 180,
        status_source: 'standard_formula_inferred',
        verified: false,
        updated_at: nowIso,
      });
    }

    // C. 枢纽特设对角连接与直连缓坡 (Hub cross-connections)
    // 三阳广场 (S07) 枢纽辐射连接
    corridors.push({
      id: 'C_HUB_S06_S07_L1',
      name: '一元门至三阳广场跨区林荫主轴',
      from_region_id: 'R_S06_L1_CREST',
      to_region_id: 'R_S07_L1_CREST',
      status: 'open',
      direction: 'both',
      capacity_per_min: 880,
      capacity_provenance: 'estimated',
      traversal_seconds: 90,
      status_source: 'standard_formula_inferred',
      verified: false,
      updated_at: nowIso,
    });
    corridors.push({
      id: 'C_HUB_S07_S08_L1',
      name: '三阳广场至五福门跨区主轴',
      from_region_id: 'R_S07_L1_CREST',
      to_region_id: 'R_S08_L1_CREST',
      status: 'open',
      direction: 'both',
      capacity_per_min: 880,
      capacity_provenance: 'estimated',
      traversal_seconds: 90,
      status_source: 'standard_formula_inferred',
      verified: false,
      updated_at: nowIso,
    });
    // 粤汉码头直通缓坡 (S05)
    corridors.push({
      id: 'C_RAMP_S05_DIRECT',
      name: '粤汉码头主观光车辆/应急无障碍直连坡道',
      from_region_id: 'R_S05_L1_CREST',
      to_region_id: 'R_GATE_05_PLAZA',
      status: 'open',
      direction: 'both',
      capacity_per_min: 960,
      capacity_provenance: 'estimated',
      traversal_seconds: 45,
      status_source: 'standard_formula_inferred',
      verified: false,
      updated_at: nowIso,
    });
    // 永清门直通武汉天地缓坡 (S10)
    corridors.push({
      id: 'C_RAMP_S10_DIRECT',
      name: '武汉天地景观天桥与无障碍下地通道',
      from_region_id: 'R_S10_L1_CREST',
      to_region_id: 'R_GATE_10_PLAZA',
      status: 'open',
      direction: 'both',
      capacity_per_min: 960,
      capacity_provenance: 'estimated',
      traversal_seconds: 40,
      status_source: 'standard_formula_inferred',
      verified: false,
      updated_at: nowIso,
    });

    // D. 严守安全红线：保留 1 条状态为 "unknown"、容量为 null 的临江未标定通道
    corridors.push({
      id: 'C_FLOOD_ESCAPE_UNKNOWN',
      name: '江汉关亲水平台低洼维修通道 (状态未知)',
      from_region_id: 'R_S01_L3_RIVER',
      to_region_id: 'R_S01_L2_ECO',
      status: 'unknown',
      direction: 'both',
      capacity_per_min: null,
      capacity_provenance: 'unknown',
      traversal_seconds: 120,
      status_source: 'hankou_marshland_safety_baseline',
      verified: false,
      updated_at: nowIso,
      closure_reason: '汛期临江低洼通道未标定，状态与容量未知，按安全铁律硬排除于规划之外',
    });

    // -----------------------------------------------------------------------
    // 3.3 自动化演示场景 Demo Scenarios (NORMAL, REROUTE, REJECT 三态)
    // -----------------------------------------------------------------------
    const demoScenarios: DemoScenario[] = [
      {
        id: 'demo_normal',
        label: '场景 A：汉口江滩常态纳凉客流安全疏散 (NORMAL)',
        description: '傍晚日常纳凉客流，主要聚集在江汉关、粤汉码头、三阳广场与武汉天地段，全网通道完好，各区域客流平稳通过就近闸口疏散。',
        expected_state: 'NORMAL',
        steps: [
          {
            action: 'observe',
            observations: {
              R_S01_L1_CREST: { count: 800, confidence: 0.92 },
              R_S01_L3_RIVER: { count: 400, confidence: 0.88 },
              R_S05_L1_CREST: { count: 600, confidence: 0.90 },
              R_S07_L1_CREST: { count: 1200, confidence: 0.95 },
              R_S07_L2_ECO: { count: 500, confidence: 0.90 },
              R_S10_L1_CREST: { count: 700, confidence: 0.92 },
            },
          },
          { action: 'recompute' },
        ],
      },
      {
        id: 'demo_flood_closure',
        label: '场景 B：三阳门主闸防洪封闸与动态重规划 (REROUTE)',
        description: '突发汛期江水上涨或闸门结构维修，三阳门疏散闸口紧急封锁，规划引擎动态分流三阳广场客流至相邻的一元门与五福门。',
        expected_state: 'REROUTE',
        steps: [
          {
            action: 'observe',
            observations: {
              R_S07_L1_CREST: { count: 1500, confidence: 0.95 },
              R_S07_L2_ECO: { count: 600, confidence: 0.92 },
              R_S06_L1_CREST: { count: 400, confidence: 0.90 },
              R_S08_L1_CREST: { count: 400, confidence: 0.90 },
            },
          },
          {
            action: 'incident.create',
            type: 'corridor_closure',
            severity: 'high',
            description: '三阳门防洪拼装闸门实施应急封堵，出入口关闭',
            affected: {
              region_ids: ['R_GATE_07_PLAZA'],
              corridor_ids: ['C_S07_L1_GATE'],
              exit_ids: ['GATE_07_G07'],
            },
            ref: 'inc_sanyang_closure',
          },
          {
            action: 'incident.confirm',
            ref: 'inc_sanyang_closure',
          },
          { action: 'recompute' },
        ],
      },
      {
        id: 'demo_capacity_shortage',
        label: '场景 C：跨年夜极限客流冲击与容量拒绝 (REJECT)',
        description: '跨年倒计时瞬间，江汉关与三阳广场区域聚集极限客流，且江汉门与三阳门同时发生严重瓶颈拥堵，独立校验器硬拦截并触发 REJECT。',
        expected_state: 'REJECT',
        steps: [
          {
            action: 'observe',
            observations: {
              R_S01_L1_CREST: { count: 12000, confidence: 0.95 },
              R_S01_L3_RIVER: { count: 6000, confidence: 0.90 },
              R_S07_L1_CREST: { count: 20000, confidence: 0.96 },
              R_S07_L2_ECO: { count: 8000, confidence: 0.92 },
            },
          },
          {
            action: 'incident.create',
            type: 'crowd_surge',
            severity: 'critical',
            description: '江汉关与三阳广场同时突破瞬时疏散承载极限',
            affected: {
              region_ids: ['R_S01_L1_CREST', 'R_S07_L1_CREST'],
              corridor_ids: ['C_S01_L1_GATE', 'C_S07_L1_GATE'],
              exit_ids: ['GATE_01_G01', 'GATE_07_G07'],
            },
            ref: 'inc_extreme_surge',
          },
          {
            action: 'incident.confirm',
            ref: 'inc_extreme_surge',
          },
          { action: 'recompute' },
        ],
      },
    ];

    // -----------------------------------------------------------------------
    // 3.4 模拟基线客流 Simulation Baseline
    // -----------------------------------------------------------------------
    const simulationBaseline: Record<string, { count: number; confidence: number }> = {};
    for (let i = 0; i < gateLocations.length; i++) {
      const idxStr = String(i + 1).padStart(2, '0');
      const isSanyang = i === 6;
      const isJianghan = i === 0;
      const isYuehan = i === 4;
      const isTiandi = i === 9;

      simulationBaseline[`R_S${idxStr}_L1_CREST`] = {
        count: isSanyang ? 2500 : isJianghan ? 1800 : isYuehan ? 1200 : isTiandi ? 1500 : 600,
        confidence: 0.92,
      };
      simulationBaseline[`R_S${idxStr}_L2_ECO`] = {
        count: isSanyang ? 800 : isJianghan ? 600 : 300,
        confidence: 0.88,
      };
      simulationBaseline[`R_S${idxStr}_L3_RIVER`] = {
        count: isSanyang ? 500 : isJianghan ? 400 : 200,
        confidence: 0.85,
      };
    }

    // -----------------------------------------------------------------------
    // 3.5 组装完整场景对象
    // -----------------------------------------------------------------------
    const scenario: SafetyScenario = {
      scenario_id: 'hankou-marshland-v1',
      name: '武汉汉口江滩 · 真实地理拓扑研究场景',
      version: '1.0.0',
      description: '武汉汉口江滩 (一期与二期，江汉门至长江二桥段，总长 3.6 km) 真实地理环境研究级疏散仿真场景。包含 11 座防洪闸口、四层竖向防洪立体空间 (16.0m 亲水平台、25.0m 耐水生态带、28.8m 滩顶主平台及 31.0m 防洪大堤堤顶)，严格建模楼梯与爬升通道 40% 通行能力折减。',
      notice: '真实地理拓扑研究场景：采用 geodesic_anchor_mesh_v1 测地锚点网格与 standard_formula_inferred 容量推导构建，verified: false。所有面积与通过耗时保留物理度量，示意坐标映射至 [0, 2400]x[0, 600] 画布。未经现场全站仪复测不得用于实际疏散应急指挥。',
      config: {
        horizon_minutes: 10,
        max_observation_age_seconds: 90,
        min_confidence: 0.6,
        trend_window_seconds: 300,
        density_consistency_tolerance: 0.25,
        work_order_reservation_ttl_minutes: 15,
        prediction_max_relative_interval_width: 0.5,
        default_thresholds: {
          watch_density: 1.0,
          high_density: 2.0,
          critical_density: 3.0,
          rise_rate_watch: 0.5,
          source: '中国建筑设计防火规范 GB 50016-2014 与 Fruin 行人服务水平 E 级安全标准',
        },
      },
      regions,
      corridors,
      exits,
      demo_scenarios: demoScenarios,
      simulation_baseline: simulationBaseline,
      map: {
        caption: '武汉汉口江滩真实地理大屏示意底图 · 测地网格投影 [0, 2400]x[0, 600]',
        backdrop: '/scenarios/hankou-marshland.png',
        backdrop_opacity: 0.35,
        landmarks: [
          { name: '江汉关钟楼 / 武汉关码头 (S01)', x: 0.05, y: 0.20 },
          { name: '粤汉码头 / 知音号 (S05)', x: 0.40, y: 0.20 },
          { name: '三阳广场中心集散枢纽 (S07)', x: 0.58, y: 0.20 },
          { name: '武汉天地商圈天桥 (S10)', x: 0.85, y: 0.20 },
          { name: '武汉长江二桥桥下 (S11)', x: 0.95, y: 0.20 },
        ],
      },
      venue: {
        name: '武汉汉口江滩公园 (一期与二期)',
        kind: 'urban_riverfront_park',
        description: '国家 4A 级旅游景区与水利风景区，集防洪屏障、市民休闲与文化展示于一体。',
        rules: [
          {
            id: 'RULE_FLOOD_PREVENTION',
            title: '防汛应急封闭硬隔离红线',
            text: '长江水位超设防水位 (25.0m) 时自动封闭三级亲水平台通道；超警戒水位时拼装铝合金防洪板封闸。',
            category: 'safety',
            mandatory: true,
            source: '武汉市防汛抗旱条例',
          },
          {
            id: 'RULE_STAIR_CROWD_CONTROL',
            title: '梯级爬升段防踩踏单向流线规则',
            text: '竖向梯道通行能力存在 40% 折减，瞬时密度超过 2.0 人/m² 时必须实行单向爬升疏导，严禁对冲。',
            category: 'operations',
            mandatory: true,
            source: '大型群众性活动安全管理条例',
          },
        ],
        uav_units: [
          {
            id: 'UAV_HANKOU_01',
            name: '江汉关—粤汉码头段空中巡逻无人机',
            status: 'available',
            source: 'synthetic_uav_fleet',
            verified: false,
          },
          {
            id: 'UAV_HANKOU_02',
            name: '三阳广场—黄浦二桥段空中巡逻无人机',
            status: 'available',
            source: 'synthetic_uav_fleet',
            verified: false,
          },
        ],
      },
      staff,
      investigation: {
        model_version: 'voi-evidence-v1',
        provenance: '合成参数：先验/似然/损失/成本由场景文件显式给出，未经真实江滩标定；不得表述为实测模型。',
        hypotheses: [
          {
            id: 'H_STABLE',
            label: '平稳',
            description: '江滩区域人流在阈值以下且趋势平稳',
            prior: 0.50,
          },
          {
            id: 'H_SURGE',
            label: '快速积聚',
            description: '晚间游客快速涌入，接近关注与高风险阈值',
            prior: 0.35,
          },
          {
            id: 'H_CRITICAL',
            label: '高危拥堵',
            description: '闸口或梯级达到极高风险临界密度，存在冲挤踩踏风险',
            prior: 0.15,
          },
        ],
        outcomes: ['signal_normal', 'signal_congested', 'inconclusive', 'unavailable'],
        likelihoods: {
          camera_query: {
            H_STABLE: { signal_normal: 0.85, signal_congested: 0.05, inconclusive: 0.07, unavailable: 0.03 },
            H_SURGE: { signal_normal: 0.15, signal_congested: 0.70, inconclusive: 0.12, unavailable: 0.03 },
            H_CRITICAL: { signal_normal: 0.03, signal_congested: 0.85, inconclusive: 0.09, unavailable: 0.03 },
          },
          staff_check: {
            H_STABLE: { signal_normal: 0.90, signal_congested: 0.04, inconclusive: 0.05, unavailable: 0.01 },
            H_SURGE: { signal_normal: 0.08, signal_congested: 0.85, inconclusive: 0.06, unavailable: 0.01 },
            H_CRITICAL: { signal_normal: 0.01, signal_congested: 0.93, inconclusive: 0.05, unavailable: 0.01 },
          },
          uav_request: {
            H_STABLE: { signal_normal: 0.88, signal_congested: 0.05, inconclusive: 0.05, unavailable: 0.02 },
            H_SURGE: { signal_normal: 0.05, signal_congested: 0.90, inconclusive: 0.03, unavailable: 0.02 },
            H_CRITICAL: { signal_normal: 0.01, signal_congested: 0.95, inconclusive: 0.02, unavailable: 0.02 },
          },
          history_query: {
            H_STABLE: { signal_normal: 0.65, signal_congested: 0.10, inconclusive: 0.20, unavailable: 0.05 },
            H_SURGE: { signal_normal: 0.15, signal_congested: 0.55, inconclusive: 0.25, unavailable: 0.05 },
            H_CRITICAL: { signal_normal: 0.05, signal_congested: 0.60, inconclusive: 0.30, unavailable: 0.05 },
          },
          prediction: {
            H_STABLE: { signal_normal: 0.70, signal_congested: 0.10, inconclusive: 0.15, unavailable: 0.05 },
            H_SURGE: { signal_normal: 0.10, signal_congested: 0.65, inconclusive: 0.20, unavailable: 0.05 },
            H_CRITICAL: { signal_normal: 0.03, signal_congested: 0.72, inconclusive: 0.20, unavailable: 0.05 },
          },
        },
        loss_matrix: {
          H_STABLE: { monitor: 0.0, dispatch: 0.15 },
          H_SURGE: { monitor: 0.45, dispatch: 0.10 },
          H_CRITICAL: { monitor: 1.00, dispatch: 0.05 },
        },
        decisions: ['monitor', 'dispatch'],
        weights: {
          risk_reduction: 1.0,
          information_gain: 0.5,
          time_cost: 0.25,
          resource_cost: 0.2,
          failure: 0.3,
        },
        normalization: {
          max_time_minutes: 10,
          max_resource_cost: 1.0,
        },
        actions: [
          {
            id: 'A_CAMERA',
            kind: 'camera_query',
            label: '查询闸口与主干道高清摄像头',
            priority: 1,
            time_cost_minutes: 0.5,
            resource_cost: 0.05,
            failure_probability: 0.03,
            base_availability: 'available',
            detects: ['camera_observation'],
            source: '汉口江滩视频监控系统',
            coverage: 'target',
            retry: {
              max_retries: 1,
              cooldown_minutes: 0.5,
              backoff_factor: 2,
            },
          },
          {
            id: 'A_STAFF',
            kind: 'staff_check',
            label: '调度现场巡防员核实人流与闸口通行状况',
            priority: 2,
            time_cost_minutes: 3.0,
            resource_cost: 0.35,
            failure_probability: 0.08,
            base_availability: 'available',
            detects: ['field_report'],
            source: '江滩安保执勤名册',
            coverage: 'target',
            retry: {
              max_retries: 1,
              cooldown_minutes: 2,
              backoff_factor: 1.5,
            },
          },
          {
            id: 'A_UAV',
            kind: 'uav_request',
            label: '申请江滩巡防无人机抵近观察',
            priority: 3,
            time_cost_minutes: 2.0,
            resource_cost: 0.55,
            failure_probability: 0.12,
            base_availability: 'available',
            detects: ['uav_observation'],
            source: '汉口江滩巡逻无人机组',
            coverage: 'neighbors',
            retry: {
              max_retries: 1,
              cooldown_minutes: 1,
              backoff_factor: 2,
            },
          },
          {
            id: 'A_HISTORY',
            kind: 'history_query',
            label: '查询区域历史客流趋势',
            priority: 4,
            time_cost_minutes: 0.2,
            resource_cost: 0.03,
            failure_probability: 0.02,
            base_availability: 'available',
            detects: ['history'],
            source: '历史客流数据库',
            coverage: 'target',
            retry: {
              max_retries: 0,
              cooldown_minutes: 0,
              backoff_factor: 1,
            },
          },
          {
            id: 'A_PREDICTION',
            kind: 'prediction',
            label: '调用短时客流预测模型',
            priority: 5,
            time_cost_minutes: 0.3,
            resource_cost: 0.05,
            failure_probability: 0.04,
            base_availability: 'available',
            detects: ['prediction'],
            source: '预测服务 ema-linear-v1',
            coverage: 'neighbors',
            retry: {
              max_retries: 0,
              cooldown_minutes: 0,
              backoff_factor: 1,
            },
          },
        ],
        stop_threshold: 0.02,
        max_investigations: 3,
        coverage_weights: {
          neighbor: 0.5,
          global: 0.3,
        },
        conflict: {
          window_minutes: 10,
          blend_prior: 0.5,
        },
        budget: {
          max_actions: 5,
          max_total_cost: 1.5,
          max_total_time_minutes: 10,
        },
      },
    };

    return scenario;
  }
}

// ---------------------------------------------------------------------------
// 4. 命令行执行入口
// ---------------------------------------------------------------------------

export function runGenerator(outputRelativePath = 'data/scenarios/hankou-marshland.json'): void {
  console.log('[GIS-Pipeline] Initializing Hankou Marshland Scenario Generator...');
  const generator = new HankouScenarioGenerator();
  const scenario = generator.generate();

  console.log(`[GIS-Pipeline] Generated ${scenario.regions.length} regions, ${scenario.corridors.length} corridors, ${scenario.exits.length} exits.`);

  // 严格执行 Zod 契约校验
  console.log('[GIS-Pipeline] Validating against SafetyScenarioSchema (Zod)...');
  const parsed = SafetyScenarioSchema.parse(scenario);

  // 严格执行引用完整性检查
  console.log('[GIS-Pipeline] Validating referential integrity...');
  const refErrors = validateScenarioReferences(parsed);
  if (refErrors.length > 0) {
    throw new Error(`Referential integrity failed:\n  ${refErrors.join('\n  ')}`);
  }

  // 输出 JSON 文件
  const projectRoot = path.resolve(__dirname, '../..');
  const outputPath = path.resolve(projectRoot, outputRelativePath);
  fs.mkdirSync(path.dirname(outputPath), { recursive: true });
  fs.writeFileSync(outputPath, JSON.stringify(parsed, null, 2), 'utf-8');

  console.log(`[GIS-Pipeline] Successfully written verified scenario JSON to:\n  ${outputPath}`);
}

if (require.main === module || process.argv[1]?.endsWith('generate-hankou-scenario.ts')) {
  try {
    runGenerator();
  } catch (err) {
    console.error('[GIS-Pipeline] Generation error:', err);
    process.exit(1);
  }
}
