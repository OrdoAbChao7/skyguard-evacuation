# SkyGuard 汉口江滩真实地理仿真 · 完整复现实操与自动化验证手册 (REPRODUCE.md)

**手册版本**: v1.0.0  
**发布日期**: 2026-11-10  
**适用范围**: 评审专家、竞赛答辩评委、学术复核人员及第三方审计机构  
**遵循原则**: 《AGENTS.md》不可触碰边界第 5 条（严禁伪造测试与数据，单命令一键复现，全闭环确定性输出）

---

## 1. 运行环境前置要求 (System Prerequisites)

本系统采用纯 TypeScript/Node.js 全栈架构，不依赖任何闭源专有环境，无需外部商用数据库或 GPU 即可在本机 CPU 完成全套模拟、规划与实证评测。

### 1.1 硬件与操作系统兼容性
- **操作系统**: Windows 10/11 (PowerShell 5.1/7.x), Linux (Ubuntu 20.04/22.04 LTS), macOS (Darwin x64/arm64)
- **CPU 建议**: 4 核及以上 x86_64 / Apple Silicon
- **内存建议**: 最低 4 GB，推荐 8 GB 及以上
- **磁盘空间**: 至少保留 1.5 GB 可用空间

### 1.2 软件依赖链
- **Node.js**: $\ge \mathbf{v20.0.0}$（实测环境：Node.js v24.19.0）
- **npm**: $\ge \mathbf{10.0.0}$
- **TypeScript**: $\ge \mathbf{5.0}$ (通过工程内嵌 `tsx` 执行，无需全局安装)

---

## 2. 极简一键全流程复现指南 (Quick Start: 3 Steps)

### 步骤 1：拉取代码并安装全量依赖
在终端中进入项目根目录：
```powershell
cd e:\Projects\skyguard-evacuation
npm install
```

### 步骤 2：执行全系统一键验证流水线
只需顺序执行以下标准化指令：
```powershell
# 1. 执行全量单元测试 (242 用例，含后端 222 + 前端 20，零回归验证)
npm test

# 2. 执行核心状态机三场景验收脚本 (NORMAL / REROUTE / REJECT)
npm run demo

# 3. 执行 MVP 业务闭环端到端验证 (感知降级、VoI主动调查、审批与工单闭环)
npm run demo:mvp

# 4. 执行 4-Tier 汉口江滩端到端全维测试套件 (143 用例，100% 独立验证)
npx tsx tests/e2e/realworld_hankou/run-all-e2e.ts

# 5. 执行全栈生产编译检查 (后端 tsc 编译 + 前端 Vite 打包)
npm run build
```

**预期结果**：上述 5 条命令全部退出码为 `0`，全网 385 项测试用例 100% 通过，终端无任何报错。

---

## 3. 独立专项模块单命令复现清单 (Subsystem CLI Triggers)

若需针对特定科学成果或工程模块进行深度复核，可使用下列专用 CLI 命令：

### 3.1 GIS 拓扑与测地锚点生成管线 (M1)
重新由 11 座闸门 WGS84 测地锚点与 CGCS2000 投影生成汉口江滩标准场景 JSON：
```powershell
npx tsx scripts/gis/generate-hankou-scenario.ts
```
- **输出文件**: `data/scenarios/hankou-marshland.json`
- **预期输出**: 生成 44 区域、78 通道、11 出口，并通过 `validateScenarioReferences` 结构校验。

### 3.2 连续客流微分动力学数值积分 (M2)
运行 RK4 四阶龙格-库塔数值积分求解器，模拟 5 大压力场景（ST-01..ST-05）下的连续客流扩散与反压回溢：
```powershell
npx tsx scripts/crowd/differential-model.ts
```
- **验证重点**: 全网人流质量守恒绝对误差 $<10^{-14}$，无非物理负密度，反压切断正常。

### 3.3 参数敏感性分析与 CFL 步长扫场 (M2 & M4)
执行局部与全局参数敏感性扫描，输出敏感度总表与收敛步长：
```powershell
npx tsx scripts/crowd/sensitivity-analysis.ts
```
- **输出文件**: `evaluation/realworld_hankou/sensitivity-results.json`
- **预期输出**: 输出楼梯饱和灵敏度 $|S_{\text{stair}}| = 1.0$，柯朗数 $\text{Co} = 0.090$。

### 3.4 30-Seed 算法对比实证评测基准 (M4)
端到端重新执行 5 大算法 $\times$ 5 大压力场景 $\times$ 30 个随机种子（共 750 次独立仿真），计算均值、标准差、Bootstrap 95% 置信区间与 Wilcoxon 假设检验：
```powershell
npx tsx scripts/benchmark/run-hankou-benchmark.ts --seeds=30
```
- **输出文件**:
  - `evaluation/realworld_hankou/benchmark-results.json`（原始数据）
  - `evaluation/realworld_hankou/BENCHMARK.md`（完整学术基准报告）
- **耗时说明**: 全量 750 轮仿真总耗时约 40 ~ 60 秒。

### 3.5 4-Tier E2E 测试套件单层独立调试 (E2E)
```powershell
# Tier 1: 12 项特性等价类划分覆盖测试 (61 用例)
npx tsx --test tests/e2e/realworld_hankou/tier1-feature.test.ts

# Tier 2: 边界值、极值与故障注入测试 (60 用例)
npx tsx --test tests/e2e/realworld_hankou/tier2-boundary.test.ts

# Tier 3: 跨特性成对与正交组合交互测试 (14 用例)
npx tsx --test tests/e2e/realworld_hankou/tier3-pairwise.test.ts

# Tier 4: 真实世界宏观工作负载场景测试 (8 用例)
npx tsx --test tests/e2e/realworld_hankou/tier4-scenarios.test.ts
```

---

## 4. 关键交付物哈希防篡改自动化检验 (Automated Integrity Verification)

为确保下载的代码仓库与场景数据未被恶意篡改或损坏，可运行内置 PowerShell 脚本进行哈希比对：

```powershell
powershell -Command @"
`$expected = @{
    'data\scenarios\stadium-evacuation.json' = '7C6F0ECCF529D469A70A7729DFC51BF2B0AA53EAD57941539BBA3A166D849264';
    'data\scenarios\hankou-marshland.json'   = '9E3C10988289E6804D08B7C4D88166C1AF947B73D2F0BC1C5C732C7D47A95B24';
    'backend\src\services\safety\validator.ts' = 'FC16E0E1FE84D1029F63E0672C60E71FAE6696CEFCB41777A34571976E0240EC';
    'backend\src\services\safety\planning\evacuation-planner.ts' = 'B067A4D9B6E9F5326C4975ABD1F495C846FBC095A1C7D3698D781F120DE6481E';
    'evaluation\realworld_hankou\benchmark-results.json' = '2DCD3C779ACED5BF1C55A7FD9A20230ED29839DFA4DE0645630503819CE55FD6';
}
`$allPass = `$true
foreach (`$file in `$expected.Keys) {
    if (Test-Path `$file) {
        `$hash = (Get-FileHash `$file -Algorithm SHA256).Hash
        if (`$hash -eq `$expected[`$file]) {
            Write-Host "[OK] `$file" -ForegroundColor Green
        } else {
            Write-Host "[MISMATCH] `$file" -ForegroundColor Red
            `$allPass = `$false
        }
    } else {
        Write-Host "[MISSING] `$file" -ForegroundColor Red
        `$allPass = `$false
    }
}
if (`$allPass) { Write-Host "`nAll Key File Hashes Verified Successfully!" -ForegroundColor Cyan }
"@
```

---

## 5. 常见异常排查与诊断手册 (Troubleshooting Guide)

| 异常现象 | 可能诱因 | 解决方案 |
| :--- | :--- | :--- |
| **`npm test` 提示端口被占用** | 后端测试残留未退出进程 | 运行 `Get-Process -Name node | Stop-Process` 终止孤立 Node 进程后重试。 |
| **`run-hankou-benchmark.ts` 内存超限** | Node 默认内存限制较小 | 运行时追加环境变量：`$env:NODE_OPTIONS="--max-old-space-size=4096"`。 |
| **Overpass API 在线查询超时** | 现场网络对海外 OSM 服务器限制 | 系统已内置离线网格回退模式（`geodesic_anchor_mesh_v1`），直接运行脚本即可无缝离线构建。 |
| **Windows 执行策略报错** | PowerShell 脚本执行策略受限 | 以管理员运行 `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` 允许本地脚本执行。 |
| **前端打包出现 Rollup 告警** | 纯静态资源打包依赖关系提示 | 属于常规优化提示，不影响 `npm run build` 成功退出码（0）。 |
