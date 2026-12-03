/**
 * POST /api/v1/safety/incidents/clear 契约测试。
 *
 * 已确认事件会关闭出口/通道：残留事件让四态至少停在 REROUTE，容量不足时直接 REJECT，
 * 使后续演示注入的结果与预期完全对不上。clear 必须清空事件库、立即重算，
 * 并让系统在重新铺底后回到「无事件」的 NORMAL。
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

/** 关闭前两个出口并立即确认，模拟「一台设备上遗留的已确认事件」。 */
async function confirmClosureIncident(server: TestServer): Promise<string> {
  const scenario = await server.request('/api/v1/safety/scenario');
  assert.equal(scenario.status, 200);
  const exitIds = (scenario.body.exits as Array<{ id: string }>).slice(0, 2).map(exit => exit.id);
  assert.equal(exitIds.length, 2);
  const admin = await login(server);
  const created = await server.request('/api/v1/safety/incidents', {
    ...jsonBody({
      type: 'corridor_closure',
      description: '测试：两个出口临时关闭',
      severity: 'high',
      affected: { exit_ids: exitIds },
      confirm_immediately: true,
      source: 'simulation',
    }),
    headers: admin,
  });
  assert.equal(created.status, 201);
  assert.equal(created.body.incident.status, 'confirmed');
  return created.body.incident.id;
}

test('无鉴权头时 incidents/clear 返回 401', async () => {
  process.env.SAFETY_SCENARIO_FILE = HANKOU_SCENARIO;
  resetSafetyServiceForTests();
  const server = await startTestServer();
  try {
    const response = await server.request('/api/v1/safety/incidents/clear', jsonBody({}));
    assert.equal(response.status, 401);
  } finally {
    await server.close();
  }
});

test('存在已确认事件时 clear 清空事件库并回读四态', async () => {
  process.env.SAFETY_SCENARIO_FILE = HANKOU_SCENARIO;
  resetSafetyServiceForTests();
  const server = await startTestServer();
  try {
    const incidentId = await confirmClosureIncident(server);
    const before = await server.request('/api/v1/safety/status');
    assert.equal(before.status, 200);
    assert.ok(before.body.state.active_incident_ids.includes(incidentId));

    const admin = await login(server);
    const cleared = await server.request('/api/v1/safety/incidents/clear', {
      ...jsonBody({}),
      headers: admin,
    });
    assert.equal(cleared.status, 200);
    assert.ok(cleared.body.cleared >= 1);
    assert.equal(cleared.body.active_after, 0);
    assert.ok(['NORMAL', 'REROUTE', 'DEGRADED', 'REJECT'].includes(cleared.body.state));
    assert.match(cleared.body.reason, /不再影响/);

    const after = await server.request('/api/v1/safety/status');
    assert.equal(after.body.incidents.length, 0);
    assert.deepEqual(after.body.state.active_incident_ids, []);
  } finally {
    await server.close();
  }
});

test('清空事件后重新铺底可回到 NORMAL（事件不再影响四态判定）', async () => {
  process.env.SAFETY_SCENARIO_FILE = HANKOU_SCENARIO;
  resetSafetyServiceForTests();
  const server = await startTestServer();
  try {
    const incidentId = await confirmClosureIncident(server);
    assert.ok(await seedBaseline(server) > 0);

    // 事件污染：即使方案本身可行，四态也会停在 REROUTE（容量被打穿时是 REJECT）。
    const polluted = await server.request('/api/v1/safety/status');
    assert.equal(polluted.status, 200);
    assert.notEqual(polluted.body.state.state, 'NORMAL');
    assert.ok(polluted.body.state.active_incident_ids.includes(incidentId));

    const admin = await login(server);
    const cleared = await server.request('/api/v1/safety/incidents/clear', {
      ...jsonBody({}),
      headers: admin,
    });
    assert.equal(cleared.status, 200);
    assert.equal(cleared.body.active_after, 0);

    // 清除后无需重新注入：同一批观测重算即应回到 NORMAL。
    const after = await server.request('/api/v1/safety/status');
    assert.equal(after.body.state.state, 'NORMAL');
    assert.ok(after.body.plan, '清空事件后必须存在已校验方案');
    assert.equal(after.body.validation.valid, true);
  } finally {
    await server.close();
  }
});
