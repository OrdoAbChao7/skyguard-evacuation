/**
 * 三阳广场独立演示数据 API（只读）。
 *
 * 定位：把陈学长 PR 中的三阳广场仿真数据包（`data/sanyang/`）原样暴露给前端演示页。
 * 刻意不提供任何写入、规划或校验入口 —— 本包是独立演示场景：
 * 12 分区（Z01–Z12）/ 14 闸口（G01–G14）/ 28 机位，与现有 44 区域 / 11 出口 / 78 走廊的
 * safety 基线编号与口径不同，不得覆盖现有安全基线与观测契约。
 *
 * 数据性质见 `data/sanyang/PROVENANCE.md`：全部为合成模拟（seed=20261115），
 * 不是真实摄录；文件缺失时返回 404 SANYANG_DATA_MISSING，不用假数据兜底。
 *
 * 路径解析沿用 `config/paths.ts`（与 data/scenarios 一致：支持 DATA_ROOT 覆盖），
 * 不写死仓库绝对路径。
 */
import { Router, type Request, type Response } from 'express';
import fs from 'node:fs';
import { resolveDataPath } from '../../config/paths';

const DATA_DIR = 'sanyang';
const SUMMARY_FILE = 'crowd-sim/summary.json';
const CAMERAS_FILE = 'map/sanyang_cameras_v1.json';
const GATES_FILE = 'map/teammate_gate_alignment.json';
const MAP_FILE = 'map/hankou_full_4tier_wgs84.geojson';
const BATCHES_FILE = 'crowd-sim/samples/region_state_batch_5s_sample.jsonl';

/** 面状要素：?simplify=1 时只返回这三类，用于低带宽底图。 */
const FACE_CLASSES = new Set(['non_walkable', 'plaza', 'flat_corridor_area']);

/** 最大分页条数：样例总计 60 条，留出余量但拒绝无界请求。 */
const MAX_BATCH_LIMIT = 200;

interface CacheEntry { mtimeMs: number; value: unknown }

const jsonCache = new Map<string, CacheEntry>();
const batchCache = new Map<string, CacheEntry>();

function fail(res: Response, status: number, code: string, message: string, detail?: unknown): null {
  res.status(status).json({ error: { code, message, ...(detail === undefined ? {} : { detail }) } });
  return null;
}

function fileOf(relativePath: string): string {
  return resolveDataPath(DATA_DIR, ...relativePath.split('/'));
}

function missing(res: Response, relativePath: string): null {
  return fail(
    res,
    404,
    'SANYANG_DATA_MISSING',
    `三阳广场数据文件缺失：data/sanyang/${relativePath}。请按 data/sanyang/PROVENANCE.md 补齐，不得用假数据兜底。`,
  );
}

function loadJson(res: Response, relativePath: string): unknown | null {
  let file: string;
  try {
    file = fileOf(relativePath);
  } catch (error) {
    return fail(res, 500, 'SANYANG_DATA_INVALID', `数据路径非法：${(error as Error).message}`);
  }
  if (!fs.existsSync(file)) return missing(res, relativePath);
  try {
    const stat = fs.statSync(file);
    const cached = jsonCache.get(file);
    if (cached && cached.mtimeMs === stat.mtimeMs) return cached.value;
    const value: unknown = JSON.parse(fs.readFileSync(file, 'utf8'));
    jsonCache.set(file, { mtimeMs: stat.mtimeMs, value });
    return value;
  } catch (error) {
    return fail(res, 500, 'SANYANG_DATA_INVALID', `数据文件无法解析：data/sanyang/${relativePath}（${(error as Error).message}）`);
  }
}

function loadBatches(res: Response): unknown[] | null {
  let file: string;
  try {
    file = fileOf(BATCHES_FILE);
  } catch (error) {
    return fail(res, 500, 'SANYANG_DATA_INVALID', `数据路径非法：${(error as Error).message}`);
  }
  if (!fs.existsSync(file)) return missing(res, BATCHES_FILE);
  try {
    const stat = fs.statSync(file);
    const cached = batchCache.get(file);
    if (cached && cached.mtimeMs === stat.mtimeMs) return cached.value as unknown[];
    const rows = fs.readFileSync(file, 'utf8')
      .split(/\r?\n/)
      .filter(line => line.trim().length > 0)
      .map(line => JSON.parse(line) as unknown);
    batchCache.set(file, { mtimeMs: stat.mtimeMs, value: rows });
    return rows;
  } catch (error) {
    return fail(res, 500, 'SANYANG_DATA_INVALID', `批次文件无法解析：data/sanyang/${BATCHES_FILE}（${(error as Error).message}）`);
  }
}

function queryOf(req: Request, name: string): string | undefined {
  const value = req.query[name];
  if (Array.isArray(value)) return typeof value[0] === 'string' ? value[0] : undefined;
  return typeof value === 'string' ? value : undefined;
}

export const sanyangRouter = Router();

/** 全天统计摘要（12 分区定义 + metrics + 两个 1Hz 切片窗口）。原样返回。 */
sanyangRouter.get('/summary', (_req, res) => {
  const summary = loadJson(res, SUMMARY_FILE);
  if (summary === null) return;
  res.json(summary);
});

/** 28 台机位定义（含 fov_polygon_wgs84）。原样返回。 */
sanyangRouter.get('/cameras', (_req, res) => {
  const cameras = loadJson(res, CAMERAS_FILE);
  if (cameras === null) return;
  res.json(cameras);
});

/** 14 座闸口对齐契约（G01–G14）。原样返回。 */
sanyangRouter.get('/gates', (_req, res) => {
  const gates = loadJson(res, GATES_FILE);
  if (gates === null) return;
  res.json(gates);
});

/** 底图 geojson（WGS84）。?simplify=1 只返回 plaza / flat_corridor_area / non_walkable 面。 */
sanyangRouter.get('/map', (req, res) => {
  const map = loadJson(res, MAP_FILE);
  if (map === null) return;
  if (queryOf(req, 'simplify') !== '1') {
    res.json(map);
    return;
  }
  const collection = map as { type?: string; features?: Array<{ properties?: Record<string, unknown> }> };
  const features = Array.isArray(collection.features) ? collection.features : [];
  res.json({
    type: 'FeatureCollection',
    simplified: true,
    note: '简化模式仅返回面状要素（plaza / flat_corridor_area / non_walkable）；线状、点位与机位不在其中。',
    features: features.filter(feature => FACE_CLASSES.has(String(feature.properties?.class ?? ''))),
  });
});

/** 5s 批次分页（样例共 60 条 = 300 秒）。超出范围返回空数组 + next_from: null。 */
sanyangRouter.get('/batches', (req, res) => {
  const fromRaw = queryOf(req, 'from');
  const limitRaw = queryOf(req, 'limit');
  const from = fromRaw === undefined ? 0 : Number(fromRaw);
  const limit = limitRaw === undefined ? 60 : Number(limitRaw);

  if (!Number.isInteger(from) || from < 0) {
    return fail(res, 400, 'INVALID_QUERY', 'from 必须是不小于 0 的整数', { from: fromRaw });
  }
  if (!Number.isInteger(limit) || limit < 1 || limit > MAX_BATCH_LIMIT) {
    return fail(res, 400, 'INVALID_QUERY', `limit 必须是 1–${MAX_BATCH_LIMIT} 之间的整数`, { limit: limitRaw });
  }

  const rows = loadBatches(res);
  if (rows === null) return;

  const total = rows.length;
  const batches = from >= total ? [] : rows.slice(from, from + limit);
  const next = from + batches.length;
  res.json({
    total,
    from,
    limit,
    returned: batches.length,
    next_from: batches.length > 0 && next < total ? next : null,
    batches,
  });
});
