/**
 * POST /api/v1/safety/observations/reset 契约测试。
 *
 * 演示注入会反复写入同一区域；ObservationStore 保留历史，不同 provider 的人数差
 * 超过阈值时会判为 conflicting_observations，使系统保持 DEGRADED。reset 必须
 * 清空历史、把版本归零，并允许随后的一次完整铺底恢复到 NORMAL。
 */
import assert from 'node:assert/strict';
import path from 'node:path';
import test from 'node:test';
import { jsonBody, startTestServer, type TestServer } from '../helpers/api-fixtures';
import { resetSafetyServiceForTests } from '../../src/services/safety';

const HANKOU_SCENARIO = path.resolve(__dirname, '../../../data/scenarios/hankou-mvp.json');

async function login(server: TestServer): Promise<Record<string, string>> {
  const response = await server.request('/api/v1/auth/login', jsonBody({
    username: process.env.SKYGUARD_ADMIN_USERNAME || 'admin',
    password: process.env.SKYGUARD_ADMIN_PASSWORD || 'skyguard2026',
  }));
  assert.equal(response.status, 200);
  return {
    Authorization: `Bearer ${response.body.access_token}`,
    'Content-Type': 'application/json',
  };
}

type SampleMap = Record<string, { count: number; confidence: number }>;

/** 铺底：以场景 simulation_baseline 为准；缺失的启用区域补保守小样本，避免 DEGRADED。 */
async function seedBaseline(server: TestServer): Promise<number> {
  const scenario = await server.request('/api/v1/safety/scenario');
  assert.equal(scenario.status, 200);
  const observations: SampleMap = { ...(scenario.body.simulation_baseline ?? {}) };
  for (const region of scenario.body.regions as Array<{ id: string; enabled: boolean }>) {
    if (!region.enabled || region.id in observations) continue;
    observations[region.id] = { count: 200, confidence: 0.9 };
  }
  const admin = await login(server);
  const response = await server.request('/api/v1/safety/observations/simulate', {
    ...jsonBody({ observations }),
    headers: admin,
  });
  assert.equal(response.status, 201);
  return Object.keys(observations).length;
}

test('有鉴权头时 reset 清空历史、版本归零并进入 DEGRADED', async () => {
  process.env.SAFETY_SCENARIO_FILE = HANKOU_SCENARIO;
  resetSafetyServiceForTests();
  const server = await startTestServer();
  try {
    const admin = await login(server);
    const ingest = await server.request('/api/v1/safety/observations/simulate', {
      ...jsonBody({ observations: { R_S04_L1_CREST: { count: 300, confidence: 0.9 } } }),
      headers: admin,
    });
    assert.equal(ingest.status, 201);
    const before = await server.request('/api/v1/safety/status');
    assert.ok(before.body.versions.observation > 0);

    const response = await server.request('/api/v1/safety/observations/reset', {
      ...jsonBody({}),
      headers: admin,
    });
    assert.equal(response.status, 200);
    assert.equal(response.body.reset, true);
    assert.equal(response.body.observation_version, 0);
    assert.equal(response.body.state, 'DEGRADED');
  } finally {
    await server.close();
  }
});

test('无鉴权头时 reset 返回 401', async () => {
  process.env.SAFETY_SCENARIO_FILE = HANKOU_SCENARIO;
  resetSafetyServiceForTests();
  const server = await startTestServer();
  try {
    const response = await server.request('/api/v1/safety/observations/reset', jsonBody({}));
    assert.equal(response.status, 401);
  } finally {
    await server.close();
  }
});

test('reset 后重新铺底可恢复 NORMAL 并生成方案', async () => {
  process.env.SAFETY_SCENARIO_FILE = HANKOU_SCENARIO;
  resetSafetyServiceForTests();
  const server = await startTestServer();
  try {
    const admin = await login(server);
    const reset = await server.request('/api/v1/safety/observations/reset', {
      ...jsonBody({}),
      headers: admin,
    });
    assert.equal(reset.status, 200);

    const seeded = await seedBaseline(server);
    assert.ok(seeded > 0);

    const status = await server.request('/api/v1/safety/status');
    assert.equal(status.status, 200);
    assert.equal(status.body.state.state, 'NORMAL');
    assert.ok(status.body.plan);
  } finally {
    await server.close();
  }
});
