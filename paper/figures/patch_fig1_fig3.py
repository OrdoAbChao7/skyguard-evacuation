#!/usr/bin/env python3
"""Surgical high-precision updates for Fig. 1 and Fig. 3 to eliminate remaining semantic mismatches:
- Fig. 1: replace 'validateSafetyPlan, valid = false' inside validator box with 'validateSafetyPlan (hardViolations)'.
- Fig. 3(a): update 1. DEGRADED trigger text to '!inferenceHealthy / !hasObs / untrusted / !plan'.
- Fig. 3(b): cleanly redraw the HITL approval -> freshness-gated assignStaff -> execution workflow."""
import pathlib
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

ROOT = pathlib.Path(__file__).resolve().parents[2]
ORIG_DIR = ROOT / "paper" / ".aris" / "gflow_orig"
FIG_DIR = ROOT / "paper" / "figures"

FONT_REG = r"C:\Windows\Fonts\arial.ttf"
FONT_BOLD = r"C:\Windows\Fonts\arialbd.ttf"


def patch_fig1():
    im = Image.open(ORIG_DIR / "fig1_architecture.jpg").convert("RGB")
    arr = np.array(im)
    # Sample exact white background of the validator sub-box at (1520, 1020)
    bg = tuple(int(x) for x in arr[1020, 1520])
    # Replace subtitle area y=1024..1052, x=1515..1935 cleanly
    draw = ImageDraw.Draw(im)
    draw.rectangle([1515, 1022, 1938, 1054], fill=bg)
    font = ImageFont.truetype(FONT_REG, 22)
    text = "validateSafetyPlan (hardViolations)"
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    cx = 1726
    draw.text((cx - tw / 2, 1036 - th / 2 - 2), text, fill=(52, 65, 84), font=font)
    out = FIG_DIR / "fig1_architecture.jpg"
    im.save(out, quality=96, subsampling=0)
    print(f"Patched Fig. 1 -> {out}")


def patch_fig3():
    im = Image.open(ORIG_DIR / "fig3_safety_lifecycle.jpg").convert("RGB")
    arr = np.array(im)

    # 1. Patch Fig. 3(a) Box 1. DEGRADED subtitle at exact y=767..804, x=125..860
    draw = ImageDraw.Draw(im)
    bg_box1 = tuple(int(x) for x in arr[770, 200])
    draw.rectangle([125, 767, 860, 804], fill=bg_box1)
    font_a = ImageFont.truetype(FONT_REG, 22)
    txt_a = "!inferenceHealthy / !hasObs / untrusted / !plan"
    draw.text((130, 771), txt_a, fill=(55, 65, 81), font=font_a)

    # 2. Redraw Fig. 3(b) clean workflow diagram inside x=1405..2640, y=636..1315
    x0, y0, x1, y1 = 1405, 636, 2640, 1315
    w, h = x1 - x0, y1 - y0
    card_bg = arr[650, 1410]
    card_hex = "#{:02x}{:02x}{:02x}".format(*card_bg)

    dpi = 200
    fig = plt.figure(figsize=(w / dpi, h / dpi), dpi=dpi)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")
    fig.patch.set_facecolor(card_hex)
    ax.set_facecolor(card_hex)

    def draw_box(bx, by, bw, bh, title, sub, fc, ec, title_col="#0F172A", sub_col="#334155"):
        box = FancyBboxPatch(
            (bx - bw / 2, by - bh / 2), bw, bh,
            boxstyle="round,pad=0.35,rounding_size=2.0",
            facecolor=fc, edgecolor=ec, linewidth=1.55, zorder=3
        )
        ax.add_patch(box)
        ax.text(bx, by + bh * 0.16, title, ha="center", va="center", fontsize=8.4, fontweight="bold", color=title_col, zorder=4)
        ax.text(bx, by - bh * 0.21, sub, ha="center", va="center", fontsize=7.0, color=sub_col, zorder=4)

    def arrow(xA, yA, xB, yB, lw=1.45, col="#334155", rad=0.0):
        ax.annotate(
            "", xy=(xB, yB), xytext=(xA, yA),
            arrowprops=dict(arrowstyle="-|>,head_width=0.35,head_length=0.55",
                            color=col, lw=lw, connectionstyle=f"arc3,rad={rad}"),
            zorder=2
        )

    # Top centered agent creation box
    draw_box(50.0, 88.5, 58.0, 15.0,
             "Agent Create: PENDING_APPROVAL + HELD",
             "Budget Pre-Check | Soft Staff Lock | context_version",
             fc="#ECFDF5", ec="#0F766E", title_col="#064E3B")

    # Orthogonal split from bottom of top box (50, 81) to left APPROVED (27, 65.5) and right RELEASED (73, 65.5)
    ax.plot([50.0, 50.0], [80.8, 76.5], color="#334155", lw=1.45, zorder=2)
    ax.plot([27.0, 73.0], [76.5, 76.5], color="#334155", lw=1.45, zorder=2)
    arrow(27.0, 76.5, 27.0, 71.8)
    arrow(73.0, 76.5, 73.0, 71.8)
    ax.text(35.0, 78.3, "Operator Approve", ha="center", va="bottom", fontsize=7.2, fontweight="bold", color="#0F172A",
            bbox=dict(boxstyle="round,pad=0.14", fc=card_hex, ec="none"))
    ax.text(65.5, 78.3, "Reject / Cancel / TTL", ha="center", va="bottom", fontsize=7.2, fontweight="bold", color="#7F1D1D",
            bbox=dict(boxstyle="round,pad=0.14", fc=card_hex, ec="none"))

    # Right terminal box: RELEASED / EXPIRED
    draw_box(73.0, 62.8, 39.5, 16.5,
             "RELEASED / EXPIRED",
             "Instant Staff & Budget Release",
             fc="#FEF2F2", ec="#B91C1C", title_col="#7F1D1D")

    # Left stage 1: APPROVED
    draw_box(27.0, 63.0, 39.5, 15.5,
             "APPROVED (Held -> Confirmed)",
             "Approval Record Validated (Pre-Dispatch)",
             fc="#EFF6FF", ec="#1D4ED8", title_col="#1E3A8A")

    # Vertical freshness gate arrow to ASSIGNED
    arrow(27.0, 55.0, 27.0, 44.8)
    ax.text(27.0, 49.9, "assignStaff + Fresh context_version?\n(Stale Blocks Dispatch -> Reconfirm)",
            ha="center", va="center", fontsize=6.45, fontweight="bold", color="#1E3A8A",
            bbox=dict(boxstyle="round,pad=0.18", fc="#FFFFFF", ec="#93C5FD", lw=0.8), zorder=5)

    # Left stage 2: CONFIRMED & ASSIGNED
    draw_box(27.0, 36.2, 39.5, 15.5,
             "CONFIRMED & ASSIGNED",
             "Staff Bound (requireAssignedStaff)",
             fc="#F0F9FF", ec="#0369A1", title_col="#0C4A6E")

    # Vertical arrow from ASSIGNED down to COMPLETED
    arrow(27.0, 28.2, 27.0, 17.8)
    ax.text(27.0, 23.0, "Execution + Feedback",
            ha="center", va="center", fontsize=6.9, fontweight="bold", color="#065F46",
            bbox=dict(boxstyle="round,pad=0.14", fc=card_hex, ec="none"), zorder=5)

    # Bottom left terminal box: COMPLETED
    draw_box(27.0, 9.2, 39.5, 15.5,
             "COMPLETED (Settled)",
             "Field Feedback -> version++ & Audit",
             fc="#ECFDF5", ec="#15803D", title_col="#14532D")

    # Horizontal branch from ASSIGNED right side (46.9, 36.2) -> down to FAILED / CANCELLED (73, 9.2)
    ax.plot([46.9, 73.0], [36.2, 36.2], color="#334155", lw=1.45, zorder=2)
    arrow(73.0, 36.2, 73.0, 17.8)
    ax.text(60.5, 37.8, "Fail / Cancel", ha="center", va="bottom", fontsize=7.0, fontweight="bold", color="#78350F",
            bbox=dict(boxstyle="round,pad=0.14", fc=card_hex, ec="none"), zorder=5)

    # Bottom right terminal box: FAILED / CANCELLED
    draw_box(73.0, 9.2, 39.5, 15.5,
             "FAILED / CANCELLED",
             "Unsettled Release + Audit Log",
             fc="#FFFBEB", ec="#B45309", title_col="#78350F")

    tmp = ORIG_DIR / "fig3_right_workflow.png"
    fig.savefig(tmp, dpi=dpi, facecolor=card_hex)
    plt.close(fig)

    patch_b = Image.open(tmp).convert("RGB").resize((w, h), Image.Resampling.LANCZOS)
    im.paste(patch_b, (x0, y0))
    out = FIG_DIR / "fig3_safety_lifecycle.jpg"
    im.save(out, quality=96, subsampling=0)
    print(f"Patched Fig. 3 -> {out}")


if __name__ == "__main__":
    patch_fig1()
    patch_fig3()
