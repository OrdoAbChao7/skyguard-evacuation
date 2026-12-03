# POST /api/v1/safety/plan/simulate

## 用途

只读情景推演接口。调用方可以临时关闭/开放出口、封控区域，指定活动预计人数与推演时限，并复用当前进程中的最新事件计算一次疏散方案。

接口使用克隆后的场景和临时 `SafetyDecisionService`，不会修改当前场景、约束版本、观测版本、发布方案或四态决策。它是研究原型的辅助比较接口，不是方案发布或人工审批接口。

## 请求

```http
POST /api/v1/safety/plan/simulate
Content-Type: application/json
```

```json
{
  "disabled_exits": ["GATE_02_G02", "GATE_09_G09"],
  "opened_exits": [],
  "closed_regions": ["R_GATE_01_PLAZA"],
  "horizon_minutes": 30,
  "estimated_persons": 30000,
  "corridor_capacity_multiplier": 1.4,
  "scenario_name": "G02+G09 同时失效"
}
```

| 字段 | 类型 | 必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| `disabled_exits` | `string[]` | 否 | `[]` | 临时关闭的出口 ID |
| `opened_exits` | `string[]` | 否 | `[]` | 临时开放的出口 ID；与 `disabled_exits` 同时出现时保留关闭语义 |
| `closed_regions` | `string[]` | 否 | `[]` | 临时禁用的区域 ID |
| `horizon_minutes` | 1–360 的正整数 | 否 | 场景配置值 | 本次只读推演的规划时域，参与求解 |
| `estimated_persons` | 正整数，≤10,000,000 | 否 | 不覆盖 | 总人数按各启用区域 `holding_capacity_persons` 比例分摊为本次推演的合成观测 |
| `corridor_capacity_multiplier` | 1–2 的小数 | 否 | 不覆盖 | 建议措施「单向管制」的通道容量倍率；未标定启发式 |
| `scenario_name` | 非空字符串，最长 200 字符 | 否 | `未命名情景` | 仅在响应中回显 |

`estimated_persons` 的分摊使用最大余数法，保证各区域人数合计精确等于请求值。它只写入临时 `ObservationStore`，不会覆盖真实观测。

`corridor_capacity_multiplier`、`opened_exits` 与 `horizon_minutes` 都只作用于本次克隆场景，不改变 `data/scenarios/*.json`，也不代表现场措施已经实施。

此接口不加写操作鉴权，因为它不写入运行状态。生产环境的读鉴权边界仍应按部署策略配置。

## 成功响应

```json
{
  "simulation_id": "sim-20261121T143000-8f3a",
  "scenario_name": "G02+G09 同时失效",
  "applied": {
    "disabled_exits": ["GATE_02_G02", "GATE_09_G09"],
    "opened_exits": [],
    "closed_regions": ["R_GATE_01_PLAZA"],
    "horizon_minutes": 30,
    "estimated_persons": 30000,
    "corridor_capacity_multiplier": 1.4
  },
  "state": {
    "state": "NORMAL",
    "headline": "当前观测可信且方案已通过独立校验",
    "reasons": [],
    "publishable": true
  },
  "plan": {},
  "validation": {},
  "exclusions": [
    {
      "kind": "exit",
      "id": "GATE_02_G02",
      "reason": "disabled_by_simulation"
    },
    {
      "kind": "region",
      "id": "R_GATE_01_PLAZA",
      "reason": "closed_by_simulation"
    }
  ],
  "solve_ms": 12
}
```

`state` 是现有四态状态机的完整快照。`plan` 和 `validation` 分别为现有 `EvacuationPlan` 与 `SafetyValidationResult` 契约；数据不可信或无法形成候选方案时可以为 `null`。

`exclusions.reason` 的可能值：

| `kind` | `reason` | 含义 |
| --- | --- | --- |
| `exit` | `disabled_by_simulation` | 出口存在，已在本次克隆场景中关闭 |
| `exit` | `opened_by_simulation` | 出口存在，已在本次克隆场景中设为 open |
| `region` | `closed_by_simulation` | 区域存在，已在本次克隆场景中禁用 |
| `exit` / `region` | `not_found` | ID 不存在，未应用该项 |

未知 ID 不会导致整个请求失败。接口返回 `200`，并把每个未知 ID 记录为 `not_found`，避免静默忽略。

## 错误响应

### 400 INVALID_INPUT

请求体不符合 Zod 契约，例如数组中含空字符串、`horizon_minutes` 不是正整数，或 `scenario_name` 为空。

```json
{
  "error": {
    "code": "INVALID_INPUT",
    "message": "请求体不合法",
    "detail": []
  }
}
```

### 500 SIMULATION_FAILED

临时服务创建或求解抛出异常。

```json
{
  "error": {
    "code": "SIMULATION_FAILED",
    "message": "情景推演失败",
    "detail": "具体错误信息"
  }
}
```

## 契约测试

测试文件：`backend/tests/safety/plan-simulate.test.ts`。

| 用例 | 输入 | 验证结果 |
| --- | --- | --- |
| 基线 | 无关闭项 | 返回 `200`、`NORMAL/REROUTE` 且 `plan` 非空 |
| 单闸口失效 | 关闭 `GATE_02_G02` | 方案不向该出口分配人员，exclusions 记录关闭原因 |
| 双闸口失效 | 关闭 `GATE_02_G02`、`GATE_09_G09` | 当前容量仍充足，返回可用重分配方案，两个出口均为零分配 |
| 容量不足 | 关闭除 `GATE_07_G07` 外的 10 个出口 | 返回 `REJECT` 且不可发布 |
| 非法 ID | 关闭 `NOT_EXIST` | 返回 `200`，exclusions 含 `not_found` |
| 预计人数 | `estimated_persons=30000`、`horizon_minutes=20` | `plan.total_persons=30000`，各区域分摊与 `holding_capacity_persons` 比例误差 ≤1 人，`plan.horizon_minutes=20` |
| 建议措施 | 同时关闭/开放同一出口并设置 `corridor_capacity_multiplier=1.4` | 保留关闭语义，`applied` 如实回显倍率 |
| 状态隔离 | 关闭出口与区域后再次读取 `/status` | 当前版本和决策指纹保持不变；忽略每次读取都会变化的 `decided_at` |

测试基线会为所有 44 个启用区域准备观测，以验证规划与容量语义。补齐的门区人数仅属于测试夹具，不是场景测量值或运行时默认数据。

## 已知限制

- `estimated_persons` 是按 `holding_capacity_persons` 比例分摊的**合成人数**，不是活动售票数或现场实测人数；分摊假设“人群按在留容量分布”，真实场景需另行标定。
- `corridor_capacity_multiplier` 的 1.4 倍是前端建议措施的未标定启发式，只用于比较“单向管制”假设；不是容量测量值，也不代表现场已实施管制。
- `horizon_minutes` 现已参与本次推演，但延长时限不会改变通道物理容量，也不能替代独立校验器对逐分钟容量的复核。
- `opened_exits` 只是临时把出口状态改为 `open`；没有 `standby` 语义的真实数据支撑，不得把该结果表述为备用闸口已现场启用。
- `simulation_baseline` 现已覆盖全部 44 个启用区域（提交 `b00bb9d` 在 `data/scenarios/hankou-mvp.json` 的 `overrides` 里补齐了 11 个 `R_GATE_*_PLAZA`）。在此之前只覆盖 33/44，缺观测的区域会被判为不可信，整机进入 `DEGRADED` 且不产生方案。
- 观测有效期仍是 `config.max_observation_age_seconds = 90`：写入基线后 90 秒内 `/status` 为 `NORMAL`，超时即因 `stale` 转 `DEGRADED`（实测 `stale:134s>90s`）。这是设计属性，不是缺陷；需要稳定画面时应每 ≤60 秒重放一次写入，而不是调大阈值。
- 每次请求只计算一次，不写入当前运行状态，也不会把临时方案发布为当前方案；推演结果不构成人工审批或发布依据。
