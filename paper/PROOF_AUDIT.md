本轮投稿审计判定为 **FAIL**。定理 2 的生产状态机结论在其明确前提下成立，但不能直接推广到动态仿真的区域决策。算法 1 在缺少候选方案时也无法按所写的生产路径执行。这两处会改变读者对发布门禁的理解。

### 定理与公式

| 审计项 | 结论 |
|---|---|
| 定理 1 | 在场景资产 ID 唯一、有效网络由同一场景完整构造的前提下成立。缺失 ID 由引用检查拦截。已知 ID 的有效状态为 `unknown` 或被事件覆盖为 `closed` 时产生硬违规，基础容量为 `null` 时也产生硬违规。验证器据此返回 `valid=false`，且没有读取 `plan.status`。建议把 ID 唯一性写入量化域，因为构图及验证均按 ID 建 `Map`。 [论文](/E:/Projects/skyguard-evacuation/paper/sections/4_safety_kernel.tex:84) · [验证器](/E:/Projects/skyguard-evacuation/backend/src/services/safety/validator.ts:105) · [有效网络](/E:/Projects/skyguard-evacuation/backend/src/services/safety/network.ts:89) |
| 定理 2 | 生产分支的判定顺序与代码一致。观测不可信或无方案先进入 `DEGRADED`，非版本类硬违规进入 `REJECT`，剩余版本失效进入不可发布的 `REROUTE`，其余按事件存在与否进入可发布的 `REROUTE` 或 `NORMAL`。该结论依赖调用方提供匹配的验证结果。动态部分关于旧路线回退的局部充要条件成立，但区域 `validated` 可以与全局不可发布状态并存。 [论文](/E:/Projects/skyguard-evacuation/paper/sections/4_safety_kernel.tex:91) · [状态机](/E:/Projects/skyguard-evacuation/backend/src/services/safety/state-machine.ts:120) · [动态降级](/E:/Projects/skyguard-evacuation/scripts/simulation/v752/safety.ts:311) |
| 定理 3 | 在 \(W>0\)、每条采纳记录误差至多为 \(\epsilon\) 及精确实数算术下成立。非负归一化权重给出 \(\epsilon\) 上界，四位小数舍入增加至多 \(5\times10^{-5}\)，公共偏差因权重和为 1 原样保留。筛选、偏斜、冲突和记录数门槛与代码一致。`reliabilityFloor=0` 时，两条相同的零权重记录可以通过门槛并返回 `usable=true`、`value=NaN`，因此 \(W>0\) 是实质前提。 [论文](/E:/Projects/skyguard-evacuation/paper/sections/4_safety_kernel.tex:98) · [融合实现](/E:/Projects/skyguard-evacuation/backend/src/services/safety/fusion/fusion.ts:238) |
| 命题 4 | 成立。受限最小值可达，且受限类与全局最优解集不相交，因此受限最小值严格大于全局最小值。\(K<S(U^*)\) 只排除选定的 \(U^*\)，严格性来自对整个最优解集的排除。C65 支持所测配置的经验陈述，论文也明确限定了这一点。 [命题](/E:/Projects/skyguard-evacuation/paper/sections/4_safety_kernel.tex:112) · [研究主张](/E:/Projects/skyguard-evacuation/research/CLAIMS.md) |
| 公式 (2) | `main.tex` 的包含顺序使融合误差界为公式 (1)，Weidmann 速度为公式 (2)。低密度分支 \(\rho\le0.02\)、拥挤分支 \(\rho\ge\rho_{\max}\)、中间指数式及三个参数均与 E1 Python 实现一致。Python 末尾的限幅在中间分支的实数定义域内不会改变结果。 [主文件](/E:/Projects/skyguard-evacuation/paper/main.tex:46) · [共享符号](/E:/Projects/skyguard-evacuation/paper/math_commands.tex) · [公式](/E:/Projects/skyguard-evacuation/paper/sections/5_methodology.tex:13) · [E1 实现](/E:/Projects/skyguard-evacuation/evaluation/paper_tits_2026/run_colab_e1_hankou_ctm.py:36) |

### 算法 1 逐行核对

| 算法行 | 与实现的对应关系 |
|---|---|
| 1 | **缺少候选方案分支。** 先调用 `validateSafetyPlan(input)`，该函数随即读取 `plan.horizon_minutes`。第 2 行才检查 \(\pi=\bot\)，因此空方案无法沿伪代码到达 `DEGRADED`。实际 `currentState()` 可将缺失的方案直接传给状态机。 [算法](/E:/Projects/skyguard-evacuation/paper/sections/4_safety_kernel.tex:67) · [验证器](/E:/Projects/skyguard-evacuation/backend/src/services/safety/validator.ts:53) · [生产调用](/E:/Projects/skyguard-evacuation/backend/src/services/safety/decision-service.ts:375) |
| 2 | 在第 1 行有可验证方案时，硬违规分组、四态顺序和发布标志与实现一致。生产路径的事件集合应明确为传入状态机的 `activeIncidentIds`，调用方会排除 `sensor_failure`。 [状态机](/E:/Projects/skyguard-evacuation/backend/src/services/safety/state-machine.ts:124) · [生产调用](/E:/Projects/skyguard-evacuation/backend/src/services/safety/decision-service.ts:379) |
| 3–5 | 动态初始化、遍历场景区域，以及只将存在且不可信、人数为 `null` 或正数的观测加入全局不可信集合，均与实现一致。第 3 行漏写四个计数器的初始化。 [仿真](/E:/Projects/skyguard-evacuation/scripts/simulation/v752/safety.ts:182) |
| 6–7 | 无候选时，旧路线通过 `routeCheck` 才可续用，否则为 `no_route`。有候选但起点观测不可信时，旧路线通过才可续用，否则为 `rejected`。伪代码的 “valid previous route” 应显式定义为当前 `routeCheck` 无硬违规。 [仿真](/E:/Projects/skyguard-evacuation/scripts/simulation/v752/safety.ts:201) |
| 8–9 | 候选路线的 `routeCheck` 硬违规会进入全局违规集合，路径区域观测不可信只触发局部拒绝。这与实现一致。第 8 行漏写按候选检查标记递增的四个计数器，因此无法由伪代码复现返回的计数。 [仿真](/E:/Projects/skyguard-evacuation/scripts/simulation/v752/safety.ts:253) |
| 10 | 一次状态机调用、观测存在性和事件触发失效的规则均一致。`minimalPlan` 是占位方案，内部验证结果来自区域检查。 [仿真](/E:/Projects/skyguard-evacuation/scripts/simulation/v752/safety.ts:290) |
| 11–12 | 仅全局 `REJECT` 会改写已标记为 `validated` 的区域。返回值包含摘要、区域决策和计数，摘要省略 `publishable`。这忠实描述了当前代码，也限定了定理 2 的适用范围。 [仿真](/E:/Projects/skyguard-evacuation/scripts/simulation/v752/safety.ts:324) |

**决定性反例。** 取一个有可信观测、候选路线通过局部检查的区域，再令一个活动事件存在，但该事件不影响这条路线。仿真先将该区域标记为 `validated`，随后因 `planInvalidated=true` 得到全局 `REROUTE`，状态机内部的 `publishable=false`。由于只有 `REJECT` 触发区域降级，返回的区域仍为 `validated`。因此，论文若要声称动态执行也遵循定理 2 的全局发布门禁，就需要给出消费端如何执行该门禁的证据。当前审计所覆盖的动态入口只能支持局部筛查和旧路线回退的结论。 [论文](/E:/Projects/skyguard-evacuation/paper/sections/4_safety_kernel.tex:91) · [状态机](/E:/Projects/skyguard-evacuation/backend/src/services/safety/state-machine.ts:161) · [仿真](/E:/Projects/skyguard-evacuation/scripts/simulation/v752/safety.ts:311)

本次结论来自对本地论文和源码的静态审计，包含手工构造的反例。`proof-checker` 所指定的外部复核工具在当前会话不可用，未生成跨模型复核记录。

```json
{
  "verdict": "FAIL",
  "reason_code": "critical_gap",
  "summary": "定理 2 的生产发布结论依赖匹配的验证结果。动态仿真可同时返回全局不可发布的 REROUTE 和局部 validated 路线，稿件缺少消费端发布门禁的证据。算法 1 的生产路径也在检查空方案前调用了需要非空方案的验证器。"
}
```