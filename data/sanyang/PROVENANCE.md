# 三阳广场仿真数据包 · 数据性质说明

## 数据来源
- 来源：合作同学提交的 `gpt-6/sanyang-map-and-crowd-sim/` 数据目录（随本仓库工作树引入，未改写数值）。
- 本地核验：`data/sanyang/` 中的 `summary.json`、`teammate_gate_alignment.json`、机位 JSON、
  geojson 与样例 CSV/JSONL 均为对应原文件的**原样复制**，未增删字段或调整数字。
- 上游说明见 `gpt-6/sanyang-map-and-crowd-sim/README.md`；全天大表 Release 链接
  `https://github.com/imsquner/skyguard-vision/releases/tag/v2026.11.25-sanyang-crowd-sim`
  本机访问返回 404，未取得大表（也未核验上游提交号）。

## 数据性质（必须随界面展示）
- 全部人流、机位观测、热力结果均为**合成模拟**，种子 `seed=20261115`，场景日 `2026-11-15` 金秋菊花会。
- **不是真实摄录或实测客流。**
- 28 台摄像头全部是**虚拟机位**，`UAV-01` 为模拟补盲机位，**未接入任何真实无人机**。
- `observation_status = "synthetic_ground_truth"` 表示仿真真值，**不是视觉检测结果**。
- `quality = "ok"` 为仿真默认值，不代表真实遮挡/漏检质量。
- 最低亲水层 `Z12_RIVER_WALK_23M`：源数据标高 `16.0m`、现场未核实是否为 `23.0m`，
  状态 `unverified_16m_vs_23m`；引用该层面积/高程时必须保留此 provenance，**不得写成实测**。

## 与主系统的关系
- 本包是**独立演示场景**：12 分区（Z01–Z12）/ 14 闸口（G01–G14）/ 28 机位。
- 现有主系统基线为 44 区域 / 11 出口 / 78 走廊。
- 两者编号与口径不同；**不得覆盖现有 safety 基线与观测契约**。

## 已知缺口（实测确认）
- **全天 24h 原始大表不在仓库内**（约 3.5 GB 文本 / 764 MB 压缩包；README 指向的 Release 链接当前 404）。
- 仓库内 `region_state_batch_5s_sample.jsonl` 仅 **60 行 = 300 秒**，时间跨度
  `2026-11-15T00:00:00+08:00` → `00:04:55`，属**凌晨低谷**，`total_people` 仅 25–29 人。
- 全天窗口数应为 17,280（24h × 每 5s），样例覆盖率 **0.35%**。
- 因此界面上**全天曲线必须取自 `summary.json.metrics` 的统计值**，不得用 60 条样例冒充全天。
