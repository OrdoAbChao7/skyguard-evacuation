# SkyGuard IEEE Transactions Narrative Report (Single Source of Truth)

> **Nature of System**: Research prototype / decision-support architecture for large-scale urban waterfront and public-venue crowd evacuation. **Not** a certified emergency command system.
> **Provenance Discipline**: Every quantitative claim in this report traces directly to code or raw JSON artifacts listed below. Frozen repository directories (`evaluation/v61..v75`, `evaluation/voi-v2`, `evaluation/real-data`, `evaluation/realworld_hankou/v752`, `data/scenarios/hankou-marshland-v752-base.json`) are untouched.

---

## 1. Code-Verified Safety Kernel & Architecture

- **14-Family / 33-Code Independent Validator** (`backend/src/services/safety/validator.ts`, `validateSafetyPlan`):
  - `CHECK_NAMES` (14 named families): `version_match`, `reference_integrity`, `corridor_direction`, `path_chain`, `corridor_status`, `corridor_capacity`, `exit_status`, `exit_capacity`, `flow_conservation`, `demand_completeness`, `demand_matches_observations`, `observation_trust`, `horizon_bounds`, `totals_consistency`.
  - **33 hard violation codes** across those 14 families (30 non-stale hard codes + 3 staleness codes: `stale_scenario`, `stale_constraints`, `stale_observations`): `closed_corridor_used`, `closed_exit_used`, `corridor_capacity_exceeded`, `corridor_capacity_unknown`, `corridor_direction_violation`, `demand_mismatch`, `duplicate_route_id`, `exit_capacity_exceeded`, `exit_capacity_unknown`, `exit_total_capacity_exceeded`, `flow_conservation_violation`, `horizon_exceeded`, `invalid_persons`, `invalid_time_order`, `observation_invalid`, `observation_low_confidence`, `observation_missing`, `observation_stale`, `path_broken_chain`, `path_does_not_reach_exit`, `route_arrival_mismatch`, `stale_constraints`, `stale_observations`, `stale_scenario`, `step_duration_mismatch`, `step_time_inconsistent`, `totals_inconsistent`, `unknown_corridor`, `unknown_corridor_used`, `unknown_exit`, `unknown_exit_used`, `unknown_region`, `unresolved_demand`.
  - Pure function: never reads planner self-reported `plan.status` or feasibility flags.
- **Four-State Fail-Closed State Machine** (`backend/src/services/safety/state-machine.ts`, `decideSafetyState`):
  - Strict dominance hierarchy: `DEGRADED > REJECT > REROUTE > NORMAL`.
  - `publishable = true` and `validated_route_display_allowed = true` ONLY in `NORMAL` or validated `REROUTE`.
  - In `DEGRADED`, `publishable = false`; dynamic safety layer (`scripts/simulation/v752/safety.ts`) evaluates `!route` first (returning `degraded_continue` if valid `previous` exists, else `no_route`), and for submitted candidate routes returns `degraded_continue` when `!trusted` (or global `REJECT`) with valid `previous`, else `rejected`.
- **HITL & Bounded Agency** (`backend/src/services/mvp/ops.ts`, `ops/model.ts`, `budget.ts`, `agent.ts`, `mcp/server.ts`):
  - 15 MCP tools (`observation.ts` [9], `planning.ts` [3], `work-orders.ts` [3]); Agents can only create `PENDING_APPROVAL`/`DRAFT` work orders backed by atomic `ResourceReservation` holds; `idempotency_key` is optional (`agent.ts` uses local `hasOpenRegionOrder` deduplication without passing a key, while supplied keys trigger SHA-256 request-fingerprint matching and `409` conflict rejection on non-empty differing fingerprints in `ops.ts:305`); only `admin`/`safety_operator` can approve/reject/dispatch/cancel; only assigned `staff` (`requireAssignedStaff`) can accept/start/complete/fail (`submit_worker_feedback` restricted to `['staff']`); `context_version` drift marks orders `stale`, blocking dispatch until operator reconfirmation.

---

## 2. Hankou Riverfront 44-Zone Topology & Frozen V7.5.2 Benchmark

- **Scenario Topology** (`data/scenarios/hankou-marshland-v752-base.json`, SHA-256 `65d0bb051f4622633068521c958faa27cb4cadbd9cc1396656c34553393c38cb`):
  - **44 regions**, **78 corridors** (77 open + 1 unknown `C_FLOOD_ESCAPE_UNKNOWN` with `status: "unknown"`, `capacity_per_min: null`), **11 exits** (`total_exit_cap = 8,040 persons/min`), total estimated area **$733,600\text{ m}^2$**.
  - Provenance: *Geographically Anchored Estimated Scenario* (`verified: false`); capacities and areas are estimated/inferred, not field-surveyed.
- **Frozen V7.5.2 Benchmark** (`evaluation/realworld_hankou/v752/benchmark-summary.json`, 4 strategies × 5 scenarios × 30 seeds = 600 runs, 60-min horizon, $\Delta t = 0.25\text{ min}$):
  - **Invariants**: 600/600 `mass_balance_ok` (`residual == 0`), `oracle_reads = 0`, `unvalidated_executions = 0`, `unknown_corridor_entries = 0`, `dangerous_route_publications = 0`.
  - **ST-01 (18,000, nominal)**: All 4 strategies identical (`completed = 18,000`, `makespan = 17.25 min`, `max_density = 0.0455 p/m^2`).
  - **ST-02 (120,000, holiday peak, 25% exit factor, 7 aux gates closed at t=5 min)**:
    - `STATIC_SHORTEST_PATH`: `completed = 59,300`, `unserved = 60,700`, `max_density = 1.391`, `switches = 0` (1,540 closed-exit rejections).
    - `GREEDY_DYNAMIC`: `completed = 63,984.9 +/- 1,317.4`, `unserved = 56,015.1`, `max_density = 1.975 +/- 0.102`, `backpressure = 1.9`, `switches = 510.0 +/- 45.4`, `rerouted = 34,529.9` (`+4,684.9` vs STATIC, 95% CI `[4,135.1, 5,148.4]`, $p=0.0005$).
    - `V73_STABILITY`: `completed = 63,629.7 +/- 2,670.9`, `max_density = 1.720 +/- 0.180` (`-0.255` vs GREEDY, $p=0.0005$), `switches = 354.3 +/- 37.2` (`-155.7`, $p=0.0005$).
    - `V74_COMMITMENT` (**negative result**): `completed = 53,165.0 +/- 3,586.2` (`-10,464.8` vs V73, 95% CI `[-11,958.0, -9,084.9]`, $p=0.0005$, worse on 29/30 seeds), `max_density = 2.461 +/- 0.164`, `backpressure = 84.2`, `switches = 75.3`.
  - **ST-03 (80,000 surge)**: All 4 identical (`completed = 78,511`, `unserved = 1,489`, `makespan = 60 min`, `max_density = 0.354`).
  - **ST-04 (60,000, 11 L3->L2 corridors + G07 closed t=5..20 min)**: `STATIC` & `GREEDY` `completed = 59,385` (`unserved = 615`, `max_density = 0.220`), `GREEDY` `switches = 17.9` / `rerouted = 15,570` (`165` vs `11` closed-corridor attempts); `V73` & `V74` `completed = 49,962` (`-9,423` vs GREEDY, `unserved = 10,038`, `switches = 10.2` / `3.0`).
  - **ST-05 (45,000, S01/S03/S07 degraded t=5..30 min)**: All 4 identical (`completed = 45,000`, `makespan = 42.25 min`, `225` untrusted obs/run -> `225` `degraded_continue`/run, `0` rejected, `0` oracle reads).
  - **Known V7.5.2 Gate E Limitation**: 4/5 scenarios had zero completion variance across seeds (only ST-02 had 80 distinct completion outcomes across 120 runs).

---

## 3. Colab Supplementary Experiment E1: Stochastic Multi-Wave Nonlinear Weidmann-CTM (180-Min Horizon, Right-Censored at H=180)

- **Source**: `evaluation/paper_tits_2026/e1_summary.json` (`run_colab_e1_hankou_ctm.py`, 600 runs across 30 seeds × 4 stochastic scenarios × 5 strategies + 120 `SC-5` fault-injection trials; executed on Google Colab CPU VM in 137.1 s).
- **Physical Model**: Nonlinear Weidmann (1993) speed-density fundamental diagram ($v_0=1.34\text{ m/s}$, $\gamma=1.913\text{ p/m}^2$ with $\rho$ in $\text{p/m}^2$ so $\gamma(1/\rho - 1/\rho_{\max})$ is dimensionless, $\rho_{\max}=5.4\text{ p/m}^2$ — literature parameters, not Hankou-surveyed) + downstream CTM supply/demand backpressure + $180\text{ min}$ horizon (`makespan = 180.0` whenever `unserved > 0`; `32/600` runs right-censored: `SC-1 STATIC 30/30` and `V74 2/30`).
- **Invariants & Seed Variance**:
  - `all_mass_residuals_zero = true` (600/600 runs have `max_mass_residual == 0`), `total_unvalidated_execs = 0`. **Planner vs Validator isolation**: the *planner* never reads `vault`; `validate_dynamic()` receives authoritative `vault.corridor_status` and `vault.exit_status` (`run_colab_e1_hankou_ctm.py` lines 726–729), and `total_oracle_reads = 0` reflects counter initialization rather than taint telemetry. Note: `total_unknown_corridor_entries = 515` in `e1_summary.json` records combined sub-minute corridor non-open/missing/zero-capacity skip triggers (`!c or vault.corridor_status[cid] != "open" or !c.capacity_per_min`, lines 765–767) exclusively in `SC-2` (`SC-1=0, SC-2=515, SC-3=0, SC-4=0`; zero movement occurred, zero entries into `C_FLOOD_ESCAPE_UNKNOWN`, interpreted in aggregate as sub-minute L3->L2 closures between 1-min ticks without per-event attribution).
  - **Non-degenerate seed variance achieved**: `distinct_completed == 30/30` across ALL 4 scenarios (`SC-1` through `SC-4`) and all 5 strategies (stochastic demand + strategy differences; `SC-3`/`SC-4` show zero strategy divergence).
- **SC-1 (Stochastic Holiday Peak 105k–134k + Multi-Wave Inflow + Gate Closure Jitter)**:
  - `STATIC_SHORTEST`: `completed = 102,785.3`, `unserved = 31,578.3` (right-censored at `180 min` on `30/30` seeds), `makespan = 180.00 min`, `rho_max = 1.1712`, `switches = 0` (`route_switches` events), `queue = 11,273,323.3`.
  - `GREEDY_DYNAMIC`: `completed = 134,363.6`, `unserved = 0.0`, `makespan = 151.05 min`, `rho_max = 1.2754`, `switches = 749.77`, `queue = 7,949,604.8`, `solve_ms = 0.773`.
  - `MPC_V73_STABILITY`: `completed = 134,363.6`, `unserved = 0.0`, `makespan = 160.13 min` (`+9.083 min`, 95% CI `[6.475, 11.317]`, $p_{\text{raw}}=0.0005$), `rho_max = 1.4685` (`+0.1931`, $p_{\text{raw}}=0.0005$), `switches = 436.13` (`-313.63`, `-41.8%`, $p_{\text{raw}}=0.0005$).
  - `MPC_V74_COMMITMENT`: `completed = 134,333.4`, `unserved = 30.2` (right-censored at `180 min` on `2/30` seeds), `makespan = 163.41 min`, `rho_max = 1.5246`, `switches = 415.10`.
  - `MPC_PARETO_GATED`: `completed = 134,363.6`, `unserved = 0.0`, `makespan = 156.03 min` (`-4.108 min` vs V73, 95% CI `[-6.425, -1.683]`, $p_{\text{raw}}=0.0065$, $p_{\text{holm}}=0.4548$ — not significant after Holm), `rho_max = 1.3832` (`-0.0853` vs V73, $p_{\text{raw}}=0.0030$), `switches = 560.63` (`-189.13` / `-25.2%` vs GREEDY, $p_{\text{raw}}=0.0005$).
- **SC-2 (Stochastic Terrace Blockade & Recovery, ~65.7k)**:
  - `STATIC_SHORTEST`: `completed = 65,745.2`, `makespan = 64.88 min`, `rho_max = 0.2436`, `switches = 0`.
  - `GREEDY_DYNAMIC`: `completed = 65,745.2`, `makespan = 62.74 min` (`-2.133 min` vs STATIC, $p_{\text{raw}}=0.0005$), `rho_max = 0.2330`, `switches = 19.23`.
  - `MPC_V73_STABILITY` / `MPC_V74_COMMITMENT` (**commitment trap after reopening**): `switches = 6.00`, BUT `makespan = 135.28 / 136.86 min` (`+72.53 min` vs GREEDY, 95% CI `[70.15, 74.92]`, $p_{\text{raw}}=0.0005$), `rho_max = 0.3783 / 0.3827`.
  - `MPC_PARETO_GATED`: `makespan = 64.82 min` (`-70.4583 min` vs V73, 95% CI `[-73.125, -67.4917]`, $p_{\text{raw}}=0.0005$, $p_{\text{holm}}=0.05$; `+2.0750 min` vs GREEDY, `p_raw=0.0010`, `p_holm=0.0740` ns), `rho_max = 0.2331`, `switches = 8.53` (`-10.70` / `-55.6%` vs GREEDY, $p_{\text{raw}}=0.0005$, $p_{\text{holm}}=0.05$). (Holm family: 100 tests; 2,000 resamples.)
- **SC-3 & SC-4**: Identical across strategies (`95,165.2` / `48,716.6` completed, `0` unserved, `90.11` / `42.29 min` makespan), confirming boundary invariance when bottlenecks or symmetric sensor outages do not alter rerouting choice.
- **SC-5 (Python `validate_dynamic()` Adversarial Fault Injection, 120 trials = 30 seeds × 4 fault classes)**:
  - `UNGATED_PLANNER`: **120/120** unsafe publications assigned by script construction (`30/30` per class: `unknown_corridor_leak`, `closed_exit_race`, `capacity_overrun_flag` [injecting dangerous destination density $\ge 1.5\rho_{\text{jam}}$], `stale_conflict_sensor`).
  - `SKYGUARD_FAIL_CLOSED`: **120/120** blocked by Python `validate_dynamic()` (`0/120` unsafe publications; distinct from the 33-code TypeScript `validateSafetyPlan()` kernel).

---

## 4. Frozen V7.5 Multi-Track Benchmarks (8-Region Stress Testbed, 30 Seeds)

Source: `evaluation/v75/v75-final-20261110/` & `evaluation/v74/v74-final-20261110T105851/` (synthetic scenes/inflows; FIFO + BPR + exit service decay).

- **Track A — Low-FPR Surge Detection** (`detection_summary.json`, 30 seeds × 7 mechanisms × 7 detectors):
  - `naive3sigma`: Recall `1.0000`, Precision `0.8276`, F1 `0.9057`, No-change FPR `0.2778`, FA/100 `0.7460`.
  - `cusum`: Recall `1.0000`, Precision `0.8054`, F1 `0.8922`, FPR `0.3222`, FA/100 `3.0556`.
  - `adaptive_cusum`: Recall `1.0000`, Precision `0.7947`, F1 `0.8856`, FPR `0.3444`, FA/100 `0.5079`.
  - `sprt`: Recall `1.0000`, Precision `0.7792`, F1 `0.8759`, FPR `0.3778`, FA/100 `0.7143`.
  - `reliability_dual` (dual-threshold + persistence + multi-sensor reliability confirmation): Recall `1.0000`, Precision `1.0000`, F1 `1.0000`, No-change FPR `0.0000`, FA/100 `0.0000` (tradeoff: 1–2 step detection delay on surge/missing/delayed vs 0.1–0.7 step for baselines).
  - Ablation: `dual_persist1` reintroduces FPR `0.1000` (`stable` FPR `0.1667`, `noisy` `0.0333`); `dual_no_multisensor` reintroduces FPR `0.0667` (`conflicting` FPR `0.2000`).
- **Track B & D — Route Stability Pareto & Honest Negative Results** (`stability_summary.json`, `multiobjective_summary.json`, 30 seeds × 8 scenarios = 240 instances):
  - `legacy_static`: `unserved = 953.04`, `makespan = 19.625`, `queue = 61,141.8`, `switches = 0`, `violations = 1.8042`.
  - `mpc_standard`: `unserved = 16.47`, `makespan = 9.917`, `queue = 20,030.4`, `max_density = 2.145`, `switches = 3,820.8`, `osc = 571.9`, `violations = 0.0542`, `solve = 9.02 ms`.
  - `mpc_global_commitment`: `unserved = 0`, `makespan = 10.592`, `queue = 23,714.5`, `max_density = 2.441`, `switches = 1,561.1`, `osc = 133.4`, `violations = 0`.
  - `mpc_adaptive_v73`: `unserved = 0`, `makespan = 10.879`, `queue = 23,998.6`, `max_density = 2.441`, `switches = 1,369.0`, `osc = 93.4`, `violations = 0`.
  - `mpc_pareto_gate`: `unserved = 3.81`, `makespan = 10.492`, `queue = 20,892.3`, `max_density = 2.186`, `switches = 1,837.7`, `osc = 136.1`, `gate_rejections = 3.896`, `violations = 0.0125`, cumulative run solve time `solve_ms = 40.9667 ms/run` (vs `mpc_standard` `9.0208 ms/run`, `mpc_adaptive_v73` `16.0458 ms/run` — horizon cumulative `total_solve_ms`, distinct from E1 per-tick `ms/tick`).
  - `mpc_emergency_recovery`: `unserved = 0`, `makespan = 10.592`, `queue = 22,820.4`, `max_density = 2.339`, `switches = 2,214.4`, `osc = 252.9`, `violations = 0`.
  - **Negative Results Preserved**:
    1. Zero-tolerance (`0/0`) execution gating rejects all candidates (no "zero-cost stability" exists under this congested backpressure model; documented in `docs/V74_EXPERIMENT_REPORT.md` lines 66–72).
    2. `risk_sensitive` (`riskDiscount=0.9`, V7.4) is sample-by-sample identical to `mpc_adaptive_v73` (`NOT_SUPPORTED`).
    3. `mpc_region_selective`: `switches = 1,623.7` > `mpc_global_commitment` (`1,561.1`) and `mpc_adaptive_v73` (`1,369.0`) (`NOT_SUPPORTED`).
    4. `mpc_capacity_aware`: `switches = 3,757.6` vs `3,820.8` (`p_holm = 0.075`, not significant) and `unserved = 13.74` (`NOT_SUPPORTED`).
  - **Multi-objective Pareto** (Track D): 238/240 instances exhibit non-trivial fronts (mean front size `8.454`); offline knee bounds `pareto_stability` (`1,206.6` switches — offline upper bound only) vs `pareto_efficiency` (`3,704.7` switches); **offline** constrained evaluation over precomputed candidates selects `no_commitment` in `139/240` instances, `emergency_release` `49`, `balanced` `36` (`21` normal feasible selections + `15` infeasible fallbacks), `efficiency` `14`, and `region_selective` `2`.
- **Track E — Multi-Sensor Fail-Closed Fusion** (`fusion_summary.json`, 30 seeds × 9 conditions × 5 methods):
  - `pipeline`: `unsafe_fuse_rate_on_strict = 0.0` (conflict & clock-skew fail-closed rate `1.0`, `1,200` stale rejections, `3,600` duplicate rejections), `decision_accuracy = 0.9719` vs `0.7744` for all 4 baselines (`best_single`, `mean`, `median`, `reliability_weighted` all have `unsafe_fuse_rate_on_strict = 1.0`).
  - Tradeoff & Negative Finding: `pipeline` availability drops to `0.7497` (`benign false fail-close = 0.0421`) vs `0.9967` for baselines; conditional MAE `5.538` vs `median` `4.677`; under persistent bias (`biased` condition), `pipeline` MAE is `13.3338` (cannot remove systematic bias via reliability weighting).

---

## 5. Public Crowd Counting Benchmark & Colab E2 Empirical Error Propagation

- **Frozen ShanghaiTech Part A Test Split** (`evaluation/real-data/RESULTS.json`, 182 images, official P2PNet `SHTechA.pth` on CPU):
  - `MAE = 57.2418`, `RMSE = 96.0415`, `NAE = 0.1319`, mean GT `433.9011`, mean pred `426.2418`, localization `F1@8px = 0.7405` (`P = 0.7471`, `R = 0.7339`), mean forward latency `966.786 ms` (`FPS = 1.034`), 182/182 deterministic repeat.
  - Density bins: `50-100` (n=7, MAE `40.00`), `100-200` (n=36, MAE `17.83`), `200-500` (n=93, MAE `46.82`), `500+` (n=46, MAE `111.78`).
  - Boundary: public dataset + official weights, not self-trained, not real venue telemetry; dataset license UNVERIFIED.
- **Colab E2 Empirical Error Propagation** (`evaluation/paper_tits_2026/e2_summary.json`, 30 seeds × 6 $\tau_c$ × 3 regimes = 540 sweep rows):
  - `UNCALIBRATED_SINGLE`: `availability = 1.0`, `unsafe_under_est_rate = 0.004905` (`259/52,800` total obs, `mean_abs_rel_err = 0.1255`, `mean_density_overshoot = 0.8752 p/m^2`).
  - `NAIVE_MEDIAN_FUSION`: `availability = 1.0`, `unsafe_under_est_rate = 0.001098` (`58/52,800` total obs, `err = 0.0811`, `overshoot = 0.6765 p/m^2`).
  - `SKYGUARD_FAIL_CLOSED` ($\tau_c = 0.60$): `availability = 0.655701` (`34,621/52,800` published), `degraded_rate = 0.3443`, `unsafe_under_est_rate = 0.000189` (`10/52,800` total obs where `rho_true >= 2.17` & `rho_est < 1.65`; conditional `10/34,621 = 0.000289`; **25.9× raw reduction** `259/10` vs single, **5.8×** `58/10` vs median), `err = 0.0711`. Sweeping 6 discrete thresholds $\tau_c \in \{0.40, 0.50, 0.60, 0.70, 0.80, 0.90\}$ maps the discrete Safety-Availability tradeoff (`unsafe` $0.000208 \to 0.000038$; `availability` $0.6886 \to 0.1358$). Note: `182` static images, `0.08` FOV tile scaling, synthetic fault injection.

---

## 6. Fair Multi-Region VoI & External Blockers

- **Frozen V6.4 Fair VoI** (`evaluation/voi-v2/2026-11-08T17-00-16-896Z/experiment_a_fair.json`, 30 seeds × 40 trials = 1,200 pairs, identical action coverage & likelihood sampling):
  - `multi`: risk reduction `0.1711` `[0.1655, 0.1768]`, cost `0.5868`, efficiency `0.2971`, coverage `6.74` regions, worst final risk `0.1022`.
  - `single`: risk reduction `0.0446` `[0.0429, 0.0464]`, cost `0.2528`, efficiency `0.2643`, coverage `1.62` regions, worst final risk `0.1099`.
  - Paired `multi - single`: `+0.1265` `[0.1209, 0.1321]`, $d_z = 1.2722$; efficiency diff `+0.0328` `[0.0140, 0.0515]`.
  - **Honest comparison**: V6.2 had inflated `+0.1682` ($d_z = 2.06$) due to unequal information permissions; under fair budget/coverage, `heuristic` (`0.3961`) and `random` (`0.3433`) achieve higher per-cost efficiency than `multi` (`0.2971`), so multi-region VoI is justified for total risk reduction under sufficient budget, not universal cost-efficiency dominance.
- **External Blockers (Explicitly Disclosed)**:
  - Huawei Cloud AgentArts: `not_configured` (local contract stub + idempotency tests only).
  - Ascend NPU / CANN / `.om`: unverified (`npu-smi=false`, `atc=false`; ONNX CPU reference benchmark only: `CPUExecutionProvider`, p50 `0.0106 ms`).
  - Real venue survey, field camera calibration, live RTSP cameras (HTTP local stream tested only), real UAV flight control (software outbox/mock HTTP bridge only), and Docker daemon deployment (`blocked`).
