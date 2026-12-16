#!/usr/bin/env python3
"""
Generate publication-grade IEEE Transactions vector PDF + PNG figures (Figs. 4-8)
directly from verified raw repository, Colab CPU (E1/E2), and Colab L4 GPU (E3) JSONs.
Zero synthetic fabrication.
"""
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpec, GridSpecFromSubplotSpec
import numpy as np

ROOT = Path(r"e:\Projects\skyguard-evacuation")
OUT = ROOT / "paper" / "figures"
OUT.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["DejaVu Sans", "Arial", "Helvetica"],
    "font.size": 8.0,
    "axes.titlesize": 8.6,
    "axes.titleweight": "bold",
    "axes.labelsize": 7.8,
    "xtick.labelsize": 7.0,
    "ytick.labelsize": 7.0,
    "legend.fontsize": 6.4,
    "axes.linewidth": 0.7,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "grid.linewidth": 0.45,
    "grid.linestyle": "--",
    "grid.alpha": 0.35,
    "savefig.dpi": 300,
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
})

NAVY = "#1B365D"
TEAL = "#0F766E"
AMBER = "#B45309"
CRIMSON = "#B91C1C"
SLATE = "#475569"
BLUE = "#2563EB"
PURPLE = "#6D28D9"


def save_fig(fig, name: str):
    fig.savefig(OUT / f"{name}.pdf", bbox_inches="tight", pad_inches=0.04)
    fig.savefig(OUT / f"{name}.png", dpi=260, bbox_inches="tight", pad_inches=0.04)
    plt.close(fig)


def make_fig4_hankou_stochastic_ctm():
    e1 = json.loads((ROOT / "evaluation" / "paper_tits_2026" / "e1_summary.json").read_text(encoding="utf-8"))
    v752 = json.loads((ROOT / "evaluation" / "realworld_hankou" / "v752" / "benchmark-summary.json").read_text(encoding="utf-8"))

    fig, axes = plt.subplots(1, 4, figsize=(7.15, 2.20))

    # Panel (a): V7.5.2 ST-02 Completed Evacuees
    ax = axes[0]
    st_labels = ["STATIC", "GREEDY", "V73", "V74"]
    st_keys = ["STATIC_SHORTEST_PATH", "GREEDY_DYNAMIC", "V73_STABILITY", "V74_COMMITMENT"]
    st02_means = [v752["summaries"]["ST-02"][k]["completed_persons"]["mean"] / 1000.0 for k in st_keys]
    st02_sds = [v752["summaries"]["ST-02"][k]["completed_persons"]["std"] / 1000.0 for k in st_keys]
    cols = [SLATE, TEAL, BLUE, CRIMSON]
    x = np.arange(len(st_labels))
    ax.bar(x, st02_means, yerr=st02_sds, capsize=2.3, color=cols, alpha=0.88, width=0.60, error_kw={"lw": 0.8})
    ax.set_xticks(x)
    ax.set_xticklabels(st_labels, rotation=22, ha="right")
    ax.set_ylabel("Completed (k evac.)")
    ax.set_title("(a) ST-02 (60 min, ±1 SD)")
    ax.set_ylim(0, 76)
    ax.grid(True, axis="y")

    # Panel (b): Colab E1 SC-1 Holiday Peak Makespan vs Route Switches
    ax = axes[1]
    e1_keys = ["STATIC_SHORTEST", "GREEDY_DYNAMIC", "MPC_V73_STABILITY", "MPC_V74_COMMITMENT", "MPC_PARETO_GATED"]
    e1_lbls = ["Static", "Greedy", "V73", "V74", "Pareto-G"]
    e1_cols = [SLATE, TEAL, BLUE, CRIMSON, AMBER]
    mks = [e1["summary"]["SC-1"][k]["makespan_min"]["mean"] for k in e1_keys]
    sws = [e1["summary"]["SC-1"][k]["route_switches"]["mean"] for k in e1_keys]
    for sw, mk, lbl, col in zip(sws, mks, e1_lbls, e1_cols):
        ax.scatter([sw], [mk], color=col, s=44, zorder=4)
    ann_b = {
        "Static": (35, 173.5),
        "V74": (250, 170.0),
        "V73": (195, 157.5),
        "Pareto-G": (345, 146.5),
        "Greedy": (605, 143.2),
    }
    for sw, mk, lbl, col in zip(sws, mks, e1_lbls, e1_cols):
        tx, ty = ann_b[lbl]
        tag = lbl
        if lbl == "Static":
            tag = "Static* (30/30)"
            ax.scatter([sw], [mk], facecolors="white", edgecolors=col, linewidths=1.4, s=50, zorder=5)
        elif lbl == "V74":
            tag = "V74* (2/30)"
            ax.scatter([sw], [mk], facecolors="white", edgecolors=col, linewidths=1.4, s=50, zorder=5)
        ax.annotate(tag, (sw, mk), xytext=(tx, ty), fontsize=5.8, color=col, fontweight="bold",
                    arrowprops=dict(arrowstyle="-", color=col, lw=0.55, alpha=0.7))
    ax.set_xlabel("Route Switches (SC-1)")
    ax.set_ylabel("Makespan (min)")
    ax.set_title("(b) E1 SC-1 (*Censored)")
    ax.set_xlim(-65, 860)
    ax.set_ylim(140, 188)
    ax.grid(True)

    # Panel (c): Colab E1 SC-2 Blockade Recovery Trap vs Pareto-Gated
    ax = axes[2]
    sc2_mks = [e1["summary"]["SC-2"][k]["makespan_min"]["mean"] for k in e1_keys]
    sc2_sds = [e1["summary"]["SC-2"][k]["makespan_min"]["sd"] for k in e1_keys]
    x2 = np.arange(len(e1_lbls))
    ax.bar(x2, sc2_mks, yerr=sc2_sds, capsize=2.2, color=e1_cols, alpha=0.88, width=0.60, error_kw={"lw": 0.8})
    ax.set_xticks(x2)
    ax.set_xticklabels(["Stat.", "Grdy", "V73", "V74", "Gate"], rotation=22, ha="right")
    ax.set_ylabel("Makespan (min)")
    ax.set_title("(c) E1 SC-2 (±1 SD)")
    ax.set_ylim(0, 168)
    ax.annotate("-70.5 min", xy=(4, 70), xytext=(3.82, 108), fontsize=6.2, color=AMBER, fontweight="bold",
                ha="center", bbox=dict(boxstyle="round,pad=0.14", fc="white", ec="none", alpha=0.88),
                arrowprops=dict(arrowstyle="->", color=AMBER, lw=0.85))
    ax.grid(True, axis="y")

    # Panel (d): SC-5 Python validate_dynamic() Fault Injection Gate (120 trials)
    ax = axes[3]
    sc5 = e1["sc5_fault_injection"]["by_class"]
    cls_keys = ["unknown_corridor_leak", "closed_exit_race", "capacity_overrun_flag", "stale_conflict_sensor"]
    cls_lbls = ["Unk.\nCorr.", "Closed\nExit", "Dens.\nOver.", "Stale/\nConf."]
    ung = [sc5[k]["ungated_unsafe"] for k in cls_keys]
    sky = [sc5[k]["skyguard_blocked"] for k in cls_keys]
    x3 = np.arange(len(cls_keys))
    ax.bar(x3 - 0.18, ung, width=0.34, color=CRIMSON, alpha=0.85, label="Ungated (Constr.)")
    ax.bar(x3 + 0.18, sky, width=0.34, color=TEAL, alpha=0.90, label="validate_dynamic")
    ax.set_xticks(x3)
    ax.set_xticklabels(cls_lbls, fontsize=6.3)
    ax.set_ylabel("Trials (of 30): Unsafe / Blocked")
    ax.set_title("(d) SC-5 Python Gate")
    ax.set_ylim(0, 45)
    ax.legend(loc="upper right", fontsize=5.4, frameon=True)
    ax.grid(True, axis="y")

    plt.tight_layout(w_pad=0.85)
    save_fig(fig, "fig4_hankou_stochastic_ctm")


def _tier_rank(rid: str) -> int:
    if "_GATE_" in rid:
        return 0
    if "_L1_" in rid:
        return 1
    if "_L2_" in rid:
        return 2
    return 3


def make_fig5_l4_spatiotemporal_ctm():
    e3a = json.loads((ROOT / "evaluation" / "paper_tits_2026_l4" / "e3a_spatiotemporal_ctm.json").read_text(encoding="utf-8"))
    e3b = json.loads((ROOT / "evaluation" / "paper_tits_2026_l4" / "e3b_gpu_permutation_audit.json").read_text(encoding="utf-8"))

    reg_order = e3a["region_order"]
    perm_idx = sorted(range(len(reg_order)), key=lambda i: (_tier_rank(reg_order[i]), reg_order[i]))
    v73_mat = np.array(e3a["heatmaps_seed20261201"]["SC-2"]["MPC_V73_STABILITY"])[perm_idx, :155]
    par_mat = np.array(e3a["heatmaps_seed20261201"]["SC-2"]["MPC_PARETO_GATED"])[perm_idx, :155]
    vmax = max(float(v73_mat.max()), float(par_mat.max()), 0.36)

    fig = plt.figure(figsize=(7.25, 2.58))
    outer = GridSpec(1, 3, width_ratios=[1.22, 1.05, 0.96], wspace=0.52)

    # Panel (a): Dual stacked spatiotemporal density heatmaps (SC-2 seed 20261201)
    gs_a = GridSpecFromSubplotSpec(2, 1, subplot_spec=outer[0], hspace=0.28)
    ax_top = fig.add_subplot(gs_a[0])
    ax_bot = fig.add_subplot(gs_a[1], sharex=ax_top)

    for ax, mat, ttl in [
        (ax_top, v73_mat, "(a1) SC-2 V73 Trap (126.50 min)"),
        (ax_bot, par_mat, "(a2) SC-2 Pareto-G (60.25 min)"),
    ]:
        im = ax.imshow(mat, aspect="auto", cmap="YlOrRd", vmin=0.0, vmax=vmax, origin="upper", interpolation="nearest")
        for y_div in [10.5, 21.5, 32.5]:
            ax.axhline(y_div, color="white", lw=0.65, alpha=0.85)
        ax.axvline(5, color=NAVY, ls="--", lw=0.8)
        ax.axvline(20, color=NAVY, ls="--", lw=0.8)
        ax.set_yticks([5, 16, 27, 38])
        ax.set_yticklabels(["Gate", "L1", "L2", "L3"], fontsize=6.2)
        ax.set_title(ttl, fontsize=7.5, pad=2.5)
        ax.spines["top"].set_visible(True)
        ax.spines["right"].set_visible(True)

    plt.setp(ax_top.get_xticklabels(), visible=False)
    ax_bot.set_xlabel("Simulation Time (min)")
    ax_top.text(23, 8.2, "Closed\n5-20m", color=NAVY, fontsize=5.5, fontweight="bold", ha="left")
    cbar = fig.colorbar(im, ax=[ax_top, ax_bot], fraction=0.048, pad=0.03)
    cbar.ax.tick_params(labelsize=5.8)
    cbar.ax.set_title(r"$\rho$", fontsize=6.6, pad=2.0)

    # Panel (b): 30-seed mean cumulative evacuation curves ± 95% empirical envelope (SC-2)
    ax_b = fig.add_subplot(outer[1])
    t_grid = np.array(e3a["minute_grid_curves"][:155])
    sc2_curves = e3a["cumulative_curves_30seeds"]["SC-2"]
    for st, lbl, col, ls in [
        ("GREEDY_DYNAMIC", "Greedy", TEAL, "-"),
        ("MPC_PARETO_GATED", "Pareto-G", AMBER, "-"),
        ("STATIC_SHORTEST", "Static", SLATE, ":"),
        ("MPC_V73_STABILITY", "V73 Trap", BLUE, "--"),
        ("MPC_V74_COMMITMENT", "V74 Trap", CRIMSON, "-."),
    ]:
        m = np.array(sc2_curves[st]["mean"][:155]) / 1000.0
        lo = np.array(sc2_curves[st]["p025"][:155]) / 1000.0
        hi = np.array(sc2_curves[st]["p975"][:155]) / 1000.0
        ax_b.plot(t_grid, m, color=col, ls=ls, lw=1.3, label=lbl)
        if st in ("MPC_PARETO_GATED", "MPC_V73_STABILITY"):
            ax_b.fill_between(t_grid, lo, hi, color=col, alpha=0.14)
    ax_b.axvspan(5, 20, color=CRIMSON, alpha=0.08, label="Closed 5-20m")
    ax_b.set_xlabel("Simulation Time (min)")
    ax_b.set_ylabel("Completed (k evac.)")
    ax_b.set_title("(b) SC-2 Traces (300/300 SC-1/2 Parity)", fontsize=7.8)
    ax_b.set_xlim(0, 152)
    ax_b.set_ylim(0, 72)
    ax_b.legend(loc="lower right", fontsize=5.3, ncol=2, frameon=True)
    ax_b.grid(True)

    # Panel (c): NVIDIA L4 20,000-perm vs 2,000-perm Holm significance convergence
    ax_c = fig.add_subplot(outer[2])
    tests_focus = [
        ("SC-2", "MPC_PARETO_GATED - MPC_V73_STABILITY", "makespan_min", "SC2 G-V73\n(mk)"),
        ("SC-2", "MPC_PARETO_GATED - GREEDY_DYNAMIC", "route_switches", "SC2 G-Grdy\n(sw)"),
        ("SC-2", "MPC_PARETO_GATED - GREEDY_DYNAMIC", "makespan_min", "SC2 G-Grdy\n(mk, ns)"),
        ("SC-1", "MPC_PARETO_GATED - GREEDY_DYNAMIC", "makespan_min", "SC1 G-Grdy\n(mk)"),
        ("SC-1", "MPC_PARETO_GATED - MPC_V73_STABILITY", "makespan_min", "SC1 G-V73\n(mk, ns)"),
    ]
    lookup = {(r["scenario_id"], r["pair"], r["metric"]): r for r in e3b["paired_tests"]}
    y2k, y20k, ylbls = [], [], []
    for sc_id, pair, met, lbl in tests_focus:
        r = lookup[(sc_id, pair, met)]
        y2k.append(-np.log10(max(r["p_holm_2k"], 1e-6)))
        y20k.append(-np.log10(max(r["p_holm_20k"], 1e-6)))
        ylbls.append(lbl)
    yc = np.arange(len(ylbls))
    ax_c.barh(yc - 0.17, y2k, height=0.32, color=SLATE, alpha=0.82, label="Frozen 2k")
    ax_c.barh(yc + 0.17, y20k, height=0.32, color=NAVY, alpha=0.92, label="L4 20k")
    ax_c.axvline(-np.log10(0.05), color=CRIMSON, ls="--", lw=1.0, label="Holm 0.05")
    ax_c.set_yticks(yc)
    ax_c.set_yticklabels(ylbls, fontsize=5.9)
    ax_c.invert_yaxis()
    ax_c.set_xlabel(r"$-\log_{10}(p_{\mathrm{holm}})$")
    ax_c.set_title("(c) L4 Perm. (100/100 Match)", fontsize=7.8)
    ax_c.set_xlim(0, 2.75)
    ax_c.legend(loc="lower right", fontsize=5.2, frameon=True)
    ax_c.grid(True, axis="x")

    fig.subplots_adjust(left=0.055, right=0.988, top=0.90, bottom=0.17)
    save_fig(fig, "fig5_l4_spatiotemporal_ctm")


def make_fig6_pareto_stability():
    stab = json.loads((ROOT / "evaluation" / "v75" / "v75-final-20261110" / "stability_summary.json").read_text(encoding="utf-8"))
    mo = json.loads((ROOT / "evaluation" / "v75" / "v75-final-20261110" / "multiobjective_summary.json").read_text(encoding="utf-8"))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.15, 2.50))

    overall = stab["overall"]
    strategies = [
        ("mpc_standard", "Standard MPC", TEAL, "o"),
        ("mpc_global_commitment", "Global Commit", BLUE, "s"),
        ("mpc_adaptive_v73", "Adaptive V7.3", NAVY, "^"),
        ("mpc_region_selective", "Region-Sel. (Neg.)", CRIMSON, "X"),
        ("mpc_risk_adaptive_commit", "Risk-Adapt.", PURPLE, "d"),
        ("mpc_capacity_aware", "Cap.-Aware (Neg.)", "#DC2626", "v"),
        ("mpc_emergency_release", "Emerg. Release", "#0284C7", "P"),
        ("mpc_emergency_recovery", "Emerg. Recovery", "#059669", "*"),
        ("mpc_pareto_gate", "Pareto Gate", AMBER, "D"),
    ]
    ann_p = {
        "Standard MPC": (3560, 19.35),
        "Global Commit": (1030, 23.02),
        "Adaptive V7.3": (1520, 24.48),
        "Region-Sel. (Neg.)": (1950, 23.95),
        "Risk-Adapt.": (3140, 21.88),
        "Cap.-Aware (Neg.)": (2450, 19.62),
        "Emerg. Release": (2560, 20.42),
        "Emerg. Recovery": (2380, 22.85),
        "Pareto Gate": (1540, 20.30),
    }
    for key, lbl, col, mk in strategies:
        sw = overall[key]["switch_persons"]["mean"]
        q = overall[key]["queue_person_minutes"]["mean"] / 1000.0
        un = overall[key]["unserved"]["mean"]
        ax1.scatter([sw], [q], color=col, marker=mk, s=50 if mk != "*" else 74, zorder=5,
                    edgecolors="black" if un == 0 else "none", linewidths=0.5)
        tx, ty = ann_p[lbl]
        ax1.annotate(lbl, (sw, q), xytext=(tx, ty), fontsize=5.8, color=col,
                     arrowprops=dict(arrowstyle="-", color=col, lw=0.55, alpha=0.7))

    for pkey, plbl, pmk, (kx, ky) in [
        ("pareto_stability", "Offline Knee (Stab.)", "P", (1020, 24.72)),
        ("pareto_efficiency", "Offline Knee (Eff.)", "P", (2550, 20.90)),
    ]:
        ps = mo["selection_summary"][pkey]
        ax1.scatter([ps["switch_persons"]], [ps["queue_person_minutes"] / 1000.0],
                    color="black", marker=pmk, s=48, zorder=6)
        ax1.annotate(plbl, (ps["switch_persons"], ps["queue_person_minutes"] / 1000.0),
                     xytext=(kx, ky), fontsize=5.7, color="black", style="italic",
                     arrowprops=dict(arrowstyle="-", color="black", lw=0.5, alpha=0.6))

    ax1.set_xlabel("Cumulative Switch Exposure (person-switches)")
    ax1.set_ylabel("Cumulative Queue (k p·min)")
    ax1.set_title("(a) Track B/D Queue vs. Switch Exposure (n=240)")
    ax1.set_xlim(950, 4200)
    ax1.set_ylim(19.2, 25.15)
    ax1.grid(True)

    # Panel (b): Unserved vs Peak Density across strategies
    keys_b = ["mpc_standard", "mpc_global_commitment", "mpc_adaptive_v73", "mpc_region_selective",
              "mpc_risk_adaptive_commit", "mpc_capacity_aware", "mpc_emergency_recovery", "mpc_pareto_gate"]
    lbls_b = ["Std", "Gbl-C", "Adp73", "Reg-S*", "Rsk-A", "Cap-A*", "Emg-R", "Prt-G"]
    uns = [overall[k]["unserved"]["mean"] for k in keys_b]
    dens = [overall[k]["max_density"]["mean"] for k in keys_b]
    xb = np.arange(len(keys_b))
    ax2_r = ax2.twinx()
    ax2_r.spines["top"].set_visible(False)
    ax2.bar(xb - 0.18, uns, width=0.34, color=CRIMSON, alpha=0.82, label="Unserved Evacuees")
    ax2_r.bar(xb + 0.18, dens, width=0.34, color=NAVY, alpha=0.82, label="Peak Density (p/m²)")
    ax2_r.axhline(2.17, color=AMBER, ls="--", lw=1.0, label="Fruin LOS-F (2.17)")
    ax2.set_xticks(xb)
    ax2.set_xticklabels(lbls_b, rotation=24, ha="right", fontsize=6.6)
    ax2.set_ylabel("Mean Unserved Evacuees", color=CRIMSON)
    ax2_r.set_ylabel("Mean Peak Density (p/m²)", color=NAVY)
    ax2.set_title("(b) Residual Unserved vs. Density Cost (*Neg.)")
    ax2.set_ylim(0, 21)
    ax2_r.set_ylim(0, 2.95)
    lines1, labels1 = ax2.get_legend_handles_labels()
    lines2, labels2 = ax2_r.get_legend_handles_labels()
    ax2.legend(lines1 + lines2, labels1 + labels2, loc="upper right", fontsize=5.8, frameon=True)
    ax2.grid(True, axis="y")

    plt.tight_layout(w_pad=1.5)
    save_fig(fig, "fig6_pareto_stability")


def make_fig7_detection_fusion_perception():
    det = json.loads((ROOT / "evaluation" / "v75" / "v75-final-20261110" / "detection_summary.json").read_text(encoding="utf-8"))
    fus = json.loads((ROOT / "evaluation" / "v75" / "v75-final-20261110" / "fusion_summary.json").read_text(encoding="utf-8"))
    e2 = json.loads((ROOT / "evaluation" / "paper_tits_2026" / "e2_summary.json").read_text(encoding="utf-8"))
    e3c = json.loads((ROOT / "evaluation" / "paper_tits_2026_l4" / "e3c_l4_perception_surface.json").read_text(encoding="utf-8"))

    fig, axes = plt.subplots(1, 4, figsize=(7.15, 2.25))

    # Panel (a): Track A Detector F1 vs No-change FPR
    ax = axes[0]
    d_keys = ["naive3sigma", "cusum", "adaptive_cusum", "sprt", "dual_persist1", "dual_no_multisensor", "reliability_dual"]
    d_lbls = ["3sig", "CUS", "A-CUS", "SPRT", "No-Per", "No-Mlt", "Rel-D"]
    fprs = [det["summary"][k]["aggregate"]["false_positive_rate"] * 100.0 for k in d_keys]
    f1s = [det["summary"][k]["aggregate"]["f1"] for k in d_keys]
    xd = np.arange(len(d_keys))
    ax.bar(xd, fprs, color=[SLATE]*4 + [AMBER, CRIMSON, TEAL], alpha=0.88, width=0.62)
    ax.set_xticks(xd)
    ax.set_xticklabels(d_lbls, rotation=32, ha="right", fontsize=6.0)
    ax.set_ylabel("No-Change FPR (%)")
    ax.set_title("(a) Track A FPR")
    ax.set_ylim(0, 46)
    for i, (fp, f1) in enumerate(zip(fprs, f1s)):
        ax.text(i, fp + 1.0, f"{f1:.2f}", ha="center", fontsize=5.2)
    ax.grid(True, axis="y")

    # Panel (b): Track E Multi-Sensor Fusion Trade-Off
    ax = axes[1]
    f_keys = ["best_single", "mean", "median", "reliability_weighted", "pipeline"]
    f_lbls = ["B-1", "Mean", "Med", "Rel-W", "Pipe"]
    acc = [fus["overall"][k]["decision_accuracy"] * 100.0 for k in f_keys]
    uns = [fus["overall"][k]["unsafe_fuse_rate_on_strict"] * 100.0 for k in f_keys]
    avail = [fus["overall"][k]["availability"] * 100.0 for k in f_keys]
    xf = np.arange(len(f_keys))
    ax.bar(xf - 0.25, acc, width=0.25, color=NAVY, label="Acc")
    ax.bar(xf, avail, width=0.25, color=TEAL, label="Avail")
    ax.bar(xf + 0.25, uns, width=0.25, color=CRIMSON, label="Unsafe")
    ax.set_xticks(xf)
    ax.set_xticklabels(f_lbls, rotation=24, ha="right", fontsize=6.1)
    ax.set_ylabel("Rate (%)")
    ax.set_title("(b) Track E Fusion")
    ax.set_ylim(0, 148)
    ax.legend(loc="upper right", fontsize=5.1, frameon=True, ncol=2)
    ax.grid(True, axis="y")

    # Panel (c): Colab E2 ShanghaiTech P2PNet Error Propagation Sweep
    ax = axes[2]
    taus = [f"{t:.2f}" for t in e2["tau_grid"]]
    avail_sg = [e2["summary"][t]["SKYGUARD_FAIL_CLOSED"]["availability"]["mean"] * 100.0 for t in taus]
    uns_sg = [e2["summary"][t]["SKYGUARD_FAIL_CLOSED"]["unsafe_under_est_rate"]["mean"] * 1000.0 for t in taus]
    uns_uncal = e2["summary"]["0.60"]["UNCALIBRATED_SINGLE"]["unsafe_under_est_rate"]["mean"] * 1000.0
    uns_med = e2["summary"]["0.60"]["NAIVE_MEDIAN_FUSION"]["unsafe_under_est_rate"]["mean"] * 1000.0

    ax.plot(avail_sg, uns_sg, "-o", color=TEAL, lw=1.35, ms=4.0, label="SkyGuard")
    offsets = {"0.90": (-2.0, 0.42), "0.80": (-2.0, 0.42), "0.70": (-13.0, 0.55),
               "0.60": (-4.0, 0.85), "0.50": (4.0, 0.45), "0.40": (7.0, 0.12)}
    for t, av, un in zip(taus, avail_sg, uns_sg):
        dx, dy = offsets.get(t, (0, 0.3))
        ax.annotate(t, (av, un), xytext=(av + dx, un + dy), fontsize=5.4, color=NAVY,
                    arrowprops=dict(arrowstyle="-", color=NAVY, lw=0.45, alpha=0.6))
    ax.axhline(uns_uncal, color=CRIMSON, ls="--", lw=0.95, label=f"Single ({uns_uncal:.2f})")
    ax.axhline(uns_med, color=AMBER, ls=":", lw=1.05, label=f"Median ({uns_med:.2f})")
    ax.set_xlabel("Availability (%)")
    ax.set_ylabel("Unsafe / 1k obs")
    ax.set_title("(c) E2 Sweep (540)")
    ax.set_xlim(5, 102)
    ax.set_ylim(-0.2, 5.6)
    ax.legend(loc="center left", fontsize=5.1, frameon=True)
    ax.grid(True)

    # Panel (d): Colab L4 GPU E3-C 110M-Sample Phase Surface (tau_c x p_fault)
    ax = axes[3]
    tau_g = np.array(e3c["tau_grid"])
    pf_g = np.array(e3c["pfault_grid"])
    n_pf, n_tau = len(pf_g), len(tau_g)
    unsafe_10k = np.zeros((n_pf, n_tau))
    avail_mat = np.zeros((n_pf, n_tau))
    for i, r in enumerate(e3c["surface"]):
        ip = i // n_tau
        it = i % n_tau
        unsafe_10k[ip, it] = r["unsafe_total_rate"] * 10000.0
        avail_mat[ip, it] = r["availability"] * 100.0

    dtau = float(tau_g[1] - tau_g[0]) / 2.0
    dpf = float(pf_g[1] - pf_g[0]) / 2.0
    im = ax.imshow(unsafe_10k, origin="lower", aspect="auto", cmap="YlGnBu_r",
                   extent=[float(tau_g[0]) - dtau, float(tau_g[-1]) + dtau,
                           float(pf_g[0]) - dpf, float(pf_g[-1]) + dpf],
                   vmin=0.0, vmax=float(unsafe_10k.max()))
    T_grid, P_grid = np.meshgrid(tau_g, pf_g)
    cs = ax.contour(T_grid, P_grid, avail_mat, levels=[50, 65, 80], colors=["white", "gold", "#A7F3D0"],
                    linewidths=0.95, linestyles=["--", "-", ":"])
    ax.clabel(cs, fmt="%d%%", fontsize=5.4, inline=True)
    ax.scatter([0.60], [0.28], marker="*", s=62, color=CRIMSON, edgecolors="white", linewidths=0.6, zorder=6)
    ax.annotate("(0.60, 0.28)", (0.60, 0.28), xytext=(0.40, 0.41), fontsize=5.3, color="white", fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.14", fc=NAVY, ec="none", alpha=0.82),
                arrowprops=dict(arrowstyle="->", color="white", lw=0.75))
    ax.set_xlabel(r"Conf. Threshold $\tau_c$")
    ax.set_ylabel(r"Fault Prob. $p_{\mathrm{fault}}$")
    ax.set_title(r"(d) L4 4.4M$\times$25 (/10k)")
    ax.spines["top"].set_visible(True)
    ax.spines["right"].set_visible(True)
    cbar = fig.colorbar(im, ax=ax, fraction=0.048, pad=0.03)
    cbar.ax.tick_params(labelsize=5.6)

    plt.tight_layout(w_pad=0.95)
    save_fig(fig, "fig7_detection_fusion_perception")


def make_fig8_voi_and_latency():
    voi = json.loads((ROOT / "evaluation" / "voi-v2" / "2026-11-08T17-00-16-896Z" / "experiment_a_fair.json").read_text(encoding="utf-8"))
    e1 = json.loads((ROOT / "evaluation" / "paper_tits_2026" / "e1_summary.json").read_text(encoding="utf-8"))
    stb = json.loads((ROOT / "evaluation" / "v75" / "v75-final-20261110" / "stability_summary.json").read_text(encoding="utf-8"))

    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(7.15, 2.25))

    # Panel (a): V6.4 Fair VoI Risk Reduction vs Cost & Efficiency
    s = voi["summary"]
    v_keys = ["single", "fixed", "heuristic", "random", "multi"]
    v_lbls = ["Single", "Fixed", "Heuristic", "Random", "Multi-Region"]
    v_cols = [SLATE, PURPLE, AMBER, BLUE, TEAL]
    ben = [s[k]["benefit"]["mean"] for k in v_keys]
    cost = [s[k]["cost"]["mean"] for k in v_keys]
    eff = [s[k]["efficiency"]["mean"] for k in v_keys]
    for lbl, c, b, e, col in zip(v_lbls, cost, ben, eff, v_cols):
        ax1.scatter([c], [b], color=col, s=46, zorder=5)
        ox, oy = 0.015, -0.008
        if lbl == "Heuristic":
            ox, oy = 0.018, 0.006
        elif lbl == "Multi-Region":
            ox, oy = -0.23, -0.025
        elif lbl == "Random":
            ox, oy = -0.09, 0.014
        elif lbl == "Single":
            ox, oy = -0.055, 0.016
        elif lbl == "Fixed":
            ox, oy = 0.02, -0.012
        ax1.annotate(f"{lbl}\n({e:.3f})", (c, b), xytext=(c + ox, b + oy), fontsize=5.7, color=col, fontweight="bold")
    ax1.set_xlabel("Mean Investigation Cost")
    ax1.set_ylabel("Mean Risk Reduction")
    ax1.set_title("(a) V6.4 Fair VoI (n=1,200)")
    ax1.set_xlim(0.02, 0.67)
    ax1.set_ylim(0.0, 0.21)
    ax1.grid(True)

    # Panel (b): Colab E1 Per-Control-Tick Wall Time (ms/tick, Python, ±1 SD)
    e1_keys = ["STATIC_SHORTEST", "GREEDY_DYNAMIC", "MPC_V73_STABILITY", "MPC_V74_COMMITMENT", "MPC_PARETO_GATED"]
    e1_lbls = ["Stat.", "Greedy", "V73", "V74", "Pareto-G"]
    e1_m = [e1["summary"]["SC-1"][k]["solve_ms_mean"]["mean"] for k in e1_keys]
    e1_sd = [e1["summary"]["SC-1"][k]["solve_ms_mean"]["sd"] for k in e1_keys]
    x2 = np.arange(len(e1_lbls))
    ax2.bar(x2, e1_m, yerr=e1_sd, capsize=2.2, color=[SLATE, TEAL, BLUE, CRIMSON, AMBER], alpha=0.88, width=0.58)
    ax2.set_xticks(x2)
    ax2.set_xticklabels(e1_lbls, rotation=22, ha="right", fontsize=6.5)
    ax2.set_ylabel("Wall Time (ms/tick)")
    ax2.set_title("(b) E1 SC-1 (ms/tick, Python)")
    ax2.set_ylim(0, 1.45)
    ax2.grid(True, axis="y")

    # Panel (c): V7.5 Cumulative Per-Run Solve Time (ms/run, TypeScript, ±1 SD)
    v75_keys = ["legacy_static", "mpc_standard", "mpc_adaptive_v73", "mpc_emergency_recovery", "mpc_pareto_gate"]
    v75_lbls = ["Static", "Std MPC", "Adp V73", "Emg-Rec", "Pareto-G"]
    v75_m = [stb["overall"][k]["solve_ms"]["mean"] for k in v75_keys]
    v75_sd = [stb["overall"][k]["solve_ms"]["sd"] for k in v75_keys]
    x3 = np.arange(len(v75_lbls))
    ax3.bar(x3, v75_m, yerr=v75_sd, capsize=2.2, color=[SLATE, TEAL, NAVY, "#059669", AMBER], alpha=0.88, width=0.58)
    ax3.set_xticks(x3)
    ax3.set_xticklabels(v75_lbls, rotation=22, ha="right", fontsize=6.5)
    ax3.set_ylabel("Cumul. Solve Time (ms/run)")
    ax3.set_title("(c) V7.5 (ms/run, TS Horizon)")
    ax3.set_ylim(0, 62)
    ax3.grid(True, axis="y")

    plt.tight_layout(w_pad=0.95)
    save_fig(fig, "fig8_voi_and_latency")


if __name__ == "__main__":
    make_fig4_hankou_stochastic_ctm()
    make_fig5_l4_spatiotemporal_ctm()
    make_fig6_pareto_stability()
    make_fig7_detection_fusion_perception()
    make_fig8_voi_and_latency()
    print("Generated cohesive Figs 4-8 PDF+PNG (including L4 E3 Fig 5 & Fig 7d) successfully.")
