#!/usr/bin/env python3
"""
Surgically knock out off-white / dot-grid exterior backgrounds on SkyGuard
architecture diagrams (fig1, fig2, fig3, fig5, fig6) to seamless pure #FFFFFF
for Word/PDF white-page integration while strictly preserving all card interiors,
colored fills, isometric illustrations, arrows, and anti-aliased text.
"""

from __future__ import annotations

import shutil
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage


REPO_ROOT = Path(__file__).resolve().parent.parent
FIG_DIR = REPO_ROOT / "submission" / "figures"
BACKUP_DIR = FIG_DIR / "orig_before_matting"

TARGETS = [
    "fig1_system_architecture.png",
    "fig2_agentarts_workflow.png",
    "fig3_safety_statemachine_and_reservation.png",
    "fig5_rag_knowledge_workflow.png",
    "fig6_commercial_roi.png",
]


def knockout_to_pure_white(src_path: Path, dst_path: Path) -> dict:
    im = Image.open(src_path).convert("RGB")
    arr = np.asarray(im, dtype=np.float32)
    h, w, _ = arr.shape
    scale = (w / 1376.0) ** 2  # ~1.0 for 1376w, ~3.9 for 2720w

    # 1. Trim any 1-4px dark scanner/JPEG rim artifacts near the image outer edge
    rim = max(4, int(round(5 * (w / 1376.0))))
    inner = arr[rim : h - rim, rim : w - rim]
    ih, iw, _ = inner.shape

    r, g, b = inner[:, :, 0], inner[:, :, 1], inner[:, :, 2]
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    chroma = np.maximum(np.maximum(r, g), b) - np.minimum(np.minimum(r, g), b)
    cmin = np.minimum(np.minimum(r, g), b)

    # 2. Identify exterior canvas pixels (pale off-white/cool-gray low-chroma canvas)
    canvas_like = (cmin >= 220.0) & (lum >= 226.0) & (chroma <= 22.0)

    # Seed flood-fill from all 4 borders of the trimmed image
    seed = np.zeros((ih, iw), dtype=bool)
    seed[0, :] = canvas_like[0, :]
    seed[-1, :] = canvas_like[-1, :]
    seed[:, 0] = canvas_like[:, 0]
    seed[:, -1] = canvas_like[:, -1]

    # Connected component flood-fill across canvas_like
    struct4 = ndimage.generate_binary_structure(2, 1)
    exterior = ndimage.binary_propagation(seed, structure=struct4, mask=canvas_like)

    # Also capture any sealed exterior pockets trapped between cards & horizontal arrows
    # (identified cleanly: large canvas_like pocket matching exterior bg_rgb that encloses neutral-gray grid dots)
    bg_rgb_init = np.median(inner[exterior], axis=0)
    rem_canvas = canvas_like & (~exterior)
    lab_rem, n_rem = ndimage.label(rem_canvas, structure=struct4)
    if n_rem > 0:
        min_pocket_area = int(round(800 * scale))
        max_dot_area_chk = int(round(90 * scale))
        rem_slices = ndimage.find_objects(lab_rem)
        rem_areas = ndimage.sum(rem_canvas, lab_rem, index=np.arange(1, n_rem + 1))
        for idx, (sl, area) in enumerate(zip(rem_slices, rem_areas), start=1):
            if sl is None or area < min_pocket_area:
                continue
            pmask = lab_rem[sl] == idx
            p_med = np.median(inner[sl][pmask], axis=0)
            if float(np.abs(p_med - bg_rgb_init).max()) > 5.0:
                continue
            # Check if this pocket encloses >= 2 neutral-gray grid dots
            filled = ndimage.binary_fill_holes(pmask)
            holes = filled & (~pmask)
            h_lab, h_n = ndimage.label(holes, structure=np.ones((3, 3), dtype=int))
            dot_hits = 0
            if h_n > 0:
                h_areas = ndimage.sum(holes, h_lab, index=np.arange(1, h_n + 1))
                for hid, ha in enumerate(h_areas, start=1):
                    if ha <= max_dot_area_chk:
                        hm = h_lab == hid
                        if float(lum[sl][hm].mean()) >= 180.0 and float(chroma[sl][hm].mean()) <= 18.0:
                            dot_hits += 1
            if dot_hits >= 2:
                exterior[sl][pmask] = True

    # 3. Detect & remove isolated neutral-gray grid dots sitting inside exterior
    #    (small non-exterior blobs completely surrounded by exterior canvas,
    #     with light-gray neutral color, NEVER touching dark text or colored arrows)
    non_ext = ~exterior
    labeled, n_comp = ndimage.label(non_ext, structure=np.ones((3, 3), dtype=int))
    max_dot_area = int(round(90 * scale))
    dots_removed = 0

    if n_comp > 0:
        slices = ndimage.find_objects(labeled)
        areas = ndimage.sum(non_ext, labeled, index=np.arange(1, n_comp + 1))
        for idx, (sl, area) in enumerate(zip(slices, areas), start=1):
            if sl is None or area > max_dot_area:
                continue
            sub_mask = labeled[sl] == idx
            mean_lum = float(lum[sl][sub_mask].mean())
            min_lum = float(lum[sl][sub_mask].min())
            mean_chr = float(chroma[sl][sub_mask].mean())
            max_chr = float(chroma[sl][sub_mask].max())
            # Grid dots are pale neutral gray (never dark text < 130, never colored arrows > 26)
            if mean_lum >= 180.0 and min_lum >= 150.0 and mean_chr <= 18.0 and max_chr <= 28.0:
                exterior[sl][sub_mask] = True
                dots_removed += 1

    # Re-propagate once after dot removal in case a dot touched a tiny bright pocket
    exterior = ndimage.binary_propagation(exterior, structure=struct4, mask=(canvas_like | exterior))

    # 4. Also clean tiny enclosed off-white counter-holes inside exterior text
    #    (e.g., inside Chinese characters '回'/'口'/'闭' or '0'/'O' floating in exterior)
    #    Identify large foreground structures (cards + bottom bar) first so we never touch card interiors
    non_ext2 = ~exterior
    labeled2, n_comp2 = ndimage.label(non_ext2, structure=np.ones((3, 3), dtype=int))
    card_mask = np.zeros((ih, iw), dtype=bool)
    min_card_area = int(round(18000 * scale))
    if n_comp2 > 0:
        areas2 = ndimage.sum(non_ext2, labeled2, index=np.arange(1, n_comp2 + 1))
        large_ids = np.where(areas2 >= min_card_area)[0] + 1
        if len(large_ids) > 0:
            card_mask = np.isin(labeled2, large_ids)
            card_mask = ndimage.binary_fill_holes(card_mask)

    # Anything outside card_mask that is canvas_like (e.g., inside letter loops in exterior) -> exterior
    exterior = exterior | ((~card_mask) & canvas_like)

    # 5. Estimate exterior background RGB for smooth anti-aliased fringe unmixing
    bg_rgb = np.median(inner[exterior], axis=0)  # e.g. [243.5, 247.2, 249.3]

    # 6. Build output image:
    #    - exterior pixels -> pure (255, 255, 255)
    #    - 2px transition fringe immediately adjacent to exterior -> white-point lift
    #      so anti-aliased text/arrows/card borders blend seamlessly into #FFFFFF with 0 gray halo
    out = inner.copy()
    fringe_dil = ndimage.binary_dilation(exterior, iterations=max(2, int(round(2 * (w / 1376.0)))))
    fringe = fringe_dil & (~exterior)

    # Smooth white-point color lift on fringe pixels: bg_rgb -> 255, black -> 0
    gain = 255.0 / np.maximum(bg_rgb, 1.0)
    # Blend gently only where pixel is reasonably bright/close to background so solid card borders keep exact hue
    fringe_lum = lum[fringe]
    alpha_lift = np.clip((fringe_lum - 140.0) / 90.0, 0.0, 1.0)[:, None]
    lifted = np.clip(out[fringe] * gain[None, :], 0.0, 255.0)
    out[fringe] = out[fringe] * (1.0 - alpha_lift) + lifted * alpha_lift

    # Snap pure exterior to exact #FFFFFF
    out[exterior] = 255.0

    # 7. Crop tightly to actual content and add clean uniform pure-white padding
    out_u8 = np.clip(np.round(out), 0, 255).astype(np.uint8)
    non_white = np.any(out_u8 < 252, axis=2)
    ys, xs = np.where(non_white)
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    cropped = out_u8[y0:y1, x0:x1]

    pad = max(16, int(round(18 * (w / 1376.0))))
    final = np.full((cropped.shape[0] + 2 * pad, cropped.shape[1] + 2 * pad, 3), 255, dtype=np.uint8)
    final[pad : pad + cropped.shape[0], pad : pad + cropped.shape[1]] = cropped

    Image.fromarray(final, mode="RGB").save(dst_path, format="PNG", optimize=True)

    border = np.concatenate([final[0, :], final[-1, :], final[:, 0], final[:, -1]])
    return {
        "file": dst_path.name,
        "orig_size": (w, h),
        "new_size": (final.shape[1], final.shape[0]),
        "bg_rgb": [round(float(x), 1) for x in bg_rgb],
        "exterior_pct": round(float(exterior.mean() * 100.0), 1),
        "dots_removed": dots_removed,
        "border_min": border.min(axis=0).tolist(),
    }


def main() -> None:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    for name in TARGETS:
        path = FIG_DIR / name
        bak = BACKUP_DIR / name
        if not bak.exists():
            shutil.copy2(path, bak)
        res = knockout_to_pure_white(bak, path)
        print(res)


if __name__ == "__main__":
    main()
