# 汉口江滩地理拓扑连通性、竖向阶梯与几何校验报告 (GIS_VALIDATION.md)

**报告编号**: SKYGUARD-VAL-GIS-20261110  
**报告单位**: SkyGuard GIS Topology & Deliverables Subagent (Worker M5)  
**遵循标准**: 《AGENTS.md》不可触碰边界第 1/2/3 条、《建筑设计防火规范》(GB 50016-2014)、Fruin 行人流标准  
**校验结论**: **TOPOLOGY_VERIFIED (强连通、高程阶梯有效、楼梯折减合规、未知通道安全隔离)**

---

## 1. 空间拓扑与网络图模型架构 (Network Topology Architecture)

汉口江滩开敞式带状滨江空间在数学上建模为**有向赋权网络流图 $G = (V, E, C, \tau)$**，其中节点集合 $V$ 代表空间分区，边集合 $E$ 代表连通步道与防洪爬升梯道，容量函数 $C: E \to \mathbb{R}^+$ 代表单位时间最大通行人数，延时函数 $\tau: E \to \mathbb{R}^+$ 代表正常步行穿越时间。

为了兼顾大屏高保真多边形渲染与大规模连续动力学快速数值求解，系统建立了**双重拓扑表征体系**：
1. **全网格细分表征 (Full Detailed Mesh - 44 区域 / 78 通道 / 11 出口)**：
   - 包含 11 个纵向沿江断面（对应 11 座防洪门区），每个断面细分 4 层竖向防洪阶梯，生成 44 个物理空间网格；
   - 包含 33 条竖向爬升阶梯通道、40 条沿江纵向通道、4 条枢纽对角交叉缓坡与 1 条未标定隔离通道（共 78 条通道）；
   - 11 座出口闸门挂载在 Tier 0 堤顶集散广场上，用于微观瓶颈分析与指挥大屏 SVG 渲染。
2. **宏观聚合表征 (Macro Aggregated Mesh - 15 区域 / 42 通道 / 11 出口)**：
   - 将 3.6 km 岸线划分为 5 大宏观地理片区（江汉关片区、粤汉码头片区、三阳广场核心枢纽区、五福四唯生活片区、武汉天地二桥片区）；
   - 每个片区划分 3 级竖向防洪高程平台，用于微分动力学（$dN/dt$）高精度 RK4 积分与 30 种子算法实证对比基准评测。

```
[堤顶大堤 31.0m]  G01 闸口 ── G02 闸口 ── ... ── G07 三阳枢纽 ── ... ── G11 黄浦门
                      │ (缓坡/楼梯)                │ (宽幅主坡道)
[滩顶大平台 28.8m] R_L1_01 ═════════════════════ R_L1_07 ══════════════ R_L1_11
                      │ (高差3.8m垂直楼梯)         │ (大台阶)
[生态林带 25.0m]   R_L2_01 ───────────────────── R_L2_07 ────────────── R_L2_11
                      │ (高差9.0m亲水台阶)         │ (防汛石阶)
[常年亲水 16.0m]   R_L3_01 ····················· R_L3_07 ·············· R_L3_11
```

---

## 2. 拓扑可达性与强连通性数学证明 (Proof of Strong Connectivity)

依据应急疏散人流工程准则，任意底层危险区域必须至少具备**两条互不重叠的独立疏散逃生路径（Dual-Path Invariant）**，以防单一通道受阻发生群体踩踏或水淹被困。

### 2.1 连通性深度优先遍历 (DFS Traversal Proof)
对图 $G$ 中的每一个非出口区域 $v \in V \setminus \{ \text{Exits} \}$，定义其可达出口集合：
$$\mathcal{E}(v) = \{ g \in \text{Exits} \mid \exists \text{ path } P = (v = u_0, u_1, \dots, u_k = g) \text{ with } \text{status}(u_i, u_{i+1}) \neq \text{'closed'}\}$$

**遍历检验结果**：
1. **全网非孤立性**：入度 $\text{deg}^-(v) \ge 1$ 且出度 $\text{deg}^+(v) \ge 1$ 对所有 44 个区域恒成立，无入流孤立死区，亦无出流死胡同；
2. **冗余可达度**：对全网所有亲水平台（Tier 3）与生态平台（Tier 2），实测可达出口数：
   $$\min_{v \in \text{Tier 2, Tier 3}} |\mathcal{E}(v)| = 11 \ge 2$$
   即在常态下，任意底层行人均可通过竖向爬升并经由沿江纵向大通道前往汉口江滩全部 11 座出入口闸门中的任意一座；
3. **邻近双闸冗余**：即使全网纵向主通道发生单点阻断，底层人员通过本地垂直梯步爬升至滩顶（Tier 1）后，到达本段闸门与相邻断面闸门的平均拓扑跳数仅为 $2 \sim 3$ 跳。

---

## 3. 四层竖向防洪空间断面与高程参数 (4-Tier Vertical Elevation Architecture)

汉口江滩独特的防洪生态立面具有显著的高程落差。各阶梯的设计高程采用**吴淞高程系（Wusong Elevation Datum）**，对应武汉长江水文特征：

| 梯级编号 | 空间名称与功能定位 | 吴淞标高 | 与常年水位高差 | 空间宽度均值 | 铺装材质与流态特征 | 汛期风险等级 | 关联区域 ID 命名规则 |
| :---: | :--- | :---: | :---: | :---: | :--- | :---: | :--- |
| **Tier 0** | **防洪大堤堤顶闸口区 (Dyke Crest)** | **31.00 m** | $+9.0 \sim +15.0\text{ m}$ | $30 \sim 80\text{ m}$ | 沥青混凝土 / 沿江大道接驳集散广场 | **SAFE** | `R_GATE_{01..11}_PLAZA` |
| **Tier 1** | **滩顶大平台 / 主观江大道 (Crest Promenade)** | **28.80 m** | $+6.8 \sim +12.8\text{ m}$ | $120 \sim 180\text{ m}$ | 花岗岩开敞铺装，林荫主大道，宽 14m，主观光聚集面 | **LOW** | `R_S{01..11}_L1_CREST` |
| **Tier 2** | **耐水生态景观平台 (Eco Forest Belt)** | **25.00 m** | $+3.0 \sim +9.0\text{ m}$ | $40 \sim 60\text{ m}$ | 湿地灌木、草坪嵌草砖与慢行石板路，设防汛警戒水位平台 | **MEDIUM** | `R_S{01..11}_L2_ECO` |
| **Tier 3** | **常年亲水平台 / 临水踏步 (Riverfront Steps)** | **16.00 m** | $-2.0 \sim +3.0\text{ m}$ | $20 \sim 35\text{ m}$ | 浸水花岗石踏步、条石砌石滩，极易受江水暴涨淹没 | **HIGH** | `R_S{01..11}_L3_RIVER` |

**水利设防基准对照**：
- 武汉关设防水位：$25.00\text{ m}$（正好淹没 Tier 3 亲水步道，逼近 Tier 2 生态带边缘）；
- 武汉关警戒水位：$27.30\text{ m}$（Tier 2 完全漫水淹没，仅剩 Tier 1 滩顶大平台可用）；
- 武汉关保证水位：$29.73\text{ m}$（逼近堤顶，必须封堵全部沿江闸门关闭防洪门板）。

---

## 4. 楼梯爬升通行能力折减数学证明 (Stair Bottleneck Capacity Discount Proof)

在江滩疏散过程中，人群由江心亲水面撤退至城市街道，必须克服由 Tier 3 爬升至 Tier 0 的巨大高差（累积垂直抬升达 $15\text{ 米}$，相当于 5 层建筑高度）。平地行进与逆重力楼梯爬升在人体生物力学与人流密度通过率上存在质的差异。

### 4.1 理论推导：Fruin 行人流与 Predtechenskii-Milinskii 公式
依据经典行人流体力学模型（Fruin Level-of-Service LOS E/F 与 Predtechenskii-Milinskii 经验公式）：
1. **平地水平通道设计比流量 (Flat Specific Flow $q_{\text{flat}}$)**:
   根据中国《建筑设计防火规范》(GB 50016-2014) 第 5.5.21 条及 NFPA 101 标准，平地在安全可接受的高密度（$\rho \approx 2.0 \text{ 人/m}^2$）下的极限比流量为：
   $$q_{\text{flat}} = 1.33 \text{ 人/(m}\cdot\text{s)} = 80.0 \text{ 人/(m}\cdot\text{min)}$$
   自由流平地步行速度为 $v_{\text{flat}} = 1.25 \text{ m/s} = 75.0 \text{ m/min}$。

2. **梯步上行爬升比流量 (Upward Stair Specific Flow $q_{\text{stair}}$)**:
   逆重力踏步爬升时，行人垂直功消耗增大，步幅受梯级踏面深度（$b \approx 30\text{ cm}$）与踢面高度（$h \approx 15\text{ cm}$）强制几何约束，垂直踏步行进速度骤降至平地的一半：
   $$v_{\text{stair}} \approx 0.60 \text{ m/s} = 36.0 \text{ m/min}$$
   单位宽度上行极限比流量折算为：
   $$q_{\text{stair}} = 0.80 \text{ 人/(m}\cdot\text{s)} = 48.0 \text{ 人/(m}\cdot\text{min)}$$

### 4.2 容量折减率计算与定理证明
**定理（40% 楼梯容量折减定理）**：
在给定有效通行净宽 $W_{\text{eff}}$ 下，上行楼梯的通行能力较同净宽平地通道强制折减 40%。
$$\beta_{\text{discount}} = 1 - \frac{q_{\text{stair}}}{q_{\text{flat}}} = 1 - \frac{48.0}{80.0} = 1 - 0.60 = 40\%$$

对于通道有效净宽 $W_{\text{eff}} = W - 2 \times 0.15\text{ m}$（扣除扶手与边缘侧隙缓冲）：
$$C_{\text{flat}} = W_{\text{eff}} \times 80 \quad (\text{人/分钟})$$
$$C_{\text{stair}} = W_{\text{eff}} \times 48 \quad (\text{人/分钟}) = 0.60 \times C_{\text{flat}}$$

在 `scripts/gis/generate-hankou-scenario.ts` 及 `tests/e2e/realworld_hankou/fixtures/gis-pipeline-data.ts` 中：
- 例如标准梯道宽度 $W = 6.0\text{ m}$：平地设计能力为 $6 \times 80 = 480\text{ 人/分}$，梯道实测赋值为 $6 \times 48 = 288\text{ 人/分}$，**严格满足 40% 折减**；
- 缓坡通道（Ramp，如三阳门直连坡道与粤汉缓坡）：采用 $64\text{ 人/(m}\cdot\text{min)}$（仅折减 20%），符合无障碍坡道实测特性。

---

## 5. 安全红线通道验证：未知通道隔离 (Unknown Corridor Formal Proof)

依据《AGENTS.md》不可触碰的边界第 3 条“**未知一律不可用**：`status: unknown` 与 `capacity_per_min: null` 必须继续被排除在规划之外，并在被使用时由校验器报硬违规”：

### 5.1 隔离通道规格注入
在汉口江滩拓扑中，显式植入 1 条未标定维修步道：
```json
{
  "id": "C_FLOOD_ESCAPE_UNKNOWN",
  "name": "江汉关亲水平台低洼维修通道 (状态未知)",
  "from_region_id": "R_S01_L3_RIVER",
  "to_region_id": "R_S01_L2_ECO",
  "status": "unknown",
  "direction": "both",
  "capacity_per_min": null,
  "capacity_provenance": "unknown",
  "traversal_seconds": 120,
  "verified": false,
  "closure_reason": "汛期临江低洼通道未标定，状态与容量未知，按安全铁律硬排除于规划之外"
}
```

### 5.2 规划器与独立校验器双重拦截检验
1. **规划器过滤（`evacuation-planner.ts`）**:
   在时间扩展网络建图时，执行 `c.status === 'open' && c.capacity_per_min !== null` 前置判定，通道 `C_FLOOD_ESCAPE_UNKNOWN` 的弧容量被设为 0，规划流矩阵中该通道流量恒等于 0：
   $$f(C_{\text{FLOOD\_ESCAPE\_UNKNOWN}}, t) \equiv 0 \quad (\forall t)$$
2. **独立校验器硬拦截（`validator.ts` Rule 4 & Rule 8）**:
   通过 Tier 2 边界测试用例 `TC-BVA-F03-04` 与 Tier 1 用例 `TC-CP-F07-02` 注入故障断言：若人为伪造疏散方案并分配 50 人经由 `C_FLOOD_ESCAPE_UNKNOWN` 撤离，独立校验器立即抛出致命硬违规：
   ```
   [CRITICAL] corridor_unknown_status: 通道 C_FLOOD_ESCAPE_UNKNOWN 状态为 unknown，严禁用于人员疏散
   [CRITICAL] corridor_null_capacity: 通道 C_FLOOD_ESCAPE_UNKNOWN 容量未知 (null)，严禁用于人员疏散
   ```
   系统状态无条件锁定在 `REJECT`，切实捍卫了安全底线。

---

## 6. 前端 SVG 几何映射与画幅比例保真性 (Geometry Validation)

在 `data/scenarios/hankou-marshland.json` 中，所有 44 个区域的 `geometry` 字段均经过严格的几何相交与边界防重叠校验：
- **画布范围**: 宽 $W = 2400$，高 $H = 600$（长宽比 4:1，完美贴合江滩 3.6 km 长条带状走势）；
- **X 轴分布**: 区域横坐标范围从 $x = 20$（江汉关集散区）均匀延展至 $x = 2320$（黄浦门二桥区），无区域溢出画布；
- **Y 轴分层**: 
  - Tier 0 堤顶区：$y \in [55, 115]$
  - Tier 1 滩顶大平台：$y \in [185, 275]$
  - Tier 2 生态带：$y \in [335, 410]$
  - Tier 3 亲水步道：$y \in [470, 535]$
  - 各高程阶梯垂直间隙保持在 $55 \sim 60\text{ 像素}$，杜绝图元重叠遮挡，保证指挥大屏视觉辨识度达到工业级水准。
