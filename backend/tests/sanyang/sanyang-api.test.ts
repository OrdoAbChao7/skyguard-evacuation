/**
 * 三阳广场只读 API 契约测试。
 *
 * 目的：
 *  1. 数据文件缺失时 fail closed（404 SANYANG_DATA_MISSING），不得返回假数据；
 *  2. 5 个接口原样暴露数据包（535 feature / 28 机位 / 14 闸口 / 60 批次）；
 *  3. 分页越界返回空数组 + next_from:null，非法参数 400；
 *  4. 单块数据缺失不影响其他接口。
 */
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import test from 'node:test';
import { startTestServer, type TestServer } from '../helpers/api-fixtures';

const REPO_DATA = path.resolve(__dirname, '../../../data/sanyang');

/** 逐文件递归拷贝；本机 `fs.cpSync` 递归复制在 Windows 临时目录上会抛 EIO。 */
function copyDirRecursive(src: string, dest: string): void {
  fs.mkdirSync(dest, { recursive: true });
  for (const entry of fs.readdirSync(src, { withFileTypes: true })) {
    const srcPath = path.join(src, entry.name);
    const destPath = path.join(dest, entry.name);
    if (entry.isDirectory()) {
      copyDirRecursive(srcPath, destPath);
    } else {
      fs.copyFileSync(srcPath, destPath);
    }
  }
}

function seedSanyang(dataRoot: string): void {
  copyDirRecursive(REPO_DATA, path.join(dataRoot, 'sanyang'));
}

async function withSeededServer(run: (server: TestServer) => Promise<void>): Promise<void> {
  const server = await startTestServer();
  try {
    seedSanyang(server.dataRoot);
    await run(server);
  } finally {
    await server.close();
  }
}

test('GET /summary 原样返回 12 分区与全天 metrics', async () => {
  await withSeededServer(async server => {
    const response = await server.request('/api/v1/sanyang/summary');
    assert.equal(response.status, 200);
    assert.equal(response.body.zones.length, 12);
    assert.equal(response.body.metrics.total_unique_persons, 73005);
    assert.equal(response.body.metrics.morning_peak, 1203);
    assert.equal(response.body.metrics.lunch_valley_min, 82);
    assert.equal(response.body.metrics.afternoon_chrysanthemum_peak, 4923);
    assert.equal(response.body.metrics.afternoon_peak_time_bj, '15:52');
    assert.equal(response.body.metrics.evening_all_day_peak, 8083);
    assert.equal(response.body.metrics.evening_peak_time_bj, '20:12');
    assert.equal(response.body.peak_1hz_slices.evening.unique_persons, 9612);
  });
});

test('GET /cameras 返回 28 台机位，UAV-01 仍标记为虚拟机位', async () => {
  await withSeededServer(async server => {
    const response = await server.request('/api/v1/sanyang/cameras');
    assert.equal(response.status, 200);
    assert.equal(response.body.total_cameras, 28);
    assert.equal(response.body.cameras.length, 28);
    const uav = response.body.cameras.find((camera: any) => camera.camera_id === 'UAV-01');
    assert.ok(uav, '缺少 UAV-01');
    assert.equal(uav.camera_type, 'uav_mobile');
    assert.equal(uav.is_simulated, true);
    assert.ok(Array.isArray(uav.fov_polygon_wgs84) && uav.fov_polygon_wgs84.length >= 3);
    const fixed = response.body.cameras.filter((camera: any) => camera.camera_type !== 'uav_mobile');
    assert.equal(fixed.length, 27);
    assert.ok(fixed.every((camera: any) => Array.isArray(camera.fov_polygon_wgs84)));
  });
});

test('GET /gates 返回 14 座闸口 G01–G14', async () => {
  await withSeededServer(async server => {
    const response = await server.request('/api/v1/sanyang/gates');
    assert.equal(response.status, 200);
    assert.equal(response.body.gates.length, 14);
    const ids = response.body.gates.map((gate: any) => gate.physical_gate_id);
    assert.deepEqual(ids, Array.from({ length: 14 }, (_, index) => `G${String(index + 1).padStart(2, '0')}`));
  });
});

test('GET /map 返回 535 个 feature，simplify=1 只保留面状要素', async () => {
  await withSeededServer(async server => {
    const full = await server.request('/api/v1/sanyang/map');
    assert.equal(full.status, 200);
    assert.equal(full.body.features.length, 535);
    const counts = full.body.features.reduce((acc: Record<string, number>, feature: any) => {
      const klass = String(feature.properties?.class ?? 'unknown');
      acc[klass] = (acc[klass] ?? 0) + 1;
      return acc;
    }, {});
    assert.equal(counts.plaza, 4);
    assert.equal(counts.flat_corridor_area, 4);
    assert.equal(counts.flat_corridor_centerline, 248);
    assert.equal(counts.stairs, 32);
    assert.equal(counts.ramp, 14);
    assert.equal(counts.gate_exit, 14);
    assert.equal(counts.blocked_crossing, 40);

    const simplified = await server.request('/api/v1/sanyang/map?simplify=1');
    assert.equal(simplified.status, 200);
    assert.equal(simplified.body.simplified, true);
    assert.equal(simplified.body.features.length, 9);
    const classes = new Set(simplified.body.features.map((feature: any) => feature.properties.class));
    assert.deepEqual([...classes].sort(), ['flat_corridor_area', 'non_walkable', 'plaza']);
  });
});

test('GET /batches 分页：60 条 / 起点正确 / 越界为空 / 非法参数 400', async () => {
  await withSeededServer(async server => {
    const all = await server.request('/api/v1/sanyang/batches?limit=60');
    assert.equal(all.status, 200);
    assert.equal(all.body.total, 60);
    assert.equal(all.body.returned, 60);
    assert.equal(all.body.next_from, null);
    assert.equal(all.body.batches[0].timestamp_bj, '2026-11-15T00:00:00+08:00');
    assert.equal(all.body.batches[59].timestamp_bj, '2026-11-15T00:04:55+08:00');
    assert.equal(all.body.batches[0].regions.length, 12);
    assert.ok(all.body.batches.every((batch: any) => batch.total_people >= 25 && batch.total_people <= 29));

    const page = await server.request('/api/v1/sanyang/batches?from=55&limit=10');
    assert.equal(page.status, 200);
    assert.equal(page.body.returned, 5);
    assert.equal(page.body.next_from, null);

    const beyond = await server.request('/api/v1/sanyang/batches?from=60');
    assert.equal(beyond.status, 200);
    assert.deepEqual(beyond.body.batches, []);
    assert.equal(beyond.body.next_from, null);

    for (const query of ['limit=0', 'limit=500', 'limit=abc', 'from=-1', 'from=1.5']) {
      const bad = await server.request(`/api/v1/sanyang/batches?${query}`);
      assert.equal(bad.status, 400, `${query} 应被拒绝`);
      assert.equal(bad.body.error.code, 'INVALID_QUERY');
    }
  });
});

test('数据文件缺失时返回 404 SANYANG_DATA_MISSING，不用假数据兜底', async () => {
  const server = await startTestServer();
  try {
    for (const endpoint of ['summary', 'cameras', 'gates', 'map', 'batches']) {
      const response = await server.request(`/api/v1/sanyang/${endpoint}`);
      assert.equal(response.status, 404, `${endpoint} 缺失时必须 404`);
      assert.equal(response.body.error.code, 'SANYANG_DATA_MISSING');
      assert.ok(response.body.error.message.includes('data/sanyang/'));
      assert.equal(response.body.metrics, undefined);
      assert.equal(response.body.cameras, undefined);
    }
  } finally {
    await server.close();
  }
});

test('单块缺失只影响对应接口：有 summary 无 cameras 时 cameras 仍 404', async () => {
  await withSeededServer(async server => {
    fs.rmSync(path.join(server.dataRoot, 'sanyang', 'map', 'sanyang_cameras_v1.json'));
    const summary = await server.request('/api/v1/sanyang/summary');
    assert.equal(summary.status, 200);
    const cameras = await server.request('/api/v1/sanyang/cameras');
    assert.equal(cameras.status, 404);
    assert.equal(cameras.body.error.code, 'SANYANG_DATA_MISSING');
    const gates = await server.request('/api/v1/sanyang/gates');
    assert.equal(gates.status, 200);
  });
});

test('只读：POST /api/v1/sanyang/summary 不提供写入入口', async () => {
  await withSeededServer(async server => {
    const response = await server.request('/api/v1/sanyang/summary', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: '{}',
    });
    assert.ok(response.status === 404 || response.status === 405, `POST 不应成功：${response.status}`);
  });
});

