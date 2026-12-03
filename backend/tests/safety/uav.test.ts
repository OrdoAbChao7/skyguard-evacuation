import assert from 'node:assert/strict';
import path from 'node:path';
import test, { after, before } from 'node:test';
import { jsonBody, startTestServer, type TestServer } from '../helpers/api-fixtures';
import { resetSafetyServiceForTests } from '../../src/services/safety';

const HANKOU_SCENARIO = path.resolve(__dirname, '../../../data/scenarios/hankou-mvp.json');

let server: TestServer;

async function login(): Promise<Record<string, string>> {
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

before(async () => {
  process.env.SAFETY_SCENARIO_FILE = HANKOU_SCENARIO;
  resetSafetyServiceForTests();
  server = await startTestServer();
});

after(async () => {
  await server.close();
  resetSafetyServiceForTests();
  delete process.env.SAFETY_SCENARIO_FILE;
});

test('GET /api/v1/safety/uav 基线：units 原样透传且每个单元恰好 5 个键', async () => {
  const response = await server.request('/api/v1/safety/uav');
  assert.equal(response.status, 200);
  assert.deepEqual(
    Object.keys(response.body).sort(),
    ['dispatch_policy', 'observation', 'rules', 'sorties', 'units'],
  );
  assert.equal(response.body.units.length, 2);
  for (const unit of response.body.units as Array<Record<string, unknown>>) {
    assert.deepEqual(Object.keys(unit).sort(), ['id', 'name', 'source', 'status', 'verified']);
    assert.equal(typeof unit.id, 'string');
    assert.equal(typeof unit.name, 'string');
    assert.equal(typeof unit.status, 'string');
    assert.equal(typeof unit.source, 'string');
    assert.equal(typeof unit.verified, 'boolean');
  }

  // 读接口不需要写鉴权：带合法 JWT 读取结果与匿名读取完全一致。
  const admin = await login();
  const authed = await server.request('/api/v1/safety/uav', { headers: admin });
  assert.equal(authed.status, 200);
  assert.deepEqual(authed.body, response.body);
});

test('GET /api/v1/safety/uav rules：首条为梯级爬升段单向流线规则', async () => {
  const response = await server.request('/api/v1/safety/uav');
  assert.equal(response.status, 200);
  assert.ok(Array.isArray(response.body.rules));
  assert.ok(response.body.rules.length >= 1);
  assert.equal(response.body.rules[0].id, 'RULE_STAIR_CROWD_CONTROL');
  assert.equal(typeof response.body.rules[0].title, 'string');
  assert.ok(response.body.rules[0].title.length > 0);
  assert.match(response.body.rules[0].text, /40% 折减/);
});

test('GET /api/v1/safety/uav sorties：后端无航次数据时如实返回空数组', async () => {
  const response = await server.request('/api/v1/safety/uav');
  assert.equal(response.status, 200);
  assert.ok(Array.isArray(response.body.sorties));
  assert.equal(response.body.sorties.length, 0);
});

test('GET /api/v1/safety/uav dispatch_policy：事件驱动、不提供连续视频流', async () => {
  const response = await server.request('/api/v1/safety/uav');
  assert.equal(response.status, 200);
  const policy = response.body.dispatch_policy;
  assert.equal(policy.mode, 'event_driven');
  assert.equal(policy.continuous_video, false);
  assert.equal(policy.triggers.length, 3);
  assert.deepEqual(
    policy.triggers.map((trigger: { id: string }) => trigger.id),
    ['entry_inspection', 'exit_inspection', 'reverse_flow'],
  );
  assert.equal(response.body.observation.max_age_seconds, 90);
  assert.ok(
    response.body.observation.last_valid_at === null
      || typeof response.body.observation.last_valid_at === 'string',
  );
});