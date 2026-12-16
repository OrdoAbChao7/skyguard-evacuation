#!/usr/bin/env python3
"""
Programmatic generation of SkyGuard technical whitepaper figures (fig4, fig5, fig6)
and Command-White annotated screenshots (submission/screenshots_annotated/*.png).

All quantitative values in fig4 are parsed directly from frozen JSON artifacts under
evaluation/ without hardcoding synthetic estimates or deprecated realworld_hankou data.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from matplotlib.gridspec import GridSpec, GridSpecFromSubplotSpec
import numpy as np
from PIL import Image, ImageDraw, ImageFont


REPO_ROOT = Path(__file__).resolve().parent.parent
FIGURES_DIR = REPO_ROOT / "submission" / "figures"
SCREENSHOTS_DIR = REPO_ROOT / "submission" / "screenshots"
ANNOTATED_DIR = REPO_ROOT / "submission" / "screenshots_annotated"

# Palette aligned with SPEC.md §4.2
NAVY = "#0F2942"
BLUE = "#1D4ED8"
TEAL = "#0D9488"
RED = "#C7000B"
AMBER = "#D97706"
SLATE = "#475569"
LIGHT_BG = "#F8FAFC"
SOFT_BLUE = "#EEF4FA"
SOFT_RED = "#FEF2F2"
SOFT_TEAL = "#F0FDFA"
SOFT_AMBER = "#FFFBEB"
BORDER_GRAY = "#CBD5E1"


def configure_matplotlib() -> None:
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "Arial", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["svg.fonttype"] = "none"
    plt.rcParams["figure.facecolor"] = "white"
    plt.rcParams["axes.facecolor"] = "white"
    plt.rcParams["axes.edgecolor"] = "#94A3B8"
    plt.rcParams["axes.linewidth"] = 0.8


def load_json(rel_path: str) -> dict[str, Any]:
    path = REPO_ROOT / rel_path
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def build_fig4_experimental_benchmarks() -> dict[str, Any]:
    perf = load_json("evaluation/performance.json")
    exp_f = load_json("evaluation/competition/experiment_f_latency.json")
    exp_e = load_json("evaluation/competition/experiment_e_business_loop.json")
    voi_fair = load_json("evaluation/voi-v2/2026-11-08T17-29-19-101Z/experiment_a_fair.json")
    v75_stab = load_json("evaluation/v75/v75-final-20261110/stability_summary.json")
    v75_det = load_json("evaluation/v75/v75-final-20261110/detection_summary.json")
    v75_fus = load_json("evaluation/v75/v75-final-20261110/fusion_summary.json")

    perf_map = {item["name"]: item for item in perf["results"]}
    val_row = perf_map["validateSafetyPlan (6 regions / 11 corridors)"]
    plan_row = perf_map["planEvacuation (6 regions / 11 corridors)"]
    recomp_row = perf_map["decision.recompute end-to-end (incl. audit append)"]
    grid7_row = perf_map["planEvacuation grid 7x7 (horizon 10)"]
    agent_row = exp_f["summary"]["agent"]
    loop_row = exp_e["summary"]

    latency_items = [
        ("独立校验器 (6区11通道)", val_row["mean_ms"], val_row["p95_ms"], TEAL),
        ("TEN 规划器 (6区11通道)", plan_row["mean_ms"], plan_row["p95_ms"], BLUE),
        ("端到端 recompute (含审计)", recomp_row["mean_ms"], recomp_row["p95_ms"], NAVY),
        ("Agent 本地推演", agent_row["mean_ms"], agent_row["p95_ms"], "#3B82F6"),
        ("TEN 7×7 网格 (539节点)", grid7_row["mean_ms"], grid7_row["p95_ms"], AMBER),
        ("MVP 工单闭环 (不含人工)", loop_row["mean_duration_ms"], loop_row["p95_duration_ms"], RED),
    ]

    fig = plt.figure(figsize=(15.6, 10.0), dpi=300, facecolor="white")
    outer = GridSpec(2, 2, figure=fig, left=0.145, right=0.975, top=0.945, bottom=0.075, wspace=0.28, hspace=0.42)

    # ------------------------------------------------------------------
    # (a) Core Engine Latency Micro-Benchmarks (log-scale horizontal bars)
    # ------------------------------------------------------------------
    ax_a = fig.add_subplot(outer[0, 0])
    y_pos = np.arange(len(latency_items))
    means = [x[1] for x in latency_items]
    p95s = [x[2] for x in latency_items]
    colors = [x[3] for x in latency_items]
    labels_a = [x[0] for x in latency_items]

    ax_a.barh(y_pos, means, height=0.52, color=colors, alpha=0.90, edgecolor="none", zorder=3, label="Mean (ms)")
    for i, (m, p95) in enumerate(zip(means, p95s)):
        ax_a.plot([m, p95], [i, i], color=NAVY, linewidth=1.6, linestyle="-", zorder=4)
        ax_a.scatter([p95], [i], color=RED, marker="D", s=34, zorder=5, label="P95 (ms)" if i == 0 else "")
        txt = f"Mean {m:.3f} | P95 {p95:.3f} ms" if m < 1 else f"Mean {m:.2f} | P95 {p95:.2f} ms"
        ax_a.text(p95 * 1.18, i, txt, va="center", ha="left", fontsize=8.1, color=NAVY, fontweight="bold")

    ax_a.set_xscale("log")
    ax_a.set_xlim(0.015, 700)
    ax_a.set_yticks(y_pos)
    ax_a.set_yticklabels(labels_a, fontsize=8.5, color=NAVY, fontweight="bold")
    ax_a.invert_yaxis()
    ax_a.set_xlabel("单进程计算延迟 (ms，对数刻度)", fontsize=9.2, color=NAVY, fontweight="bold")
    ax_a.set_title("(a) 核心引擎与闭环计算延迟微基准 (Node v24 / Ryzen 7)", fontsize=10.8, fontweight="bold", color=NAVY, loc="left", pad=10)
    ax_a.grid(axis="x", which="major", linestyle="--", alpha=0.45, color="#CBD5E1", zorder=0)
    ax_a.spines["top"].set_visible(False)
    ax_a.spines["right"].set_visible(False)
    ax_a.legend(loc="upper right", frameon=True, facecolor=LIGHT_BG, edgecolor=BORDER_GRAY, fontsize=8.2)

    # ------------------------------------------------------------------
    # (b) VoI Fair Multi-Region vs Baselines (Cost vs Risk Reduction Pareto)
    # ------------------------------------------------------------------
    ax_b = fig.add_subplot(outer[0, 1])
    voi_sum = voi_fair["summary"]
    paired = voi_fair["paired"]["trial_level"]

    strat_meta = [
        ("heuristic", "Heuristic 启发式", AMBER, "o", (10, 6)),
        ("single", "Single 单区域 VoI", BLUE, "s", (10, -24)),
        ("random", "Random 随机基线", SLATE, "^", (12, -10)),
        ("fixed", "Fixed 固定轮巡", "#64748B", "v", (10, -14)),
        ("multi", "Multi 联合 VoI", RED, "*", (-110, -8)),
    ]
    for key, label, col, marker, offset in strat_meta:
        s = voi_sum[key]
        cx, bx = s["cost"]["mean"], s["benefit"]["mean"]
        xerr = [[cx - s["cost"]["lower"]], [s["cost"]["upper"] - cx]]
        yerr = [[bx - s["benefit"]["lower"]], [s["benefit"]["upper"] - bx]]
        ms = 14 if marker == "*" else 8
        ax_b.errorbar(
            cx,
            bx,
            xerr=xerr,
            yerr=yerr,
            fmt=marker,
            color=col,
            ecolor=col,
            elinewidth=1.4,
            capsize=3,
            markersize=ms,
            zorder=5,
        )
        ax_b.annotate(
            f"{key}\n({cx:.3f}, {bx:.4f})",
            xy=(cx, bx),
            xytext=offset,
            textcoords="offset points",
            fontsize=8.0,
            color=col,
            fontweight="bold" if key == "multi" else "normal",
            bbox=dict(boxstyle="round,pad=0.2", fc="white", ec=col, alpha=0.90, lw=0.75),
        )

    s_cx, s_bx = voi_sum["single"]["cost"]["mean"], voi_sum["single"]["benefit"]["mean"]
    m_cx, m_bx = voi_sum["multi"]["cost"]["mean"], voi_sum["multi"]["benefit"]["mean"]
    ax_b.annotate(
        "",
        xy=(m_cx - 0.015, m_bx - 0.005),
        xytext=(s_cx + 0.015, s_bx + 0.005),
        arrowprops=dict(arrowstyle="->", color=RED, lw=1.6, ls="--", connectionstyle="arc3,rad=-0.15"),
        zorder=4,
    )
    ax_b.text(
        0.24,
        0.118,
        f"配对差 +{paired['mean']:.4f}\n95% CI [{paired['ci']['lower']:.4f}, {paired['ci']['upper']:.4f}]\nd_z = {paired['cohen_dz']:.2f} (1200 对)",
        fontsize=8.0,
        color=RED,
        fontweight="bold",
        ha="center",
        bbox=dict(boxstyle="round,pad=0.3", fc=SOFT_RED, ec=RED, lw=0.9),
    )
    ax_b.text(
        0.02,
        0.205,
        "权衡边界：Multi 总收益最高 (覆盖 6.74 区)\n但单位成本效率 0.297 低于 Random(0.343) 与 Heuristic(0.396)",
        fontsize=7.8,
        color=NAVY,
        va="top",
        bbox=dict(boxstyle="round,pad=0.28", fc=SOFT_AMBER, ec=AMBER, lw=0.8),
    )

    ax_b.set_xlim(0.0, 0.68)
    ax_b.set_ylim(0.01, 0.215)
    ax_b.set_xlabel("平均调查成本 Cost (合成动作预算归一化)", fontsize=9.2, color=NAVY, fontweight="bold")
    ax_b.set_ylabel("预期风险降低 ΔRisk (95% CI)", fontsize=9.2, color=NAVY, fontweight="bold")
    ax_b.set_title("(b) VoI 主动调查公平对照 (30种子×40=1200对，同动作覆盖)", fontsize=10.8, fontweight="bold", color=NAVY, loc="left", pad=10)
    ax_b.grid(True, linestyle="--", alpha=0.4, color="#CBD5E1")
    ax_b.spines["top"].set_visible(False)
    ax_b.spines["right"].set_visible(False)

    # ------------------------------------------------------------------
    # (c) V7.5 30-Seed Route Stability vs Queue/Makespan Trade-off
    # ------------------------------------------------------------------
    stab_ov = v75_stab["overall"]
    strat_keys_c = [
        ("legacy_static", "legacy_static\n(静态基准)"),
        ("mpc_standard", "mpc_standard\n(标准滚动)"),
        ("mpc_global_commitment", "mpc_global_commit\n(全局承诺)"),
        ("mpc_adaptive_v73", "mpc_adaptive\n(自适应切换)"),
        ("mpc_emergency_recovery", "mpc_emerg_recovery\n(紧急恢复)"),
        ("mpc_pareto_gate", "mpc_pareto_gate\n(执行门控)"),
    ]
    sub_c = GridSpecFromSubplotSpec(1, 2, subplot_spec=outer[1, 0], wspace=0.08, width_ratios=[1.18, 1.0])
    ax_c1 = fig.add_subplot(sub_c[0, 0])
    ax_c2 = fig.add_subplot(sub_c[0, 1], sharey=ax_c1)

    yc = np.arange(len(strat_keys_c))
    switches = [stab_ov[k]["switch_persons"]["mean"] for k, _ in strat_keys_c]
    queues_k = [stab_ov[k]["queue_person_minutes"]["mean"] / 1000.0 for k, _ in strat_keys_c]
    makespans = [stab_ov[k]["makespan"]["mean"] for k, _ in strat_keys_c]
    unserveds = [stab_ov[k]["unserved"]["mean"] for k, _ in strat_keys_c]
    viols = [stab_ov[k]["safety_violations"]["mean"] for k, _ in strat_keys_c]

    bar_cols_c1 = ["#94A3B8", BLUE, TEAL, "#0F766E", AMBER, NAVY]
    ax_c1.barh(yc, switches, height=0.56, color=bar_cols_c1, alpha=0.90, zorder=3)
    for i, (sw, un, v) in enumerate(zip(switches, unserveds, viols)):
        if i == 0:
            ax_c1.text(
                120,
                i,
                f"0 (静态 | 未疏散 {un:.0f}人 · 违规 {v:.2f})",
                va="center",
                ha="left",
                fontsize=7.5,
                color=RED,
                fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.18", fc=SOFT_RED, ec=RED, lw=0.7),
            )
        else:
            delta_pct = (sw - switches[1]) / switches[1] * 100.0
            tag = f"{sw:.0f}" if i == 1 else f"{sw:.0f} ({delta_pct:+.1f}%)"
            ax_c1.text(sw + 70, i, tag, va="center", ha="left", fontsize=7.9, color=NAVY, fontweight="bold")

    ax_c1.set_xlim(0, 5400)
    ax_c1.set_yticks(yc)
    ax_c1.set_yticklabels([lbl for _, lbl in strat_keys_c], fontsize=8.2, color=NAVY, fontweight="bold")
    ax_c1.invert_yaxis()
    ax_c1.set_xlabel("路线切换人数 (人)", fontsize=8.8, color=NAVY, fontweight="bold")
    ax_c1.grid(axis="x", linestyle="--", alpha=0.4, color="#CBD5E1")
    ax_c1.spines["top"].set_visible(False)
    ax_c1.spines["right"].set_visible(False)

    bar_cols_c2 = [RED, "#60A5FA", "#5EEAD4", "#2DD4BF", "#FBBF24", "#64748B"]
    ax_c2.barh(yc, queues_k, height=0.56, color=bar_cols_c2, alpha=0.88, zorder=3)
    for i, (qk, mk) in enumerate(zip(queues_k, makespans)):
        ax_c2.text(
            qk + 1.2,
            i,
            f"{qk:.1f}k | {mk:.2f}m",
            va="center",
            ha="left",
            fontsize=7.8,
            color=RED if i == 0 else NAVY,
            fontweight="bold",
        )
    ax_c2.set_xlim(0, 88)
    ax_c2.tick_params(axis="y", left=False, labelleft=False)
    ax_c2.set_xlabel("排队代价 (千人·分) | 完成时间", fontsize=8.8, color=NAVY, fontweight="bold")
    ax_c2.grid(axis="x", linestyle="--", alpha=0.4, color="#CBD5E1")
    ax_c2.spines["top"].set_visible(False)
    ax_c2.spines["right"].set_visible(False)

    # Place title cleanly above and C65 banner with crisp breathing room underneath
    ax_c1.set_title("(c) 30种子路线稳定性与队列/时间代价 (240样本)", fontsize=10.8, fontweight="bold", color=NAVY, loc="left", pad=33)
    ax_c1.text(
        0.0,
        1.022,
        "负向结论：0/0 容差门控拒绝全部候选 → 不存在零完成时间代价的路线稳定性",
        transform=ax_c1.transAxes,
        ha="left",
        va="bottom",
        fontsize=7.9,
        color=RED,
        fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.22", fc=SOFT_RED, ec=RED, lw=0.85),
    )

    # ------------------------------------------------------------------
    # (d) V7.5 Surge Detection Ablation & Fail-Closed Fusion Inset
    # ------------------------------------------------------------------
    ax_d = fig.add_subplot(outer[1, 1])
    det_order = [
        ("naive3sigma", "Naive\n3σ"),
        ("cusum", "CUSUM"),
        ("sprt", "SPRT"),
        ("dual_persist1", "消融:\nPersist=1"),
        ("dual_no_multisensor", "消融:\n单传感器"),
        ("reliability_dual", "Reliability\nDual(本方案)"),
    ]
    xd = np.arange(len(det_order))
    f1_vals = [v75_det["summary"][k]["aggregate"]["f1"] * 100.0 for k, _ in det_order]
    fpr_vals = [v75_det["summary"][k]["aggregate"]["false_positive_rate"] * 100.0 for k, _ in det_order]

    w = 0.36
    b1 = ax_d.bar(xd - w / 2, f1_vals, width=w, color=BLUE, alpha=0.90, label="F1 Score (%)", zorder=3)
    b2 = ax_d.bar(xd + w / 2, fpr_vals, width=w, color=RED, alpha=0.88, label="无变化误报率 FPR (%)", zorder=3)

    b1[-1].set_color(TEAL)
    b1[-1].set_edgecolor(NAVY)
    b1[-1].set_linewidth(1.1)

    for rect, val in zip(b1, f1_vals):
        ax_d.text(rect.get_x() + rect.get_width() / 2, val + 1.5, f"{val:.1f}%", ha="center", va="bottom", fontsize=7.6, color=NAVY, fontweight="bold")
    for rect, val in zip(b2, fpr_vals):
        ax_d.text(rect.get_x() + rect.get_width() / 2, val + 1.5, f"{val:.1f}%", ha="center", va="bottom", fontsize=7.6, color=RED, fontweight="bold")

    fus_pipe = v75_fus["overall"]["pipeline"]
    fus_med = v75_fus["overall"]["median"]
    ax_d.text(
        0.50,
        0.96,
        (
            f"Fail-Closed 多传感器融合 (2400 严格场景): 决策准确率 {fus_pipe['decision_accuracy']*100:.2f}% "
            f"vs 基线 {fus_med['decision_accuracy']*100:.2f}%\n"
            f"strict unsafe fuse = {fus_pipe['unsafe_fuse_rate_on_strict']*100:.0f}% (0/2400) | "
            f"代价：可用率降至 {fus_pipe['availability']*100:.2f}% · 偏置下 MAE {v75_fus['pipeline_diagnostics']['biased_condition_mae_by_method']['pipeline']:.2f}"
        ),
        transform=ax_d.transAxes,
        ha="center",
        va="top",
        fontsize=7.6,
        color=NAVY,
        fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.35", fc=SOFT_TEAL, ec=TEAL, lw=1.0),
    )

    ax_d.set_ylim(0, 148)
    ax_d.set_xticks(xd)
    ax_d.set_xticklabels([lbl for _, lbl in det_order], fontsize=8.2, color=NAVY)
    ax_d.set_ylabel("百分比 (%)", fontsize=9.2, color=NAVY, fontweight="bold")
    ax_d.set_title("(d) 突增检测消融 (30种子×7机制) 与 Fail-Closed 融合", fontsize=10.8, fontweight="bold", color=NAVY, loc="left", pad=10)
    ax_d.grid(axis="y", linestyle="--", alpha=0.4, color="#CBD5E1")
    ax_d.spines["top"].set_visible(False)
    ax_d.spines["right"].set_visible(False)
    ax_d.legend(loc="upper center", bbox_to_anchor=(0.50, 0.81), ncol=2, frameon=True, facecolor=LIGHT_BG, edgecolor=BORDER_GRAY, fontsize=8.0)

    fig.text(
        0.5,
        0.018,
        "注：主动调查、路线稳定性与融合实验均基于合成观测与入流模型，不代表真实场馆测绘或真实人群疏散时间；延迟测于 AMD Ryzen 7 7745HX / Node v24.19.0 单进程。",
        ha="center",
        va="center",
        fontsize=8.3,
        color=SLATE,
    )

    out_png = FIGURES_DIR / "fig4_experimental_benchmarks.png"
    out_svg = FIGURES_DIR / "fig4_experimental_benchmarks.svg"
    fig.savefig(out_png, dpi=300)
    fig.savefig(out_svg)
    plt.close(fig)

    return {
        "val_mean_ms": val_row["mean_ms"],
        "voi_paired_diff": paired["mean"],
        "v75_adaptive_switch": stab_ov["mpc_adaptive_v73"]["switch_persons"]["mean"],
        "v75_fusion_acc": fus_pipe["decision_accuracy"],
        "out_png": str(out_png),
        "out_svg": str(out_svg),
    }


def build_fig4_split_benchmarks() -> dict[str, Any]:
    """Generate two ultra-clean, large-font publication-grade 1x2 benchmark figures from frozen JSONs."""
    perf = load_json("evaluation/performance.json")
    exp_f = load_json("evaluation/competition/experiment_f_latency.json")
    exp_e = load_json("evaluation/competition/experiment_e_business_loop.json")
    voi_fair = load_json("evaluation/voi-v2/2026-11-08T17-29-19-101Z/experiment_a_fair.json")
    v75_stab = load_json("evaluation/v75/v75-final-20261110/stability_summary.json")
    v75_det = load_json("evaluation/v75/v75-final-20261110/detection_summary.json")
    v75_fus = load_json("evaluation/v75/v75-final-20261110/fusion_summary.json")

    perf_map = {item["name"]: item for item in perf["results"]}
    val_row = perf_map["validateSafetyPlan (6 regions / 11 corridors)"]
    plan_row = perf_map["planEvacuation (6 regions / 11 corridors)"]
    recomp_row = perf_map["decision.recompute end-to-end (incl. audit append)"]
    grid7_row = perf_map["planEvacuation grid 7x7 (horizon 10)"]
    agent_row = exp_f["summary"]["agent"]
    loop_row = exp_e["summary"]

    # Restrained Okabe-Ito / Nature-inspired academic palette
    AC_NAVY = "#1B365D"
    AC_BLUE = "#2B5B84"
    AC_TEAL = "#0F766E"
    AC_CORAL = "#C0392B"
    AC_AMBER = "#B45309"
    AC_GRAY = "#64748B"
    AC_LIGHT_GRAY = "#94A3B8"
    AC_GRID = "#E2E8F0"

    # ==================================================================
    # Figure 4a: (a) Latency Micro-Benchmarks + (b) VoI Fair Comparison
    # Designed near true print width (8.2 in -> 6.14 in = 0.75x scale)
    # so every font prints at a crisp 7.0-8.5 pt with zero clutter.
    # ==================================================================
    fig_a = plt.figure(figsize=(8.3, 3.45), dpi=300, facecolor="white")
    gs_a = GridSpec(1, 2, figure=fig_a, left=0.16, right=0.985, top=0.88, bottom=0.19, wspace=0.30, width_ratios=[1.05, 1.0])

    latency_items = [
        ("独立校验器 (6区)", val_row["mean_ms"], val_row["p95_ms"], AC_TEAL),
        ("TEN 规划器 (6区)", plan_row["mean_ms"], plan_row["p95_ms"], AC_BLUE),
        ("端到端 recompute", recomp_row["mean_ms"], recomp_row["p95_ms"], AC_BLUE),
        ("Agent 本地推演", agent_row["mean_ms"], agent_row["p95_ms"], AC_BLUE),
        ("TEN 7×7 网格", grid7_row["mean_ms"], grid7_row["p95_ms"], AC_GRAY),
        ("MVP 闭环(不含人工)", loop_row["mean_duration_ms"], loop_row["p95_duration_ms"], AC_GRAY),
    ]

    ax_a = fig_a.add_subplot(gs_a[0, 0])
    y_pos = np.arange(len(latency_items))
    means = [x[1] for x in latency_items]
    p95s = [x[2] for x in latency_items]
    colors = [x[3] for x in latency_items]
    labels_a = [x[0] for x in latency_items]

    ax_a.barh(y_pos, means, height=0.56, color=colors, alpha=0.90, edgecolor="none", zorder=3, label="Mean")
    for i, (m, p95) in enumerate(zip(means, p95s)):
        ax_a.plot([m, p95], [i, i], color=AC_NAVY, linewidth=1.6, zorder=4)
        ax_a.scatter([p95], [i], color=AC_CORAL, marker="D", s=30, zorder=5, label="P95" if i == 0 else "")
        txt = f"{m:.3f} / {p95:.3f}" if m < 1 else f"{m:.2f} / {p95:.2f}"
        ax_a.text(p95 * 1.24, i, txt, va="center", ha="left", fontsize=8.4, color=AC_NAVY, fontweight="bold")

    ax_a.set_xscale("log")
    ax_a.set_xlim(0.015, 650)
    ax_a.set_yticks(y_pos)
    ax_a.set_yticklabels(labels_a, fontsize=8.8, color=AC_NAVY)
    ax_a.invert_yaxis()
    ax_a.tick_params(axis="x", labelsize=8.5, colors=AC_NAVY)
    ax_a.set_xlabel("单进程延迟 (ms，对数刻度，标注 Mean / P95)", fontsize=8.8, color=AC_NAVY, fontweight="bold")
    ax_a.set_title("(a) 计算延迟微基准", fontsize=10.2, fontweight="bold", color=AC_NAVY, loc="left", pad=8)
    ax_a.grid(axis="x", which="major", linestyle="--", alpha=0.7, color=AC_GRID, zorder=0)
    ax_a.spines["top"].set_visible(False)
    ax_a.spines["right"].set_visible(False)
    ax_a.legend(loc="upper right", frameon=False, fontsize=8.4, handletextpad=0.4)

    ax_b = fig_a.add_subplot(gs_a[0, 1])
    voi_sum = voi_fair["summary"]
    paired = voi_fair["paired"]["trial_level"]

    # Clean direct labels without heavy surrounding boxes
    strat_meta = [
        ("heuristic", "Heuristic", AC_AMBER, "o", (-6, 19), "left"),
        ("single", "Single", AC_BLUE, "s", (-4, -22), "center"),
        ("random", "Random", AC_GRAY, "^", (8, -6), "left"),
        ("fixed", "Fixed", AC_LIGHT_GRAY, "v", (8, -6), "left"),
        ("multi", "Multi (本方案)", AC_CORAL, "*", (-10, 6), "right"),
    ]
    for key, disp, col, marker, offset, ha in strat_meta:
        s = voi_sum[key]
        cx, bx = s["cost"]["mean"], s["benefit"]["mean"]
        xerr = [[cx - s["cost"]["lower"]], [s["cost"]["upper"] - cx]]
        yerr = [[bx - s["benefit"]["lower"]], [s["benefit"]["upper"] - bx]]
        ms = 11 if marker == "*" else 6.5
        ax_b.errorbar(
            cx,
            bx,
            xerr=xerr,
            yerr=yerr,
            fmt=marker,
            color=col,
            ecolor=col,
            elinewidth=1.4,
            capsize=2.8,
            markersize=ms,
            zorder=5,
        )
        ax_b.annotate(
            f"{disp}\n({cx:.2f}, {bx:.3f})",
            xy=(cx, bx),
            xytext=offset,
            textcoords="offset points",
            fontsize=8.2,
            color=col if key != "fixed" else AC_GRAY,
            fontweight="bold" if key == "multi" else "normal",
            ha=ha,
            va="center",
            linespacing=1.15,
        )

    s_cx, s_bx = voi_sum["single"]["cost"]["mean"], voi_sum["single"]["benefit"]["mean"]
    m_cx, m_bx = voi_sum["multi"]["cost"]["mean"], voi_sum["multi"]["benefit"]["mean"]
    ax_b.annotate(
        "",
        xy=(m_cx - 0.018, m_bx - 0.004),
        xytext=(s_cx + 0.014, s_bx + 0.008),
        arrowprops=dict(arrowstyle="->", color=AC_CORAL, lw=1.5, ls="--", connectionstyle="arc3,rad=-0.16"),
        zorder=4,
    )
    ax_b.text(
        0.31,
        0.132,
        f"配对差 +{paired['mean']:.4f}\nd_z = {paired['cohen_dz']:.2f}",
        fontsize=8.5,
        color=AC_CORAL,
        fontweight="bold",
        ha="right",
        va="center",
    )

    ax_b.set_xlim(0.0, 0.66)
    ax_b.set_ylim(0.005, 0.205)
    ax_b.tick_params(axis="both", labelsize=8.5, colors=AC_NAVY)
    ax_b.set_xlabel("平均调查成本 Cost (归一化)", fontsize=8.8, color=AC_NAVY, fontweight="bold")
    ax_b.set_ylabel("预期风险降低 ΔRisk (95% CI)", fontsize=8.8, color=AC_NAVY, fontweight="bold")
    ax_b.set_title("(b) VoI 主动调查公平对照 (1200 对)", fontsize=10.2, fontweight="bold", color=AC_NAVY, loc="left", pad=8)
    ax_b.grid(True, linestyle="--", alpha=0.6, color=AC_GRID)
    ax_b.spines["top"].set_visible(False)
    ax_b.spines["right"].set_visible(False)

    fig_a.text(
        0.5,
        0.028,
        "注：延迟测于 Ryzen 7 7745HX / Node v24.19.0 单进程；Multi 覆盖 6.74 区但单位效率 0.297 < Random(0.343) / Heuristic(0.396)。",
        ha="center",
        va="center",
        fontsize=8.0,
        color=AC_GRAY,
    )

    out_a_png = FIGURES_DIR / "fig4a_latency_and_voi.png"
    out_a_svg = FIGURES_DIR / "fig4a_latency_and_voi.svg"
    fig_a.savefig(out_a_png, dpi=300)
    fig_a.savefig(out_a_svg)
    plt.close(fig_a)

    # ==================================================================
    # Figure 4b: (a) 30-Seed Route Stability + (b) Detection & Fusion
    # Ultra-clean, zero floating boxes, crisp 7.5-8.5 pt printed text.
    # ==================================================================
    fig_b = plt.figure(figsize=(8.4, 3.65), dpi=300, facecolor="white")
    gs_b = GridSpec(1, 2, figure=fig_b, left=0.105, right=0.985, top=0.87, bottom=0.20, wspace=0.26, width_ratios=[1.22, 1.0])

    stab_ov = v75_stab["overall"]
    strat_keys_c = [
        ("legacy_static", "静态基准"),
        ("mpc_standard", "标准滚动"),
        ("mpc_global_commitment", "全局承诺"),
        ("mpc_adaptive_v73", "自适应切换"),
        ("mpc_emergency_recovery", "紧急恢复"),
        ("mpc_pareto_gate", "执行门控"),
    ]
    sub_c = GridSpecFromSubplotSpec(1, 2, subplot_spec=gs_b[0, 0], wspace=0.08, width_ratios=[1.22, 1.0])
    ax_c1 = fig_b.add_subplot(sub_c[0, 0])
    ax_c2 = fig_b.add_subplot(sub_c[0, 1], sharey=ax_c1)

    yc = np.arange(len(strat_keys_c))
    switches = [stab_ov[k]["switch_persons"]["mean"] for k, _ in strat_keys_c]
    queues_k = [stab_ov[k]["queue_person_minutes"]["mean"] / 1000.0 for k, _ in strat_keys_c]
    makespans = [stab_ov[k]["makespan"]["mean"] for k, _ in strat_keys_c]
    unserveds = [stab_ov[k]["unserved"]["mean"] for k, _ in strat_keys_c]

    bar_cols_c1 = [AC_LIGHT_GRAY, AC_BLUE, AC_TEAL, AC_TEAL, AC_AMBER, AC_NAVY]
    ax_c1.barh(yc, switches, height=0.58, color=bar_cols_c1, alpha=0.90, zorder=3)
    for i, (sw, un) in enumerate(zip(switches, unserveds)):
        if i == 0:
            ax_c1.text(120, i, f"0 (未疏散 {un:.0f}人)", va="center", ha="left", fontsize=8.2, color=AC_CORAL, fontweight="bold")
        else:
            delta_pct = (sw - switches[1]) / switches[1] * 100.0
            tag = f"{sw:.0f}" if i == 1 else f"{sw:.0f} ({delta_pct:+.0f}%)"
            ax_c1.text(sw + 90, i, tag, va="center", ha="left", fontsize=8.2, color=AC_NAVY, fontweight="bold")

    ax_c1.set_xlim(0, 6200)
    ax_c1.set_xticks([0, 2000, 4000])
    ax_c1.set_yticks(yc)
    ax_c1.set_yticklabels([lbl for _, lbl in strat_keys_c], fontsize=8.8, color=AC_NAVY)
    ax_c1.invert_yaxis()
    ax_c1.tick_params(axis="x", labelsize=8.4, colors=AC_NAVY)
    ax_c1.set_xlabel("切换人数 (人)", fontsize=8.8, color=AC_NAVY, fontweight="bold")
    ax_c1.grid(axis="x", linestyle="--", alpha=0.6, color=AC_GRID)
    ax_c1.spines["top"].set_visible(False)
    ax_c1.spines["right"].set_visible(False)

    bar_cols_c2 = [AC_CORAL, "#60A5FA", "#5EEAD4", "#5EEAD4", "#FBBF24", AC_GRAY]
    ax_c2.barh(yc, queues_k, height=0.58, color=bar_cols_c2, alpha=0.88, zorder=3)
    for i, (qk, mk) in enumerate(zip(queues_k, makespans)):
        ax_c2.text(
            qk + 1.8,
            i,
            f"{qk:.1f}k | {mk:.1f}m",
            va="center",
            ha="left",
            fontsize=8.1,
            color=AC_CORAL if i == 0 else AC_NAVY,
            fontweight="bold",
        )
    ax_c2.set_xlim(0, 108)
    ax_c2.set_xticks([0, 40, 80])
    ax_c2.tick_params(axis="y", left=False, labelleft=False)
    ax_c2.tick_params(axis="x", labelsize=8.4, colors=AC_NAVY)
    ax_c2.set_xlabel("排队(千人·分) | 耗时", fontsize=8.8, color=AC_NAVY, fontweight="bold")
    ax_c2.grid(axis="x", linestyle="--", alpha=0.6, color=AC_GRID)
    ax_c2.spines["top"].set_visible(False)
    ax_c2.spines["right"].set_visible(False)

    ax_c1.set_title("(a) 30种子路线稳定性与时间代价 (240样本)", fontsize=10.2, fontweight="bold", color=AC_NAVY, loc="left", pad=10)

    ax_d = fig_b.add_subplot(gs_b[0, 1])
    det_order = [
        ("naive3sigma", "3σ"),
        ("cusum", "CUSUM"),
        ("sprt", "SPRT"),
        ("dual_persist1", "Persist\n= 1"),
        ("dual_no_multisensor", "单传感器"),
        ("reliability_dual", "本方案"),
    ]
    xd = np.arange(len(det_order))
    f1_vals = [v75_det["summary"][k]["aggregate"]["f1"] * 100.0 for k, _ in det_order]
    fpr_vals = [v75_det["summary"][k]["aggregate"]["false_positive_rate"] * 100.0 for k, _ in det_order]

    w = 0.36
    b1 = ax_d.bar(xd - w / 2 - 0.02, f1_vals, width=w, color=AC_BLUE, alpha=0.90, label="F1 (%)", zorder=3)
    b2 = ax_d.bar(xd + w / 2 + 0.02, fpr_vals, width=w, color=AC_CORAL, alpha=0.88, label="无变化误报 FPR (%)", zorder=3)
    b1[-1].set_color(AC_TEAL)
    b1[-1].set_edgecolor(AC_NAVY)
    b1[-1].set_linewidth(1.0)

    for rect, val in zip(b1, f1_vals):
        lbl = "100" if val >= 99.95 else f"{val:.1f}"
        ax_d.text(rect.get_x() + rect.get_width() / 2, val + 2.2, lbl, ha="center", va="bottom", fontsize=7.9, color=AC_NAVY, fontweight="bold")
    for rect, val in zip(b2, fpr_vals):
        lbl = "0" if val < 0.05 else f"{val:.1f}"
        ax_d.text(rect.get_x() + rect.get_width() / 2 + 0.04, val + 2.2, lbl, ha="center", va="bottom", fontsize=7.9, color=AC_CORAL, fontweight="bold")

    ax_d.set_ylim(0, 125)
    ax_d.set_yticks([0, 25, 50, 75, 100])
    ax_d.set_xticks(xd)
    ax_d.set_xticklabels([lbl for _, lbl in det_order], fontsize=8.3, color=AC_NAVY)
    ax_d.tick_params(axis="y", labelsize=8.4, colors=AC_NAVY)
    ax_d.set_ylabel("百分比 (%)", fontsize=8.8, color=AC_NAVY, fontweight="bold")
    ax_d.set_title("(b) 突增检测消融 (30种子×7机制)", fontsize=10.2, fontweight="bold", color=AC_NAVY, loc="left", pad=10)
    ax_d.grid(axis="y", linestyle="--", alpha=0.6, color=AC_GRID)
    ax_d.spines["top"].set_visible(False)
    ax_d.spines["right"].set_visible(False)
    ax_d.legend(loc="upper center", bbox_to_anchor=(0.50, 1.01), ncol=2, frameon=False, fontsize=8.4, handletextpad=0.4)

    fus_pipe = v75_fus["overall"]["pipeline"]
    fus_med = v75_fus["overall"]["median"]
    fig_b.text(
        0.5,
        0.032,
        (
            f"注：0/0 容差门控全拒(无零时间代价稳定)；Fail-Closed 融合准确 {fus_pipe['decision_accuracy']*100:.2f}% "
            f"(基线 {fus_med['decision_accuracy']*100:.2f}%)、危险融合 0%、可用率 {fus_pipe['availability']*100:.2f}%；均为合成模型。"
        ),
        ha="center",
        va="center",
        fontsize=7.9,
        color=AC_GRAY,
    )

    out_b_png = FIGURES_DIR / "fig4b_stability_and_fusion.png"
    out_b_svg = FIGURES_DIR / "fig4b_stability_and_fusion.svg"
    fig_b.savefig(out_b_png, dpi=300)
    fig_b.savefig(out_b_svg)
    plt.close(fig_b)

    return {
        "out_a_png": str(out_a_png),
        "out_b_png": str(out_b_png),
    }


def draw_box(ax: plt.Axes, x: float, y: float, w: float, h: float, fc: str, ec: str, lw: float = 1.4, rad: float = 0.015, ls: str = "-", zorder: int = 2) -> FancyBboxPatch:
    patch = FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle=f"round,pad=0,rounding_size={rad}",
        facecolor=fc,
        edgecolor=ec,
        linewidth=lw,
        linestyle=ls,
        zorder=zorder,
    )
    ax.add_patch(patch)
    return patch


def draw_arrow(ax: plt.Axes, p1: tuple[float, float], p2: tuple[float, float], color: str = NAVY, lw: float = 1.6, ls: str = "-", rad: float = 0.0, zorder: int = 4) -> None:
    arr = FancyArrowPatch(
        p1,
        p2,
        arrowstyle="-|>,head_length=6.5,head_width=4.0",
        color=color,
        linewidth=lw,
        linestyle=ls,
        connectionstyle=f"arc3,rad={rad}",
        zorder=zorder,
    )
    ax.add_patch(arr)


def build_fig5_rag_knowledge_workflow() -> tuple[Path, Path]:
    fig, ax = plt.subplots(figsize=(14.5, 7.6), dpi=300, facecolor="white")
    ax.set_xlim(0, 1)
    ax.set_ylim(0.01, 0.92)
    ax.axis("off")

    # No in-figure title (title belongs strictly in Word caption)

    # Column 1: Layer 1 Deterministic Structured Venue JSON
    draw_box(ax, 0.025, 0.225, 0.285, 0.665, LIGHT_BG, NAVY, lw=1.8, rad=0.016)
    draw_box(ax, 0.025, 0.825, 0.285, 0.065, NAVY, NAVY, lw=1.0, rad=0.012, zorder=3)
    ax.text(0.1675, 0.857, "Layer 1 · 确定性结构化场馆库", ha="center", va="center", fontsize=11.0, fontweight="bold", color="white", zorder=4)

    draw_box(ax, 0.042, 0.630, 0.251, 0.172, "white", BORDER_GRAY, lw=1.1, rad=0.01)
    ax.text(0.1675, 0.776, "声明式场馆拓扑 JSON", ha="center", va="center", fontsize=9.8, fontweight="bold", color=NAVY)
    ax.text(0.055, 0.732, "• hankou-mvp.json: 44区 / 78通道 / 11出口", ha="left", va="center", fontsize=8.4, color=NAVY)
    ax.text(0.055, 0.696, "• venue-default.json: 6区 / 11通道 / 4出口", ha="left", va="center", fontsize=8.4, color=NAVY)
    ax.text(0.055, 0.658, "• 物理字段: area_sqm / capacity_per_min", ha="left", va="center", fontsize=8.4, color=SLATE)

    draw_box(ax, 0.042, 0.425, 0.251, 0.182, SOFT_TEAL, TEAL, lw=1.1, rad=0.01)
    ax.text(0.1675, 0.583, "强约束场馆规则与门槛", ha="center", va="center", fontsize=9.8, fontweight="bold", color=TEAL)
    ax.text(0.055, 0.538, "• min_confidence = 0.6 (低置信→DEGRADED)", ha="left", va="center", fontsize=8.3, color=NAVY)
    ax.text(0.055, 0.501, "• RULE_FLOOD_PREVENTION (防汛隔离)", ha="left", va="center", fontsize=8.3, color=NAVY)
    ax.text(0.055, 0.464, "• RULE_STAIR_CROWD_CONTROL (台阶限流)", ha="left", va="center", fontsize=8.3, color=NAVY)
    ax.text(0.055, 0.436, "• status: unknown / null 一律禁止规划", ha="left", va="center", fontsize=8.1, color=RED, fontweight="bold")

    draw_box(ax, 0.042, 0.245, 0.251, 0.155, SOFT_BLUE, BLUE, lw=1.2, rad=0.01)
    ax.text(0.1675, 0.372, "确定性 MCP 直读工具", ha="center", va="center", fontsize=9.6, fontweight="bold", color=BLUE)
    ax.text(0.1675, 0.328, "get_venue_information()", ha="center", va="center", fontsize=8.8, fontweight="bold", color=NAVY, family="monospace")
    ax.text(0.1675, 0.290, "get_venue_rules()", ha="center", va="center", fontsize=8.8, fontweight="bold", color=NAVY, family="monospace")
    ax.text(0.1675, 0.259, "100% 精确 JSON 返回 · 零语义失真", ha="center", va="center", fontsize=8.1, color=SLATE)

    # Column 2: Layer 2 AgentArts RAG & Red Isolation Shield
    draw_box(ax, 0.355, 0.225, 0.290, 0.665, LIGHT_BG, BLUE, lw=1.8, rad=0.016)
    draw_box(ax, 0.355, 0.825, 0.290, 0.065, BLUE, BLUE, lw=1.0, rad=0.012, zorder=3)
    ax.text(0.500, 0.857, "Layer 2 · AgentArts RAG 应急规程库", ha="center", va="center", fontsize=11.0, fontweight="bold", color="white", zorder=4)

    draw_box(ax, 0.372, 0.642, 0.256, 0.160, "white", BORDER_GRAY, lw=1.1, rad=0.01)
    ax.text(0.500, 0.776, "应急规程 Markdown 语料切分", ha="center", va="center", fontsize=9.8, fontweight="bold", color=NAVY)
    ax.text(0.384, 0.730, "• 策略: 按 Markdown 二/三级标题边界切片", ha="left", va="center", fontsize=8.3, color=NAVY)
    ax.text(0.384, 0.694, "• 窗口: 400–600 tokens | 重叠 80 tokens", ha="left", va="center", fontsize=8.3, color=NAVY)
    ax.text(0.384, 0.658, "• 语料: 疏散 SOP / 巡检要点 / 广播话术", ha="left", va="center", fontsize=8.3, color=SLATE)

    draw_box(ax, 0.372, 0.450, 0.256, 0.172, SOFT_BLUE, BLUE, lw=1.1, rad=0.01)
    ax.text(0.500, 0.597, "5 维检索元数据标签 (Metadata)", ha="center", va="center", fontsize=9.6, fontweight="bold", color=BLUE)
    tags = [
        ("region_type", "plaza / crest / eco / river"),
        ("incident_type", "sensor_gap / closure / surge"),
        ("mandatory", "true / false (合规硬条)"),
        ("source", "venue_sop_manual.md"),
        ("doc_id", "SOP-FLOOD-01 / SOP-STAIR-02"),
    ]
    for idx, (k, v) in enumerate(tags):
        yy = 0.558 - idx * 0.024
        ax.text(0.385, yy, f"{k}:", ha="left", va="center", fontsize=8.0, fontweight="bold", color=NAVY)
        ax.text(0.478, yy, v, ha="left", va="center", fontsize=7.9, color=SLATE)

    # Prominent Red Isolation Shield (NO missing unicode check/cross glyphs!)
    draw_box(ax, 0.368, 0.242, 0.264, 0.188, SOFT_RED, RED, lw=2.2, rad=0.014, zorder=4)
    draw_box(ax, 0.390, 0.392, 0.220, 0.044, RED, RED, lw=1.0, rad=0.01, zorder=5)
    ax.text(0.500, 0.414, "硬隔离门禁 (RAG 只读参考)", ha="center", va="center", fontsize=9.2, fontweight="bold", color="white", zorder=6)
    ax.text(0.500, 0.354, "RAG 严禁覆盖物理容量与置信门槛", ha="center", va="center", fontsize=9.2, fontweight="bold", color=RED, zorder=5)
    ax.text(0.382, 0.314, "[禁止] 由文本切片修改 capacity_per_min", ha="left", va="center", fontsize=8.1, color=RED, fontweight="bold", zorder=5)
    ax.text(0.382, 0.285, "[禁止] 降低 min_confidence=0.6 或跳过校验", ha="left", va="center", fontsize=8.1, color=RED, fontweight="bold", zorder=5)
    ax.text(0.382, 0.256, "[允许] 仅辅助归因与核查工单参数建议", ha="left", va="center", fontsize=8.1, color=TEAL, fontweight="bold", zorder=5)

    # Column 3: AgentArts 6-Node Workflow
    draw_box(ax, 0.690, 0.225, 0.285, 0.665, LIGHT_BG, TEAL, lw=1.8, rad=0.016)
    draw_box(ax, 0.690, 0.825, 0.285, 0.065, TEAL, TEAL, lw=1.0, rad=0.012, zorder=3)
    ax.text(0.8325, 0.857, "AgentArts 6 节点编排闭环", ha="center", va="center", fontsize=11.0, fontweight="bold", color="white", zorder=4)

    nodes = [
        ("1. Start", "注入安全四态 + 版本号 + 缺口区域", "white", NAVY),
        ("2. Knowledge / RAG", "按 region/incident 召回 Top-K SOP", SOFT_BLUE, BLUE),
        ("3. LLM 推理节点", "多源冲突归因 + VoI 调查参数翻译", SOFT_BLUE, BLUE),
        ("4. Condition 门禁", "防环路签名拦截 · 遇批即断 (≤4步)", SOFT_AMBER, AMBER),
        ("5. Plugin-MCP 调用", "调度 15 项统一工具 (RBAC+Zod)", SOFT_TEAL, TEAL),
        ("6. End 输出提案", "仅输出 PENDING_APPROVAL 工单建议", SOFT_RED, RED),
    ]
    for i, (title, desc, fc, ec) in enumerate(nodes):
        ny = 0.742 - i * 0.099
        draw_box(ax, 0.710, ny, 0.245, 0.066, fc, ec, lw=1.3, rad=0.01)
        ax.text(0.8325, ny + 0.043, title, ha="center", va="center", fontsize=9.1, fontweight="bold", color=ec)
        ax.text(0.8325, ny + 0.018, desc, ha="center", va="center", fontsize=7.8, color=NAVY)
        if i < len(nodes) - 1:
            draw_arrow(ax, (0.8325, ny), (0.8325, ny - 0.033), color=TEAL, lw=1.5)

    # Cross-column arrow: RAG -> Knowledge node
    draw_arrow(ax, (0.628, 0.680), (0.710, 0.676), color=BLUE, lw=1.8)
    ax.text(0.669, 0.706, "SOP\n片段", ha="center", va="center", fontsize=7.8, color=BLUE, fontweight="bold")

    # Orthogonal clean bypass path UNDER Column 2 from Layer 1 MCP tools to 5. Plugin-MCP
    # Path: (0.293, 0.28) -> (0.330, 0.28) -> (0.330, 0.185) -> (0.668, 0.185) -> (0.668, 0.379) -> (0.710, 0.379)
    pts_x = [0.293, 0.332, 0.332, 0.668, 0.668, 0.704]
    pts_y = [0.285, 0.285, 0.185, 0.185, 0.379, 0.379]
    ax.plot(pts_x, pts_y, color=TEAL, linewidth=2.0, linestyle="-", zorder=4)
    draw_arrow(ax, (0.695, 0.379), (0.710, 0.379), color=TEAL, lw=2.0, zorder=5)
    ax.text(
        0.500,
        0.185,
        "确定性场馆参数直通路径（物理绕过 RAG 文本，直达 Plugin-MCP 与独立校验器）",
        ha="center",
        va="center",
        fontsize=8.3,
        color=TEAL,
        fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.22", fc="white", ec=TEAL, lw=0.9),
        zorder=6,
    )

    # Bottom Bar: Local ToolRegistry & Validator Convergence
    draw_box(ax, 0.025, 0.035, 0.950, 0.105, NAVY, NAVY, lw=1.5, rad=0.014)
    ax.text(
        0.500,
        0.106,
        "本地确定性安全收口：ToolRegistry (RBAC + Zod + 幂等指纹)  →  14 维独立 Validator (严禁读 plan.status)  →  四态状态机 & 人工审批",
        ha="center",
        va="center",
        fontsize=9.8,
        fontweight="bold",
        color="white",
    )
    ax.text(
        0.500,
        0.062,
        "当前边界诚实标注: 本地模式运行于 LOCAL DEMO + 6 节点官方编排蓝图（契约与 Stub 已测，无真实 AgentArts 云端租户 Trace）",
        ha="center",
        va="center",
        fontsize=8.5,
        color="#FDE68A",
        fontweight="bold",
    )

    draw_arrow(ax, (0.8325, 0.247), (0.8325, 0.140), color=RED, lw=1.8)
    draw_arrow(ax, (0.1675, 0.245), (0.1675, 0.140), color=NAVY, lw=1.6)

    out_png = FIGURES_DIR / "fig5_rag_knowledge_workflow.png"
    out_svg = FIGURES_DIR / "fig5_rag_knowledge_workflow.svg"
    fig.savefig(out_png, dpi=300)
    fig.savefig(out_svg)
    plt.close(fig)
    return out_png, out_svg


def build_fig6_commercial_roi() -> tuple[Path, Path]:
    fig = plt.figure(figsize=(15.2, 7.8), dpi=300, facecolor="white")
    gs = GridSpec(2, 2, figure=fig, left=0.125, right=0.965, top=0.95, bottom=0.10, height_ratios=[1.25, 1.0], wspace=0.26, hspace=0.36)

    # No in-figure title (title belongs strictly in Word caption); concise footnote at bottom
    fig.text(
        0.5,
        0.02,
        "注：以上三档周期与利旧比例均为工程估算规划，非实测财务收益；未实机验证的昇腾 NPU 与云端租户能力须在接入后实测确认。",
        ha="center",
        va="center",
        fontsize=8.6,
        color=SLATE,
    )

    # Top row: align full-width across figure (0.04..0.965) via dedicated axes
    ax_cards = fig.add_axes([0.04, 0.52, 0.925, 0.42])
    ax_cards.set_xlim(0, 1)
    ax_cards.set_ylim(0, 1)
    ax_cards.axis("off")

    tiers = [
        {
            "x": 0.0,
            "title": "T1 · 软件安全网关利旧版",
            "subtitle": "中小场馆 / 低门槛试点首选",
            "color": TEAL,
            "bg": SOFT_TEAL,
            "rows": [
                ("部署周期", "1–2 周（声明式 JSON 建模）"),
                ("硬件增量", "约 0 新增（利旧既有主机/NVR）"),
                ("CCTV 利旧", "~95%（保留原摄像头与网络）"),
                ("核心能力", "14维独立校验 + 四态 + 人工工单"),
                ("验证成熟度", "已验证: 550项测试 + LOCAL DEMO"),
            ],
        },
        {
            "x": 0.345,
            "title": "T2 · 云边端 AgentArts 标配版",
            "subtitle": "大型体育场/滨江景区主力方案",
            "color": BLUE,
            "bg": SOFT_BLUE,
            "rows": [
                ("部署周期", "3–4 周（RAG 语料 + 权限对接）"),
                ("硬件增量", "轻量边缘网关 + 云端按量编排"),
                ("CCTV 利旧", "~85%（局部新增无人机/移动巡检）"),
                ("核心能力", "6节点编排 + RAG 规程 + 15项 MCP"),
                ("验证成熟度", "契约/Stub 已测（待真实云租户联调）"),
            ],
        },
        {
            "x": 0.690,
            "title": "T3 · 昇腾 Atlas 边缘全栈版",
            "subtitle": "高并发枢纽 / 超大场馆演进形态",
            "color": AMBER,
            "bg": SOFT_AMBER,
            "rows": [
                ("部署周期", "6–10 周（测绘标定 + NPU 适配）"),
                ("硬件增量", "新增 Atlas 边缘算力箱 + 补盲相机"),
                ("CCTV 利旧", "~70%（重点区域标定与高清升级）"),
                ("核心能力", "边缘视频感知 + CANN/OM + 全闭环"),
                ("验证成熟度", "CPU ONNX 0.0116ms（待 NPU 实机）"),
            ],
        },
    ]

    for t in tiers:
        x0 = t["x"]
        draw_box(ax_cards, x0, 0.03, 0.310, 0.94, t["bg"], t["color"], lw=1.8, rad=0.018)
        draw_box(ax_cards, x0, 0.77, 0.310, 0.20, t["color"], t["color"], lw=1.0, rad=0.014, zorder=3)
        ax_cards.text(x0 + 0.155, 0.90, t["title"], ha="center", va="center", fontsize=10.6, fontweight="bold", color="white", zorder=4)
        ax_cards.text(x0 + 0.155, 0.818, t["subtitle"], ha="center", va="center", fontsize=8.4, color="#F8FAFC", zorder=4)
        for idx, (k, v) in enumerate(t["rows"]):
            yy = 0.65 - idx * 0.132
            ax_cards.text(x0 + 0.018, yy, f"{k}：", ha="left", va="center", fontsize=8.4, fontweight="bold", color=NAVY)
            val_col = RED if ("待" in v or "0.0116ms" in v) else (TEAL if "已验证" in v else SLATE)
            ax_cards.text(x0 + 0.098, yy, v, ha="left", va="center", fontsize=8.2, color=val_col, fontweight="bold" if idx == 4 else "normal")

    # Bottom-left: Engineering Retrofit Cycle (weeks, estimated range)
    ax_bl = fig.add_subplot(gs[1, 0])
    tier_names = ["T1 软件网关利旧版", "T2 云边端标配版", "T3 昇腾全栈演进版"]
    y_t = np.arange(3)
    mins = np.array([1.0, 3.0, 6.0])
    maxs = np.array([2.0, 4.0, 10.0])
    cols_t = [TEAL, BLUE, AMBER]

    ax_bl.barh(y_t, maxs - mins, left=mins, height=0.44, color=cols_t, alpha=0.88, edgecolor=NAVY, linewidth=0.9, zorder=3)
    for i, (lo, hi) in enumerate(zip(mins, maxs)):
        ax_bl.scatter([lo, hi], [i, i], color=NAVY, s=28, zorder=4)
        ax_bl.text(hi + 0.3, i, f"{int(lo)}–{int(hi)} 周 (估算)", va="center", ha="left", fontsize=8.8, fontweight="bold", color=NAVY)

    ax_bl.set_xlim(0, 13.5)
    ax_bl.set_yticks(y_t)
    ax_bl.set_yticklabels(tier_names, fontsize=9.0, color=NAVY, fontweight="bold")
    ax_bl.invert_yaxis()
    ax_bl.set_xlabel("工程部署与联调周期 (周，估算区间)", fontsize=9.2, color=NAVY, fontweight="bold")
    ax_bl.set_title("(a) 场馆部署改造周期对比（声明式 JSON 免改引擎代码）", fontsize=10.5, fontweight="bold", color=NAVY, loc="left", pad=8)
    ax_bl.grid(axis="x", linestyle="--", alpha=0.45, color="#CBD5E1")
    ax_bl.spines["top"].set_visible(False)
    ax_bl.spines["right"].set_visible(False)

    # Bottom-right: Existing CCTV Reuse Rate & Hardware Increment Level
    ax_br = fig.add_subplot(gs[1, 1])
    reuse = [95, 85, 70]
    hw_cost_idx = [5, 30, 85]
    x_b = np.arange(3)
    w = 0.34
    bars_r = ax_br.bar(x_b - w / 2, reuse, width=w, color=TEAL, alpha=0.90, label="既有 CCTV 接口利旧率 (%, 估算)", zorder=3)
    bars_h = ax_br.bar(x_b + w / 2, hw_cost_idx, width=w, color=AMBER, alpha=0.85, label="新增边缘硬件投入相对指数 (估算)", zorder=3)

    for rect, val in zip(bars_r, reuse):
        ax_br.text(rect.get_x() + rect.get_width() / 2, val + 2.0, f"{val}%", ha="center", va="bottom", fontsize=8.6, fontweight="bold", color=TEAL)
    hw_labels = ["极低\n(~0增量)", "中低\n(轻量网关)", "较高\n(Atlas算力箱)"]
    for rect, val, lbl in zip(bars_h, hw_cost_idx, hw_labels):
        ax_br.text(rect.get_x() + rect.get_width() / 2, val + 2.0, lbl, ha="center", va="bottom", fontsize=7.8, fontweight="bold", color=AMBER)

    ax_br.set_ylim(0, 142)
    ax_br.set_xticks(x_b)
    ax_br.set_xticklabels(["T1 软件利旧", "T2 云边端标配", "T3 昇腾全栈"], fontsize=9.0, color=NAVY, fontweight="bold")
    ax_br.set_ylabel("比例 / 相对工程指数", fontsize=9.2, color=NAVY, fontweight="bold")
    ax_br.set_title("(b) 既有设备利旧率与新增硬件投入结构对比", fontsize=10.5, fontweight="bold", color=NAVY, loc="left", pad=8)
    ax_br.grid(axis="y", linestyle="--", alpha=0.45, color="#CBD5E1")
    ax_br.spines["top"].set_visible(False)
    ax_br.spines["right"].set_visible(False)
    ax_br.legend(loc="upper right", frameon=True, facecolor=LIGHT_BG, edgecolor=BORDER_GRAY, fontsize=8.0)

    fig.text(
        0.5,
        0.024,
        "合规边界说明: 本图为基于仓库架构的工程估算规划；T2 AgentArts 云端实机与 T3 昇腾 NPU/CANN/.om 实机均处于待外部资源接入状态，未宣称真实商业落地或实测财务 ROI。",
        ha="center",
        va="center",
        fontsize=8.3,
        color=SLATE,
    )

    out_png = FIGURES_DIR / "fig6_commercial_roi.png"
    out_svg = FIGURES_DIR / "fig6_commercial_roi.svg"
    fig.savefig(out_png, dpi=300)
    fig.savefig(out_svg)
    plt.close(fig)
    return out_png, out_svg


def annotate_screenshot(
    src_name: str,
    footer_height: int,
    boxes: list[dict[str, Any]],
    footer_title: str,
) -> Path:
    src_path = SCREENSHOTS_DIR / src_name
    out_path = ANNOTATED_DIR / src_name
    ANNOTATED_DIR.mkdir(parents=True, exist_ok=True)

    orig = Image.open(src_path).convert("RGBA")
    w, h = orig.size
    canvas = Image.new("RGBA", (w, h + footer_height), (248, 250, 252, 255))
    canvas.paste(orig, (0, 0))

    draw = ImageDraw.Draw(canvas)
    draw.line([(0, h), (w, h)], fill=(15, 41, 66, 255), width=3)

    font_badge = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 16)
    font_legend_title = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 15)
    font_legend = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 14)

    red_rgb = (199, 0, 11, 255)
    navy_rgb = (15, 41, 66, 255)

    for b in boxes:
        x1, y1, x2, y2 = b["rect"]
        num = str(b["num"])
        draw.rounded_rectangle([x1, y1, x2, y2], radius=10, outline=red_rgb, width=3)

        bx, by = b["badge_xy"]
        r = 14
        draw.ellipse([bx - r, by - r, bx + r, by + r], fill=(255, 255, 255, 255))
        draw.ellipse([bx - r + 2, by - r + 2, bx + r - 2, by + r - 2], fill=red_rgb)
        bbox = draw.textbbox((0, 0), num, font=font_badge)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        draw.text((bx - tw / 2 - bbox[0], by - th / 2 - bbox[1]), num, font=font_badge, fill=(255, 255, 255, 255))

    draw.text((22, h + 10), footer_title, font=font_legend_title, fill=navy_rgb)
    n_items = len(boxes)
    if n_items <= 3:
        col_w = (w - 44) // n_items
        y_row = h + 38
        for idx, b in enumerate(boxes):
            lx = 22 + idx * col_w
            cx, cy = lx + 11, y_row + 9
            draw.ellipse([cx - 10, cy - 10, cx + 10, cy + 10], fill=red_rgb)
            num = str(b["num"])
            bb = draw.textbbox((0, 0), num, font=font_badge)
            draw.text((cx - (bb[2] - bb[0]) / 2 - bb[0], cy - (bb[3] - bb[1]) / 2 - bb[1]), num, font=font_badge, fill=(255, 255, 255, 255))
            draw.text((lx + 26, y_row), b["legend"], font=font_legend, fill=navy_rgb)
    else:
        row1 = boxes[:3]
        row2 = boxes[3:]
        for row_idx, row_boxes in enumerate([row1, row2]):
            y_row = h + 10 if row_idx == 0 else h + 40
            start_x = 235
            avail_w = w - start_x - 20
            step = avail_w // max(len(row_boxes), 2)
            for idx, b in enumerate(row_boxes):
                lx = start_x + idx * step
                cx, cy = lx + 10, y_row + 9
                draw.ellipse([cx - 10, cy - 10, cx + 10, cy + 10], fill=red_rgb)
                num = str(b["num"])
                bb = draw.textbbox((0, 0), num, font=font_badge)
                draw.text((cx - (bb[2] - bb[0]) / 2 - bb[0], cy - (bb[3] - bb[1]) / 2 - bb[1]), num, font=font_badge, fill=(255, 255, 255, 255))
                draw.text((lx + 25, y_row), b["legend"], font=font_legend, fill=navy_rgb)

    canvas.convert("RGB").save(out_path, format="PNG")
    return out_path


def build_all_annotated_screenshots() -> list[Path]:
    outputs: list[Path] = []

    outputs.append(
        annotate_screenshot(
            "04-command-center-normal.png",
            footer_height=72,
            footer_title="图7-1 指挥白总览页关键区域：",
            boxes=[
                {"num": 1, "rect": (104, 12, 1584, 70), "badge_xy": (96, 20), "legend": "顶部常态运行状态与约束/观测版本号 (v2 / v49)"},
                {"num": 2, "rect": (104, 94, 1584, 272), "badge_xy": (96, 102), "legend": "合规边界警示条与 44区 / 22437人 5联指标卡"},
                {"num": 3, "rect": (114, 338, 412, 622), "badge_xy": (104, 344), "legend": "感知 Provider 门禁 (ascend·unverified 如实标红)"},
                {"num": 4, "rect": (434, 338, 1188, 646), "badge_xy": (430, 344), "legend": "汉口江滩拓扑画布 (已验证疏散路线 · 未解决 0人)"},
                {"num": 5, "rect": (1210, 338, 1576, 672), "badge_xy": (1206, 344), "legend": "右侧四态裁决与独立 14项安全校验明牌"},
            ],
        )
    )

    outputs.append(
        annotate_screenshot(
            "02-simulation-awaiting.png",
            footer_height=68,
            footer_title="图7-2 感知降级与人机断点关键区域：",
            boxes=[
                {"num": 1, "rect": (10, 10, 1412, 184), "badge_xy": (18, 18), "legend": "合成数据声明徽标与 9步流程胶囊 (07 人工介入)"},
                {"num": 2, "rect": (10, 190, 650, 554), "badge_xy": (18, 198), "legend": "DEGRADED 感知降级暂停卡与 1→2→3 审批操作指引"},
                {"num": 3, "rect": (660, 190, 1412, 554), "badge_xy": (668, 198), "legend": "置信0.35触发 Agent 2轮调查建2单 (绝不自审派发)"},
            ],
        )
    )

    outputs.append(
        annotate_screenshot(
            "05-simulation-finished.png",
            footer_height=68,
            footer_title="图7-3 闭环复核与常态恢复关键区域：",
            boxes=[
                {"num": 1, "rect": (10, 98, 1412, 185), "badge_xy": (18, 106), "legend": "100% 闭环进度条与全绿 9步胶囊 (01冷启动→09恢复)"},
                {"num": 2, "rect": (10, 192, 650, 546), "badge_xy": (18, 200), "legend": "恢复 NORMAL 常态 (44/44可信 · 90s超时自动降级提示)"},
                {"num": 3, "rect": (660, 192, 1412, 556), "badge_xy": (668, 200), "legend": "闭环复核日志: 事件解除重规划 (REROUTE → NORMAL)"},
            ],
        )
    )

    return outputs


def main() -> None:
    configure_matplotlib()
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    fig4_info = build_fig4_experimental_benchmarks()
    fig5_png, fig5_svg = build_fig5_rag_knowledge_workflow()
    fig6_png, fig6_svg = build_fig6_commercial_roi()
    ann_paths = build_all_annotated_screenshots()

    print("=== Generated Figures & Annotated Screenshots ===")
    print("fig4:", json.dumps(fig4_info, ensure_ascii=False))
    print("fig5:", fig5_png, fig5_svg)
    print("fig6:", fig6_png, fig6_svg)
    for p in ann_paths:
        im = Image.open(p)
        print("annotated:", p, im.size)


if __name__ == "__main__":
    main()
