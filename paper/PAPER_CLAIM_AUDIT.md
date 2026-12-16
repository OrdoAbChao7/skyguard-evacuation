**投稿审计结论为 `FAIL`。** 核对发现一处明确的单位错误，以及几处会影响读者复核结果的统计标注和证据映射缺口。主要实验效应在已核对的数据中得到支持。

| 优先级 | 发现 | 投稿前应修正的内容 |
|---|---|---|
| 阻断 | §VII-A 将总出口通行能力写成 `8,040 p/m`。场景的 11 个出口按 `capacity_per_min` 求和为 `8,040 persons/min`，§V 和摘要也采用每分钟口径。 | 将讨论中的单位改为 `p/min`。[讨论](/E:/Projects/skyguard-evacuation/paper/sections/7_discussion.tex:7) · [场景源数据](/E:/Projects/skyguard-evacuation/data/scenarios/hankou-marshland-v752-base.json) |
| 重要 | §VI-A 将 SC-2 的 `−70.4583 min`、95% CI `[-73.1250, −67.4917]` 和两套 Holm p 值放在 E3-B 的叙述下。差值及点态、未校正的 bootstrap CI 来自冻结 E1，E3-B 提供置换检验和 Holm 判定。 | 在结果句中明确区间与 p 值各自的来源和校正口径。[结果](/E:/Projects/skyguard-evacuation/paper/sections/6_results.tex:8) · [E1](/E:/Projects/skyguard-evacuation/evaluation/paper_tits_2026/e1_summary.json) · [E3-B](/E:/Projects/skyguard-evacuation/evaluation/paper_tits_2026_l4/e3b_gpu_permutation_audit.json) |
| 重要 | Fig. 4b 将 SC-1 的 `180.00 min` 右删失值绘为普通 makespan 点，V74 的均值也包含两个删失值。Fig. 5b 的阴影取 30 个种子的逐时刻 `p025–p975`，图注没有定义其统计含义。 | 给 Fig. 4b 标出删失及其汇总方式，并在 Fig. 5b 图注注明经验分位数带。[绘图源码](/E:/Projects/skyguard-evacuation/paper/figures/generate_paper_figures.py:75) · [Fig. 5b 分位数计算](/E:/Projects/skyguard-evacuation/paper/figures/generate_paper_figures.py:193) |
| 重要 | E1 冻结记录支持 515 次聚合跳过检查全部发生于 SC-2。计数合并了缺失、关闭和无容量的通道，记录没有保留对应通道 ID。当前措辞仍容易让读者把 L3→L2 转移和指定未知通道理解为逐事件核验结果。 | 将 515 次限定为聚合计数，并把具体通道归因表述为基于代码的解释。[结果](/E:/Projects/skyguard-evacuation/paper/sections/6_results.tex:6) · [E1 汇总](/E:/Projects/skyguard-evacuation/evaluation/paper_tits_2026/e1_summary.json) |
| 重要 | `CLAIM_EVIDENCE_MAP.json` 的 86 个 ID 唯一，`n` 均为正整数，`source_path` 均存在，`reported_value` 均为非空字符串或数字。映射仍缺少 Hankou ST-02 配对差值、CI、p 值和 `29/30`，以及 E1 切换次数的配对检验。SC-3/SC-4 条目还指向只绘制 SC-1 或 SC-2 的面板。 | 补齐配对证据并逐条纠正图号。把复合条目的样本单位写清楚，例如 E3-B 的 100 项检验、每项 30 个配对种子和 20,000 次置换。[证据映射](/E:/Projects/skyguard-evacuation/paper/CLAIM_EVIDENCE_MAP.json:318) |

直接从源 JSON 做了 **179 项** Hankou/E1 和稳定性表格数值比较，以及 **180 项** E1 映射数值比较，均在所示精度的舍入范围内。另核对了 Table I 的 14 个检查族和 33 个代码、VoI 的 trial/seed/cluster-bootstrap 区间、检测与融合的关键分母、P2PNet 的 forward-only 延迟、ONNX CPU 的 p50/mean，以及场景和 E2 残差输入的 SHA-256。Table IV 对 `1,623.70` 和 `1,561.14` 的 `switches` 表述应具体写成 **person-switches**。Table V 的检测延迟范围与各变更机制的**中位数**相符，表头应注明这一汇总口径。[结果表](/E:/Projects/skyguard-evacuation/paper/sections/6_results.tex:90)

**Round-2 复核。** 当前稿件已体现生产与动态路径分开、条件化的稳定性命题、按记录去重的融合假设、E3-A 的 300/300 **端点**一致性、E3-B 的 CUDA 计时范围，以及 E3-C 的 **440 万次抽样复用于 1.10 亿次阈值评估**。对 E3-C 的 625 个网格单元复算确认，25 个固定故障概率切片的总不安全次数均随阈值非递增，25 个切片的条件不安全率均至少上升过一次。Fig. 8 的 `ms/tick` 与 `ms/run` 也已分开。右删失的修订落实到了表格，Fig. 4b 仍有上述缺口。[方法](/E:/Projects/skyguard-evacuation/paper/sections/5_methodology.tex) · [E3-C 源数据](/E:/Projects/skyguard-evacuation/evaluation/paper_tits_2026_l4/e3c_l4_perception_surface.json) · [绘图源码](/E:/Projects/skyguard-evacuation/paper/figures/generate_paper_figures.py)

本次审计为只读。图表核验以生成源码和 JSON 输入为依据，未逐像素比对最终 PDF，也未完成全部 86 条映射的逐字段语义验收。技能指定的跨模型审稿接口在本会话不可用，Hankou、E1 和 E3 另由一个无历史上下文的审查代理复核。

```json
{
  "verdict": "FAIL",
  "reason_code": "claim_mismatch",
  "summary": "出口容量单位错误，E1 区间的来源和校正口径需澄清，图中删失与经验分位数带需补标，证据映射仍有缺项和错误面板指向。"
}
```