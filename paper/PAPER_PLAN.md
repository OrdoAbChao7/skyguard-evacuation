# Paper Plan: IEEE Transactions on Intelligent Transportation Systems (T-ITS)

- **Target Venue**: *IEEE Transactions on Intelligent Transportation Systems* (`\documentclass[journal]{IEEEtran}`, two-column, numeric `\cite{}`, `\bibliographystyle{IEEEtran}`).
- **Page Budget**: **12–14 pages total (including references)**; target **13.0–13.5 pages**.
- **Proposed Title**: *SkyGuard: A Fail-Closed Safety Kernel and Risk-Adaptive Dynamic Evacuation Architecture for Large-Scale Urban Waterfront Venues*
- **One-Sentence Contribution**: SkyGuard decouples untrusted rolling-horizon evacuation optimization and multi-agent orchestration from an independent 14-family (33-code) fail-closed safety kernel under a strict four-state dominance gate (`DEGRADED > REJECT > REROUTE > NORMAL`), proving hard-constraint invariant enforcement while mapping the exact empirical trade-offs between route stability, surge detection latency, perception availability, and evacuation throughput across a 44-zone urban waterfront topology.

---

## Claims-Evidence Matrix

| ID | Claim | Raw Evidence Source | Section | Table / Fig | Honesty Boundary |
|---|---|---|---|---|---|
| CL-1 | 14-family / 33-code pure validator + 4-state `DEGRADED>REJECT>REROUTE>NORMAL` gate blocks 100% of injected faults & maintains `0` unvalidated executions | `validator.ts`, `state-machine.ts`, `e1_summary.json` (SC-5), `v752/benchmark-summary.json` | §IV-A, §IV-B, §VI-B | Table I, Table III, Fig. 1, Fig. 3(d) | Checks model-level hard invariants; not physical life-safety certification |
| CL-2 | Exact integer mass-conserving nonlinear Weidmann-CTM evaluation on 44-zone Hankou topology resolves V7.5.2 Gate E variance deficit & demonstrates Pareto-gated MPC superiority over V73/V74 commitment traps | `e1_summary.json` (`SC-1..SC-4`, 600 runs), `v752/benchmark-summary.json` (600 runs) | §V-A, §VI-A | Table II, Table III, Fig. 2, Fig. 3(a–c) | Geographically anchored estimated geometry; literature Weidmann parameters |
| CL-3 | Zero-cost route stability does not exist under execution-aware CTM/FIFO; commitment mechanisms reduce switching by 42–69% at measurable makespan/density cost (and V74/zone-selective/capacity-aware/risk-sensitive failures are preserved) | `v75/.../stability_summary.json`, `multiobjective_summary.json`, `v74/.../stability_summary.json`, `e1_summary.json` | §IV-C, §VI-C, §VII | Table IV, Fig. 4 | Synthetic 8-zone & Hankou topologies; offline knee bounds are not online selectors |
| CL-4 | Dual-threshold + persistence + multi-sensor reliability surge detector achieves 0.0000 FPR / 1.0000 recall at 1–2 step delay; fail-closed fusion achieves 0.0000 unsafe fuse rate under conflict/skew at 0.7497 availability and cannot remove persistent bias | `v75/.../detection_summary.json`, `fusion_summary.json` | §IV-D, §VI-D | Table V, Fig. 5(a–b) | Synthetic sensor fault profiles; reliability score is a proxy, not ground-truth accuracy |
| CL-5 | Propagating empirical ShanghaiTech Part A P2PNet residuals (182 images, MAE 57.24, F1@8px 0.7405) into the safety kernel yields a 26.0x reduction in unsafe LOS-F under-estimation (`0.000189` vs `0.004905` at $\tau_c=0.60$) along a tunable Safety-Availability frontier | `real-data/RESULTS.json`, `e2_summary.json` (540 sweep rows) | §VI-E | Table V, Fig. 5(c) | Official P2PNet weights on public dataset (license UNVERIFIED); scaled tile mapping |
| CL-6 | Fair multi-region VoI increases total risk reduction (`0.1711` vs `0.0446`, $d_z=1.27$) while exposing lower per-cost efficiency than heuristic/random (`0.2971` vs `0.3961`/`0.3433`); bounded HITL orchestration enforces approval isolation | `voi-v2/.../experiment_a_fair.json`, `ops.ts`, `budget.ts` | §IV-E, §VI-F | Table VI, Fig. 6 | Synthetic trials; AgentArts/Ascend NPU/UAV/Docker remain externally blocked |

---

## Section-by-Section Structure & Page Budget (Target: 13.0–13.5 pages total)

1. **Title, Author Block, Abstract (~210 words), Index Terms** (~0.45 p)
   - Self-contained 5-part abstract + concrete numbers (`600` frozen + `600` stochastic Weidmann-CTM runs, `120/120` fault blocking, `70.46 min` recovery savings, `26.0x` perception-error safety gain) + explicit research-prototype scope qualifier.
2. **I. Introduction** (~1.4 p)
   - Motivation: three coupled failure modes in high-density waterfront/venue evacuation (physical blind spots, planner-execution temporal mismatch, unverified AI/sensor trust).
   - Gap in prior literature (optimization papers assume clean telemetry; Simplex papers lack spatial evacuation graphs & active VoI).
   - Four falsifiable contributions + early quantitative results preview + paper roadmap.
3. **II. Related Work** (~1.1 p)
   - A. Macroscopic & Cell-Transmission Evacuation Modeling (`daganzo1994cell`, `daganzo1995cell`, `fruin1971pedestrian`, `weidmann1993transporttechnik`, `helbing1995social`, `lammel2010representation`, `pel2012review`).
   - B. Dynamic Network Flow & Route Stability (`ford1958constructing`, `hoppe2000quickest`, `hamacher2002mathematical`, `lu2005capacity`, `bayram2016optimization`, `murray2013evacuation`, `mayne2000constrained`).
   - C. Active Perception, VoI, Surge Detection & Crowd Counting (`howard1966information`, `russell1991principles`, `bajcsy1988active`, `kaelbling1998planning`, `krause2008near`, `zhang2016single`, `li2018csrnet`, `song2021rethinking`, `wang2021nwpu`, `zhang2019wide`, `page1954continuous`, `wald1945sequential`, `gibbs2021adaptive`, `barber2023conformal`, `khaleghi2013multisensor`).
   - D. Fail-Closed Safety Architectures & AI Governance (`sha2001using`, `bak2009system`, `leveson2011engineering`, `amodei2016concrete`, `nist2023airmf`, `iso42001`, `mcp2025spec`).
4. **III. System Model & Dual-Plane Architecture** (~1.7 p)
   - A. 44-Zone Hankou Riverfront Spatial Graph & Provenance (`Fig. 2`).
   - B. Dual-Plane Isolation & Strict Oracle Boundary (`Fig. 1`).
   - C. Human-in-the-Loop Orchestration & Bounded Agency (`PENDING_APPROVAL`, idempotency fingerprints, soft reservations, 15 MCP tools).
5. **IV. Formal Safety Kernel & Risk-Adaptive Control** (~2.5 p)
   - A. 14-Family / 33-Code Pure Validator & **Theorem 1 (Non-Bypassable Safety & Unknown-Asset Exclusion)** + Proof + `Table I`.
   - B. Four-State Dominance Lattice & **Theorem 2 (Priority Dominance & Fail-Closed Non-Publication)** + Proof + **Algorithm 1**.
   - C. Execution-Aware Pareto Commitment Gating & **Proposition 4 (Zero-Cost Stability Impossibility under Capacity-Constrained Backpressure)** + Proof.
   - D. Low-FPR Dual-Threshold Surge Detection, Fail-Closed Multi-Sensor Fusion & **Theorem 3 (Bounded-Error Safety Under Conflict/Skew Rejection)** + Proof.
   - E. Fair Multi-Region VoI Active Investigation.
6. **V. Experimental Setup & Reproducibility Protocol** (~0.9 p)
   - Frozen V7.5.2 (600 runs), Colab E1 Stochastic Weidmann-CTM (600 runs + 120 fault trials), V7.5 Multi-Track (Tracks A, B, D, E), Colab E2 ShanghaiTech Part A P2PNet Error Propagation (182 images -> 540 sweeps), V6.4 Fair VoI (1,200 pairs), Bootstrap (`efron1979bootstrap`) & Holm-Bonferroni (`holm1979simple`) protocol.
7. **VI. Experimental Results & Mechanistic Analysis** (~3.2 p)
   - A. Hankou V7.5.2 & Colab E1 Stochastic Weidmann-CTM (`Table II`, `Table III`, `Fig. 3`).
   - B. Adversarial Fault-Injection Gate (`SC-5`, `120/120` blocked).
   - C. Stability-Efficiency Pareto & Negative Mechanisms (`Table IV`, `Fig. 4`).
   - D. Low-FPR Surge Detection & Fail-Closed Fusion (`Table V`, `Fig. 5a–b`).
   - E. Empirical P2PNet Perception Error Propagation (`Table V`, `Fig. 5c`).
   - F. Fair Multi-Region VoI & Sub-10ms Computational Budget (`Table VI`, `Fig. 6`).
8. **VII. Honest Negative Findings, Scope Boundaries & External Blockers** (~0.85 p)
   - Systematic accounting of negative mechanisms + explicit disclosure of unverified external platforms (AgentArts, Ascend NPU/CANN, real UAVs, Docker, uncalibrated Hankou field survey).
9. **VIII. Conclusion** (~0.3 p)
10. **References** (~1.1 p, 39 verified IEEE entries).
