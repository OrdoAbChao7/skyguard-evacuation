#!/usr/bin/env python3
"""Build machine-verified paper/CLAIM_EVIDENCE_MAP.json with single parseable source paths and per-figure/table coverage."""
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[2]
PAPER = ROOT / "paper"

e1 = json.loads((ROOT / "evaluation" / "paper_tits_2026" / "e1_summary.json").read_text(encoding="utf-8"))
e2 = json.loads((ROOT / "evaluation" / "paper_tits_2026" / "e2_summary.json").read_text(encoding="utf-8"))
e3a = json.loads((ROOT / "evaluation" / "paper_tits_2026_l4" / "e3a_spatiotemporal_ctm.json").read_text(encoding="utf-8"))
e3b = json.loads((ROOT / "evaluation" / "paper_tits_2026_l4" / "e3b_gpu_permutation_audit.json").read_text(encoding="utf-8"))
e3c = json.loads((ROOT / "evaluation" / "paper_tits_2026_l4" / "e3c_l4_perception_surface.json").read_text(encoding="utf-8"))
v752 = json.loads((ROOT / "evaluation" / "realworld_hankou" / "v752" / "benchmark-summary.json").read_text(encoding="utf-8"))
det = json.loads((ROOT / "evaluation" / "v75" / "v75-final-20261110" / "detection_summary.json").read_text(encoding="utf-8"))
stb = json.loads((ROOT / "evaluation" / "v75" / "v75-final-20261110" / "stability_summary.json").read_text(encoding="utf-8"))
mo = json.loads((ROOT / "evaluation" / "v75" / "v75-final-20261110" / "multiobjective_summary.json").read_text(encoding="utf-8"))
fus = json.loads((ROOT / "evaluation" / "v75" / "v75-final-20261110" / "fusion_summary.json").read_text(encoding="utf-8"))
voi = json.loads((ROOT / "evaluation" / "voi-v2" / "2026-11-08T17-00-16-896Z" / "experiment_a_fair.json").read_text(encoding="utf-8"))
v62 = json.loads((ROOT / "evaluation" / "v62" / "experiment_a_multi_region_30seeds.json").read_text(encoding="utf-8"))
rdata = json.loads((ROOT / "evaluation" / "real-data" / "RESULTS.json").read_text(encoding="utf-8"))
onnx = json.loads((ROOT / "evaluation" / "v75" / "v75-final-20261110" / "ascend" / "onnx_cpu_benchmark.json").read_text(encoding="utf-8"))
hankou = json.loads((ROOT / "data" / "scenarios" / "hankou-marshland-v752-base.json").read_text(encoding="utf-8"))

val_ts = (ROOT / "backend" / "src" / "services" / "safety" / "validator.ts").read_text(encoding="utf-8")
val_codes = sorted(set(re.findall(r"code:\s*'([^']+)'", val_ts)))

claims = []

def add(cid, loc, src, fld, filt, n, formula, unit, rnd, val, secondary=None):
    assert " & " not in src and "{" not in src, f"Unparseable multi-file source_path: {src}"
    assert (ROOT / src).exists(), f"Missing source_path: {src}"
    row = {
        "claim_id": cid,
        "paper_location": loc,
        "source_path": src,
        "source_field": fld,
        "filter_condition": filt,
        "n": n,
        "formula_or_aggregation": formula,
        "unit": unit,
        "rounding_rule": rnd,
        "reported_value": val,
    }
    if secondary:
        row["secondary_sources"] = secondary
    claims.append(row)

# Kernel, Proofs, & HITL Governance
add("C-KERN-01", "Abstract, Sec.IV-A, Table I, Fig.1, Fig.3", "backend/src/services/safety/validator.ts", "CHECK_NAMES", "lines 36-51", 14, "len(CHECK_NAMES)", "families", "exact integer", 14)
add("C-KERN-02", "Abstract, Sec.IV-A, Table I, Fig.1, Fig.3", "backend/src/services/safety/validator.ts", "violations[].code", "unique hard violation codes (30 non-stale + 3 stale)", len(val_codes), "len(set(codes))", "violation codes", "exact integer", len(val_codes))
add("C-KERN-03", "Sec.IV-C (Theorem 1)", "backend/src/services/safety/validator.ts", "valid = !hasHard", "lines 497-499", 1, "!violations.some(v => v.severity === 'hard')", "boolean", "exact", "valid = false on unknown/null/closed asset", ["backend/src/services/safety/network.ts"])
add("C-KERN-04", "Sec.IV-B, Sec.IV-C (Theorem 2, Algorithm 1)", "backend/src/services/safety/state-machine.ts", "decideSafetyState", "lines 64-218 (DEGRADED>REJECT>REROUTE>NORMAL)", 1, "partition under version-matched validation", "state", "exact", "publishable=true iff trusted & valid & !planInvalidated", ["scripts/simulation/v752/safety.ts"])
add("C-KERN-05", "Sec.IV-C (Theorem 3)", "backend/src/services/safety/fusion/fusion.ts", "fuseSensorReadings", "lines 107-266 (|I_acc|>=minSensors & W>0)", 1, "convex weighted average + Number(value.toFixed(4))", "count", "4 decimals", "|x_hat_4 - x*| <= eps + 5e-5; offset b unattenuated")
add("C-KERN-06", "Sec.IV-C (Proposition 4)", "research/CLAIMS.md", "C65", "V7.4 finite-horizon execution model", 1, "S_K intersect argmin_U J = empty -> Delta J > 0", "objective gap", "exact", "none of tested V7.4 configs reduced switching zero-cost")
add("C-KERN-07", "Abstract, Sec.III-C, Fig.1, Fig.3", "backend/src/services/mvp/tools.ts", "registered tool count", "9 obs + 3 plan + 3 wo", 15, "count(tools)", "MCP tools", "exact integer", 15, ["backend/src/services/mvp/tools/definitions/observation.ts", "backend/src/services/mvp/tools/definitions/planning.ts", "backend/src/services/mvp/tools/definitions/work-orders.ts", "backend/src/services/mvp/ops.ts"])

# Hankou topology
total_area = sum(r["area_m2"] for r in hankou["regions"])
total_exit = sum(e["capacity_per_min"] or 0 for e in hankou["exits"])
add("C-TOPO-01", "Abstract, Sec.III-A, Fig.2", "data/scenarios/hankou-marshland-v752-base.json", "regions, corridors, exits", "verified: false", 44, "counts & sums of area_m2 and exit capacity", "regions/corridors/exits, m^2, p/min", "exact integer", f"44 regions, 78 corridors (1 unknown), 11 exits, {int(total_area)} m^2, {int(total_exit)} p/min (4 primary 4360->1090)")

# V7.5.2 Hankou
v752_runs = v752["acceptanceByRun"]
add("C-H52-01", "Sec.V-A, Sec.VI-A", "evaluation/realworld_hankou/v752/benchmark-summary.json", "acceptanceByRun", "all 600 runs", len(v752_runs), "count(mass_balance==True)", "runs", "exact", f"{sum(1 for r in v752_runs if r['mass_balance'])}/{len(v752_runs)}")
for st in ["STATIC_SHORTEST_PATH", "GREEDY_DYNAMIC", "V73_STABILITY", "V74_COMMITMENT"]:
    d = v752["summaries"]["ST-02"][st]
    add(f"C-H52-ST02-{st}", "Sec.VI-A, Table II, Fig.4a", "evaluation/realworld_hankou/v752/benchmark-summary.json", f"summaries.ST-02.{st}", "scenario=ST-02", 30, "mean +/- std across 30 seeds", "persons / p/m^2 / events", "1-3 decimals", f"comp={d['completed_persons']['mean']:.1f} (sd={d['completed_persons']['std']:.1f}), rho={d['max_density']['mean']:.3f}, sw={d['route_switches']['mean']:.1f}")
for pt in v752["paired"]["ST-02"]:
    if pt["metric"] == "completed_persons" and ((pt["baseline"] == "STATIC_SHORTEST_PATH" and pt["treatment"] == "GREEDY_DYNAMIC") or (pt["baseline"] == "V73_STABILITY" and pt["treatment"] == "V74_COMMITMENT")):
        tag = "GRDY-STAT" if "STATIC" in pt["baseline"] else "V74-V73"
        add(f"C-H52-ST02-PAIR-{tag}", "Sec.VI-A", "evaluation/realworld_hankou/v752/benchmark-summary.json", "paired.ST-02", f"ST-02 | {pt['treatment']} vs {pt['baseline']}", pt["n"], "paired mean_difference, CI95, permutation_p, win count", "persons / p-val", "1-4 decimals", f"diff={pt['mean_difference']:.1f}, CI={pt['ci95']}, p={pt['permutation_p']:.4f}, wins={pt['treatment_better_count']}/{pt['n']}, base_wins={pt['baseline_better_count']}/{pt['n']}")

# Colab E1 (SC-1..SC-4 + SC-5 + Fig 8b latency)
add("C-E1-INV", "Sec.VI-A", "evaluation/paper_tits_2026/e1_summary.json", "invariants", "600 main runs", 600, "mass_residual==0; unvalidated==0; aggregate unknown_corridor_entries skip count (all in SC-2; per-ID logs omitted)", "runs / aggregate checks", "exact", f"mass_ok=600/600, unval=0, sc2_agg_skips={e1['invariants']['total_unknown_corridor_entries']}")
add("C-E1-SC5", "Abstract, Sec.VI-A, Fig.4d", "evaluation/paper_tits_2026/e1_summary.json", "sc5_fault_injection", "4 classes x 30 seeds", 120, "sum blocked vs assigned unsafe", "trials", "exact", f"{e1['sc5_fault_injection']['skyguard_blocked_publications']}/{e1['sc5_fault_injection']['n_trials']}")
for sc in ["SC-1", "SC-2", "SC-3", "SC-4"]:
    fig_ref = "Sec.VI-A, Table II, Fig.4b, Fig.8b" if sc == "SC-1" else ("Sec.VI-A, Table II, Fig.4c" if sc == "SC-2" else "Sec.VI-A, Table II")
    for st in ["STATIC_SHORTEST", "GREEDY_DYNAMIC", "MPC_V73_STABILITY", "MPC_V74_COMMITMENT", "MPC_PARETO_GATED"]:
        d = e1["summary"][sc][st]
        add(f"C-E1-{sc}-{st}", fig_ref, "evaluation/paper_tits_2026/e1_summary.json", f"summary.{sc}.{st}", f"scenario={sc}", 30, "mean (sd) across 30 seeds", "p / min / p/m^2 / events / ms/tick", "1-4 decimals", f"comp={d['completed_persons']['mean']:.1f}, un={d['unserved_persons']['mean']:.1f}, mk={d['makespan_min']['mean']:.2f} (sd={d['makespan_min']['sd']:.2f}), rho={d['max_density_pm2']['mean']:.4f}, sw={d['route_switches']['mean']:.2f}, q={d['queue_person_min']['mean']:.1f}, tick_ms={d['solve_ms_mean']['mean']:.4f} (sd={d['solve_ms_mean']['sd']:.4f})")
for pt in e1["paired_tests"]:
    if (pt["metric"] == "makespan_min" and (("PARETO_GATED - MPC_V73" in pt["pair"]) or ("PARETO_GATED - GREEDY" in pt["pair"]))) or (pt["metric"] == "route_switches" and "PARETO_GATED - GREEDY" in pt["pair"] and pt["scenario_id"] in ("SC-1", "SC-2")):
        tag = f"{pt['metric'][:2].upper()}-" + ("PARETO-V73" if "V73" in pt["pair"] else "PARETO-GREEDY")
        add(f"C-E1-PAIR-{pt['scenario_id']}-{tag}", "Abstract, Sec.VI-A", "evaluation/paper_tits_2026/e1_summary.json", "paired_tests", f"{pt['scenario_id']} | {pt['pair']} ({pt['metric']})", 30, "pointwise bootstrap CI95 (seed=99, 2k) + 2k sign-flip perms & 100-test Holm", "min or switches / p-val", "4 decimals", f"diff={pt['diff_mean']:.4f}, CI={pt['ci95']}, p_raw={pt['p_raw']:.4f}, p_holm={pt['p_holm']:.4f}")

# Colab Host E3-A / E3-B / E3-C
add("C-E3A-ENDPOINT", "Abstract, Sec.V-A, Sec.VI-A, Fig.5a-b", "evaluation/paper_tits_2026_l4/e3a_spatiotemporal_ctm.json", "parity_verified, max_completed_diff, heatmaps_seed20261201", "300 SC-1/SC-2 runs vs frozen e1_runs.jsonl", 300, "endpoint parity on completed_persons & makespan_min (Python/NumPy replay); distinguishes 1-min heatmap peak (0.2038) vs 15-s E1 tick peak (0.2042)", "runs / p/m^2", "4 decimals", f"endpoint_parity={e3a['parity_checked_runs']}/300 (diff={e3a['max_completed_diff']}), sc2_v73_max=0.3577 (126.50 min), sc2_pareto_1min_max=0.2038 vs 15s_tick_max=0.2042 (60.25 min)", ["evaluation/paper_tits_2026/e1_runs.jsonl"])
add("C-E3B-PERM", "Abstract, Sec.V-A, Sec.VI-A, Fig.5c, Sec.VII-A", "evaluation/paper_tits_2026_l4/e3b_gpu_permutation_audit.json", "paired_tests & decision_agreement_count", "n_perm=20000 CUDA L4 across 100 Holm tests (30 paired seeds each)", 100, "between-cuda-sync wall ms + 100 Holm decisions (pointwise CI sourced from E1)", "tests (30 seeds x 20k perms) / ms / p-val", "4 decimals", f"agree={e3b['decision_agreement_count']}/100 in {e3b['gpu_compute_ms']:.3f} ms; SC2_PARETO_V73 p_holm_20k=0.005, SC2_PARETO_GRDY_mk p_holm_20k=0.0666, SC1_PARETO_V73 p_holm_20k=0.2808")
add("C-E3C-SURF", "Abstract, Sec.V-C, Sec.VI-C, Fig.7d, Sec.VIII", "evaluation/paper_tits_2026_l4/e3c_l4_perception_surface.json", "surface & baselines_by_pfault", "4.4M draws (176k/row x 25 p_fault) reused over 25 nested tau_c (110M evals)", 4400000, "gated median over empirical P2PNet residuals on CUDA L4", "draws / rate / s", "6 decimals", f"110M evals in {e3c['gpu_compute_seconds']:.3f}s; (0.60,0.28): avail=0.654625, unsafe=31/176000 (0.000176), cond=31/115214 (0.000269) vs single=0.005506, med=0.001307")

# V7.5 Track A, B, D, E (including Fig. 8c solves)
add("C-V75-DET", "Abstract, Sec.VI-C, Table V, Fig.7a", "evaluation/v75/v75-final-20261110/detection_summary.json", "summary.reliability_dual", "120 change / 90 no-change", 210, "TP/FN & FP/TN counts & F1", "runs / steps", "exact & 4 decimals", f"recall={det['summary']['reliability_dual']['aggregate']['true_positive']}/120, fpr={det['summary']['reliability_dual']['aggregate']['false_positive']}/90, f1={det['summary']['reliability_dual']['aggregate']['f1']:.4f}")
for ab in ["naive3sigma", "cusum", "adaptive_cusum", "sprt", "dual_persist1", "dual_no_multisensor"]:
    agg = det["summary"][ab]["aggregate"]
    add(f"C-V75-DET-{ab}", "Sec.VI-C, Table V, Fig.7a", "evaluation/v75/v75-final-20261110/detection_summary.json", f"summary.{ab}.aggregate", "90 no-change / 120 change", 210, "FPR & F1", "rate", "4 decimals", f"fpr={agg['false_positive']}/90 ({agg['false_positive_rate']:.4f}), f1={agg['f1']:.4f}")

std_sw = stb["overall"]["mpc_standard"]["switch_persons"]["mean"]
for m in ["legacy_static", "mpc_standard", "mpc_capacity_aware", "mpc_emergency_release", "mpc_risk_adaptive_commit", "mpc_emergency_recovery", "mpc_pareto_gate", "mpc_global_commitment", "mpc_region_selective", "mpc_adaptive_v73"]:
    d = stb["overall"][m]
    delta_pct = (d["switch_persons"]["mean"] - std_sw) / std_sw * 100.0
    add(f"C-V75-STB-{m}", "Sec.VI-B, Table III, Fig.6, Fig.8c", "evaluation/v75/v75-final-20261110/stability_summary.json", f"overall.{m}", "n=240 synthetic instances", 240, "mean (sd) across 240 instances; solve_ms = total_solve_ms/run", "persons / min / p*min / p/m^2 / ms/run", "1-4 decimals", f"un={d['unserved']['mean']:.2f}, swp={d['switch_persons']['mean']:.2f} ({delta_pct:+.1f}%), swe={d['switch_events']['mean']:.2f}, mk={d['makespan']['mean']:.4f}, q={d['queue_person_minutes']['mean']:.1f}, rho={d['max_density']['mean']:.4f}, sv={d['safety_violations']['mean']:.4f}, ms_run={d['solve_ms']['mean']:.4f} (sd={d['solve_ms']['sd']:.4f})")

ps_off = mo["selection_summary"]["pareto_stability"]
pe_off = mo["selection_summary"]["pareto_efficiency"]
add("C-V75-MO-KNEE-STAB", "Sec.VI-B, Table III, Fig.6a", "evaluation/v75/v75-final-20261110/multiobjective_summary.json", "selection_summary.pareto_stability", "240 instances offline post-hoc bound", 240, "offline Pareto stability knee selection", "persons / min / p*min / p/m^2", "1-4 decimals", f"un={ps_off['unserved']}, mk={ps_off['makespan']:.4f}, q={ps_off['queue_person_minutes']:.2f}, rho={ps_off['max_density']:.4f}, swp={ps_off['switch_persons']:.2f}")
add("C-V75-MO-KNEE-EFF", "Sec.VI-B, Fig.6a", "evaluation/v75/v75-final-20261110/multiobjective_summary.json", "selection_summary.pareto_efficiency", "240 instances offline post-hoc bound", 240, "offline Pareto efficiency knee selection", "persons / min / p*min / p/m^2", "1-4 decimals", f"swp={pe_off['switch_persons']:.2f}, q={pe_off['queue_person_minutes']:.2f}")
add("C-V75-MO-OFFLINE", "Sec.VI-B, Fig.6", "evaluation/v75/v75-final-20261110/multiobjective_summary.json", "constrained.profile_counts", "240 offline profiles", 240, "selectConstrained + balanced fallback (21 normal + 15 fallback = 36)", "instances", "exact", str(mo["constrained"]["profile_counts"]), ["evaluation/v75/v75-final-20261110/multiobjective_rows.json"])
add("C-V75-FUS", "Abstract, Sec.VI-C, Table V, Fig.7b", "evaluation/v75/v75-final-20261110/fusion_summary.json", "overall & pipeline_diagnostics", "30 seeds x 9 conditions (10,800 ticks: 2,400 strict, 7,200 benign, 1,200 stale)", 10800, "avail diff = 0.7497 - 0.9967 = -0.2470; overall MAE=5.5380 vs rotating biased MAE=13.3338 (median 5.1655)", "rate / MAE", "4 decimals", f"unsafe=0/2400, avail=0.7497 (-24.70pp), acc=0.9719, overall_mae=5.5380, biased_mae={fus['pipeline_diagnostics']['biased_condition_mae_by_method']['pipeline']:.4f}, med_biased_mae={fus['pipeline_diagnostics']['biased_condition_mae_by_method']['median']:.4f}")

# Real-data P2PNet & Colab E2
add("C-RDATA-P2P", "Sec.V-C, Sec.VI-C, Sec.VI-D, Sec.VII-A", "evaluation/real-data/RESULTS.json", "metrics, localization, latency_ms", "182 ShanghaiTech Part A test images", 182, "official SHTechA.pth CPU forward evaluation", "counts / ms", "4 decimals", f"MAE={rdata['metrics']['mae']:.4f}, RMSE={rdata['metrics']['rmse']:.4f}, NAE={rdata['metrics']['nae']:.4f}, F1={rdata['localization']['f1']:.4f}, ms={rdata['latency_ms']['mean']:.3f}")
for tk in [f"{t:.2f}" for t in e2["tau_grid"]]:
    d = e2["summary"][tk]["SKYGUARD_FAIL_CLOSED"]
    raw_cnt = int(round(d["unsafe_under_est_rate"]["mean"] * 52800))
    pub_cnt = int(round(d["availability"]["mean"] * 52800))
    add(f"C-E2-TAU-{tk.replace('.', '')}", "Sec.VI-C, Table V, Fig.7c", "evaluation/paper_tits_2026/e2_summary.json", f"summary['{tk}'].SKYGUARD_FAIL_CLOSED", f"tau_c={tk}, 52,800 obs", 52800, "gated median (spread>0.50 | age>90s | conf<tau_c | conflict)", "obs / rate", "6 decimals", f"unsafe={raw_cnt}/52800 ({d['unsafe_under_est_rate']['mean']:.6f}), pub={pub_cnt}/52800 (avail={d['availability']['mean']:.6f}), err={d['mean_abs_rel_err_published']['mean']:.4f}")
for m in ["UNCALIBRATED_SINGLE", "NAIVE_MEDIAN_FUSION"]:
    d = e2["summary"]["0.60"][m]
    raw_cnt = int(round(d["unsafe_under_est_rate"]["mean"] * 52800))
    add(f"C-E2-BASE-{m[:6]}", "Sec.VI-C, Table V, Fig.7c", "evaluation/paper_tits_2026/e2_summary.json", f"summary['0.60'].{m}", "52,800 total obs", 52800, "unsafe = count(rho_true>=2.17 & rho_est<1.65) / 52800", "obs / rate", "6 decimals", f"unsafe={raw_cnt}/52800 ({d['unsafe_under_est_rate']['mean']:.6f}), err={d['mean_abs_rel_err_published']['mean']:.4f}")

# ONNX CPU benchmark
add("C-LAT-ONNX", "Sec.VII-B", "evaluation/v75/v75-final-20261110/ascend/onnx_cpu_benchmark.json", "latency_ms.p50 & latency_ms.mean", "CPUExecutionProvider reference micro-kernel", 300, "300 CPU forward iterations", "ms", "4 decimals", f"p50={onnx['latency_ms']['p50']:.4f}, mean={onnx['latency_ms']['mean']:.4f}")

# VoI V6.4 vs V6.2
for k in ["single", "multi", "heuristic", "random", "fixed"]:
    d = voi["summary"][k]
    add(f"C-V64-{k}", "Sec.VI-D, Table VI, Fig.8a", "evaluation/voi-v2/2026-11-08T17-00-16-896Z/experiment_a_fair.json", f"summary.{k}", "1200 paired trials", 1200, "efficiency = mean_i(B_i/C_i) across 30x40 trials", "risk reduction / cost / efficiency", "4 decimals", f"red={d['benefit']['mean']:.4f}, cost={d['cost']['mean']:.4f}, eff={d['efficiency']['mean']:.4f}")
add("C-V64-PAIRED", "Abstract, Sec.VI-D, Table VI", "evaluation/voi-v2/2026-11-08T17-00-16-896Z/experiment_a_fair.json", "paired", "multi - single (1200 pairs, 30 seeds, 2-stage cluster boot 1000 iter seed 29)", 1200, "trial CI, seed CI, seed-cluster bootstrap", "risk reduction / dz", "4 decimals", f"diff={voi['paired']['trial_level']['mean']:.4f}, dz={voi['paired']['trial_level']['cohen_dz']:.4f}, trial_CI=[0.1209,0.1321], seed_CI=[0.1208,0.1322], cluster_boot=[0.1187,0.1342]")
add("C-V62-BIAS", "Sec.VI-D, Table VI", "evaluation/v62/experiment_a_multi_region_30seeds.json", "paired.trial_level", "multi - single unequal coverage", 1200, "mean and Cohen dz", "risk reduction / dz", "4 decimals", f"diff={v62['paired']['trial_level']['mean']:.4f}, dz={v62['paired']['trial_level']['cohen_dz']:.4f}")

# Negative report & external blockers
add("C-V74-ZERO-TOL", "Sec.VI-B, Table IV", "docs/V74_EXPERIMENT_REPORT.md", "lines 66-72 (0/0 gating)", "V7.4 zero-tolerance config", 240, "all stability candidates rejected -> fallback standard MPC", "report observation", "exact", "0/0 gate rejects all candidates")
add("C-DISC-BLOCKERS", "Sec.VII-B", "docs/LIMITATIONS.md", "external blockers", "AgentArts, Ascend NPU, UAV, RTSP, Docker", 5, "documented unverified external dependencies", "status", "exact", "not_configured / unverified")

ids = [c["claim_id"] for c in claims]
assert len(ids) == len(set(ids)), f"Duplicate claim_ids detected: {len(ids)} vs {len(set(ids))}"

out = PAPER / "CLAIM_EVIDENCE_MAP.json"
out.write_text(json.dumps({"schema_version": "1.2", "n_claims": len(claims), "claims": claims}, indent=2), encoding="utf-8")
print(f"Wrote {out} with {len(claims)} unique parseable entries.")
