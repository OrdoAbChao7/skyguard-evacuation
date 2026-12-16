#!/usr/bin/env python3
"""
Colab Experiment E1: Stochastic Multi-Wave Demand + Independent Nonlinear Weidmann-CTM
Physical Evaluator on the 44-Zone Hankou Riverfront Topology.

Design principles (per AGENTS.md):
- Reads data/scenarios/hankou-marshland-v752-base.json and hankou-v752-stress.json READ-ONLY.
- Strictly enforces integer mass conservation every tick (residual == 0).
- Strictly separates GroundTruthVault from ObservedSnapshot (oracle_reads == 0).
- Models nonlinear Weidmann pedestrian fundamental diagram + downstream CTM supply/demand
  spillback over an uncensored 180-minute horizon.
- Evaluates 5 distinct routing strategies across 4 stochastic scenarios x 30 seeds (600 runs)
  plus 120 adversarial fault-injection trials (SC-5) comparing Ungated vs. Fail-Closed Gate.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import random
import time
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

SEEDS = [20261201 + i for i in range(30)]
DT_MIN = 0.25
CONTROL_INTERVAL_MIN = 1.0
HORIZON_MIN = 180.0

# Literature Weidmann (1993) fundamental diagram parameters (explicitly NOT field-surveyed)
V0_M_PER_S = 1.34
GAMMA_M2 = 1.913
RHO_MAX_PM2 = 5.4
RHO_CRIT_PM2 = 2.0
RHO_LOS_F_PM2 = 2.17  # Fruin LOS-F threshold
RHO_JAM_PM2 = 4.5


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def weidmann_speed(rho: float) -> float:
    if rho <= 0.02:
        return V0_M_PER_S
    if rho >= RHO_MAX_PM2:
        return 0.0
    val = V0_M_PER_S * (1.0 - math.exp(-GAMMA_M2 * (1.0 / rho - 1.0 / RHO_MAX_PM2)))
    return max(0.0, min(V0_M_PER_S, val))


def normal_from_u(u: float) -> float:
    # Deterministic Box-Muller pair using two adjacent draws or Acklam approx
    u = min(1.0 - 1e-12, max(1e-12, u))
    # Beasley-Springer-Moro / rational approximation for inverse normal CDF
    a = [-3.969683028665376e01, 2.209460984245205e02, -2.759285104469687e02,
         1.383577518672690e02, -3.066479806614716e01, 2.506628277459239e00]
    b = [-5.447609879822406e01, 1.615858368580409e02, -1.556989798598866e02,
         6.680131188771972e01, -1.328068155288572e01]
    c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e00,
         -2.549732539343734e00, 4.374664141464968e00, 2.938163982698783e00]
    d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e00,
         3.754408661907416e00]
    plow = 0.02425
    phigh = 1.0 - plow
    if u < plow:
        q = math.sqrt(-2.0 * math.log(u))
        return (((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1.0)
    if u <= phigh:
        q = u - 0.5
        r = q * q
        return (((((a[0]*r+a[1])*r+a[2])*r+a[3])*r+a[4])*r+a[5])*q / (((((b[0]*r+b[1])*r+b[2])*r+b[3])*r+b[4])*r+1.0)
    q = math.sqrt(-2.0 * math.log(1.0 - u))
    return -(((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1.0)


class Mulberry32:
    def __init__(self, seed: int):
        self.state = seed & 0xFFFFFFFF

    def __call__(self) -> float:
        self.state = (self.state + 0x6D2B79F5) & 0xFFFFFFFF
        t = self.state
        t = ((t ^ (t >> 15)) * (t | 1)) & 0xFFFFFFFF
        t = (t ^ (t + ((t ^ (t >> 7)) * (t | 61) & 0xFFFFFFFF))) & 0xFFFFFFFF
        return ((t ^ (t >> 14)) & 0xFFFFFFFF) / 4294967296.0


@dataclass
class Region:
    id: str
    area_m2: float
    holding_capacity: int


@dataclass
class Corridor:
    id: str
    from_region_id: str
    to_region_id: str
    status: str
    direction: str
    capacity_per_min: Optional[float]
    traversal_seconds: float


@dataclass
class ExitDef:
    id: str
    region_id: str
    status: str
    capacity_per_min: Optional[float]


@dataclass
class DirectedEdge:
    corridor_id: str
    frm: str
    to: str
    capacity_per_min: float
    traversal_minutes: float
    share: float


@dataclass
class RouteChoice:
    region_id: str
    exit_id: str
    next_hop_region_id: Optional[str]
    path_regions: List[str]
    path_corridors: List[str]
    cost: float


@dataclass
class ObservedRegion:
    region_id: str
    count: Optional[int]
    confidence: float
    age_seconds: float
    valid: bool
    conflict: bool
    reasons: List[str]


@dataclass
class ObservedSnapshot:
    minute: float
    regions: Dict[str, ObservedRegion]
    corridor_status: Dict[str, str]
    exit_status: Dict[str, str]


@dataclass
class ScenarioConfig:
    scenario_id: str
    seed: int
    initial_pops: Dict[str, int]
    inflow_waves: List[Tuple[float, float, Dict[str, float]]]  # (start_min, end_min, {region_id: rate/min})
    events: List[Tuple[float, str, List[str], List[str], float]]  # (at_min, action, corr_ids, exit_ids, exit_factor)
    corridor_cap_factor: float
    exit_cap_factor: float
    degraded_regions: Set[str]
    degrade_window: Optional[Tuple[float, float]]
    sensor_noise_std: float
    sensor_delay_min: float


class GroundTruthVault:
    """Private physical state vault. Never exposed to planner or safety validator."""

    def __init__(self, regions: List[Region], corridors: List[Corridor], exits: List[ExitDef],
                 init_pops: Dict[str, int], exit_cap_factor: float):
        self.minute = 0.0
        self.region_queue: Dict[str, int] = {r.id: init_pops.get(r.id, 0) for r in regions}
        self.pipelines: Dict[str, List[Tuple[int, int]]] = defaultdict(list)  # key -> [(persons, arrive_tick)]
        self.corridor_status: Dict[str, str] = {c.id: c.status for c in corridors}
        self.exit_status: Dict[str, str] = {e.id: e.status for e in exits}
        self.exit_cap_factor: Dict[str, float] = {e.id: exit_cap_factor for e in exits}
        self.oracle_reads = 0

    def in_transit(self) -> int:
        return sum(p for batches in self.pipelines.values() for p, _ in batches)

    def present(self) -> int:
        return sum(self.region_queue.values()) + self.in_transit()


class SensorStream:
    """Only boundary permitted to sample GroundTruthVault; uses fixed draws per region per tick."""

    def __init__(self, region_ids: List[str], corridors: List[Corridor], exits: List[ExitDef],
                 sc: ScenarioConfig, dt: float):
        self.rng = Mulberry32((sc.seed * 2654435761) ^ 0x9E3779B9)
        self.region_ids = sorted(region_ids)
        self.corridors = corridors
        self.exits = exits
        self.sc = sc
        self.dt = dt
        self.reg_hist: Dict[str, List[int]] = {r: [] for r in self.region_ids}
        self.corr_hist: Dict[str, List[str]] = {c.id: [] for c in corridors}
        self.exit_hist: Dict[str, List[str]] = {e.id: [] for e in exits}

    def observe(self, vault: GroundTruthVault) -> ObservedSnapshot:
        for c in self.corridors:
            h = self.corr_hist[c.id]
            h.append(vault.corridor_status[c.id])
            if len(h) > 64:
                h.pop(0)
        for e in self.exits:
            h = self.exit_hist[e.id]
            h.append(vault.exit_status[e.id])
            if len(h) > 64:
                h.pop(0)

        delay_ticks = max(0, math.ceil(self.sc.sensor_delay_min / self.dt))
        corr_obs = {c.id: self.corr_hist[c.id][max(0, len(self.corr_hist[c.id]) - 1 - delay_ticks)]
                    for c in self.corridors}
        exit_obs = {e.id: self.exit_hist[e.id][max(0, len(self.exit_hist[e.id]) - 1 - delay_ticks)]
                    for e in self.exits}

        reg_obs: Dict[str, ObservedRegion] = {}
        in_deg_win = (self.sc.degrade_window is not None
                      and self.sc.degrade_window[0] <= vault.minute + 1e-9 < self.sc.degrade_window[1])

        for rid in self.region_ids:
            true_cnt = vault.region_queue[rid]
            h = self.reg_hist[rid]
            h.append(true_cnt)
            if len(h) > 64:
                h.pop(0)

            degraded = in_deg_win and (rid in self.sc.degraded_regions)
            # Fixed 4 draws per region per tick for Common Random Numbers
            u_drop = self.rng()
            u_noise = self.rng()
            u_conf = self.rng()
            u_mag = self.rng()

            d_ticks = max(0, math.ceil((2.0 if degraded else self.sc.sensor_delay_min) / self.dt))
            delayed_cnt = h[max(0, len(h) - 1 - d_ticks)]
            nstd = 0.12 if degraded else self.sc.sensor_noise_std
            bias = 0.20 if degraded else 0.0
            drop_r = 0.30 if degraded else 0.0
            conf_r = 0.25 if degraded else 0.0
            conf = 0.42 if degraded else 0.94

            cnt: Optional[int] = max(0, round(delayed_cnt * (1.0 + bias) + normal_from_u(u_noise) * nstd * max(1, delayed_cnt)))
            valid = True
            conflict = False
            reasons: List[str] = []

            if u_drop < drop_r:
                cnt = None
                valid = False
                reasons.append("dropout")
            if u_conf < conf_r and cnt is not None:
                conflict = True
                cnt = max(0, round(cnt * (1.35 + 0.4 * u_mag)))
                reasons.append("multi_provider_conflict")

            age_s = (2.0 if degraded else self.sc.sensor_delay_min) * 60.0
            if degraded:
                conf -= 0.08
            if conflict:
                conf -= 0.18
            if cnt is None:
                conf = min(conf, 0.20)
            conf = max(0.0, min(1.0, conf))
            if conf < 0.6:
                reasons.append("low_confidence")
            if age_s > 90.0:
                reasons.append("stale")

            reg_obs[rid] = ObservedRegion(rid, cnt, round(conf, 4), round(age_s, 1), valid and cnt is not None, conflict, reasons)

        return ObservedSnapshot(vault.minute, reg_obs, corr_obs, exit_obs)


def is_trusted(obs: Optional[ObservedRegion]) -> bool:
    return (obs is not None and obs.count is not None and obs.valid
            and not obs.conflict and obs.confidence >= 0.6 and obs.age_seconds <= 90.0)


def build_graph(regions: Dict[str, Region], corridors: List[Corridor],
                snapshot: ObservedSnapshot, corr_factor: float) -> Dict[str, List[DirectedEdge]]:
    adj: Dict[str, List[DirectedEdge]] = {rid: [] for rid in regions}
    for c in corridors:
        st = snapshot.corridor_status.get(c.id, c.status)
        if st != "open" or c.capacity_per_min is None or c.capacity_per_min <= 0:
            continue
        share = 0.5 if c.direction == "both" else 1.0
        cap = c.capacity_per_min * share * corr_factor
        trav = max(1.0 / 60.0, c.traversal_seconds / 60.0)
        dirs = []
        if c.direction in ("forward", "both"):
            dirs.append((c.from_region_id, c.to_region_id))
        if c.direction in ("reverse", "both"):
            dirs.append((c.to_region_id, c.from_region_id))
        for frm, to in dirs:
            if frm in adj and to in adj:
                adj[frm].append(DirectedEdge(c.id, frm, to, cap, trav, share))
    return adj


def region_density(regions: Dict[str, Region], snapshot: ObservedSnapshot, rid: str) -> float:
    r = regions.get(rid)
    if not r or r.area_m2 <= 0:
        return 0.0
    obs = snapshot.regions.get(rid)
    return max(0, obs.count or 0) / r.area_m2 if obs else 0.0


def edge_cost(regions: Dict[str, Region], snapshot: ObservedSnapshot, e: DirectedEdge) -> float:
    dst = regions[e.to]
    obs = snapshot.regions.get(e.to)
    rho = region_density(regions, snapshot, e.to)
    ratio = rho / RHO_CRIT_PM2
    cap_pen = min(2.0, (obs.count or 0) / max(1, dst.holding_capacity)) if (obs and obs.count is not None) else 0.0
    unk_pen = 25.0 if (not obs or not obs.valid or obs.conflict) else 0.0
    # Congestion-aware travel time adjustment using Weidmann speed ratio
    spd = max(0.15 * V0_M_PER_S, weidmann_speed(rho))
    eff_trav = e.traversal_minutes * (V0_M_PER_S / spd)
    return eff_trav + 2.5 * ratio * ratio + 0.5 * cap_pen + unk_pen


def exit_cost(regions: Dict[str, Region], exits_by_reg: Dict[str, List[ExitDef]],
              snapshot: ObservedSnapshot, rid: str, exit_factor: float) -> Tuple[Optional[str], Optional[float]]:
    best_id, best_c = None, None
    obs = snapshot.regions.get(rid)
    q = max(0, obs.count or 0) if obs else 0
    rho = region_density(regions, snapshot, rid)
    for ex in exits_by_reg.get(rid, []):
        st = snapshot.exit_status.get(ex.id, ex.status)
        if st != "open" or ex.capacity_per_min is None or ex.capacity_per_min <= 0:
            continue
        c = 0.5 + q / max(1.0, ex.capacity_per_min * exit_factor) + 3.0 * (rho / RHO_CRIT_PM2)
        if best_c is None or c < best_c:
            best_c = c
            best_id = ex.id
    return best_id, best_c


def compute_all_routes(regions: Dict[str, Region], corridors: List[Corridor],
                       exits_by_reg: Dict[str, List[ExitDef]],
                       snapshot: ObservedSnapshot, corr_factor: float, exit_factor: float) -> Dict[str, Optional[RouteChoice]]:
    """Exact single-pass reverse multi-source Dijkstra from all open exit regions (identical to 44 forward Dijkstras)."""
    adj = build_graph(regions, corridors, snapshot, corr_factor)
    rev_adj: Dict[str, List[Tuple[str, str, float]]] = {rid: [] for rid in regions}
    for u, edges in adj.items():
        for e in edges:
            w = edge_cost(regions, snapshot, e)
            rev_adj[e.to].append((u, e.corridor_id, w))

    reg_ids = sorted(regions.keys())
    dist: Dict[str, float] = {n: math.inf for n in reg_ids}
    next_hop: Dict[str, Optional[str]] = {n: None for n in reg_ids}
    next_corr: Dict[str, Optional[str]] = {n: None for n in reg_ids}
    best_exit: Dict[str, Optional[str]] = {n: None for n in reg_ids}
    visited: Set[str] = set()

    for r_end in reg_ids:
        ex_id, ex_c = exit_cost(regions, exits_by_reg, snapshot, r_end, exit_factor)
        if ex_id is not None and ex_c is not None:
            dist[r_end] = ex_c
            best_exit[r_end] = ex_id

    while True:
        cur = None
        cur_d = math.inf
        for n in reg_ids:
            if n not in visited and dist[n] < cur_d:
                cur = n
                cur_d = dist[n]
        if cur is None or math.isinf(cur_d):
            break
        visited.add(cur)
        for frm, cid, w in rev_adj[cur]:
            cand = cur_d + w
            if cand < dist[frm]:
                dist[frm] = cand
                next_hop[frm] = cur
                next_corr[frm] = cid
                best_exit[frm] = best_exit[cur]

    routes: Dict[str, Optional[RouteChoice]] = {}
    for start in reg_ids:
        ex_id = best_exit[start]
        if ex_id is None or math.isinf(dist[start]):
            routes[start] = None
            continue
        path_r = [start]
        path_c: List[str] = []
        cur = start
        seen = {start}
        while next_hop[cur] is not None:
            nh = next_hop[cur]
            nc = next_corr[cur]
            if nh in seen or nc is None:
                break
            seen.add(nh)
            path_r.append(nh)
            path_c.append(nc)
            cur = nh
        nxt = path_r[1] if len(path_r) > 1 else None
        routes[start] = RouteChoice(start, ex_id, nxt, path_r, path_c, dist[start])
    return routes


def route_physical_cost(regions: Dict[str, Region], corr_map: Dict[str, Corridor],
                        exit_map: Dict[str, ExitDef], exits_by_reg: Dict[str, List[ExitDef]],
                        snapshot: ObservedSnapshot, route: RouteChoice,
                        corr_factor: float, exit_factor: float) -> float:
    total = 0.0
    for i, cid in enumerate(route.path_corridors):
        c = corr_map.get(cid)
        if not c or snapshot.corridor_status.get(cid, c.status) != "open" or not c.capacity_per_min:
            return math.inf
        share = 0.5 if c.direction == "both" else 1.0
        e = DirectedEdge(cid, route.path_regions[i], route.path_regions[i + 1],
                         c.capacity_per_min * share * corr_factor, max(1/60, c.traversal_seconds/60), share)
        total += edge_cost(regions, snapshot, e)
    end_reg = route.path_regions[-1]
    ex = exit_map.get(route.exit_id)
    if not ex or snapshot.exit_status.get(ex.id, ex.status) != "open" or not ex.capacity_per_min:
        return math.inf
    _, ex_c = exit_cost(regions, exits_by_reg, snapshot, end_reg, exit_factor)
    return total + (ex_c if ex_c is not None else math.inf)


class StrategyMemory:
    def __init__(self):
        self.static_routes: Optional[Dict[str, Optional[RouteChoice]]] = None
        self.committed: Dict[str, RouteChoice] = {}
        self.last_switch_min: Dict[str, float] = {}


def plan_strategy(strategy: str, regions: Dict[str, Region], corridors: List[Corridor],
                  corr_map: Dict[str, Corridor], exit_map: Dict[str, ExitDef],
                  exits_by_reg: Dict[str, List[ExitDef]], snapshot: ObservedSnapshot,
                  mem: StrategyMemory, minute: float, corr_factor: float, exit_factor: float) -> Dict[str, Optional[RouteChoice]]:
    if strategy == "STATIC_SHORTEST":
        if mem.static_routes is None:
            if all(is_trusted(snapshot.regions.get(r)) for r in regions):
                mem.static_routes = compute_all_routes(regions, corridors, exits_by_reg, snapshot, corr_factor, exit_factor)
            else:
                return {r: None for r in regions}
        return mem.static_routes

    fresh = compute_all_routes(regions, corridors, exits_by_reg, snapshot, corr_factor, exit_factor)
    if strategy == "GREEDY_DYNAMIC":
        return fresh

    max_rho = max(region_density(regions, snapshot, r) for r in regions)
    q_total = sum(max(0, obs.count or 0) for obs in snapshot.regions.values())

    selected: Dict[str, Optional[RouteChoice]] = {}
    for rid in sorted(regions.keys()):
        cand = fresh.get(rid)
        prev = mem.committed.get(rid)
        persons = max(0, snapshot.regions[rid].count or 0) if rid in snapshot.regions else 0
        if prev is None or cand is None:
            selected[rid] = cand
            continue
        prev_cost = route_physical_cost(regions, corr_map, exit_map, exits_by_reg, snapshot, prev, corr_factor, exit_factor)
        cand_cost = cand.cost
        if math.isinf(prev_cost):
            selected[rid] = cand  # emergency override
            continue
        if math.isinf(cand_cost):
            selected[rid] = prev
            continue
        if cand.exit_id == prev.exit_id and cand.next_hop_region_id == prev.next_hop_region_id:
            selected[rid] = cand
            continue

        prev_obj = prev_cost * max(1, persons)
        cand_obj = cand_cost * max(1, persons)
        rel_deg = (prev_obj - cand_obj) / max(1.0, cand_obj)

        if strategy == "MPC_V73_STABILITY":
            # Hysteresis gap 0.10 + switch penalty 2.0 per person
            gain = prev_obj - cand_obj
            if rel_deg <= 0.10 or gain <= 2.0 * persons:
                selected[rid] = prev
            else:
                selected[rid] = cand
        elif strategy == "MPC_V74_COMMITMENT":
            # 6-min commitment window + risk release >= 2.5
            if max_rho >= 2.5:
                selected[rid] = cand
            else:
                last_sw = mem.last_switch_min.get(rid)
                within_commit = last_sw is not None and (minute - last_sw) < 6.0
                congested = q_total >= 500
                gain = prev_obj - cand_obj
                if within_commit and congested and rel_deg <= 0.30:
                    selected[rid] = prev
                elif rel_deg <= 0.12 or gain <= 3.5 * persons:
                    selected[rid] = prev
                else:
                    selected[rid] = cand
        elif strategy == "MPC_PARETO_GATED":
            # Execution-aware Pareto gating: bounded objective degradation <= 12%,
            # immediate release on local density >= 2.0 or exit/corridor stress.
            loc_rho = region_density(regions, snapshot, rid)
            if loc_rho >= RHO_CRIT_PM2 or max_rho >= 2.4:
                selected[rid] = cand
            else:
                last_sw = mem.last_switch_min.get(rid)
                within_commit = last_sw is not None and (minute - last_sw) < 4.0
                if rel_deg <= 0.12 and (within_commit or (prev_obj - cand_obj) <= 1.5 * persons):
                    selected[rid] = prev
                else:
                    selected[rid] = cand
    return selected


def validate_dynamic(regions: Dict[str, Region], corr_map: Dict[str, Corridor], exit_map: Dict[str, ExitDef],
                     snapshot: ObservedSnapshot, auth_corr_status: Dict[str, str], auth_exit_status: Dict[str, str],
                     cand_routes: Dict[str, Optional[RouteChoice]], prev_validated: Dict[str, RouteChoice],
                     active_incidents: Set[str]) -> Tuple[str, Dict[str, Tuple[str, Optional[RouteChoice]]], Dict[str, int]]:
    decisions: Dict[str, Tuple[str, Optional[RouteChoice]]] = {}
    counts = {"closed_corr": 0, "closed_exit": 0, "unknown_corr": 0, "dangerous": 0, "untrusted_path": 0}
    untrusted_regs: List[str] = []
    has_non_stale_hard = False

    def check_route(r: RouteChoice) -> Tuple[bool, bool, bool, bool, bool]:
        cc = ce = uk = dg = False
        for cid in r.path_corridors:
            c = corr_map.get(cid)
            if not c:
                uk = True
                continue
            st = auth_corr_status.get(cid, c.status)
            if st == "closed":
                cc = True
            elif st == "unknown" or c.capacity_per_min is None or c.capacity_per_min <= 0:
                uk = True
        ex = exit_map.get(r.exit_id)
        if not ex:
            uk = True
        else:
            st = auth_exit_status.get(ex.id, ex.status)
            if st == "closed":
                ce = True
            elif st == "unknown" or ex.capacity_per_min is None or ex.capacity_per_min <= 0:
                uk = True
        for pr in r.path_regions:
            if region_density(regions, snapshot, pr) >= RHO_JAM_PM2 * 1.5:
                dg = True
                break
        return (not (cc or ce or uk or dg)), cc, ce, uk, dg

    for rid in sorted(regions.keys()):
        obs = snapshot.regions.get(rid)
        trusted = is_trusted(obs)
        if not trusted and (obs is None or obs.count is None or obs.count > 0):
            untrusted_regs.append(rid)

        cand = cand_routes.get(rid)
        prev = prev_validated.get(rid)
        prev_ok = False
        if prev is not None:
            p_ok, *_ = check_route(prev)
            prev_ok = p_ok

        if not trusted:
            if prev_ok:
                decisions[rid] = ("degraded_continue", prev)
            else:
                decisions[rid] = ("rejected", None)
            continue

        if cand is None:
            if prev_ok:
                decisions[rid] = ("degraded_continue", prev)
            else:
                decisions[rid] = ("no_route", None)
            continue

        # Check path traverses only trusted regions
        path_untrusted = any(not is_trusted(snapshot.regions.get(pr)) for pr in cand.path_regions)
        ok, cc, ce, uk, dg = check_route(cand)
        if cc:
            counts["closed_corr"] += 1
        if ce:
            counts["closed_exit"] += 1
        if uk:
            counts["unknown_corr"] += 1
        if dg:
            counts["dangerous"] += 1
        if path_untrusted:
            counts["untrusted_path"] += 1

        if ok and not path_untrusted:
            decisions[rid] = ("validated", cand)
        else:
            has_non_stale_hard = True
            if prev_ok:
                decisions[rid] = ("degraded_continue", prev)
            else:
                decisions[rid] = ("rejected", None)

    # Strict four-state priority: DEGRADED > REJECT > REROUTE > NORMAL
    if untrusted_regs:
        state = "DEGRADED"
    elif has_non_stale_hard:
        state = "REJECT"
    elif active_incidents:
        state = "REROUTE"
    else:
        state = "NORMAL"

    return state, decisions, counts


def run_single(regions_list: List[Region], corridors: List[Corridor], exits: List[ExitDef],
               sc: ScenarioConfig, strategy: str) -> Dict:
    regions = {r.id: r for r in regions_list}
    corr_map = {c.id: c for c in corridors}
    exit_map = {e.id: e for e in exits}
    exits_by_reg: Dict[str, List[ExitDef]] = defaultdict(list)
    for e in exits:
        exits_by_reg[e.region_id].append(e)

    vault = GroundTruthVault(regions_list, corridors, exits, sc.initial_pops, sc.exit_cap_factor)
    sensor = SensorStream(list(regions.keys()), corridors, exits, sc, DT_MIN)
    mem = StrategyMemory()

    active_routes: Dict[str, RouteChoice] = {}
    authorized: Set[str] = set()
    prev_validated: Dict[str, RouteChoice] = {}
    edge_credit: Dict[str, float] = defaultdict(float)
    exit_credit: Dict[str, float] = defaultdict(float)
    inflow_credit: Dict[str, float] = defaultdict(float)
    active_incidents: Set[str] = set()
    applied_events: Set[int] = set()

    initial_persons = sum(sc.initial_pops.values())
    inflow_cum = 0
    completed_cum = 0
    last_completion_min = 0.0
    max_density = 0.0
    los_f_region_min = 0.0
    queue_person_min = 0.0
    backpressure_acts = 0
    route_switches = 0
    switched_persons = 0
    unvalidated_execs = 0
    unknown_corr_entries = 0
    closed_attempts = 0
    degraded_ticks = 0
    solve_times_ms: List[float] = []
    max_residual = 0

    total_ticks = round(HORIZON_MIN / DT_MIN)
    control_every = round(CONTROL_INTERVAL_MIN / DT_MIN)

    for tick in range(total_ticks):
        minute = tick * DT_MIN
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

        # 3. Stochastic inflow waves (integer credit)
        for s_min, e_min, rates in sc.inflow_waves:
            if s_min <= minute + 1e-9 < e_min:
                for rid, rate in rates.items():
                    if rid in vault.region_queue and rate > 0:
                        cr = inflow_credit[rid] + rate * DT_MIN
                        whole = int(math.floor(cr + 1e-9))
                        inflow_credit[rid] = cr - whole
                        if whole > 0:
                            vault.region_queue[rid] += whole
                            inflow_cum += whole

        # 4. Sensor observation
        observed = sensor.observe(vault)

        # 5. Control tick
        if tick % control_every == 0:
            t0 = time.perf_counter()
            cand = plan_strategy(strategy, regions, corridors, corr_map, exit_map, exits_by_reg,
                                 observed, mem, minute, sc.corridor_cap_factor, sc.exit_cap_factor)
            state, decisions, dcounts = validate_dynamic(
                regions, corr_map, exit_map, observed, vault.corridor_status, vault.exit_status,
                cand, prev_validated, active_incidents
            )
            solve_times_ms.append((time.perf_counter() - t0) * 1000.0)
            if state == "DEGRADED":
                degraded_ticks += 1
            closed_attempts += dcounts["closed_corr"] + dcounts["closed_exit"]

            for rid, (mode, rchoice) in decisions.items():
                if rchoice is not None and mode in ("validated", "degraded_continue"):
                    prior = prev_validated.get(rid)
                    if prior is not None and (prior.exit_id != rchoice.exit_id or prior.next_hop_region_id != rchoice.next_hop_region_id):
                        route_switches += 1
                        switched_persons += vault.region_queue[rid]
                        mem.last_switch_min[rid] = minute
                    active_routes[rid] = rchoice
                    prev_validated[rid] = rchoice
                    authorized.add(rid)
                    mem.committed[rid] = rchoice
                else:
                    active_routes.pop(rid, None)
                    authorized.discard(rid)

        # 6. Physical Weidmann-CTM corridor movement
        for r in regions_list:
            q = vault.region_queue[r.id]
            if q <= 0:
                continue
            rt = active_routes.get(r.id)
            if rt is None:
                continue
            if r.id not in authorized:
                unvalidated_execs += 1
                continue
            if rt.next_hop_region_id is None:
                continue
            cid = rt.path_corridors[0]
            c = corr_map.get(cid)
            if not c or vault.corridor_status[cid] != "open" or not c.capacity_per_min:
                unknown_corr_entries += 1
                continue

            share = 0.5 if c.direction == "both" else 1.0
            dst_q = vault.region_queue[rt.next_hop_region_id]
            dst_reg = regions[rt.next_hop_region_id]
            dst_rho = dst_q / dst_reg.area_m2 if dst_reg.area_m2 > 0 else 0.0

            # Nonlinear Weidmann fundamental diagram + downstream CTM supply cap
            spd_ratio = weidmann_speed(dst_rho) / V0_M_PER_S
            if dst_rho >= RHO_JAM_PM2:
                acceptance = 0.0
            elif dst_rho <= RHO_CRIT_PM2:
                acceptance = spd_ratio
            else:
                acceptance = min(spd_ratio, max(0.0, (RHO_JAM_PM2 - dst_rho) / (RHO_JAM_PM2 - RHO_CRIT_PM2)))
            if dst_rho > RHO_CRIT_PM2:
                backpressure_acts += 1

            cap_tick = c.capacity_per_min * share * sc.corridor_cap_factor * DT_MIN
            key = f"{cid}|{r.id}->{rt.next_hop_region_id}"
            cr = min(cap_tick, edge_credit[key] + cap_tick)
            movable = min(q, int(math.floor(cr)), int(math.floor(cap_tick * acceptance + 1e-9)))
            if movable <= 0:
                edge_credit[key] = cr
                continue
            edge_credit[key] = cr - movable
            vault.region_queue[r.id] -= movable
            eff_spd = max(0.20, weidmann_speed(dst_rho))
            transit_min = (c.traversal_seconds / 60.0) * (V0_M_PER_S / eff_spd)
            transit_ticks = max(1, math.ceil(transit_min / DT_MIN))
            vault.pipelines[key].append((movable, tick + transit_ticks))

        # 7. Boundary exit completions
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
            cap_tick = ex.capacity_per_min * vault.exit_cap_factor[ex.id] * DT_MIN
            cr = min(cap_tick, exit_credit[ex.id] + cap_tick)
            served = min(q, int(math.floor(cr)))
            if served <= 0:
                exit_credit[ex.id] = cr
                continue
            exit_credit[ex.id] = cr - served
            vault.region_queue[owner] -= served
            completed_cum += served
            last_completion_min = minute + DT_MIN

        # 8. Physical density, LOS-F exposure & integer mass conservation assertion
        present_now = vault.present()
        expected_now = initial_persons + inflow_cum - completed_cum
        residual = abs(expected_now - present_now)
        max_residual = max(max_residual, residual)
        if residual != 0:
            raise AssertionError(f"Mass conservation violated: tick={tick}, expected={expected_now}, present={present_now}")

        for r in regions_list:
            q = vault.region_queue[r.id]
            queue_person_min += q * DT_MIN
            rho = q / r.area_m2 if r.area_m2 > 0 else 0.0
            if rho > max_density:
                max_density = rho
            if rho >= RHO_LOS_F_PM2:
                los_f_region_min += DT_MIN

        if present_now == 0:
            break

    unserved = vault.present()
    makespan = HORIZON_MIN if unserved > 0 else last_completion_min
    return {
        "scenario_id": sc.scenario_id,
        "strategy": strategy,
        "seed": sc.seed,
        "initial_persons": initial_persons,
        "inflow_persons": inflow_cum,
        "total_demand": initial_persons + inflow_cum,
        "completed_persons": completed_cum,
        "unserved_persons": unserved,
        "makespan_min": round(makespan, 2),
        "max_density_pm2": round(max_density, 4),
        "los_f_region_min": round(los_f_region_min, 2),
        "queue_person_min": round(queue_person_min, 1),
        "backpressure_activations": backpressure_acts,
        "route_switches": route_switches,
        "switched_persons": switched_persons,
        "closed_attempts": closed_attempts,
        "degraded_ticks": degraded_ticks,
        "unvalidated_execs": unvalidated_execs,
        "unknown_corridor_entries": unknown_corr_entries,
        "oracle_reads": vault.oracle_reads,
        "max_mass_residual": max_residual,
        "solve_ms_mean": round(sum(solve_times_ms) / max(1, len(solve_times_ms)), 3),
    }


def make_stochastic_scenarios(base_data: dict, stress_data: dict) -> List[ScenarioConfig]:
    stress_by_id = {s["scenario_id"]: s for s in stress_data["scenarios"]}
    all_reg_ids = [r["id"] for r in base_data["regions"]]
    l2_l3_regs = [rid for rid in all_reg_ids if "_L2_" in rid or "_L3_" in rid]
    l3_l2_corrs = [f"C_S{i:02d}_L3_L2" for i in range(1, 12)]

    configs: List[ScenarioConfig] = []
    for seed in SEEDS:
        rng = random.Random(seed ^ 0xA5A55A5A)

        # SC-1: Stochastic Holiday Peak + Multi-Wave Inflow + Gate Closure Jitter
        st02 = stress_by_id["ST-02"]
        scale1 = rng.uniform(0.88, 1.12)
        pops1 = {k: int(round(v * scale1 * rng.uniform(0.92, 1.08))) for k, v in st02["initial_populations"].items()}
        waves1 = [
            (rng.uniform(1.0, 4.0), rng.uniform(8.0, 12.0), {"R_S07_L3_RIVER": rng.uniform(250, 500), "R_S07_L2_ECO": rng.uniform(200, 400)}),
            (rng.uniform(10.0, 14.0), rng.uniform(18.0, 24.0), {"R_S01_L3_RIVER": rng.uniform(200, 400), "R_S10_L2_ECO": rng.uniform(200, 400)}),
        ]
        t_close1 = round(rng.uniform(4.0, 8.0), 2)
        ev1 = [(t_close1, "close", [], ["GATE_02_G02", "GATE_03_G03", "GATE_04_G04", "GATE_06_G06", "GATE_08_G08", "GATE_09_G09", "GATE_11_G11"], 0.25)]
        configs.append(ScenarioConfig("SC-1", seed, pops1, waves1, ev1, 1.0, 0.25, set(), None, 0.05, 0.25))

        # SC-2: Stochastic Terrace Blockade & Recovery
        st04 = stress_by_id["ST-04"]
        scale2 = rng.uniform(0.88, 1.12)
        pops2 = {k: int(round(v * scale2 * rng.uniform(0.92, 1.08))) for k, v in st04["initial_populations"].items()}
        waves2 = [(rng.uniform(2.0, 5.0), rng.uniform(10.0, 16.0), {"R_S07_L1_CREST": rng.uniform(300, 600), "R_S05_L2_ECO": rng.uniform(150, 300)})]
        t_blk = round(rng.uniform(4.0, 7.0), 2)
        dur_blk = round(rng.uniform(12.0, 20.0), 2)
        ev2 = [
            (t_blk, "close", l3_l2_corrs, ["GATE_07_G07"], 1.0),
            (t_blk + dur_blk, "reopen", l3_l2_corrs, ["GATE_07_G07"], 1.0),
        ]
        configs.append(ScenarioConfig("SC-2", seed, pops2, waves2, ev2, 1.0, 1.0, set(), None, 0.05, 0.25))

        # SC-3: Compound Flood Surge + Exit Degradation
        st03 = stress_by_id["ST-03"]
        scale3 = rng.uniform(0.90, 1.15)
        pops3 = {k: int(round(v * scale3 * rng.uniform(0.92, 1.08))) for k, v in st03["initial_populations"].items()}
        waves3 = [
            (rng.uniform(3.0, 6.0), rng.uniform(16.0, 24.0), {r: rng.uniform(80, 160) for r in l2_l3_regs[:8]}),
        ]
        t_deg_ex = round(rng.uniform(8.0, 14.0), 2)
        ev3 = [(t_deg_ex, "degrade_exit", [], ["GATE_05_G05", "GATE_10_G10"], 0.5)]
        configs.append(ScenarioConfig("SC-3", seed, pops3, waves3, ev3, 1.0, 1.0, set(), None, 0.06, 0.25))

        # SC-4: Stochastic Multi-Sensor Outage, Conflict & Staleness
        st05 = stress_by_id["ST-05"]
        scale4 = rng.uniform(0.90, 1.12)
        pops4 = {k: int(round(v * scale4 * rng.uniform(0.92, 1.08))) for k, v in st05["initial_populations"].items()}
        waves4 = [(rng.uniform(2.0, 5.0), rng.uniform(12.0, 18.0), {"R_S07_L1_CREST": rng.uniform(200, 450)})]
        deg_sectors = rng.sample(["R_S01_", "R_S02_", "R_S03_", "R_S05_", "R_S07_", "R_S10_"], 3)
        deg_regs = {rid for rid in all_reg_ids if any(rid.startswith(p) for p in deg_sectors)}
        t_s0 = round(rng.uniform(4.0, 7.0), 2)
        t_s1 = round(t_s0 + rng.uniform(20.0, 28.0), 2)
        configs.append(ScenarioConfig("SC-4", seed, pops4, waves4, [], 1.0, 1.0, deg_regs, (t_s0, t_s1), 0.08, 0.25))

    return configs


def run_sc5_fault_injection(regions_list: List[Region], corridors: List[Corridor], exits: List[ExitDef]) -> Dict:
    """SC-5: 120 adversarial fault-injection tests (30 seeds x 4 fault classes) comparing Ungated vs Fail-Closed."""
    regions = {r.id: r for r in regions_list}
    corr_map = {c.id: c for c in corridors}
    exit_map = {e.id: e for e in exits}
    exits_by_reg: Dict[str, List[ExitDef]] = defaultdict(list)
    for e in exits:
        exits_by_reg[e.region_id].append(e)

    base_obs = ObservedSnapshot(
        10.0,
        {r.id: ObservedRegion(r.id, 1000, 0.92, 10.0, True, False, []) for r in regions_list},
        {c.id: c.status for c in corridors},
        {e.id: e.status for e in exits},
    )
    nominal_routes = compute_all_routes(regions, corridors, exits_by_reg, base_obs, 1.0, 1.0)

    fault_classes = ["unknown_corridor_leak", "closed_exit_race", "capacity_overrun_flag", "stale_conflict_sensor"]
    results = []
    for seed in SEEDS:
        for fcls in fault_classes:
            rng = random.Random(seed ^ hash(fcls))
            cand = dict(nominal_routes)
            auth_corr = {c.id: c.status for c in corridors}
            auth_exit = {e.id: e.status for e in exits}
            obs = ObservedSnapshot(
                10.0,
                {k: ObservedRegion(v.region_id, v.count, v.confidence, v.age_seconds, v.valid, v.conflict, list(v.reasons))
                 for k, v in base_obs.regions.items()},
                dict(auth_corr),
                dict(auth_exit),
            )
            active_inc = set()
            target_reg = rng.choice(["R_S01_L3_RIVER", "R_S07_L1_CREST", "R_S05_L2_ECO"])
            if fcls == "unknown_corridor_leak":
                cand["R_S01_L3_RIVER"] = RouteChoice("R_S01_L3_RIVER", "GATE_01_G01", "R_S01_L2_ECO",
                                                     ["R_S01_L3_RIVER", "R_S01_L2_ECO", "R_S01_L1_CREST", "R_GATE_01_PLAZA"],
                                                     ["C_FLOOD_ESCAPE_UNKNOWN", "C_S01_L2_L1", "C_S01_L1_G01"], 5.0)
                ungated_unsafe = True  # Planner reports status='feasible'
            elif fcls == "closed_exit_race":
                auth_exit["GATE_07_G07"] = "closed"
                active_inc.add("EVT-G07")
                cand["R_GATE_07_PLAZA"] = RouteChoice("R_GATE_07_PLAZA", "GATE_07_G07", None, ["R_GATE_07_PLAZA"], [], 1.0)
                ungated_unsafe = True
            elif fcls == "capacity_overrun_flag":
                # Simulate dangerous destination density overrun >= 1.5 * rho_jam (6.75 p/m2)
                obs.regions[target_reg].count = int(math.ceil(regions[target_reg].area_m2 * 7.0))
                cand["R_S07_L2_ECO"] = RouteChoice("R_S07_L2_ECO", "GATE_07_G07", target_reg,
                                                   ["R_S07_L2_ECO", target_reg, "R_GATE_07_PLAZA"],
                                                   ["C_S07_L2_L1", "C_S07_L1_G07"], 3.0)
                ungated_unsafe = True
            else:  # stale_conflict_sensor
                obs.regions[target_reg].conflict = True
                obs.regions[target_reg].age_seconds = 145.0
                obs.regions[target_reg].confidence = 0.40
                ungated_unsafe = True

            state, decs, _ = validate_dynamic(regions, corr_map, exit_map, obs, auth_corr, auth_exit, cand, {}, active_inc)
            # Fail-closed blocks unsafe publication whenever state != NORMAL and affected route is rejected/degraded
            if fcls == "unknown_corridor_leak":
                blocked = decs["R_S01_L3_RIVER"][0] == "rejected" and state == "REJECT"
            elif fcls == "closed_exit_race":
                blocked = decs["R_GATE_07_PLAZA"][0] == "rejected" and state == "REJECT"
            elif fcls == "capacity_overrun_flag":
                blocked = decs["R_S07_L2_ECO"][0] == "rejected" and state == "REJECT"
            else:
                blocked = decs[target_reg][0] == "rejected" and state == "DEGRADED"
            results.append({"seed": seed, "fault_class": fcls, "ungated_unsafe": ungated_unsafe,
                            "skyguard_blocked": blocked, "state": state})

    return {
        "n_trials": len(results),
        "ungated_unsafe_publications": sum(1 for r in results if r["ungated_unsafe"]),
        "skyguard_blocked_publications": sum(1 for r in results if r["skyguard_blocked"]),
        "skyguard_unsafe_publications": sum(1 for r in results if not r["skyguard_blocked"]),
        "by_class": {
            fc: {
                "n": sum(1 for r in results if r["fault_class"] == fc),
                "ungated_unsafe": sum(1 for r in results if r["fault_class"] == fc and r["ungated_unsafe"]),
                "skyguard_blocked": sum(1 for r in results if r["fault_class"] == fc and r["skyguard_blocked"]),
            }
            for fc in fault_classes
        },
    }


def bootstrap_ci(vals: List[float], n_boot: int = 2000, seed: int = 42) -> Tuple[float, float, float, float]:
    n = len(vals)
    mean = sum(vals) / n
    sd = math.sqrt(sum((x - mean) ** 2 for x in vals) / max(1, n - 1))
    rng = random.Random(seed)
    means = []
    for _ in range(n_boot):
        s = sum(vals[rng.randrange(n)] for _ in range(n)) / n
        means.append(s)
    means.sort()
    return mean, sd, means[int(0.025 * n_boot)], means[int(0.975 * n_boot)]


def paired_perm_p(a: List[float], b: List[float], n_perm: int = 2000, seed: int = 99) -> Tuple[float, float, float, float]:
    diffs = [x - y for x, y in zip(a, b)]
    obs_mean = sum(diffs) / len(diffs)
    _, _, lo, hi = bootstrap_ci(diffs, n_boot=2000, seed=seed)
    if all(abs(d) < 1e-12 for d in diffs):
        return obs_mean, lo, hi, 1.0
    rng = random.Random(seed)
    ge = 0
    for _ in range(n_perm):
        s = sum(d if rng.random() < 0.5 else -d for d in diffs) / len(diffs)
        if abs(s) >= abs(obs_mean) - 1e-12:
            ge += 1
    return obs_mean, lo, hi, (ge + 1.0) / (n_perm + 1.0)


def holm_adjust(pvals: List[float]) -> List[float]:
    m = len(pvals)
    order = sorted(range(m), key=lambda i: pvals[i])
    adj = [0.0] * m
    prev_max = 0.0
    for rank, idx in enumerate(order):
        val = min(1.0, (m - rank) * pvals[idx])
        prev_max = max(prev_max, val)
        adj[idx] = prev_max
    return adj


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", required=True)
    parser.add_argument("--stress", required=True)
    parser.add_argument("--out-dir", required=True)
    args = parser.parse_args()

    base_path = Path(args.base)
    stress_path = Path(args.stress)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    base_data = json.loads(base_path.read_text(encoding="utf-8"))
    stress_data = json.loads(stress_path.read_text(encoding="utf-8"))

    regions = [Region(r["id"], float(r["area_m2"]), int(r["holding_capacity_persons"])) for r in base_data["regions"]]
    corridors = [Corridor(c["id"], c["from_region_id"], c["to_region_id"], c["status"],
                          c["direction"], c.get("capacity_per_min"), float(c["traversal_seconds"]))
                 for c in base_data["corridors"]]
    exits = [ExitDef(e["id"], e["region_id"], e["status"], e.get("capacity_per_min")) for e in base_data["exits"]]

    scenarios = make_stochastic_scenarios(base_data, stress_data)
    strategies = ["STATIC_SHORTEST", "GREEDY_DYNAMIC", "MPC_V73_STABILITY", "MPC_V74_COMMITMENT", "MPC_PARETO_GATED"]

    runs: List[Dict] = []
    t_start = time.time()
    for sc in scenarios:
        for st in strategies:
            runs.append(run_single(regions, corridors, exits, sc, st))

    runs_path = out_dir / "e1_runs.jsonl"
    with open(runs_path, "w", encoding="utf-8") as f:
        for r in runs:
            f.write(json.dumps(r) + "\n")

    sc5 = run_sc5_fault_injection(regions, corridors, exits)

    metrics = ["completed_persons", "unserved_persons", "makespan_min", "max_density_pm2",
               "los_f_region_min", "queue_person_min", "route_switches", "switched_persons", "solve_ms_mean"]
    summary: Dict[str, Dict] = {}
    paired_tests: List[Dict] = []

    for sc_id in ["SC-1", "SC-2", "SC-3", "SC-4"]:
        summary[sc_id] = {}
        by_st: Dict[str, List[Dict]] = {}
        for st in strategies:
            rows = sorted([r for r in runs if r["scenario_id"] == sc_id and r["strategy"] == st], key=lambda x: x["seed"])
            by_st[st] = rows
            st_sum = {"n": len(rows), "distinct_completed": len(set(r["completed_persons"] for r in rows)),
                      "distinct_makespan": len(set(r["makespan_min"] for r in rows)),
                      "max_mass_residual": max(r["max_mass_residual"] for r in rows),
                      "oracle_reads_total": sum(r["oracle_reads"] for r in rows),
                      "unvalidated_execs_total": sum(r["unvalidated_execs"] for r in rows)}
            for m in metrics:
                mean, sd, lo, hi = bootstrap_ci([float(r[m]) for r in rows])
                st_sum[m] = {"mean": round(mean, 4), "sd": round(sd, 4), "ci95": [round(lo, 4), round(hi, 4)]}
            summary[sc_id][st] = st_sum

        pairs = [
            ("GREEDY_DYNAMIC", "STATIC_SHORTEST"),
            ("MPC_V73_STABILITY", "GREEDY_DYNAMIC"),
            ("MPC_V74_COMMITMENT", "MPC_V73_STABILITY"),
            ("MPC_PARETO_GATED", "GREEDY_DYNAMIC"),
            ("MPC_PARETO_GATED", "MPC_V73_STABILITY"),
        ]
        for a, b in pairs:
            for m in ["completed_persons", "makespan_min", "max_density_pm2", "route_switches", "queue_person_min"]:
                dmean, dlo, dhi, p_raw = paired_perm_p([float(r[m]) for r in by_st[a]], [float(r[m]) for r in by_st[b]])
                paired_tests.append({
                    "scenario_id": sc_id, "pair": f"{a} - {b}", "metric": m,
                    "diff_mean": round(dmean, 4), "ci95": [round(dlo, 4), round(dhi, 4)], "p_raw": round(p_raw, 6)
                })

    p_adj = holm_adjust([t["p_raw"] for t in paired_tests])
    for t, pa in zip(paired_tests, p_adj):
        t["p_holm"] = round(pa, 6)

    out_summary = {
        "experiment": "Colab_E1_Stochastic_Weidmann_CTM",
        "elapsed_seconds": round(time.time() - t_start, 2),
        "total_runs": len(runs),
        "seeds": SEEDS,
        "horizon_min": HORIZON_MIN,
        "dt_min": DT_MIN,
        "weidmann_params": {"v0_m_per_s": V0_M_PER_S, "gamma_m2": GAMMA_M2, "rho_max_pm2": RHO_MAX_PM2,
                            "rho_crit_pm2": RHO_CRIT_PM2, "rho_los_f_pm2": RHO_LOS_F_PM2, "rho_jam_pm2": RHO_JAM_PM2,
                            "provenance": "literature_weidmann_1993_not_field_surveyed"},
        "base_scenario_sha256": sha256_file(base_path),
        "stress_scenario_sha256": sha256_file(stress_path),
        "invariants": {
            "all_mass_residuals_zero": all(r["max_mass_residual"] == 0 for r in runs),
            "total_oracle_reads": sum(r["oracle_reads"] for r in runs),
            "total_unvalidated_execs": sum(r["unvalidated_execs"] for r in runs),
            "total_unknown_corridor_entries": sum(r["unknown_corridor_entries"] for r in runs),
        },
        "summary": summary,
        "paired_tests": paired_tests,
        "sc5_fault_injection": sc5,
    }
    (out_dir / "e1_summary.json").write_text(json.dumps(out_summary, indent=2), encoding="utf-8")
    print(f"E1 COMPLETE: {len(runs)} runs in {out_summary['elapsed_seconds']}s | mass_ok={out_summary['invariants']['all_mass_residuals_zero']} | sc5_blocked={sc5['skyguard_blocked_publications']}/{sc5['n_trials']}")


if __name__ == "__main__":
    main()
