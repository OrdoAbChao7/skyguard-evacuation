**FAIL — 当前工作树未达到论文自己的投稿验收合同。** 最明确的阻断项是合同 §16 要求的四份带最终输入哈希的审计 JSON 全部缺失，Round 2 已经指出这个问题。科学主张方面，未发现足以认定实地部署、E3 样本规模或所列负结果被虚报的证据。仍需收紧两处安全证据表述，并区分 E3-B 的原始计时与事后统计复核。 [投稿验收合同](E:/Projects/skyguard-evacuation/paper/PAPER_ACCEPTANCE_CONTRACT.md:42) · [Round 2 原始意见](E:/Projects/skyguard-evacuation/paper/.aris/traces/review_round2.md:33)

### 拒稿论证

论文把“可审计的安全边界”作为核心贡献，但提交包还不能兑现这项承诺。结果节把初始化为零的 `oracle_reads_zero` 算作 600 次仿真全部通过的六个安全不变量之一，而这项遥测没有插桩证明读取行为。最醒目的故障拦截结果来自 Python `validate_dynamic()` 的四类脚本注入，对照组的不安全发布由构造给定。因此，`120/120` 能说明这些夹具触发了预期拦截，却不能补足生产 TypeScript 校验边界的实证覆盖。稿件已在方法和讨论中交代这些限制，使实验结果仍可保留。投稿包的硬伤在于改进日志将相关审计写成已关闭，合同却要求四份能绑定最终稿、图件和证据映射的机器可读记录，而当前目录只有对应的 Markdown 报告。以论文自己的验收标准，编辑无法确认审计意见对应这份稿件。 [结果 §VI-A](E:/Projects/skyguard-evacuation/paper/sections/6_results.tex:4) · [方法 §V](E:/Projects/skyguard-evacuation/paper/sections/5_methodology.tex:22) · [改进日志](E:/Projects/skyguard-evacuation/paper/PAPER_IMPROVEMENT_LOG.md:46)

### 逐项裁决

| 审查项 | 裁决与依据 |
| --- | --- |
| **研究原型、AgentArts、Ascend、汉口、SC-5** | **正文已回答。** 标题和摘要将系统定位为研究架构和辅助决策原型。讨论明确写明 AgentArts 为 `not_configured`，证据限于本地 stub 与契约测试。Ascend NPU、CANN 和 `.om` 仍未验证，CPU ONNX 与 CUDA L4 各有独立归属。汉口在正文、图 1 和图 2 明示 `verified: false`。SC-5 在正文和图 4d 均归于 Python 校验器，四类注入各 30 次。**仍有一处边界表述过强**，即 §VI-A 把初始化计数器列入实测通过的不变量。 [标题](E:/Projects/skyguard-evacuation/paper/main.tex:36) · [方法](E:/Projects/skyguard-evacuation/paper/sections/5_methodology.tex:22) · [部署限制](E:/Projects/skyguard-evacuation/paper/sections/7_discussion.tex:15) |
| **E3-A 终点一致性** | **已回答。** 留存结果给出 300 次比较，完成量和完工时间的最大差均为零。方法明确说明冻结运行未记录逐时序列，曲线和热图来自 Python/NumPy 主机重放。图 5a 已使用该种子的 `126.50` 和 `60.25 min`。图 5b 的图内标题仍缩写为 “Parity”，图注已明确是两个终点指标的一致性。 [方法](E:/Projects/skyguard-evacuation/paper/sections/5_methodology.tex:10) · [E3-A 原始结果](E:/Projects/skyguard-evacuation/evaluation/paper_tits_2026_l4/e3a_spatiotemporal_ctm.json) · [图 5 图注](E:/Projects/skyguard-evacuation/paper/sections/6_results.tex:54) |
| **E3-B 计时与精度** | **部分回答。** `22.283 ms` 的两次 CUDA 同步之间主机墙钟范围写对了，符号张量预生成与 CPU Holm 校正位于计时窗口之外。窗口仍包含主机循环、张量构造和 `.item()`，是混合执行耗时。原始脚本仍在 Holm 前舍入原始 \(p\) 值，并在显著性判断前舍入调整值。正文披露该行为，并报告离线未舍入复算的 `100/100` 判决一致。这说明 Round 2 的统计影响得到检查，原始执行路径的精度修复仍未落地。 [方法](E:/Projects/skyguard-evacuation/paper/sections/5_methodology.tex:10) · [计时代码](E:/Projects/skyguard-evacuation/evaluation/paper_tits_2026_l4/run_colab_l4_supplementary.py:402) |
| **E3-C 样本与评估计数** | **正文与图 7d 已回答。** `176,000 × 25 = 4,400,000` 个生成样本，每批复用于 25 个阈值，共 `110,000,000` 次样本–阈值评估。留存网格有 625 行，预设点确为 `31/176,000` 总不安全率和 `31/115,214` 已发布条件不安全率。正文保留跨故障概率的非单调实例。原始 JSON 的 `total_zone_tick_samples: 110000000` 字段名仍可能误导直接消费该文件的读者。 [方法](E:/Projects/skyguard-evacuation/paper/sections/5_methodology.tex:34) · [结果](E:/Projects/skyguard-evacuation/paper/sections/6_results.tex:121) · [E3-C 原始结果](E:/Projects/skyguard-evacuation/evaluation/paper_tits_2026_l4/e3c_l4_perception_surface.json) |
| **负结果** | **已保留。** `V74_COMMITMENT` 在 ST-02 相对 V73 少疏散 `10,464.8` 人，并列出置信区间及 `29/30` 种子的方向。`0/0` 零容差门控拒绝全部候选。`mpc_region_selective` 的切换暴露 `1,623.70` 高于全局承诺的 `1,561.14`。`mpc_capacity_aware` 的切换差异 `p_holm=0.0752`，且仍有 `13.74` 人未疏散。VoI 的 `0.2971` 低于 heuristic 的 `0.3961` 和 random 的 `0.3433`，图 8a 也保留该排序。轮换单传感器 `+40` 偏差的 MAE `13.3338` 与 median 的 `5.1655` 并列，正文已将该实验与全传感器共同偏差的数学性质分开。 [ST-02](E:/Projects/skyguard-evacuation/paper/sections/6_results.tex:4) · [稳定性结果](E:/Projects/skyguard-evacuation/paper/sections/6_results.tex:59) · [融合结果](E:/Projects/skyguard-evacuation/paper/sections/6_results.tex:119) · [VoI 结果](E:/Projects/skyguard-evacuation/paper/sections/6_results.tex:160) |

### Round 2 仍未关闭

- **R2-12，投稿阻断。** `PROOF_AUDIT.json`、`PAPER_CLAIM_AUDIT.json`、`CITATION_AUDIT.json`、`KILL_ARGUMENT.json` 均未出现在 `paper/` 根目录。证据映射现有 86 条记录，其 `source_path` 均能解析。这项检查只确认文件可达，无法替代合同要求的逐量验证和最终输入哈希。 [验收合同 §6](E:/Projects/skyguard-evacuation/paper/PAPER_ACCEPTANCE_CONTRACT.md:24) · [验收合同 §16](E:/Projects/skyguard-evacuation/paper/PAPER_ACCEPTANCE_CONTRACT.md:42)
- **R2-8、R2-10，已披露的实现残留。** E3-B 原始脚本仍有两次舍入，SC-5 仍用进程相关的 `hash(fcls)` 生成故障位置。论文所列种子可以标识该批试验，但无法单独锁定另一个 Python 进程中的同一批故障位置。 [E3-B 实现](E:/Projects/skyguard-evacuation/evaluation/paper_tits_2026_l4/run_colab_l4_supplementary.py:430) · [SC-5 采样](E:/Projects/skyguard-evacuation/evaluation/paper_tits_2026/run_colab_e1_hankou_ctm.py:946)
- **合同自身仍有两处口径冲突。** §14 将前三张图统一归为 `gflow` 示意图，改进日志则记录 Fig. 2 为示意剖面与 JSON 重绘网络图的组合。§16 的“8 个图件文件”与同句列出的三份 JPG 和五对 PDF/PNG 不一致，按列举应为 13 个文件。生成最终哈希时应以明确的文件清单为准。 [图件与审计合同](E:/Projects/skyguard-evacuation/paper/PAPER_ACCEPTANCE_CONTRACT.md:40) · [Fig. 2 重绘记录](E:/Projects/skyguard-evacuation/paper/PAPER_IMPROVEMENT_LOG.md:52)

本次是对当前本地工作树的只读审计，核对了 LaTeX、合同、改进日志、Round 2 原始意见、八张 JPG/PNG 和相关留存产物。当前会话没有技能指定的独立双线程审稿后端，因此这份裁决来自我直接核查材料，不能充当合同要求的独立审计记录。本次也未重跑 GPU 实验或重新编译投稿 PDF。

```json
{
  "verdict": "FAIL",
  "reason_code": "unresolved_critical",
  "summary": "四份带最终输入哈希的强制审计 JSON 缺失，Round 2 投稿门槛未关闭。原型边界、E3 主要统计口径和所列负结果已在稿件中披露。"
}
```