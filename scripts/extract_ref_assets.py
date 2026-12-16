#!/usr/bin/env python3
"""
Extract reusable template-only images (logos, wave backdrops, decorative icons,
mountain background) from the user's reference Huawei ICT Competition PDF,
merging SMask alpha channels cleanly so transparent overlays render properly.
"""

from __future__ import annotations

from pathlib import Path
import pymupdf
from PIL import Image


REF_PDF = Path(
    r"C:\Users\32583\.gemini\antigravity\brain\8db4f7fd-d616-4b1a-8d78-dc05ea7ef468\.user_uploaded\media_1797147934218_7196e6f5.pdf"
)
OUT_DIR = Path(__file__).resolve().parent / "ref_template_assets"

# (filename, page_0_based, xref)
TARGETS: list[tuple[str, int, int]] = [
    ("huawei_logo.png", 0, 6),
    ("ic_the_future.png", 0, 8),
    ("cover_bg.png", 0, 10),
    ("cover_wave.png", 0, 11),
    ("runner_wordcloud.png", 0, 13),
    ("toc_wave.png", 1, 65),
    ("warn_triangle.png", 5, 140),
    ("hand_pointer.png", 10, 261),
    ("target_icon.png", 11, 324),
    ("mountain_bg.png", 19, 648),
    ("small_runner.png", 19, 734),
]


def extract_pixmap_with_alpha(doc: pymupdf.Document, page_idx: int, xref: int) -> pymupdf.Pixmap:
    page = doc[page_idx]
    smask = 0
    for item in page.get_images(full=True):
        if item[0] == xref:
            smask = item[1]
            break

    base = pymupdf.Pixmap(doc, xref)
    if base.alpha:
        base = pymupdf.Pixmap(base, 0)
    if base.colorspace and base.colorspace.n not in (1, 3):
        base = pymupdf.Pixmap(pymupdf.csRGB, base)

    if smask:
        mask = pymupdf.Pixmap(doc, smask)
        if mask.alpha:
            mask = pymupdf.Pixmap(mask, 0)
        if mask.colorspace and mask.colorspace.n != 1:
            mask = pymupdf.Pixmap(pymupdf.csGRAY, mask)
        if base.width != mask.width or base.height != mask.height:
            base_rgb = pymupdf.Pixmap(pymupdf.csRGB, base) if base.colorspace.n != 3 else base
            im_base = Image.frombytes("RGB", (base_rgb.width, base_rgb.height), base_rgb.samples)
            im_mask = Image.frombytes("L", (mask.width, mask.height), mask.samples).resize(
                im_base.size, Image.Resampling.LANCZOS
            )
            im_base.putalpha(im_mask)
            return im_base  # type: ignore[return-value]
        if base.colorspace and base.colorspace.n == 1:
            base = pymupdf.Pixmap(pymupdf.csRGB, base)
        return pymupdf.Pixmap(base, mask)
    return base


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open(str(REF_PDF))
    for name, p_idx, xref in TARGETS:
        out_path = OUT_DIR / name
        res = extract_pixmap_with_alpha(doc, p_idx, xref)
        if isinstance(res, Image.Image):
            res.save(out_path, format="PNG")
            w, h, mode = res.width, res.height, res.mode
        else:
            res.save(str(out_path))
            with Image.open(out_path) as im:
                w, h, mode = im.size[0], im.size[1], im.mode
        print(f"Extracted {name:24s} -> {w}x{h} ({mode}, {out_path.stat().st_size} bytes)")
    doc.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
