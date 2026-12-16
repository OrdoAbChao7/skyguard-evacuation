#!/usr/bin/env python3
"""
Colab Experiment E2: Empirical ShanghaiTech Part A P2PNet Perception Error Propagation
into SkyGuard's Fail-Closed Safety Kernel.

Reads frozen evaluation/real-data/RESULTS.json (182 per-image GT/pred pairs) and
data/scenarios/hankou-marshland-v752-base.json READ-ONLY.
Zero fabricated perception accuracy numbers: relative errors e_i = (pred_i - gt_i)/gt_i
are sampled directly from the 182 ShanghaiTech Part A empirical test-split residuals.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
from pathlib import Path
from typing import Dict, List, Tuple

SEEDS = [20261201 + i for i in range(30)]
TAU_GRID = [0.40, 0.50, 0.60, 0.70, 0.80, 0.90]
REGIMES = ["UNCALIBRATED_SINGLE", "NAIVE_MEDIAN_FUSION", "SKYGUARD_FAIL_CLOSED"]
RHO_LOS_F_PM2 = 2.17


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def bootstrap_ci(vals: List[float], n_boot: int = 2000, seed: int = 123) -> Tuple[float, float, float, float]:
    n = len(vals)
    mean = sum(vals) / n
    sd = math.sqrt(sum((x - mean) ** 2 for x in vals) / max(1, n - 1))
    rng = random.Random(seed)
    means = sorted(sum(vals[rng.randrange(n)] for _ in range(n)) / n for _ in range(n_boot))
    return mean, sd, means[int(0.025 * n_boot)], means[int(0.975 * n_boot)]


def build_error_pools(per_image: List[Dict]) -> Dict[str, List[float]]:
    pools: Dict[str, List[float]] = {"50-100": [], "100-200": [], "200-500": [], "500+": [], "all": []}
    for row in per_image:
        gt = float(row["ground_truth"])
        pred = float(row["predicted"])
        if gt <= 0:
            continue
        rel_err = (pred - gt) / gt
        pools["all"].append(rel_err)
        if gt < 100:
            pools["50-100"].append(rel_err)
        elif gt < 200:
            pools["100-200"].append(rel_err)
        elif gt < 500:
            pools["200-500"].append(rel_err)
        else:
            pools["500+"].append(rel_err)
    return pools


def pick_pool(pools: Dict[str, List[float]], gt_count: float) -> List[float]:
    if gt_count < 100 and pools["50-100"]:
        return pools["50-100"]
    if gt_count < 200 and pools["100-200"]:
        return pools["100-200"]
    if gt_count < 500 and pools["200-500"]:
        return pools["200-500"]
    return pools["500+"] or pools["all"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", required=True)
    parser.add_argument("--base", required=True)
    parser.add_argument("--out-dir", required=True)
    args = parser.parse_args()

    res_path = Path(args.results)
    base_path = Path(args.base)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    res_data = json.loads(res_path.read_text(encoding="utf-8"))
    base_data = json.loads(base_path.read_text(encoding="utf-8"))

    pools = build_error_pools(res_data["per_image"])
    regions = base_data["regions"]

    runs: List[Dict] = []
    n_steps = 40

    for seed in SEEDS:
        rng = random.Random(seed)
        # Generate shared true regional counts & sensor states across regimes for fair CRN
        step_truth = []
        for t in range(n_steps):
            reg_states = []
            for r in regions:
                area = float(r["area_m2"])
                cap = int(r["holding_capacity_persons"])
                # True occupancy varies between 0.35 and 2.55 p/m2 (surge tail)
                rho_true = rng.uniform(0.35, 1.85) if rng.random() < 0.78 else rng.uniform(1.85, 2.55)
                gt_cnt = max(50, int(round(rho_true * area * 0.08)))  # camera FOV tile ~8% of zone or scaled count
                # Sample 3 sensor readings using empirical ShanghaiTech Part A error residuals
                pool = pick_pool(pools, gt_cnt)
                s1_err = rng.choice(pool)
                s2_err = rng.choice(pool)
                s3_err = rng.choice(pool)
                # Inject degraded/uncalibrated/conflict/stale condition on 28% of tiles
                is_degraded = rng.random() < 0.28
                if is_degraded:
                    conf = rng.uniform(0.25, 0.72)
                    age_s = rng.uniform(20.0, 140.0)
                    has_conflict = rng.random() < 0.45
                    if has_conflict:
                        s3_err = s3_err + rng.choice([-0.65, 0.75])
                else:
                    conf = rng.uniform(0.68, 0.96)
                    age_s = rng.uniform(5.0, 45.0)
                    has_conflict = False

                c1 = max(0.0, gt_cnt * (1.0 + s1_err))
                c2 = max(0.0, gt_cnt * (1.0 + s2_err))
                c3 = max(0.0, gt_cnt * (1.0 + s3_err))
                reg_states.append((r["id"], area, cap, gt_cnt, rho_true, c1, c2, c3, conf, age_s, has_conflict))
            step_truth.append(reg_states)

        for tau in TAU_GRID:
            for regime in REGIMES:
                unsafe_under_est = 0
                published = 0
                degraded_triggers = 0
                total_obs = 0
                density_overshoots: List[float] = []
                abs_rel_errs: List[float] = []

                for reg_states in step_truth:
                    for rid, area, cap, gt_cnt, rho_true, c1, c2, c3, conf, age_s, has_conflict in reg_states:
                        total_obs += 1
                        med = sorted([c1, c2, c3])[1]
                        spread = (max(c1, c2, c3) - min(c1, c2, c3)) / max(1.0, med)

                        if regime == "UNCALIBRATED_SINGLE":
                            est = c1
                            pub = True
                        elif regime == "NAIVE_MEDIAN_FUSION":
                            est = med
                            pub = True
                        else:  # SKYGUARD_FAIL_CLOSED
                            conflict_detected = has_conflict or (spread > 0.50)
                            stale = age_s > 90.0
                            low_conf = conf < tau
                            if conflict_detected or stale or low_conf:
                                pub = False
                                degraded_triggers += 1
                                est = None
                            else:
                                pub = True
                                est = med

                        if pub and est is not None:
                            published += 1
                            rel_err = abs(est - gt_cnt) / max(1.0, gt_cnt)
                            abs_rel_errs.append(rel_err)
                            est_rho = rho_true * (est / max(1.0, gt_cnt))
                            # Unsafe underestimation: true density >= LOS-F (2.17) while planner perceives < 1.65 (under-allocates safety margin)
                            if rho_true >= RHO_LOS_F_PM2 and est_rho < 1.65:
                                unsafe_under_est += 1
                                density_overshoots.append(rho_true - est_rho)

                runs.append({
                    "seed": seed,
                    "tau_c": tau,
                    "regime": regime,
                    "total_obs": total_obs,
                    "published_obs": published,
                    "availability": round(published / total_obs, 6),
                    "degraded_rate": round(degraded_triggers / total_obs, 6),
                    "unsafe_under_est_count": unsafe_under_est,
                    "unsafe_under_est_rate": round(unsafe_under_est / total_obs, 6),
                    "mean_abs_rel_err_published": round(sum(abs_rel_errs) / max(1, len(abs_rel_errs)), 6),
                    "mean_density_overshoot": round(sum(density_overshoots) / max(1, len(density_overshoots)), 4),
                })

    runs_path = out_dir / "e2_runs.jsonl"
    with open(runs_path, "w", encoding="utf-8") as f:
        for r in runs:
            f.write(json.dumps(r) + "\n")

    summary: Dict[str, Dict] = {}
    for tau in TAU_GRID:
        tk = f"{tau:.2f}"
        summary[tk] = {}
        for regime in REGIMES:
            rows = [r for r in runs if abs(r["tau_c"] - tau) < 1e-6 and r["regime"] == regime]
            s = {"n": len(rows)}
            for m in ["availability", "degraded_rate", "unsafe_under_est_rate", "mean_abs_rel_err_published", "mean_density_overshoot"]:
                mean, sd, lo, hi = bootstrap_ci([float(r[m]) for r in rows])
                s[m] = {"mean": round(mean, 6), "sd": round(sd, 6), "ci95": [round(lo, 6), round(hi, 6)]}
            summary[tk][regime] = s

    out = {
        "experiment": "Colab_E2_ShanghaiTech_Perception_Error_Propagation",
        "source_results_sha256": sha256_file(res_path),
        "base_scenario_sha256": sha256_file(base_path),
        "n_source_images": len(res_data["per_image"]),
        "source_metrics": res_data["metrics"],
        "seeds": SEEDS,
        "tau_grid": TAU_GRID,
        "pool_sizes": {k: len(v) for k, v in pools.items()},
        "summary": summary,
    }
    (out_dir / "e2_summary.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"E2 COMPLETE: {len(runs)} sweep rows | tau=0.60 SKYGUARD unsafe={summary['0.60']['SKYGUARD_FAIL_CLOSED']['unsafe_under_est_rate']['mean']:.4f} vs UNCAL={summary['0.60']['UNCALIBRATED_SINGLE']['unsafe_under_est_rate']['mean']:.4f}")


if __name__ == "__main__":
    main()
