# SkyGuard IEEE T-ITS Paper Improvement Log

This log records all substantive visual, theoretical, experimental, and provenance upgrades executed after initial full draft generation, across **Round 1 (`review_round1.md`, `Major Revision`: 12 MAJOR, 8 MINOR)** and **Round 2 (`review_round2.md`, `Major Revision`: 8 MAJOR, 5 MINOR)**.

---

## Part 1: Visual & Colab NVIDIA L4 GPU Upgrades
1. **Schematics Redrawn via `/gflow-paper-diagram` (`nano3`, 2.5D Isometric Vector Style)**:
   - Replaced early figures with approved `nano3` Option A JPGs (`fig1_architecture.jpg`, `fig2_hankou_topology.jpg`, `fig3_safety_lifecycle.jpg`).
   - Verified zero typos, crisp panel structure, and added Fig. 3 directly into Section IV (`\label{fig:kernel}`).
2. **Colab NVIDIA L4 GPU High-Resolution Supplementary Evidence Suite (`evaluation/paper_tits_2026_l4/`)**:
   - Provisioned `skyguard-l4-figs` (`NVIDIA L4 23034 MiB`, CUDA `13.0`, PyTorch `2.14.1+cu130`).
   - **E3-A** (Python/NumPy replay on host): verified `300/300` exact endpoint parity (`max_completed_diff=0`, `max_makespan_diff=0.0`) with frozen `e1_runs.jsonl` and recorded 44-zone × 180-min density maps and 30-seed curves (`Fig. 5a-b`).
   - **E3-B** (CUDA L4 GPU): computed `20,000` paired sign-flip permutations across the 100-test Holm family in `22.283 ms` (`100/100` Holm significance-decision agreement with frozen `n=2,000`; `Fig. 5c`).
   - **E3-C** (CUDA L4 GPU): generated `4,400,000` empirical-residual draws reused across `25×25` nested thresholds (`110,000,000` threshold evaluations in `0.221 s`; `Fig. 7d`).
3. **Cohesive 8-Figure Publication Suite (`fig1..fig3.jpg`, `fig4..fig8.{pdf,png}`)**:
   - Fixed Round 1 & Round 2 plot annotations: `±1 SD` bars & `min` units (`Fig. 4a-d`), `126.50 min` vs `60.25 min` exact seed `20261201` heatmap titles (`Fig. 5a`), `mpc_risk_adaptive_commit` & offline `pareto_stability` knee markers (`Fig. 6a`), `Cumulative Switch Exposure (person-switches)` (`Fig. 6a`), `F_1` bar-top annotations (`Fig. 7a`), 4-panel E2 + L4 E3-C phase contours (`Fig. 7c-d`), and strict workload/unit separation (`ms/tick` in `Fig. 8b` vs `ms/run` in `Fig. 8c`, removing double-counted V7.5.2 bars).

---

## Part 2: Round 1 Fixes (`M1–M12`, `m1–m8`)
- **M1–M4 (Theorems 1–3 & Prop. 4)**: Constrained `EffectiveNetwork` completeness, fixed `validateSafetyPlan(input)` signature, separated dual `REROUTE` modes & `candidate_route_display_allowed`, removed false `totalWeight > 0` code claim in `fusion.ts` (made $W>0$ explicit hypothesis), defined switch cost $S(U)$ & $\mathcal{S}_K$ in Proposition 4 without asserting unconditional zero-cost impossibility.
- **M5–M10 (Results, Stats & Units)**: Attributed `SC-2` delay to zero-backpressure low-density lock-in (`max rho = 0.4251`); reported exact seeds (`42`/`99`), `100`-test Holm family, and `SC-1 V74` censored subset (`140, 766`, mean `453.0`); clarified Track E single-rotating-sensor bias (`5.5380` overall vs `13.3338` biased MAE, `10,800` accuracy ticks); fixed `mpc_capacity_aware` lowest queue (`20,004.08` vs `20,030.36`), added `mpc_risk_adaptive_commit` + offline `pareto_stability` columns to Table III, and documented Track D `36 = 21 + 15`.
- **M11–M12, m1–m8**: Added commit lineage (`4025ac1`, `25c1283`, `394aee7`); resolved symbol collisions ($P_r$ routes vs $\rho$ density, $t_c$ time vs $\tau_c$ threshold, `{"forward","reverse","both"}`, $K_c \in \mathbb{N}_0 \cup \{\texttt{null}\}$); fixed piecewise Weidmann Eq.; fixed `0.0107 ms` ONNX p50; fixed `pel2012review` year `2012` in `references.bib` & `bib_lookup_report.json`; added Table VI `mean_i(B_i/C_i)` and 2-stage cluster bootstrap (`1,000` iter, `seed=29`); aligned `CLAIM_EVIDENCE_MAP.json`.

---

## Part 3: Round 2 Fixes (`R2-1..R2-13`)
1. **Algorithm 1 (`R2-1`)**: Decoupled explicit **(A) Production Request Path** (`validateSafetyPlan` -> `decideSafetyState`) vs. **(B) Continuous Dynamic Path** (`validateDynamicDecisions` -> per-region screening -> `minimalPlan` -> single `decideSafetyState` call -> `REJECT` downgrade of initially `validated` regions), replacing `stale_*` with exact `STALE_CODES` over `severity === 'hard'`.
2. **Proposition 4 & Theorem 3 (`R2-2`, `R2-3`)**: Redefined $\mathcal{U}$ in Proposition 4 as *all dynamically feasible policies* with strict separation condition $\mathcal{S}_K \cap \argmin_{\mathcal{U}} J = \varnothing$. Clarified record-level `minSensors` deduplication (`sensorId|observedAt`), exact convex offset decomposition vs. residual cancelation caveat, and separated common-mode offset ($b$) from Track E's rotating single-sensor $+40$ bias (`13.3338` vs. `median` `5.1655`).
3. **Theorems 1–2 (`R2-4`)**: Included exit active-incident closure branch (`network.ts:128–158`), exact `validator.ts:497–499` `!hasHard` return logic, and explicit `decideSafetyState` assumption of freshly matched `validation` & `untrustedRegions`.
4. **E3-A/B/C Exact Precision (`R2-5`–`R2-8`, `R2-10`)**:
   - Explicitly scoped E3-A to **Python/NumPy host replay** verifying **300/300 endpoint parity** (`completed_persons`, `makespan_min`) and corrected Fig. 5a titles (`126.50 min`, `60.25 min`).
   - Replaced `"110M samples"` with **`4.4M` generated draws reused across `110M` nested threshold evaluations** (`E3-C`), removed invalid monotonic-$p_{\text{fault}}$ claim, and reported exact `(0.60, 0.28)` counts (`0.654625` avail., `31/176,000 = 0.000176` total, `31/115,214 = 0.000269` conditional).
   - Scoped `E3-B` `22.283 ms` CUDA timing to between-sync execution (excluding host RNG generation & CPU Holm) and avoided Monte Carlo convergence overclaim.
   - Qualified `SC-2` heatmap visual lock-in as *compatible co-occurrence* (`cap_tick * acceptance` discrete speed-gated network flow) and noted `SC-5` `seed ^ hash(fcls)` process dependency.
5. **Figures, Tables, Map & LaTeX (`R2-9`, `R2-11`–`R2-13`)**: Marked Table II censored proxy `180.00*`; clarified Figs. 1–3 captions (`valid = false` example path, `ST-04`/`ST-05` exact scenario mapping, `!inferenceHealthy` & `assignStaff` staleness gate) and distinguished 15 MCP tools vs. `OpsService` internal lifecycle methods in Sec. III-C; removed `\small` from math mode in Eq. (2); separated `pel2012review` citation; rebuilt `CLAIM_EVIDENCE_MAP.json` (86 unique single-path entries covering SC-3/SC-4, Tables I–VI, and Fig. 8b/c means + SDs).

## Part 4: Post-Audit Precision Polish (Before Final 4 Sequential Submission Audits)
- Separated `\cite{pel2012review}` into an independent clause on dynamic vehicular evacuation travel-behavior modeling (`paper/sections/2_related.tex:6`).
- Scoped `SC-2` headline claims in Abstract, Introduction, Fig. 4c caption, and Conclusion strictly to observed makespan reduction (`-70.46 min`, $p_{\text{holm,20k}}=0.005$, removing the $+72.53\text{ min}$ simulated delay).
- Explicitly separated Theorem~\ref{thm:fusion}'s mathematical common-mode offset property from Track~E's single-rotating-sensor $+40$ bias experiment ($\text{MAE}=13.3338$ vs.\ \texttt{median} $5.1655$) in `paper/sections/7_discussion.tex:10`.

---

## Part 5: Final Publication & Author Readiness Revision (Post-First-Sequential-Audit)
1. **Sole Personal Authorship (`paper/main.tex`)**: Set sole author **Junjie Chen** (School of Physics and Mechanics, Wuhan University of Technology, `364633@whut.edu.cn`), standard IEEE funding/competing-interest disclosures, mandatory research-prototype disclaimer, running header, and author biography (preserving strict 12–14 page budget).
2. **Algorithm 1 & Architecture Precision (`PROOF_AUDIT` closure)**:
   - Qualified `futureToleranceMs` tolerance in `paper/sections/3_architecture.tex:18`.
   - Rewrote Algorithm 1 and Section IV-B prose (`paper/sections/4_safety_kernel.tex`) to match `validateDynamicDecisions` (`scripts/simulation/v752/safety.ts:182--359`) line-for-line: separated `routeCheck` hard violations ($V_{\text{dyn}}$) from region-only `path_regions` trust rejections, added explicit `untrustedRegions` collection and `decideSafetyState` input bindings (`inferenceHealthy`, `hasObservations`, `planInvalidated`), added `pub=false` on `DEGRADED`/`REJECT`, and separated production `(valid, S)` vs.\ dynamic `(S_sum, {d_r}, counters)` return contracts.
3. **In-Image & Quantitative Fidelity (`PAPER_CLAIM_AUDIT` + `KILL_ARGUMENT` closure)**:
   - Rebuilt `fig2_hankou_topology.jpg` via `build_fig2_hybrid.py` directly from `hankou-marshland-v752-base.json` and `hankou-v752-stress.json` (exact `C_FLOOD_ESCAPE_UNKNOWN` between `R_S01_L3_RIVER` and `R_S01_L2_ECO`, `ST-04` L3$\to$L2 band + `G07`, `ST-05` `S01/S03/S07` columns, all 78 corridors).
   - Patched `fig1_architecture.jpg` (`validateSafetyPlan (hardViolations)`) and `fig3_safety_lifecycle.jpg` (`!inferenceHealthy / !hasObs / untrusted / !plan` and separated `Operator Approve` $\to$ `APPROVED` $\to$ `assignStaff + Fresh context_version?` $\to$ `CONFIRMED & ASSIGNED`) via `patch_fig1_fig3.py`.
   - Fixed `fig7d` half-step `imshow` pixel alignment + `4.4M×25` title and `fig5b` `300/300 SC-1/2 Parity` title (`generate_paper_figures.py`).
   - Separated `V73` (`+72.53 min`) vs.\ `V74` (`+74.12 min`) delays and `PARETO_GATED` residual (`+2.08 min` ns vs.\ `GREEDY`), distinguished E3-A 15-s tick peak (`0.2042`) vs.\ 1-min heatmap peak (`0.2038`) and 155/180 snapshots, constrained E3-C monotonicity strictly to total unsafe rate (`unsafe/176,000`), verified offline unrounded integer-count Holm equivalence (`100/100`) on `e3b_gpu_permutation_audit.json`, added Table II/III censoring and bootstrap notes, and rebuilt `CLAIM_EVIDENCE_MAP.json` (86 entries).
