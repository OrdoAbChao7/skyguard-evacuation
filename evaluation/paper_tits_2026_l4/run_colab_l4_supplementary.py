#!/usr/bin/env python3
"""
Colab E3 (NVIDIA L4 GPU) Supplementary High-Resolution Evidence Suite for SkyGuard.

Reads READ-ONLY inputs:
  - data/scenarios/hankou-marshland-v752-base.json
  - data/scenarios/hankou-v752-stress.json
  - evaluation/paper_tits_2026/run_colab_e1_hankou_ctm.py
  - evaluation/paper_tits_2026/e1_runs.jsonl
  - evaluation/paper_tits_2026/e1_summary.json
  - evaluation/real-data/RESULTS.json

Produces in --out-dir (evaluation/paper_tits_2026_l4/):
  1. RUN_METADATA.json              - Verified NVIDIA L4 GPU/CUDA + CPU + library provenance & SHA256s
  2. e3a_spatiotemporal_ctm.json    - Parity-verified (300/300) 44x180 zone density maps & 30-seed curves
  3. e3b_gpu_permutation_audit.json - 20,000-resample PyTorch CUDA Holm permutation audit (100-test family)
  4. e3c_l4_perception_surface.json - 110M-sample (25x25) empirical-residual fail-closed phase surface
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import platform
import subprocess
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Set, Tuple

import numpy as np
import torch


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_e1_module(script_path: Path):
    spec = importlib.util.spec_from_file_location("e1_ctm_frozen", str(script_path))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load {script_path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["e1_ctm_frozen"] = mod
    spec.loader.exec_module(mod)
    return mod


def capture_metadata(input_files: Dict[str, Path], device: torch.device) -> Dict:
    nvidia_smi = "UNAVAILABLE"
    try:
        nvidia_smi = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"],
            stderr=subprocess.STDOUT,
        ).decode("utf-8", errors="replace").strip()
    except Exception as exc:
        nvidia_smi = f"ERROR: {exc}"

    cpu_model = platform.processor() or "UNKNOWN"
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.exists():
        for line in cpuinfo.read_text(errors="ignore").splitlines():
            if line.lower().startswith("model name"):
                cpu_model = line.split(":", 1)[1].strip()
                break

    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "gpu": {
            "cuda_available": torch.cuda.is_available(),
            "device_name": torch.cuda.get_device_name(device) if torch.cuda.is_available() else "NONE",
            "device_count": torch.cuda.device_count() if torch.cuda.is_available() else 0,
            "nvidia_smi": nvidia_smi,
            "torch_cuda_version": torch.version.cuda,
        },
        "runtime": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "cpu_model": cpu_model,
            "torch": torch.__version__,
            "numpy": np.__version__,
        },
        "input_sha256": {k: sha256_file(v) for k, v in input_files.items()},
    }


def run_single_instrumented(e1_mod, regions_list, corridors, exits, sc, strategy: str, capture_heatmap: bool = False):
    """Exact bit-for-bit execution mirror of e1_mod.run_single plus 1-minute snapshots."""
    regions = {r.id: r for r in regions_list}
    corr_map = {c.id: c for c in corridors}
    exit_map = {e.id: e for e in exits}
    exits_by_reg: Dict[str, list] = defaultdict(list)
    for e in exits:
        exits_by_reg[e.region_id].append(e)

    vault = e1_mod.GroundTruthVault(regions_list, corridors, exits, sc.initial_pops, sc.exit_cap_factor)
    sensor = e1_mod.SensorStream(list(regions.keys()), corridors, exits, sc, e1_mod.DT_MIN)
    mem = e1_mod.StrategyMemory()

    active_routes = {}
    authorized: Set[str] = set()
    prev_validated = {}
    edge_credit: Dict[str, float] = defaultdict(float)
    exit_credit: Dict[str, float] = defaultdict(float)
    inflow_credit: Dict[str, float] = defaultdict(float)
    active_incidents: Set[str] = set()
    applied_events: Set[int] = set()

    initial_persons = sum(sc.initial_pops.values())
    inflow_cum = 0
    completed_cum = 0
    last_completion_min = 0.0

    horizon_int = int(round(e1_mod.HORIZON_MIN))
    cum_by_min = np.full(horizon_int + 1, np.nan, dtype=np.float64)
    cum_by_min[0] = 0.0

    region_order = [r.id for r in regions_list]
    density_map = np.zeros((len(region_order), horizon_int), dtype=np.float32) if capture_heatmap else None

    total_ticks = round(e1_mod.HORIZON_MIN / e1_mod.DT_MIN)
    control_every = round(e1_mod.CONTROL_INTERVAL_MIN / e1_mod.DT_MIN)

    for tick in range(total_ticks):
        minute = tick * e1_mod.DT_MIN
        vault.minute = minute

        # 1. Pipeline arrivals
        for key in list(vault.pipelines.keys()):
            dst = key.split("|")[1].split("->")[1]
            rem = []
            for p, arr_tick in vault.pipelines[key]:
                if arr_tick <= tick:
                    vault.region_queue[dst] += p
                else:
                    rem.append((p, arr_tick))
            vault.pipelines[key] = rem

        # 2. Scheduled events
        for idx, (at_min, action, cids, eids, efac) in enumerate(sc.events):
            if idx in applied_events or minute + 1e-9 < at_min:
                continue
            applied_events.add(idx)
            inc_id = f"EVT-{idx}"
            if action == "close":
                active_incidents.add(inc_id)
                for cid in cids:
                    vault.corridor_status[cid] = "closed"
                for eid in eids:
                    vault.exit_status[eid] = "closed"
            elif action == "degrade_exit":
                active_incidents.add(inc_id)
                for eid in eids:
                    vault.exit_cap_factor[eid] = efac
            elif action == "reopen":
                active_incidents.clear()
                for cid in cids:
                    vault.corridor_status[cid] = corr_map[cid].status
                for eid in eids:
                    vault.exit_status[eid] = exit_map[eid].status

        # 3. Stochastic inflow waves
        for s_min, e_min, rates in sc.inflow_waves:
            if s_min <= minute + 1e-9 < e_min:
                for rid, rate in rates.items():
                    if rid in vault.region_queue and rate > 0:
                        cr = inflow_credit[rid] + rate * e1_mod.DT_MIN
                        whole = int(math.floor(cr + 1e-9))
                        inflow_credit[rid] = cr - whole
                        if whole > 0:
                            vault.region_queue[rid] += whole
                            inflow_cum += whole

        # 4. Sensor observation
        observed = sensor.observe(vault)

        # 5. Control tick
        if tick % control_every == 0:
            cand = e1_mod.plan_strategy(
                strategy, regions, corridors, corr_map, exit_map, exits_by_reg,
                observed, mem, minute, sc.corridor_cap_factor, sc.exit_cap_factor,
            )
            state, decisions, dcounts = e1_mod.validate_dynamic(
                regions, corr_map, exit_map, observed, vault.corridor_status, vault.exit_status,
                cand, prev_validated, active_incidents,
            )
            for rid, (mode, rchoice) in decisions.items():
                if rchoice is not None and mode in ("validated", "degraded_continue"):
                    prior = prev_validated.get(rid)
                    if prior is not None and (prior.exit_id != rchoice.exit_id or prior.next_hop_region_id != rchoice.next_hop_region_id):
                        mem.last_switch_min[rid] = minute
                    active_routes[rid] = rchoice
                    prev_validated[rid] = rchoice
                    authorized.add(rid)
                    mem.committed[rid] = rchoice
                else:
                    active_routes.pop(rid, None)
                    authorized.discard(rid)

        # 6. Physical Weidmann-CTM movement
        for r in regions_list:
            q = vault.region_queue[r.id]
            if q <= 0:
                continue
            rt = active_routes.get(r.id)
            if rt is None or r.id not in authorized or rt.next_hop_region_id is None:
                continue
            cid = rt.path_corridors[0]
            c = corr_map.get(cid)
            if not c or vault.corridor_status[cid] != "open" or not c.capacity_per_min:
                continue

            share = 0.5 if c.direction == "both" else 1.0
            dst_q = vault.region_queue[rt.next_hop_region_id]
            dst_reg = regions[rt.next_hop_region_id]
            dst_rho = dst_q / dst_reg.area_m2 if dst_reg.area_m2 > 0 else 0.0

            spd_ratio = e1_mod.weidmann_speed(dst_rho) / e1_mod.V0_M_PER_S
            if dst_rho >= e1_mod.RHO_JAM_PM2:
                acceptance = 0.0
            elif dst_rho <= e1_mod.RHO_CRIT_PM2:
                acceptance = spd_ratio
            else:
                acceptance = min(spd_ratio, max(0.0, (e1_mod.RHO_JAM_PM2 - dst_rho) / (e1_mod.RHO_JAM_PM2 - e1_mod.RHO_CRIT_PM2)))

            cap_tick = c.capacity_per_min * share * sc.corridor_cap_factor * e1_mod.DT_MIN
            key = f"{cid}|{r.id}->{rt.next_hop_region_id}"
            cr = min(cap_tick, edge_credit[key] + cap_tick)
            movable = min(q, int(math.floor(cr)), int(math.floor(cap_tick * acceptance + 1e-9)))
            if movable <= 0:
                edge_credit[key] = cr
                continue
            edge_credit[key] = cr - movable
            vault.region_queue[r.id] -= movable
            eff_spd = max(0.20, e1_mod.weidmann_speed(dst_rho))
            transit_min = (c.traversal_seconds / 60.0) * (e1_mod.V0_M_PER_S / eff_spd)
            transit_ticks = max(1, math.ceil(transit_min / e1_mod.DT_MIN))
            vault.pipelines[key].append((movable, tick + transit_ticks))

        # 7. Exit completions
        for ex in exits:
            if vault.exit_status[ex.id] != "open" or not ex.capacity_per_min:
                continue
            owner = ex.region_id
            rt = active_routes.get(owner)
            if not rt or owner not in authorized or rt.exit_id != ex.id or rt.next_hop_region_id is not None:
                continue
            q = vault.region_queue[owner]
            if q <= 0:
                continue
            cap_tick = ex.capacity_per_min * vault.exit_cap_factor[ex.id] * e1_mod.DT_MIN
            cr = min(cap_tick, exit_credit[ex.id] + cap_tick)
            served = min(q, int(math.floor(cr)))
            if served <= 0:
                exit_credit[ex.id] = cr
                continue
            exit_credit[ex.id] = cr - served
            vault.region_queue[owner] -= served
            completed_cum += served
            last_completion_min = minute + e1_mod.DT_MIN

        # 8. Snapshot at integer minute marks + mass check
        present_now = vault.present()
        expected_now = initial_persons + inflow_cum - completed_cum
        if expected_now != present_now:
            raise AssertionError(f"Mass conservation violated: tick={tick}, exp={expected_now}, pres={present_now}")

        if tick % control_every == 0:
            m_idx = int(round(minute))
            if 0 <= m_idx < horizon_int:
                if density_map is not None:
                    for zi, rid in enumerate(region_order):
                        density_map[zi, m_idx] = vault.region_queue[rid] / regions[rid].area_m2
        # End-of-minute cumulative trace (after tick finishes minute k+1 at tick = 4*k + 3)
        if (tick + 1) % control_every == 0:
            m_end = (tick + 1) // control_every
            if 1 <= m_end <= horizon_int:
                cum_by_min[m_end] = float(completed_cum)

        if present_now == 0:
            m_fill = min(horizon_int, int(math.ceil((minute + e1_mod.DT_MIN) - 1e-9)))
            cum_by_min[m_fill:] = float(completed_cum)
            break

    # Fill any forward NaNs if already complete
    for idx_m in range(1, horizon_int + 1):
        if math.isnan(cum_by_min[idx_m]):
            cum_by_min[idx_m] = cum_by_min[idx_m - 1]

    unserved = vault.present()
    makespan = round(e1_mod.HORIZON_MIN if unserved > 0 else last_completion_min, 2)
    return completed_cum, makespan, cum_by_min, density_map


def run_e3a(e1_mod, base_data: Dict, stress_data: Dict, frozen_runs: List[Dict]) -> Dict:
    t0 = time.perf_counter()
    regions = [e1_mod.Region(r["id"], float(r["area_m2"]), int(r["holding_capacity_persons"])) for r in base_data["regions"]]
    corridors = [e1_mod.Corridor(c["id"], c["from_region_id"], c["to_region_id"], c["status"],
                                 c["direction"], c.get("capacity_per_min"), float(c["traversal_seconds"]))
                 for c in base_data["corridors"]]
    exits = [e1_mod.ExitDef(e["id"], e["region_id"], e["status"], e.get("capacity_per_min")) for e in base_data["exits"]]

    # Sort region order cleanly by tier metadata if available, else base order
    tier_lookup = {r["id"]: r.get("tier", "UNKNOWN") for r in base_data["regions"]}
    tier_rank = {"GATE": 0, "EXIT": 0, "L1": 1, "L2": 2, "L3": 3}
    regions_sorted = sorted(regions, key=lambda r: (tier_rank.get(str(tier_lookup[r.id]).upper(), 9), r.id))

    frozen_index = {(r["scenario_id"], r["strategy"], int(r["seed"])): r for r in frozen_runs}
    scenarios = [sc for sc in e1_mod.make_stochastic_scenarios(base_data, stress_data) if sc.scenario_id in ("SC-1", "SC-2")]
    strategies = ["STATIC_SHORTEST", "GREEDY_DYNAMIC", "MPC_V73_STABILITY", "MPC_V74_COMMITMENT", "MPC_PARETO_GATED"]

    curves_raw = defaultdict(list)  # (sc_id, strategy) -> list of (181,) arrays
    heatmaps = {"SC-1": {}, "SC-2": {}}
    max_comp_diff = 0
    max_mk_diff = 0.0
    checked = 0

    for sc_idx, sc in enumerate(scenarios, 1):
        for st in strategies:
            capture = (sc.seed == 20261201 and st in ("GREEDY_DYNAMIC", "MPC_V73_STABILITY", "MPC_PARETO_GATED"))
            comp, mk, cum_arr, dmap = run_single_instrumented(
                e1_mod, regions_sorted, corridors, exits, sc, st, capture_heatmap=capture
            )
            ref = frozen_index[(sc.scenario_id, st, int(sc.seed))]
            cdiff = abs(int(comp) - int(ref["completed_persons"]))
            mdiff = abs(float(mk) - float(ref["makespan_min"]))
            max_comp_diff = max(max_comp_diff, cdiff)
            max_mk_diff = max(max_mk_diff, mdiff)
            checked += 1
            if cdiff > 0 or mdiff > 1e-6:
                raise AssertionError(f"Parity mismatch at {sc.scenario_id}/{st}/{sc.seed}: comp={comp} vs {ref['completed_persons']}, mk={mk} vs {ref['makespan_min']}")

            curves_raw[(sc.scenario_id, st)].append(cum_arr)
            if capture and dmap is not None:
                heatmaps[sc.scenario_id][st] = np.round(dmap, 4).tolist()
        if sc_idx % 10 == 0:
            print(f"[E3A] {sc_idx}/{len(scenarios)} scenario seeds verified (parity_diff={max_comp_diff})", flush=True)

    curves_summary = {}
    for sc_id in ("SC-1", "SC-2"):
        curves_summary[sc_id] = {}
        for st in strategies:
            mat = np.stack(curves_raw[(sc_id, st)], axis=0)  # (30, 181)
            curves_summary[sc_id][st] = {
                "mean": np.round(np.mean(mat, axis=0), 2).tolist(),
                "sd": np.round(np.std(mat, axis=0, ddof=1), 2).tolist(),
                "p025": np.round(np.percentile(mat, 2.5, axis=0), 2).tolist(),
                "p975": np.round(np.percentile(mat, 97.5, axis=0), 2).tolist(),
            }

    return {
        "experiment": "E3A_Hankou_Spatiotemporal_CTM",
        "elapsed_seconds": round(time.perf_counter() - t0, 3),
        "parity_verified": True,
        "parity_checked_runs": checked,
        "max_completed_diff": int(max_comp_diff),
        "max_makespan_diff": float(max_mk_diff),
        "region_order": [r.id for r in regions_sorted],
        "region_tiers": [tier_lookup[r.id] for r in regions_sorted],
        "minute_grid_heatmap": list(range(180)),
        "minute_grid_curves": list(range(181)),
        "heatmaps_seed20261201": heatmaps,
        "cumulative_curves_30seeds": curves_summary,
    }


def run_e3b(e1_mod, frozen_runs: List[Dict], e1_summary: Dict, device: torch.device, n_perm: int = 20000) -> Dict:
    t0 = time.perf_counter()
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU required for E3B")

    scenarios = ["SC-1", "SC-2", "SC-3", "SC-4"]
    pairs = [
        ("GREEDY_DYNAMIC", "STATIC_SHORTEST"),
        ("MPC_V73_STABILITY", "GREEDY_DYNAMIC"),
        ("MPC_V74_COMMITMENT", "MPC_V73_STABILITY"),
        ("MPC_PARETO_GATED", "GREEDY_DYNAMIC"),
        ("MPC_PARETO_GATED", "MPC_V73_STABILITY"),
    ]
    metrics = ["completed_persons", "makespan_min", "max_density_pm2", "route_switches", "queue_person_min"]

    by_key = defaultdict(list)
    for r in frozen_runs:
        by_key[(r["scenario_id"], r["strategy"])].append(r)
    for k in by_key:
        by_key[k].sort(key=lambda x: x["seed"])

    frozen_map = {(t["scenario_id"], t["pair"], t["metric"]): t for t in e1_summary["paired_tests"]}

    gen = torch.Generator(device=device)
    gen.manual_seed(20261213)
    signs = torch.where(torch.rand((n_perm, 30), device=device, generator=gen) < 0.5, 1.0, -1.0)  # (20000, 30)

    torch.cuda.synchronize()
    t_gpu0 = time.perf_counter()

    results = []
    for sc_id in scenarios:
        for a, b in pairs:
            rows_a = by_key[(sc_id, a)]
            rows_b = by_key[(sc_id, b)]
            for m in metrics:
                diffs = torch.tensor([float(ra[m]) - float(rb[m]) for ra, rb in zip(rows_a, rows_b)],
                                     dtype=torch.float64, device=device)
                obs_mean = float(diffs.mean().item())
                if torch.all(torch.abs(diffs) < 1e-12).item():
                    p_raw_20k = 1.0
                else:
                    perm_means = (signs.to(torch.float64) @ diffs) / 30.0
                    ge = int(torch.sum(torch.abs(perm_means) >= abs(obs_mean) - 1e-12).item())
                    p_raw_20k = (ge + 1.0) / (n_perm + 1.0)

                fr = frozen_map[(sc_id, f"{a} - {b}", m)]
                results.append({
                    "scenario_id": sc_id,
                    "pair": f"{a} - {b}",
                    "metric": m,
                    "diff_mean": round(obs_mean, 4),
                    "p_raw_2k": fr["p_raw"],
                    "p_holm_2k": fr["p_holm"],
                    "rejected_2k": fr["p_holm"] <= 0.05,
                    "p_raw_20k": round(p_raw_20k, 6),
                })

    torch.cuda.synchronize()
    gpu_ms = (time.perf_counter() - t_gpu0) * 1000.0

    p_adj_20k = e1_mod.holm_adjust([r["p_raw_20k"] for r in results])
    agreements = 0
    for r, pa in zip(results, p_adj_20k):
        r["p_holm_20k"] = round(pa, 6)
        r["rejected_20k"] = (r["p_holm_20k"] <= 0.05)
        if r["rejected_20k"] == r["rejected_2k"]:
            agreements += 1

    return {
        "experiment": "E3B_L4_GPU_20k_Permutation_Audit",
        "device": torch.cuda.get_device_name(device),
        "n_permutations": n_perm,
        "holm_family_size": len(results),
        "gpu_compute_ms": round(gpu_ms, 3),
        "elapsed_seconds": round(time.perf_counter() - t0, 3),
        "decision_agreement_count": agreements,
        "decision_agreement_rate": round(agreements / len(results), 6),
        "paired_tests": results,
    }


def run_e3c(res_data: Dict, base_data: Dict, device: torch.device) -> Dict:
    t0 = time.perf_counter()
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU required for E3C")

    pools = {"50-100": [], "100-200": [], "200-500": [], "500+": [], "all": []}
    for row in res_data["per_image"]:
        gt = float(row["ground_truth"])
        pred = float(row["predicted"])
        if gt <= 0:
            continue
        re = (pred - gt) / gt
        pools["all"].append(re)
        if gt < 100:
            pools["50-100"].append(re)
        elif gt < 200:
            pools["100-200"].append(re)
        elif gt < 500:
            pools["200-500"].append(re)
        else:
            pools["500+"].append(re)

    # Pad 4 empirical residual pools into uniform GPU tensor for vectorized indexing
    bin_names = ["50-100", "100-200", "200-500", "500+"]
    bin_lists = [pools[b] or pools["all"] for b in bin_names]
    bin_lens = torch.tensor([len(b) for b in bin_lists], dtype=torch.int64, device=device)
    max_len = int(bin_lens.max().item())
    pool_mat = torch.zeros((4, max_len), dtype=torch.float32, device=device)
    for bi, bl in enumerate(bin_lists):
        pool_mat[bi, :len(bl)] = torch.tensor(bl, dtype=torch.float32, device=device)

    areas = torch.tensor([float(r["area_m2"]) for r in base_data["regions"]], dtype=torch.float32, device=device)  # (44,)

    tau_grid = [round(0.35 + 0.025 * i, 4) for i in range(25)]   # 0.350 .. 0.950 (hits 0.40, 0.50, 0.60, 0.70, 0.80, 0.90)
    pfault_grid = [round(0.02 * i, 4) for i in range(25)]          # 0.000 .. 0.480 (hits 0.28)
    n_mc = 100
    n_zones = len(areas)  # 44
    n_ticks = 40
    samples_per_cell = n_mc * n_zones * n_ticks  # 176,000

    gen = torch.Generator(device=device)
    gen.manual_seed(20261213)

    surface_rows = []
    baseline_by_pfault = {}
    torch.cuda.synchronize()
    t_gpu0 = time.perf_counter()

    # For each p_fault row, generate shared 176,000 realizations and evaluate all 25 tau_c thresholds on GPU
    areas_vec = areas.view(1, n_zones, 1).expand(n_mc, n_zones, n_ticks).reshape(-1)  # (176000,)

    for pf in pfault_grid:
        # Generate true densities and ground-truth camera tile counts (identical distribution to E2)
        u_surge = torch.rand(samples_per_cell, device=device, generator=gen)
        u_rho1 = torch.rand(samples_per_cell, device=device, generator=gen)
        u_rho2 = torch.rand(samples_per_cell, device=device, generator=gen)
        rho_true = torch.where(
            u_surge < 0.78,
            0.35 + (1.85 - 0.35) * u_rho1,
            1.85 + (2.55 - 1.85) * u_rho2,
        )
        gt_cnt = torch.clamp(torch.round(rho_true * areas_vec * 0.08), min=50.0)

        bin_idx = torch.where(gt_cnt < 100.0, 0, torch.where(gt_cnt < 200.0, 1, torch.where(gt_cnt < 500.0, 2, 3)))
        lens = bin_lens[bin_idx]

        idx1 = torch.floor(torch.rand(samples_per_cell, device=device, generator=gen) * lens).to(torch.int64)
        idx2 = torch.floor(torch.rand(samples_per_cell, device=device, generator=gen) * lens).to(torch.int64)
        idx3 = torch.floor(torch.rand(samples_per_cell, device=device, generator=gen) * lens).to(torch.int64)
        e1 = pool_mat[bin_idx, idx1]
        e2 = pool_mat[bin_idx, idx2]
        e3 = pool_mat[bin_idx, idx3]

        is_deg = torch.rand(samples_per_cell, device=device, generator=gen) < pf
        conf = torch.where(
            is_deg,
            0.25 + (0.72 - 0.25) * torch.rand(samples_per_cell, device=device, generator=gen),
            0.68 + (0.96 - 0.68) * torch.rand(samples_per_cell, device=device, generator=gen),
        )
        age_s = torch.where(
            is_deg,
            20.0 + (140.0 - 20.0) * torch.rand(samples_per_cell, device=device, generator=gen),
            5.0 + (45.0 - 5.0) * torch.rand(samples_per_cell, device=device, generator=gen),
        )
        has_conflict = is_deg & (torch.rand(samples_per_cell, device=device, generator=gen) < 0.45)
        shift_dir = torch.where(torch.rand(samples_per_cell, device=device, generator=gen) < 0.5, -0.65, 0.75)
        e3 = torch.where(has_conflict, e3 + shift_dir, e3)

        c1 = torch.clamp(gt_cnt * (1.0 + e1), min=0.0)
        c2 = torch.clamp(gt_cnt * (1.0 + e2), min=0.0)
        c3 = torch.clamp(gt_cnt * (1.0 + e3), min=0.0)

        c_stack = torch.stack([c1, c2, c3], dim=1)
        med = torch.median(c_stack, dim=1).values
        spread = (torch.max(c_stack, dim=1).values - torch.min(c_stack, dim=1).values) / torch.clamp(med, min=1.0)

        true_los_f = rho_true >= 2.17
        est_rho_single = rho_true * (c1 / torch.clamp(gt_cnt, min=1.0))
        est_rho_med = rho_true * (med / torch.clamp(gt_cnt, min=1.0))
        unsafe_single = float((true_los_f & (est_rho_single < 1.65)).float().mean().item())
        unsafe_med = float((true_los_f & (est_rho_med < 1.65)).float().mean().item())
        baseline_by_pfault[f"{pf:.2f}"] = {
            "single_unsafe_rate": round(unsafe_single, 6),
            "median_unsafe_rate": round(unsafe_med, 6),
        }

        hard_gate = has_conflict | (spread > 0.50) | (age_s > 90.0)
        unsafe_med_mask = true_los_f & (est_rho_med < 1.65)
        abs_rel_med = torch.abs(med - gt_cnt) / torch.clamp(gt_cnt, min=1.0)

        for tau in tau_grid:
            pub = (~hard_gate) & (conf >= tau)
            pub_count = int(pub.sum().item())
            unsafe_cnt = int((pub & unsafe_med_mask).sum().item())
            avail = pub_count / float(samples_per_cell)
            unsafe_tot = unsafe_cnt / float(samples_per_cell)
            unsafe_cond = (unsafe_cnt / float(pub_count)) if pub_count > 0 else 0.0
            mae_pub = float(abs_rel_med[pub].mean().item()) if pub_count > 0 else None
            surface_rows.append({
                "tau_c": tau,
                "p_fault": pf,
                "samples": samples_per_cell,
                "published": pub_count,
                "availability": round(avail, 6),
                "degraded_rate": round(1.0 - avail, 6),
                "unsafe_total_count": unsafe_cnt,
                "unsafe_total_rate": round(unsafe_tot, 6),
                "unsafe_cond_rate": round(unsafe_cond, 6),
                "mean_abs_rel_err_pub": round(mae_pub, 6) if mae_pub is not None else None,
            })

    torch.cuda.synchronize()
    gpu_s = time.perf_counter() - t_gpu0

    return {
        "experiment": "E3C_L4_GPU_Perception_Phase_Surface",
        "device": torch.cuda.get_device_name(device),
        "n_source_images": len(res_data["per_image"]),
        "grid_shape": [len(pfault_grid), len(tau_grid)],
        "tau_grid": tau_grid,
        "pfault_grid": pfault_grid,
        "samples_per_cell": samples_per_cell,
        "total_zone_tick_samples": samples_per_cell * len(tau_grid) * len(pfault_grid),
        "gpu_compute_seconds": round(gpu_s, 3),
        "elapsed_seconds": round(time.perf_counter() - t0, 3),
        "baselines_by_pfault": baseline_by_pfault,
        "surface": surface_rows,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--in-dir", default="/content/l4_inputs")
    parser.add_argument("--out-dir", default="/content/l4_out")
    args, _ = parser.parse_known_args()

    in_dir = Path(args.in_dir)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    paths = {
        "base_scenario": in_dir / "hankou-marshland-v752-base.json",
        "stress_scenario": in_dir / "hankou-v752-stress.json",
        "e1_script": in_dir / "run_colab_e1_hankou_ctm.py",
        "e1_runs": in_dir / "e1_runs.jsonl",
        "e1_summary": in_dir / "e1_summary.json",
        "real_data_results": in_dir / "RESULTS.json",
    }

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU NOT AVAILABLE. Refusing silent CPU fallback.")
    device = torch.device("cuda:0")

    meta = capture_metadata(paths, device)
    print(f"[L4 PROVENANCE] GPU={meta['gpu']['device_name']} | nvidia-smi={meta['gpu']['nvidia_smi']} | CUDA={meta['gpu']['torch_cuda_version']}")

    base_data = json.loads(paths["base_scenario"].read_text(encoding="utf-8"))
    stress_data = json.loads(paths["stress_scenario"].read_text(encoding="utf-8"))
    e1_summary = json.loads(paths["e1_summary"].read_text(encoding="utf-8"))
    res_data = json.loads(paths["real_data_results"].read_text(encoding="utf-8"))
    frozen_runs = [json.loads(line) for line in paths["e1_runs"].read_text(encoding="utf-8").splitlines() if line.strip()]
    e1_mod = load_e1_module(paths["e1_script"])

    e3a = run_e3a(e1_mod, base_data, stress_data, frozen_runs)
    print(f"[E3A] parity={e3a['parity_verified']} ({e3a['parity_checked_runs']} runs, diff={e3a['max_completed_diff']}) in {e3a['elapsed_seconds']}s")

    e3b = run_e3b(e1_mod, frozen_runs, e1_summary, device, n_perm=20000)
    print(f"[E3B] 20k perms on {e3b['device']} in {e3b['gpu_compute_ms']} ms | agreement={e3b['decision_agreement_count']}/{e3b['holm_family_size']}")

    e3c = run_e3c(res_data, base_data, device)
    print(f"[E3C] {e3c['total_zone_tick_samples']:,} samples on {e3c['device']} in {e3c['gpu_compute_seconds']}s")

    (out_dir / "RUN_METADATA.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    (out_dir / "e3a_spatiotemporal_ctm.json").write_text(json.dumps(e3a), encoding="utf-8")
    (out_dir / "e3b_gpu_permutation_audit.json").write_text(json.dumps(e3b, indent=2), encoding="utf-8")
    (out_dir / "e3c_l4_perception_surface.json").write_text(json.dumps(e3c), encoding="utf-8")
    print("[DONE] All L4 E3 artifacts written cleanly.")


if __name__ == "__main__":
    main()
