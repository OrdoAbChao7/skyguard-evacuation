#!/usr/bin/env python3
"""Build publication-grade Fig. 2 combining the 2.5D isometric elevation cutaway (left)
with an exact JSON-rendered 44-zone / 78-corridor / 11-exit network & stress overlay (right)."""
import json
import pathlib
import numpy as np
from PIL import Image
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Circle
from matplotlib.lines import Line2D

ROOT = pathlib.Path(__file__).resolve().parents[2]
ORIG = ROOT / "paper" / ".aris" / "gflow_orig" / "fig2_hankou_topology.jpg"
OUT = ROOT / "paper" / "figures" / "fig2_hankou_topology.jpg"

BASE_JSON = ROOT / "data" / "scenarios" / "hankou-marshland-v752-base.json"
STRESS_JSON = ROOT / "data" / "scenarios" / "hankou-v752-stress.json"


def build():
    base = json.loads(BASE_JSON.read_text(encoding="utf-8"))
    stress = json.loads(STRESS_JSON.read_text(encoding="utf-8"))
    st_map = {s["scenario_id"]: s for s in stress["scenarios"]}

    # Parse exact stress elements from JSON
    st02_closed_exits = set()
    for ev in st_map["ST-02"]["events"]:
        if ev["action"] == "close":
            st02_closed_exits.update(ev.get("exit_ids", []))
    st04_closed_corridors = set()
    st04_closed_exits = set()
    for ev in st_map["ST-04"]["events"]:
        if ev["action"] == "close":
            st04_closed_corridors.update(ev.get("corridor_ids", []))
            st04_closed_exits.update(ev.get("exit_ids", []))
    st05_prefixes = tuple(st_map["ST-05"]["sensor_profile"]["degraded_region_prefixes"])

    orig = Image.open(ORIG).convert("RGB")
    W, H = orig.size  # 2720 x 1530

    # Right card geometry matching left card (y=202..1479, x=1381..2668)
    cx0, cy0, cx1, cy1 = 1372, 194, 2678, 1488
    cw, ch = cx1 - cx0, cy1 - cy0

    dpi = 200
    fig = plt.figure(figsize=(cw / dpi, ch / dpi), dpi=dpi)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")

    # Background card with subtle rounded border matching left panel
    fig.patch.set_facecolor("#FFFFFF")
    card = FancyBboxPatch(
        (0.6, 0.8), 98.8, 98.4,
        boxstyle="round,pad=0.3,rounding_size=2.0",
        facecolor="#F4F8FB", edgecolor="#BCCAD6", linewidth=1.35, zorder=0
    )
    ax.add_patch(card)

    # Panel title matching "(a) 4-Tier Floodplain Elevation Cutaway"
    ax.text(50.0, 94.3, "(b) 44-Zone / 78-Corridor Graph & Stress Overlays",
            ha="center", va="center", fontsize=11.8, fontweight="bold", color="#0F2942")

    # Subtitle & ST-02 summary (compact font so zero border clipping)
    total_exit_cap = sum(e["capacity_per_min"] or 0 for e in base["exits"])
    ax.text(50.0, 89.6,
            f"11 Exits ({total_exit_cap:,} p/min) | Primary Open: G01,G05,G07,G10 (4,360->1,090 p/min in ST-02) | 7 Closed (t=5m)",
            ha="center", va="center", fontsize=6.05, color="#1F4E5F", fontweight="bold")

    # Coordinate mapping for 11 columns S01..S11 (generous left margin for unknown corridor badge)
    xs = {col: 15.2 + (col - 1) * 7.85 for col in range(1, 12)}
    ys = {"RIVER": 18.0, "ECO": 40.0, "CREST": 61.2, "PLAZA": 79.4}

    def region_pos(rid):
        if rid.startswith("R_GATE_"):
            col = int(rid.split("_")[2])
            return xs[col], ys["PLAZA"], col, "PLAZA"
        parts = rid.split("_")
        col = int(parts[1][1:])
        tier = parts[3]  # CREST, ECO, RIVER
        return xs[col], ys[tier], col, tier

    pos = {r["id"]: region_pos(r["id"]) for r in base["regions"]}

    # ST-05 degraded column boxes strictly over L3/L2/L1 (prefixes R_S01_, R_S03_, R_S07_)
    for rid_pref in st05_prefixes:
        col = int(rid_pref.split("_")[1][1:])
        bx = xs[col]
        box = FancyBboxPatch(
            (bx - 3.35, ys["RIVER"] - 5.2), 6.7, (ys["CREST"] - ys["RIVER"]) + 10.2,
            boxstyle="round,pad=0.2,rounding_size=1.0",
            facecolor="#FEF2F2", alpha=0.55, edgecolor="#B91C1C",
            linewidth=1.15, linestyle=(0, (3, 2)), zorder=1
        )
        ax.add_patch(box)
        ax.text(bx, ys["RIVER"] - 7.3, f"S{col:02d}", ha="center", va="center",
                fontsize=7.0, fontweight="bold", color="#B91C1C")
    ax.text(xs[11] + 2.5, ys["RIVER"] - 7.3,
            "ST-05 Degraded (t=5-30m): S01, S03, S07",
            ha="right", va="center", fontsize=6.3, color="#B91C1C", fontweight="bold")

    # Tier labels anchored cleanly over col 2..11 so left unknown badge never overlaps
    tier_headers = [
        ("PLAZA", ys["PLAZA"] + 4.4, "Gate Tier (31.0 m): 11 Plazas + Exits G01-G11"),
        ("CREST", ys["CREST"] + 4.2, "L1 Main Crest (28.8 m, 11 Zones)"),
        ("ECO", ys["ECO"] + 4.2, "L2 Eco-Terraces (25.0 m, 11 Zones)"),
        ("RIVER", ys["RIVER"] + 4.2, "L3 Promenade (16.0 m, 11 Zones)"),
    ]
    for _, ty, lbl in tier_headers:
        ax.text(xs[1] - 2.0, ty, lbl, ha="left", va="center", fontsize=7.0, fontweight="bold", color="#0F2942",
                bbox=dict(boxstyle="round,pad=0.14", fc="#F4F8FB", ec="none", alpha=0.92), zorder=4)

    # ST-04 amber closure band strictly between L3 (RIVER) and L2 (ECO)
    band = FancyBboxPatch(
        (xs[1] - 2.8, (ys["RIVER"] + ys["ECO"]) / 2 - 2.8),
        (xs[11] - xs[1]) + 5.6, 5.6,
        boxstyle="round,pad=0.15,rounding_size=0.9",
        facecolor="#FDE68A", edgecolor="#B45309", linewidth=1.2, alpha=0.92, zorder=4
    )
    ax.add_patch(band)
    ax.text((xs[1] + xs[11]) / 2, (ys["RIVER"] + ys["ECO"]) / 2,
            "ST-04 Closure Band (t=5-20m): 11 L3->L2 Corridors Closed (+ G07 Closed Above)",
            ha="center", va="center", fontsize=6.5, fontweight="bold", color="#78350F", zorder=5)

    # Plot ALL 78 corridors verbatim from base JSON
    drawn_edges = set()
    for c in base["corridors"]:
        u, v = c["from_region_id"], c["to_region_id"]
        x1, y1, col1, t1 = pos[u]
        x2, y2, col2, t2 = pos[v]
        if c["status"] == "unknown" or c["capacity_per_min"] is None:
            # C_FLOOD_ESCAPE_UNKNOWN strictly connecting R_S01_L3_RIVER <-> R_S01_L2_ECO
            ax.annotate(
                "", xy=(x2 - 1.7, y2 - 0.5), xytext=(x1 - 1.7, y1 + 0.5),
                arrowprops=dict(arrowstyle="<->", color="#B91C1C", lw=1.8, ls=(0, (4, 2.5)),
                                connectionstyle="arc3,rad=-0.42"),
                zorder=6
            )
            ax.text(6.6, (y1 + y2) / 2 + 1.5,
                    "C_FLOOD_ESCAPE_UNKNOWN\nR_S01_L3_RIVER <-> L2_ECO\nstatus: unknown | cap: null",
                    ha="center", va="center", rotation=90, fontsize=5.8, fontweight="bold",
                    color="#991B1B",
                    bbox=dict(boxstyle="round,pad=0.2", fc="#FEF2F2", ec="#DC2626", lw=0.8), zorder=7)
            continue

        key = tuple(sorted((u, v)))
        is_st04 = c["id"] in st04_closed_corridors
        if key in drawn_edges:
            # Parallel ramp or hub link (C_HUB_*, C_RAMP_*) rendered as subtle curved arc
            ax.annotate(
                "", xy=(x2, y2), xytext=(x1, y1),
                arrowprops=dict(arrowstyle="-", color="#0284C7", lw=1.15, ls="--",
                                connectionstyle="arc3,rad=0.28", alpha=0.85),
                zorder=2
            )
            continue
        drawn_edges.add(key)

        col_line = "#B45309" if is_st04 else "#64748B"
        lw_line = 1.65 if is_st04 else 0.95
        ax.plot([x1, x2], [y1, y2], color=col_line, lw=lw_line, alpha=0.90, zorder=2)

    # Plot L3, L2, L1 zone circles (33 zones)
    for r in base["regions"]:
        rx, ry, col, tier = pos[r["id"]]
        if tier == "PLAZA":
            continue
        c_node = Circle((rx, ry), radius=1.55, facecolor="#FFFFFF", edgecolor="#0F2942", linewidth=1.25, zorder=5)
        ax.add_patch(c_node)
        lbl = f"Z3-{col:02d}" if tier == "RIVER" else (f"Z2-{col:02d}" if tier == "ECO" else f"Z1-{col:02d}")
        ax.text(rx, ry - 2.65, lbl, ha="center", va="center", fontsize=6.1, color="#1E293B", zorder=6)

    # Plot 11 Gate Plaza nodes + Exit markers verbatim from JSON + ST-02 + ST-04
    for ex in base["exits"]:
        rx, ry, col, _ = pos[ex["region_id"]]
        eid = ex["id"]
        closed_st02 = eid in st02_closed_exits
        closed_st04 = eid in st04_closed_exits
        if not closed_st02:
            # Primary open gate (G01, G05, G07, G10)
            ax.scatter([rx], [ry], marker="*", s=185, color="#15803D", edgecolors="#052E16", linewidths=0.75, zorder=6)
        else:
            # Closed in ST-02
            ax.scatter([rx], [ry], marker="X", s=115, color="#DC2626", edgecolors="#7F1D1D", linewidths=0.65, zorder=6)

        if closed_st04:
            # Highlight G07 also closed in ST-04
            ring = Circle((rx, ry), radius=2.35, facecolor="none", edgecolor="#D97706", linewidth=1.6, zorder=7)
            ax.add_patch(ring)
            ax.text(rx, ry + 3.1, "ST-04", ha="center", va="center", fontsize=5.8, fontweight="bold",
                    color="#92400E", bbox=dict(boxstyle="round,pad=0.12", fc="#FEF3C7", ec="#D97706", lw=0.6), zorder=8)

        ax.text(rx, ry - 2.75, f"G{col:02d}", ha="center", va="center", fontsize=6.5, fontweight="bold",
                color="#0F2942", zorder=6)

    # Compact legend strip at bottom
    handles = [
        Line2D([0], [0], marker="*", color="w", markerfacecolor="#15803D", markeredgecolor="#052E16", markersize=9, label="Primary Open (G01,G05,G07,G10)"),
        Line2D([0], [0], marker="X", color="w", markerfacecolor="#DC2626", markeredgecolor="#7F1D1D", markersize=7.5, label="ST-02 Closed Exit (t=5m)"),
        Line2D([0], [0], color="#B45309", lw=2.2, label="ST-04 L3->L2 + G07 Closed (t=5-20m)"),
        Line2D([0], [0], color="#B91C1C", lw=1.8, ls=(0, (3, 2)), label="Unknown Asset / ST-05 Degraded Col"),
        Line2D([0], [0], color="#0284C7", lw=1.2, ls="--", label="Hub / Ramp Cross-Link (78 Total)"),
    ]
    ax.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.52, 0.012), ncol=3,
              fontsize=5.95, frameon=True, facecolor="#FFFFFF", edgecolor="#CBD5E1",
              handlelength=1.8, columnspacing=1.0)

    tmp_panel = ROOT / "paper" / ".aris" / "gflow_orig" / "fig2_right_panel.png"
    fig.savefig(tmp_panel, dpi=dpi, facecolor="#FFFFFF")
    plt.close(fig)

    panel_img = Image.open(tmp_panel).convert("RGB").resize((cw, ch), Image.Resampling.LANCZOS)
    out_img = orig.copy()
    out_img.paste(panel_img, (cx0, cy0))
    out_img.save(OUT, quality=96, subsampling=0)
    print(f"Saved exact JSON-hybrid Fig. 2 to {OUT} ({out_img.size})")


if __name__ == "__main__":
    build()
