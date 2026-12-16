#!/usr/bin/env python3
"""
Build a polished, 1:1 native editable 27-slide PowerPoint deck
(`submission/SkyGuard_项目答辩汇报PPT.pptx`) and export its vector PDF
(`submission/SkyGuard_项目答辩汇报PPT.pdf`) via PowerPoint COM.

Retains the exact Huawei ICT Competition template geometry (960.4 x 540.0 pt),
signature blue-purple palette, master chrome, and extracted decorative assets,
while upgrading typographic hierarchy (MiSans Demibold + Microsoft YaHei UI +
DIN Next LT Pro), soft modern card styling, clean academic tables, and rich
verified repository figures/screenshots.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml import parse_xml
from pptx.oxml.ns import qn
from pptx.util import Pt


REPO_ROOT = Path(__file__).resolve().parent.parent
SUBMISSION_DIR = REPO_ROOT / "submission"
TPL_DIR = Path(__file__).resolve().parent / "ref_template_assets"
DERIVED_DIR = TPL_DIR / "derived"
FIG_DIR = SUBMISSION_DIR / "figures"
SHOT_DIR = SUBMISSION_DIR / "screenshots_annotated"
RAW_SHOT_DIR = SUBMISSION_DIR / "screenshots"
PPT_ASSETS_DIR = REPO_ROOT / "docs" / "ppt-assets"
PAPER_DIR = REPO_ROOT / "paper"
GPT6_DIR = REPO_ROOT / "gpt-6"

OUT_PPTX = SUBMISSION_DIR / "SkyGuard_项目答辩汇报PPT.pptx"
OUT_PDF = SUBMISSION_DIR / "SkyGuard_项目答辩汇报PPT.pdf"

# Core Huawei ICT Reference Palette + Modern Visual Hierarchy Neutrals
C_PERI = RGBColor(0x85, 0x80, 0xF2)
C_PERI_DARK = RGBColor(0x5B, 0x54, 0xE8)
C_PERI_NAV = RGBColor(0x7A, 0x75, 0xE8)
C_PURPLE = RGBColor(0x6B, 0x2F, 0xA0)
C_PURPLE_HERO = RGBColor(0x5B, 0x21, 0xB6)
C_NAVY = RGBColor(0x10, 0x48, 0x62)
C_NAVY_DARK = RGBColor(0x0C, 0x44, 0x5E)
C_RED = RGBColor(0xC0, 0x00, 0x00)
C_RED_BRIGHT = RGBColor(0xDC, 0x26, 0x26)
C_GOLD = RGBColor(0xFF, 0xC0, 0x00)
C_ORANGE = RGBColor(0xE9, 0x71, 0x32)
C_WHITE = RGBColor(0xFF, 0xFF, 0xFF)
C_INK = RGBColor(0x0F, 0x17, 0x2A)
C_TEXT_DARK = RGBColor(0x1E, 0x29, 0x3B)
C_MUTED = RGBColor(0x5A, 0x68, 0x7A)
C_BLACK = C_INK

C_LAV_BG = RGBColor(0xEE, 0xF1, 0xFA)
C_LAV_CARD = RGBColor(0xF6, 0xF8, 0xFE)
C_LAV_TRAP = RGBColor(0xE5, 0xE8, 0xFA)
C_LAV_ALT = RGBColor(0xEE, 0xF0, 0xFC)
C_PEACH = RGBColor(0xFD, 0xEC, 0xE4)
C_PINK_SOFT = RGBColor(0xFE, 0xE2, 0xE2)
C_PINK_BD = RGBColor(0xFC, 0xA5, 0xA5)
C_GREEN_BG = RGBColor(0xEC, 0xF7, 0xEC)
C_GREEN_BD = RGBColor(0x86, 0xEF, 0xAC)
C_TEAL = RGBColor(0x0F, 0x76, 0x6E)
C_BORDER_SOFT = RGBColor(0xD6, 0xDB, 0xF2)
C_BORDER_GRAY = RGBColor(0xCB, 0xD5, 0xE1)
C_TBL_LINE = RGBColor(0xDC, 0xE2, 0xF0)
C_ARROW_BLUE = RGBColor(0x95, 0xA2, 0xEC)
C_ARROW_SKY = RGBColor(0xA6, 0xCA, 0xEC)
C_LINE_BLUE = RGBColor(0x43, 0x94, 0xE4)
C_DASH_BLUE = RGBColor(0x71, 0xAA, 0xE0)
C_GRAY_ARROW = RGBColor(0x94, 0xA3, 0xB8)

# Static Dual-Track Typography (verified installed TrueType fonts on Windows)
FONT_DISPLAY_CN = "MiSans Demibold"
FONT_DISPLAY_LATIN = "DIN Next LT Pro Medium"
FONT_BODY_CN = "Microsoft YaHei UI"
FONT_BODY_LATIN = "DIN Next LT Pro"
FONT_KPI_LATIN = "DIN Next LT Pro Bold"
FONT_MONO = "Consolas"

NAV_SECTIONS = [
    ("项目背景", 404.0),
    ("总体设计", 516.0),
    ("技术创新", 624.0),
    ("平台适配", 732.0),
    ("项目进展", 840.0),
]

SLIDE_W = 960.4
SLIDE_H = 540.0


# ---------------------------------------------------------------------------
# Derived asset preparation
# ---------------------------------------------------------------------------

def _crop_save(src: Path, dst: Path, box: tuple[int, int, int, int]) -> None:
    if not src.exists():
        raise FileNotFoundError(f"Source asset missing: {src}")
    with Image.open(src) as im:
        cropped = im.crop(box)
        cropped.save(dst, format="PNG")


def prepare_derived_assets() -> None:
    """Prepare clean cropped panels & whitepaper page-1 render into DERIVED_DIR."""
    DERIVED_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Whitepaper cover render from PDF page 1
    wp_pdf = SUBMISSION_DIR / "SkyGuard_项目技术设计说明书.pdf"
    wp_png = DERIVED_DIR / "whitepaper_cover.png"
    if not wp_pdf.exists():
        raise FileNotFoundError(f"Whitepaper PDF missing: {wp_pdf}")
    if not wp_png.exists() or wp_png.stat().st_mtime < wp_pdf.stat().st_mtime:
        prefix = DERIVED_DIR / "wp_tmp"
        subprocess.run(
            ["pdftoppm", "-png", "-r", "180", "-f", "1", "-l", "1", str(wp_pdf), str(prefix)],
            check=True,
        )
        candidates = sorted(DERIVED_DIR.glob("wp_tmp-*.png"))
        if not candidates:
            raise RuntimeError("pdftoppm produced no output for whitepaper cover")
        shutil.move(str(candidates[0]), str(wp_png))

    # 2. Clean z18 satellite 3-timestamp heatmap (strip right broken-glyph colorbar & top title)
    _crop_save(
        GPT6_DIR / "sanyang-map-and-crowd-sim" / "demos" / "sanyang_sat_topo_showcase.png",
        DERIVED_DIR / "sanyang_sat_heatmap_clean.png",
        (15, 88, 1345, 955),
    )

    # 3. Top-2 rows (C1, C2) BEFORE vs AFTER multi-cam head-detection filtering
    _crop_save(
        GPT6_DIR / "head-optimization" / "demos" / "wildtrack-7cam-head-replay" / "before_after_filter.png",
        DERIVED_DIR / "wildtrack_before_after_top2.png",
        (0, 0, 1280, 720),
    )

    # 4. Hankou 4-tier elevation + G01-G14 floodgates engineering map
    _crop_save(
        GPT6_DIR / "sanyang-map-and-crowd-sim" / "map-v2" / "hankou_full_4tier_overview.png",
        DERIVED_DIR / "hankou_4tier_map_crop.png",
        (60, 360, 2060, 2900),
    )

    # 5. Clean subpanels from fig4a (latency bar chart & VoI scatter) at pure-white split gap x=1327..1460
    fig4a = FIG_DIR / "fig4a_latency_and_voi.png"
    _crop_save(fig4a, DERIVED_DIR / "fig4a_panel_latency.png", (0, 0, 1345, 955))
    _crop_save(fig4a, DERIVED_DIR / "fig4a_panel_voi.png", (1355, 0, 2490, 955))

    # 6. Pareto scatter left panel from paper fig4
    _crop_save(
        PAPER_DIR / "figures" / "fig4_pareto_stability.png",
        DERIVED_DIR / "fig4_pareto_left.png",
        (0, 0, 910, 613),
    )

    # 7. Clean copy of paper fig5 detection + fusion + error frontier
    shutil.copyfile(
        PAPER_DIR / "figures" / "fig5_detection_fusion_perception.png",
        DERIVED_DIR / "fig5_det_fusion_ab.png",
    )


def tpl(name: str) -> Path:
    p = TPL_DIR / name
    if not p.exists():
        raise FileNotFoundError(f"Missing extracted template asset: {p}")
    return p


def drv(name: str) -> Path:
    p = DERIVED_DIR / name
    if not p.exists():
        raise FileNotFoundError(f"Missing derived asset: {p}")
    return p


# ---------------------------------------------------------------------------
# Typography & Low-level Visual Helpers
# ---------------------------------------------------------------------------

def _set_ea_latin(rPr, latin_face: str, ea_face: str) -> None:
    for tag, face in (("a:latin", latin_face), ("a:ea", ea_face), ("a:cs", latin_face)):
        node = rPr.find(qn(tag))
        if node is None:
            node = parse_xml(f'<{tag} xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" typeface="{face}"/>')
            rPr.append(node)
        else:
            node.set("typeface", face)


def set_run_font(
    run,
    size_pt: float,
    bold: bool = False,
    color: RGBColor = C_TEXT_DARK,
    role: str = "body",
) -> None:
    if role == "display":
        latin_face = FONT_KPI_LATIN if bold else FONT_DISPLAY_LATIN
        ea_face = FONT_DISPLAY_CN
        run_bold = bold
    elif role == "kpi":
        latin_face = FONT_KPI_LATIN
        ea_face = FONT_DISPLAY_CN
        run_bold = True
    elif role == "mono":
        latin_face = FONT_MONO
        ea_face = FONT_BODY_CN
        run_bold = bold
    else:
        latin_face = FONT_KPI_LATIN if bold else FONT_BODY_LATIN
        ea_face = FONT_BODY_CN
        run_bold = bold

    run.font.name = latin_face
    run.font.size = Pt(size_pt)
    run.font.bold = run_bold
    run.font.color.rgb = color
    rPr = run._r.get_or_add_rPr()
    _set_ea_latin(rPr, latin_face, ea_face)


def add_textbox(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    lines: list,
    align: PP_ALIGN = PP_ALIGN.LEFT,
    valign: MSO_ANCHOR = MSO_ANCHOR.TOP,
    line_spacing: float = 1.24,
    space_after: float = 3.5,
    margin_lr: float = 4.0,
    margin_tb: float = 2.0,
    default_role: str = "body",
):
    tb = slide.shapes.add_textbox(Pt(x), Pt(y), Pt(w), Pt(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = Pt(margin_lr)
    tf.margin_right = Pt(margin_lr)
    tf.margin_top = Pt(margin_tb)
    tf.margin_bottom = Pt(margin_tb)

    for idx, item in enumerate(lines):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line_spacing
        p.space_after = Pt(space_after if idx < len(lines) - 1 else 0)
        spans = item if isinstance(item, list) else [item]
        for span in spans:
            if len(span) == 5:
                text, size_pt, bold, color, role = span
            else:
                text, size_pt, bold, color = span
                role = default_role
            r = p.add_run()
            r.text = text
            set_run_font(r, size_pt, bold=bold, color=color, role=role)
    return tb


def add_rect(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    fill: RGBColor | None = C_WHITE,
    line_color: RGBColor | None = None,
    line_w: float = 0.85,
    rounded: bool = False,
    dash: bool = False,
    radius_adj: float | None = None,
):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    shp = slide.shapes.add_shape(shape_type, Pt(x), Pt(y), Pt(w), Pt(h))
    if rounded and radius_adj is not None and len(shp.adjustments) > 0:
        shp.adjustments[0] = radius_adj
    if fill is None:
        shp.fill.background()
    else:
        shp.fill.solid()
        shp.fill.fore_color.rgb = fill
    if line_color is None:
        shp.line.fill.background()
    else:
        shp.line.color.rgb = line_color
        shp.line.width = Pt(line_w)
        if dash:
            shp.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    return shp


def add_pill_text(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    text: str,
    fill: RGBColor = C_PERI,
    text_color: RGBColor = C_WHITE,
    size_pt: float = 15.0,
    bold: bool = True,
    line_color: RGBColor | None = None,
    line_w: float = 0.9,
    radius_adj: float = 0.48,
    role: str = "display",
):
    shp = add_rect(slide, x, y, w, h, fill=fill, line_color=line_color, line_w=line_w, rounded=True, radius_adj=radius_adj)
    tf = shp.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = Pt(6)
    tf.margin_right = Pt(6)
    tf.margin_top = Pt(1.5)
    tf.margin_bottom = Pt(1.5)
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = text
    set_run_font(r, size_pt, bold=bold, color=text_color, role=role)
    return shp


def add_pic_fit(slide, img_path: Path, x: float, y: float, w: float, h: float, crop_fill: bool = False):
    with Image.open(img_path) as im:
        iw, ih = im.size
    if crop_fill:
        box_ratio = w / h
        img_ratio = iw / ih
        pic = slide.shapes.add_picture(str(img_path), Pt(x), Pt(y), Pt(w), Pt(h))
        if img_ratio > box_ratio:
            crop_frac = (1.0 - box_ratio / img_ratio) / 2.0
            pic.crop_left = crop_frac
            pic.crop_right = crop_frac
        elif img_ratio < box_ratio:
            crop_frac = (1.0 - img_ratio / box_ratio) / 2.0
            pic.crop_top = crop_frac
            pic.crop_bottom = crop_frac
        return pic
    scale = min(w / iw, h / ih)
    nw = iw * scale
    nh = ih * scale
    px = x + (w - nw) / 2.0
    py = y + (h - nh) / 2.0
    return slide.shapes.add_picture(str(img_path), Pt(px), Pt(py), Pt(nw), Pt(nh))


def add_framed_pic(
    slide,
    img_path: Path,
    x: float,
    y: float,
    w: float,
    h: float,
    crop_fill: bool = False,
    pad: float = 4.0,
    bg: RGBColor = C_WHITE,
    border: RGBColor | None = C_BORDER_SOFT,
    line_w: float = 0.75,
    rounded: bool = True,
    radius_adj: float = 0.04,
    shadow: bool = True,
    caption: str | None = None,
    cap_h: float = 20.0,
    cap_size: float = 9.8,
):
    frm = add_rect(slide, x, y, w, h, fill=bg, line_color=border, line_w=line_w, rounded=rounded, radius_adj=radius_adj)
    if shadow:
        add_shadow_xml(frm)
    pic_h = h - 2 * pad - (cap_h if caption else 0.0)
    pic = add_pic_fit(slide, img_path, x + pad, y + pad, w - 2 * pad, max(12.0, pic_h), crop_fill=crop_fill)
    if caption:
        add_textbox(
            slide,
            x + 4.0,
            y + h - cap_h - 2.0,
            w - 8.0,
            cap_h,
            [(caption, cap_size, False, C_MUTED)],
            align=PP_ALIGN.CENTER,
            valign=MSO_ANCHOR.MIDDLE,
            margin_lr=2.0,
            margin_tb=0.0,
        )
    return frm, pic


def add_shadow_xml(shape, soft: bool = True) -> None:
    spPr = shape._element.spPr
    blur = "76200" if soft else "50800"
    dist = "22000" if soft else "25400"
    alpha = "18000" if soft else "30000"
    effectLst = parse_xml(
        '<a:effectLst xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
        f'  <a:outerShdw blurRad="{blur}" dist="{dist}" dir="5400000" algn="ctr" rotWithShape="0">'
        f'    <a:srgbClr val="64748B"><a:alpha val="{alpha}"/></a:srgbClr>'
        '  </a:outerShdw>'
        '</a:effectLst>'
    )
    spPr.append(effectLst)


def add_polyline(slide, pts: list[tuple[float, float]], color: RGBColor = C_LINE_BLUE, width_pt: float = 2.8):
    fb = slide.shapes.build_freeform(Pt(pts[0][0]), Pt(pts[0][1]))
    fb.add_line_segments([(Pt(px), Pt(py)) for px, py in pts[1:]], close=False)
    shp = fb.convert_to_shape()
    shp.fill.background()
    shp.line.color.rgb = color
    shp.line.width = Pt(width_pt)
    return shp


def _set_cell_borders(cell, left=None, right=None, top=None, bottom=None) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    for tag, spec in (("a:lnL", left), ("a:lnR", right), ("a:lnT", top), ("a:lnB", bottom)):
        old = tcPr.find(qn(tag))
        if old is not None:
            tcPr.remove(old)
        if spec is None:
            el = parse_xml(f'<{tag} xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:noFill/></{tag}>')
        else:
            hex_col, w_pt = spec
            w_emu = int(round(w_pt * 12700))
            el = parse_xml(
                f'<{tag} xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" w="{w_emu}" cap="flat" cmpd="sng" algn="ctr">'
                f'  <a:solidFill><a:srgbClr val="{hex_col}"/></a:solidFill>'
                f'</{tag}>'
            )
        tcPr.append(el)


def add_table_styled(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    headers: list[str],
    rows: list[list[str]],
    col_widths: list[float],
    header_size: float = 11.5,
    cell_size: float = 10.5,
    bold_first_col: bool = True,
):
    tbl_shape = slide.shapes.add_table(len(rows) + 1, len(headers), Pt(x), Pt(y), Pt(w), Pt(h))
    table = tbl_shape.table
    tblPr = table._tbl.tblPr
    tblPr.set("firstRow", "0")
    tblPr.set("bandRow", "0")

    for ci, cw in enumerate(col_widths):
        table.columns[ci].width = Pt(cw)

    # Header row: clean #8580F2 pill bar feel + subtle indigo bottom rule, no vertical lines
    for ci, htext in enumerate(headers):
        cell = table.cell(0, ci)
        cell.fill.solid()
        cell.fill.fore_color.rgb = C_PERI
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        cell.margin_left = Pt(6)
        cell.margin_right = Pt(6)
        cell.margin_top = Pt(3)
        cell.margin_bottom = Pt(3)
        _set_cell_borders(cell, left=None, right=None, top=None, bottom=("5B54E8", 1.25))
        p = cell.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER if ci > 0 else PP_ALIGN.LEFT
        r = p.add_run()
        r.text = htext
        set_run_font(r, header_size, bold=True, color=C_WHITE, role="display")

    # Body rows: clean horizontal dividers only (academic publication style)
    for ri, row in enumerate(rows):
        bg = C_WHITE if ri % 2 == 0 else C_LAV_CARD
        is_last = ri == len(rows) - 1
        bottom_spec = ("8580F2", 1.25) if is_last else ("DCE2F0", 0.65)
        for ci, val in enumerate(row):
            cell = table.cell(ri + 1, ci)
            cell.fill.solid()
            cell.fill.fore_color.rgb = bg
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = Pt(6)
            cell.margin_right = Pt(6)
            cell.margin_top = Pt(3)
            cell.margin_bottom = Pt(3)
            _set_cell_borders(cell, left=None, right=None, top=None, bottom=bottom_spec)
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER if ci > 0 else PP_ALIGN.LEFT
            p.line_spacing = 1.16
            r = p.add_run()
            r.text = val
            is_bold = (ci == 0 and bold_first_col) or (is_last and "合计" in row[0])
            set_run_font(r, cell_size, bold=is_bold, color=C_INK if is_bold else C_TEXT_DARK, role="body")
    return tbl_shape


def add_master_chrome(slide, title: str, active_idx: int) -> None:
    add_rect(slide, 0, 0, SLIDE_W, SLIDE_H, fill=C_WHITE)

    # Auto-scaled single-line top-left display title
    equiv_chars = sum(1.0 if ord(ch) > 127 else 0.56 for ch in title)
    title_sz = 24.5 if equiv_chars <= 13.6 else max(18.0, min(23.5, int(350.0 / equiv_chars * 2.0) / 2.0))
    add_textbox(
        slide,
        32.0,
        8.0,
        364.0,
        42.0,
        [(title, title_sz, True, C_PERI_DARK, "display")],
        valign=MSO_ANCHOR.MIDDLE,
        margin_lr=0,
        margin_tb=0,
    )

    # Top-right 5-section navigation
    for idx, (label, nx) in enumerate(NAV_SECTIONS):
        if idx == active_idx:
            add_pill_text(
                slide,
                nx,
                13.0,
                96.0,
                31.0,
                label,
                fill=C_PERI,
                text_color=C_WHITE,
                size_pt=16.5,
                bold=True,
                radius_adj=0.48,
                role="display",
            )
        else:
            add_textbox(
                slide,
                nx,
                13.0,
                96.0,
                31.0,
                [(label, 16.5, False, C_PERI_NAV, "display")],
                align=PP_ALIGN.CENTER,
                valign=MSO_ANCHOR.MIDDLE,
                margin_lr=0,
                margin_tb=0,
            )

    # Clean divider line
    add_rect(slide, 20.0, 54.5, 920.4, 2.2, fill=C_PERI)


def add_bottom_bar(slide, spans: list[tuple[str, bool]], font_size: float = 22.5) -> None:
    add_rect(slide, 0, 476.0, SLIDE_W, 64.0, fill=C_PERI)
    styled = [(txt, font_size, True, C_GOLD if is_gold else C_WHITE, "display") for txt, is_gold in spans]
    add_textbox(
        slide,
        40.0,
        478.0,
        880.4,
        58.0,
        [styled],
        align=PP_ALIGN.CENTER,
        valign=MSO_ANCHOR.MIDDLE,
        margin_lr=4,
        margin_tb=2,
    )


# ---------------------------------------------------------------------------
# Slide Builders (P01 - P27)
# ---------------------------------------------------------------------------

def build_p01(prs: Presentation) -> None:
    s = prs.slides.add_slide(prs.slide_layouts[6])
    s.shapes.add_picture(str(tpl("cover_bg.png")), Pt(0), Pt(0), Pt(SLIDE_W), Pt(SLIDE_H))
    s.shapes.add_picture(str(tpl("cover_wave.png")), Pt(0), Pt(183.9), Pt(SLIDE_W), Pt(356.1))
    s.shapes.add_picture(str(tpl("huawei_logo.png")), Pt(30.5), Pt(29.5), Pt(118.2), Pt(25.9))
    s.shapes.add_picture(str(tpl("ic_the_future.png")), Pt(811.1), Pt(497.1), Pt(119.5), Pt(13.4))
    s.shapes.add_picture(str(tpl("runner_wordcloud.png")), Pt(292.7), Pt(260.0), Pt(357.7), Pt(224.1))

    add_textbox(
        s,
        96.0,
        48.0,
        768.0,
        172.0,
        [
            ("第十一届华为ICT大赛中国创新赛", 30.0, True, C_PURPLE, "display"),
            ("赛题2：基于华为云 AgentArts 智能体开发平台的 Agent 设计和应用", 18.0, False, C_PURPLE, "body"),
            ("[参赛院校 + 队伍名称]", 20.5, True, C_PERI_DARK, "display"),
            ("SkyGuard：可信主动感知与安全受约束疏散决策智能体", 24.5, True, C_PURPLE_HERO, "display"),
        ],
        align=PP_ALIGN.CENTER,
        line_spacing=1.24,
        space_after=5.0,
    )
    add_pill_text(
        s,
        292.0,
        220.0,
        376.0,
        26.0,
        "研究原型 · 辅助决策（非真实应急指挥系统）",
        fill=C_LAV_BG,
        text_color=C_NAVY,
        size_pt=12.0,
        bold=True,
        line_color=C_BORDER_SOFT,
        line_w=0.9,
        radius_adj=0.48,
        role="display",
    )


def build_p02(prs: Presentation) -> None:
    s = prs.slides.add_slide(prs.slide_layouts[6])
    s.shapes.add_picture(str(tpl("cover_bg.png")), Pt(0), Pt(0), Pt(SLIDE_W), Pt(SLIDE_H))
    s.shapes.add_picture(str(tpl("toc_wave.png")), Pt(0), Pt(267.4), Pt(SLIDE_W), Pt(272.7))

    fb = s.shapes.build_freeform(Pt(0), Pt(0))
    fb.add_line_segments([(Pt(260.6), Pt(0)), (Pt(335.4), Pt(540.0)), (Pt(0), Pt(540.0))], close=True)
    trap = fb.convert_to_shape()
    trap.fill.solid()
    trap.fill.fore_color.rgb = C_LAV_TRAP
    trap.line.fill.background()

    s.shapes.add_picture(str(tpl("ic_the_future.png")), Pt(811.1), Pt(497.1), Pt(119.5), Pt(13.4))
    s.shapes.add_picture(str(tpl("runner_wordcloud.png")), Pt(7.0), Pt(423.8), Pt(141.7), Pt(88.7))

    add_textbox(
        s,
        12.0,
        192.0,
        250.0,
        160.0,
        [
            ("目录", 52.0, True, C_PURPLE, "display"),
            ("CONTENTS", 36.0, True, C_PERI_DARK, "kpi"),
        ],
        align=PP_ALIGN.CENTER,
        line_spacing=1.10,
        space_after=4.0,
    )

    chapters = [
        ("01", "项目背景", "Background & Pain Points", 53.6),
        ("02", "总体设计", "System Architecture", 143.5),
        ("03", "技术创新", "Key Innovations", 233.5),
        ("04", "平台适配与安全", "Platform & Guardrails", 323.3),
        ("05", "项目进展与展望", "Progress & Deliverables", 411.6),
    ]
    for num, label, eng, cy in chapters:
        card = s.shapes.add_shape(MSO_SHAPE.SNIP_1_RECTANGLE, Pt(404.9), Pt(cy), Pt(438.0), Pt(55.3))
        card.fill.solid()
        card.fill.fore_color.rgb = C_WHITE
        card.line.color.rgb = C_BORDER_SOFT
        card.line.width = Pt(0.85)
        add_shadow_xml(card)

        fold_fb = s.shapes.build_freeform(Pt(423.0), Pt(cy - 7.0))
        fold_fb.add_line_segments(
            [(Pt(475.3), Pt(cy - 7.0)), (Pt(481.5), Pt(cy + 1.9)), (Pt(416.8), Pt(cy + 1.9))], close=True
        )
        fold = fold_fb.convert_to_shape()
        fold.fill.solid()
        fold.fill.fore_color.rgb = C_NAVY
        fold.line.fill.background()

        badge = add_rect(s, 423.0, cy - 7.0, 52.3, 58.1, fill=C_PERI)
        tf = badge.text_frame
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = num
        set_run_font(r, 25.0, bold=True, color=C_WHITE, role="kpi")

        add_textbox(
            s,
            492.0,
            cy + 4.0,
            210.0,
            47.0,
            [(label, 23.0, True, C_PURPLE, "display")],
            align=PP_ALIGN.LEFT,
            valign=MSO_ANCHOR.MIDDLE,
        )
        add_textbox(
            s,
            698.0,
            cy + 4.0,
            134.0,
            47.0,
            [(eng, 10.5, False, C_MUTED, "body")],
            align=PP_ALIGN.RIGHT,
            valign=MSO_ANCHOR.MIDDLE,
        )


def build_p03(prs: Presentation) -> None:
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_master_chrome(s, "行业痛点", 0)

    sides = [
        (
            "传统人工与静态预案",
            PPT_ASSETS_DIR / "scenes" / "scene-stadium-isometric.jpg",
            PPT_ASSETS_DIR / "icons" / "cctv-blindspot.jpg",
            [
                [("• 盲区失真：", 12.5, True, C_INK), ("复杂场馆与开放滨水视野遮挡大，未标定监控易失真", 12.5, False, C_TEXT_DARK)],
                [("• 静态僵化：", 12.5, True, C_INK), ("固定疏散预案无法动态应对突发封控与闸口临时失效", 12.5, False, C_TEXT_DARK)],
                [("• 经验依赖：", 12.5, True, C_INK), ("跨区域风险联动分析与人工派单高度依赖现场经验", 12.5, False, C_TEXT_DARK)],
            ],
            "盲",
            32.0,
        ),
        (
            "通用大模型直接决策",
            PPT_ASSETS_DIR / "04-pillar3-ai-guardrail.jpg",
            PPT_ASSETS_DIR / "03-pillar2-capacity-routing.jpg",
            [
                [("• 越权幻觉：", 12.5, True, C_INK), ("大模型自生成参数或直接审批，易引发重复/越界派单", 12.5, False, C_TEXT_DARK)],
                [("• 无视物理：", 12.5, True, C_INK), ("忽略通道物理容量与双向对冲上限，易导致局部拥堵", 12.5, False, C_TEXT_DARK)],
                [("• 黑盒无底：", 12.5, True, C_INK), ("缺乏独立物理校验、四态熔断机制与全链路审计留痕", 12.5, False, C_TEXT_DARK)],
            ],
            "险",
            490.0,
        ),
    ]
    for title, img_l, img_r, pts, big_ch, sx in sides:
        card = add_rect(s, sx, 74.0, 438.0, 386.0, fill=C_LAV_CARD, line_color=C_BORDER_SOFT, line_w=0.85, rounded=True, radius_adj=0.05)
        add_shadow_xml(card)
        add_pill_text(s, sx + 18.0, 86.0, 200.0, 30.0, title, fill=C_PERI, text_color=C_WHITE, size_pt=14.5, radius_adj=0.45)

        add_framed_pic(s, img_l, sx + 16.0, 128.0, 198.0, 144.0, crop_fill=True, pad=3.5)
        add_framed_pic(s, img_r, sx + 224.0, 128.0, 198.0, 144.0, crop_fill=True, pad=3.5)

        add_textbox(
            s,
            sx + 16.0,
            286.0,
            326.0,
            162.0,
            pts,
            line_spacing=1.32,
            space_after=8.0,
        )

        # Soft-red circular seal badge for 盲 / 险
        badge = s.shapes.add_shape(MSO_SHAPE.OVAL, Pt(sx + 354.0), Pt(322.0), Pt(66.0), Pt(66.0))
        badge.fill.solid()
        badge.fill.fore_color.rgb = C_PINK_SOFT
        badge.line.color.rgb = C_PINK_BD
        badge.line.width = Pt(1.5)
        tf = badge.text_frame
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = big_ch
        set_run_font(r, 34.0, bold=True, color=C_RED, role="display")

    add_bottom_bar(
        s,
        [
            ("大型活动散场疏散", False),
            ("感知盲区大、大模型越权险", True),
            ("，亟需可信受约束智能体方案", False),
        ],
        font_size=23.0,
    )


def build_p04(prs: Presentation) -> None:
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_master_chrome(s, "发展趋势", 0)

    top_cards = [
        (PPT_ASSETS_DIR / "05-pillar4-field-stewards.jpg", "大型体育场馆常态化散场", 38.0),
        (PPT_ASSETS_DIR / "01-cover-riverfront-hero.jpg", "开放滨水空间大客流管控", 352.0),
        (PPT_ASSETS_DIR / "scenes" / "scene-venue-isometric.jpg", "突发封控与闸口失效重构", 666.0),
    ]
    for img_p, cap, cx in top_cards:
        add_framed_pic(s, img_p, cx, 76.0, 256.0, 152.0, crop_fill=True, pad=4.0)
        add_textbox(s, cx, 232.0, 256.0, 28.0, [(cap, 14.5, True, C_PERI_DARK, "display")], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    add_rect(s, 38.0, 270.0, 884.0, 186.0, fill=C_LAV_CARD, line_color=C_NAVY_DARK, line_w=1.6, rounded=True, dash=True, radius_adj=0.10)
    add_framed_pic(s, PPT_ASSETS_DIR / "02-pillar1-uav-blindspot.jpg", 54.0, 286.0, 176.0, 154.0, crop_fill=True, pad=3.5)

    add_textbox(
        s,
        240.0,
        286.0,
        140.0,
        154.0,
        [
            ("• 主动调查补盲", 14.0, True, C_RED, "display"),
            ("• 确定约束校验", 14.0, True, C_RED, "display"),
            ("• 人工审批闭环", 14.0, True, C_RED, "display"),
            ("• 全链路可审计", 14.0, True, C_RED, "display"),
        ],
        align=PP_ALIGN.LEFT,
        valign=MSO_ANCHOR.MIDDLE,
        line_spacing=1.22,
        space_after=8.0,
    )

    arr = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Pt(388.0), Pt(338.0), Pt(38.0), Pt(48.0))
    arr.fill.solid()
    arr.fill.fore_color.rgb = C_ORANGE
    arr.line.fill.background()

    pill_center = add_rect(s, 434.0, 326.0, 120.0, 72.0, fill=C_LAV_TRAP, line_color=C_PERI, line_w=1.0, rounded=True, radius_adj=0.16)
    add_shadow_xml(pill_center)
    add_textbox(
        s,
        436.0,
        326.0,
        116.0,
        72.0,
        [("可信安全\n决策智能体", 15.0, True, C_NAVY_DARK, "display")],
        align=PP_ALIGN.CENTER,
        valign=MSO_ANCHOR.MIDDLE,
    )

    add_framed_pic(s, SHOT_DIR / "04-command-center-normal.png", 566.0, 286.0, 168.0, 154.0, crop_fill=False, pad=3.0)
    add_framed_pic(s, SHOT_DIR / "02-simulation-awaiting.png", 742.0, 286.0, 168.0, 154.0, crop_fill=False, pad=3.0)

    add_bottom_bar(
        s,
        [
            ("“主动感知 + 独立校验 + 人工授权”正成为公共安全辅助决策的", False),
            ("核心技术趋势", True),
        ],
        font_size=22.0,
    )


def build_p05(prs: Presentation) -> None:
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_master_chrome(s, "政策与赛题契合", 0)

    cols = [
        (
            "“人工智能+”公共安全",
            "国务院《人工智能+行动意见》",
            PPT_ASSETS_DIR / "icons" / "safety-shield.jpg",
            [
                ("融合导向：", "推动 AI 与公共安全治理深度融合"),
                ("可控底线：", "强调安全可控、辅助研判与人机协同"),
                ("治理闭环：", "构建防风险、可监管的行业智能底座"),
            ],
            36.0,
        ),
        (
            "智慧城市数字化发展",
            "国家数据局《全域数字化转型意见》",
            PPT_ASSETS_DIR / "scenes" / "scene-hankou-isometric.jpg",
            [
                ("监测预警：", "强化城市运行安全监测与态势感知"),
                ("推演能力：", "推进多源数据融合与突发事件推演"),
                ("韧性提升：", "提升大型公共场所客流韧性治理水平"),
            ],
            346.0,
        ),
        (
            "AgentArts 智能体生态",
            "第十一届华为ICT大赛 · 赛题2",
            PPT_ASSETS_DIR / "icons" / "brand-emblem.jpg",
            [
                ("平台编排：", "基于 AgentArts 完成工作流与安全门禁设计"),
                ("知识工具：", "集成双层 RAG 隔离、15 项 MCP 工具调用"),
                ("工程闭环：", "打造可审计、可复现的行业辅助决策 Demo"),
            ],
            656.0,
        ),
    ]
    for idx, (head, doc_tag, icon_p, pts, cx) in enumerate(cols):
        add_textbox(s, cx + 10.0, 74.0, 250.0, 38.0, [(head, 19.0, True, C_PERI_DARK, "display")], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
        if idx < 2:
            arr = s.shapes.add_shape(MSO_SHAPE.CURVED_DOWN_ARROW, Pt(cx + 258.0), Pt(76.0), Pt(60.0), Pt(32.0))
            arr.fill.solid()
            arr.fill.fore_color.rgb = C_ARROW_BLUE
            arr.line.fill.background()

        card = add_rect(s, cx, 122.0, 270.0, 336.0, fill=C_WHITE, line_color=C_BORDER_SOFT, line_w=0.9, rounded=True, radius_adj=0.05)
        add_shadow_xml(card)

        add_rect(s, cx + 12.0, 134.0, 246.0, 56.0, fill=C_LAV_CARD, rounded=True, radius_adj=0.14)
        add_framed_pic(s, icon_p, cx + 18.0, 140.0, 44.0, 44.0, crop_fill=True, pad=2.0, shadow=False)
        add_textbox(s, cx + 68.0, 138.0, 184.0, 48.0, [("政策 / 赛事导向摘要", 13.5, True, C_NAVY, "display")], valign=MSO_ANCHOR.MIDDLE)

        add_rect(s, cx + 14.0, 204.0, 242.0, 40.0, fill=C_WHITE, line_color=C_RED_BRIGHT, line_w=1.6, rounded=True, radius_adj=0.12)
        add_textbox(s, cx + 16.0, 206.0, 238.0, 36.0, [(doc_tag, 12.5, True, C_RED, "display")], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

        rich_lines = [[(f"▪ {k}", 12.5, True, C_PERI_DARK), (v, 12.5, False, C_TEXT_DARK)] for k, v in pts]
        add_textbox(s, cx + 14.0, 258.0, 242.0, 186.0, rich_lines, line_spacing=1.34, space_after=10.0)

    add_bottom_bar(
        s,
        [
            ("政策引领与赛题要求双轮驱动，推动智能体向", False),
            ("高可信受约束执行", True),
            ("全面深化", False),
        ],
        font_size=23.0,
    )


def build_p06(prs: Presentation) -> None:
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_master_chrome(s, "核心问题剖析", 0)

    cols = [
        (
            "感知失真与盲区",
            "未标定摄像机与跨传感器冲突导致态势失真，低于 0.6 置信门槛即失去决策依据。",
            PPT_ASSETS_DIR / "02-pillar1-uav-blindspot.jpg",
            [
                [("• 盲区明显：", 12.0, True, C_INK), ("监控大面积遮挡导致视野缺失", 12.0, False, C_TEXT_DARK)],
                [("• 误报偏高：", 12.0, True, C_INK), ("单源阈值稳态误报达 ", 12.0, False, C_TEXT_DARK), ("27.8%–37.8%", 12.0, True, C_RED)],
                [("• 融合风险：", 12.0, True, C_INK), ("时钟偏移若静默融合将污染规划", 12.0, False, C_TEXT_DARK)],
            ],
            "不可信数据直接入规划，极易引发错误疏散指引",
            36.0,
        ),
        (
            "路线震荡与冲突",
            "静态预案无法响应突发封控，高频动态重规划又导致引导指令频繁翻转。",
            PPT_ASSETS_DIR / "03-pillar2-capacity-routing.jpg",
            [
                [("• 静态滞留：", 11.5, True, C_INK), ("突发封控下静态留滞 ", 11.5, False, C_TEXT_DARK), ("953人", 11.5, True, C_RED)],
                [("• 指令震荡：", 11.5, True, C_INK), ("标准滚动 MPC 切换达 ", 11.5, False, C_TEXT_DARK), ("3821人", 11.5, True, C_RED)],
                [("• 双向超限：", 11.5, True, C_INK), ("未共享物理容量易引发对冲超限", 11.5, False, C_TEXT_DARK)],
            ],
            "现场广播与引导指令频繁翻转，执行代价过高",
            352.0,
        ),
        (
            "智能体越权黑盒",
            "通用大模型陷入“只重生成、轻物理校核”的危险黑盒困境。",
            PPT_ASSETS_DIR / "04-pillar3-ai-guardrail.jpg",
            [
                [("• 循环越界：", 12.0, True, C_INK), ("自由多轮循环易死循环或重复建单", 12.0, False, C_TEXT_DARK)],
                [("• 参数篡改：", 12.0, True, C_INK), ("RAG 文本混入数值易", 12.0, False, C_TEXT_DARK), ("覆写容量门槛", 12.0, True, C_RED)],
                [("• 审批过期：", 12.0, True, C_INK), ("缺乏上下文版本号，变更后旧单失效", 12.0, False, C_TEXT_DARK)],
            ],
            "缺乏独立物理校验与人工最终授权安全底线",
            668.0,
        ),
    ]
    for title, top_txt, img_p, low_lines, warn_txt, cx in cols:
        card = add_rect(s, cx, 86.0, 260.0, 358.0, fill=C_LAV_CARD, line_color=C_BORDER_SOFT, line_w=0.8, rounded=True, radius_adj=0.06)
        add_shadow_xml(card)
        add_pill_text(s, cx + 44.0, 72.0, 172.0, 30.0, title, fill=C_PERI, text_color=C_WHITE, size_pt=15.0, radius_adj=0.45)
        add_textbox(s, cx + 14.0, 110.0, 232.0, 56.0, [(top_txt, 12.0, False, C_TEXT_DARK)], line_spacing=1.24)
        add_framed_pic(s, img_p, cx + 24.0, 172.0, 212.0, 126.0, crop_fill=True, pad=3.5)
        add_textbox(s, cx + 14.0, 308.0, 232.0, 126.0, low_lines, line_spacing=1.28, space_after=5.0)

        s.shapes.add_picture(str(tpl("warn_triangle.png")), Pt(cx - 6.0), Pt(455.0), Pt(42.0), Pt(54.0))
        add_rect(s, cx + 42.0, 464.0, 218.0, 42.0, fill=C_PEACH, line_color=C_PINK_BD, line_w=0.6, rounded=True, radius_adj=0.24)
        add_textbox(s, cx + 46.0, 465.0, 210.0, 40.0, [(warn_txt, 11.2, True, C_INK)], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)


def build_p07(prs: Presentation) -> None:
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_master_chrome(s, "竞品分析", 0)

    left_card = add_rect(s, 30.0, 74.0, 294.0, 386.0, fill=C_LAV_CARD, line_color=C_BORDER_SOFT, line_w=0.8, rounded=True, radius_adj=0.05)
    add_shadow_xml(left_card)
    add_rect(s, 30.0, 74.0, 294.0, 32.0, fill=C_ARROW_BLUE)
    add_textbox(s, 30.0, 74.0, 294.0, 32.0, [("现有传统预案与通用 Agent", 14.5, True, C_WHITE, "display")], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    add_framed_pic(s, PPT_ASSETS_DIR / "icons" / "cctv-blindspot.jpg", 44.0, 120.0, 166.0, 118.0, crop_fill=True, pad=3.0)
    add_framed_pic(s, PPT_ASSETS_DIR / "04-pillar3-ai-guardrail.jpg", 128.0, 178.0, 180.0, 122.0, crop_fill=True, pad=3.0)

    for by, b_spans in [
        (316.0, [("依赖", 11.5, False, C_TEXT_DARK), ("静态预案", 11.5, True, C_RED), ("，无法应对未知通道与突发封控", 11.5, False, C_TEXT_DARK)]),
        (382.0, [("大模型黑盒直出，", 11.5, False, C_TEXT_DARK), ("缺乏物理校验与防越权机制", 11.5, True, C_RED)]),
    ]:
        b = add_rect(s, 44.0, by, 266.0, 54.0, fill=C_WHITE, line_color=C_BORDER_SOFT, line_w=0.75, rounded=True, radius_adj=0.12)
        add_shadow_xml(b)
        add_textbox(s, 52.0, by + 4.0, 250.0, 46.0, [b_spans], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    arr = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Pt(332.0), Pt(244.0), Pt(28.0), Pt(36.0))
    arr.fill.solid()
    arr.fill.fore_color.rgb = C_ARROW_SKY
    arr.line.fill.background()

    add_rect(s, 368.0, 76.0, 562.0, 384.0, fill=C_WHITE, line_color=C_GRAY_ARROW, line_w=1.5, rounded=True, dash=True, radius_adj=0.05)
    add_rect(s, 384.0, 90.0, 530.0, 290.0, fill=C_LAV_CARD, rounded=True, radius_adj=0.07)
    add_pill_text(s, 502.0, 74.0, 294.0, 32.0, "我们的可信受约束方案", fill=C_PERI, text_color=C_WHITE, size_pt=16.0, radius_adj=0.5)

    pillars = [
        ("云端编排", PPT_ASSETS_DIR / "icons" / "edge-drone.jpg", "AgentArts 6节点\n+ 15项 MCP 工具", 398.0),
        ("主动推理", PPT_ASSETS_DIR / "icons" / "validator-gate.jpg", "VoI 预算调查\n+ TEN/MPC 规划", 566.0),
        ("安全内核", PPT_ASSETS_DIR / "icons" / "safety-shield.jpg", "14维独立校验\n+ 四态状态机", 734.0),
    ]
    for p_title, p_img, p_sub, px in pillars:
        add_rect(s, px, 134.0, 158.0, 232.0, fill=C_LAV_BG, line_color=C_BORDER_SOFT, line_w=0.6, rounded=True, radius_adj=0.10)
        add_rect(s, px + 18.0, 122.0, 122.0, 28.0, fill=C_ARROW_BLUE, rounded=True, radius_adj=0.35)
        add_textbox(s, px + 18.0, 122.0, 122.0, 28.0, [(p_title, 14.0, True, C_WHITE, "display")], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
        add_framed_pic(s, p_img, px + 24.0, 162.0, 110.0, 110.0, crop_fill=True, pad=3.0)
        add_textbox(s, px + 8.0, 282.0, 142.0, 74.0, [(p_sub, 12.8, True, C_TEXT_DARK)], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    bottom_pills = [
        ("零越权协同", "遇批即断绝不自审", 384.0),
        ("独立校验门禁", "绝不复用规划标志", 565.0),
        ("全证据可复现", "30种子与550测试", 746.0),
    ]
    for bt, bs, bx in bottom_pills:
        box = add_rect(s, bx, 392.0, 168.0, 56.0, fill=C_WHITE, line_color=C_BORDER_SOFT, line_w=0.8, rounded=True, radius_adj=0.12)
        add_shadow_xml(box)
        add_rect(s, bx + 16.0, 392.0, 136.0, 2.5, fill=C_PERI)
        add_textbox(s, bx + 4.0, 398.0, 160.0, 46.0, [(bt, 13.5, True, C_RED, "display"), (bs, 11.5, False, C_TEXT_DARK)], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE, space_after=2.0)

    add_bottom_bar(
        s,
        [
            ("守住公共安全辅助决策底线，打造", False),
            ("主动感知、独立校验、人工授权", True),
            ("的闭环研究原型", False),
        ],
        font_size=22.5,
    )


def build_p08(prs: Presentation) -> None:
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_master_chrome(s, "系统总体架构设计", 1)

    add_framed_pic(s, FIG_DIR / "fig1_system_architecture.png", 24.0, 64.0, 912.4, 424.0, crop_fill=False, pad=6.0, bg=C_LAV_CARD)

    add_rect(s, 24.0, 496.0, 912.4, 34.0, fill=C_LAV_BG, line_color=C_BORDER_SOFT, line_w=0.75, rounded=True, radius_adj=0.35)
    add_textbox(
        s,
        36.0,
        497.0,
        888.4,
        32.0,
        [
            [
                ("架构核心：", 12.0, True, C_PERI_DARK, "display"),
                ("4+1 确定性安全内核  ·  ", 12.0, True, C_INK),
                ("AgentArts 6 节点有界编排 + 15 项统一 MCP 工具  ·  ", 12.0, False, C_TEXT_DARK),
                ("独立校验器绝不读取 plan.status", 12.0, True, C_RED),
            ]
        ],
        align=PP_ALIGN.CENTER,
        valign=MSO_ANCHOR.MIDDLE,
    )


def build_p09(prs: Presentation) -> None:
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_master_chrome(s, "数据采集与场景体系", 1)

    # Left 2x2 showcase with high-value engineering maps & replays
    cards = [
        (PPT_ASSETS_DIR / "scenes" / "scene-hankou-isometric.jpg", "hankou-mvp.json (44区/78通道/11出口)", 26.0, 68.0, True),
        (PAPER_DIR / "figures" / "fig2_hankou_topology.png", "44区四级高程拓扑与 unknown 硬禁用", 258.0, 68.0, False),
        (drv("sanyang_sat_heatmap_clean.png"), "三阳 28 机位 z18 合成热力推演 (只读隔离)", 26.0, 268.0, False),
        (GPT6_DIR / "head-optimization" / "demos" / "wildtrack-7cam-head-replay" / "head-wall-preview.png", "公开多机位头检投影回放示例 (非现场实采)", 258.0, 268.0, False),
    ]
    for img_p, cap, cx, cy, cf in cards:
        add_framed_pic(s, img_p, cx, cy, 222.0, 188.0, crop_fill=cf, pad=5.0, caption=cap, cap_h=24.0, cap_size=9.5)

    blocks = [
        (
            "声明式合成场景数据集",
            [
                [("• 拓扑规模：", 13.0, True, C_PERI_DARK), ("汉口江滩 44区/78道/11出口 + 基础场馆 6区/11道/4出口", 13.0, False, C_TEXT_DARK)],
                [("• 内置规则：", 13.0, True, C_PERI_DARK), ("防汛 RULE_FLOOD_PREVENTION 与台阶折减限流规则", 13.0, False, C_TEXT_DARK)],
                [("• 诚实边界：", 13.0, True, C_PERI_DARK), ("含 unknown 未知通道强制禁用；面积/容量均为估算值", 13.0, False, C_TEXT_DARK)],
            ],
            70.0,
        ),
        (
            "公开视觉评测与回放隔离链路",
            [
                [("• 视觉评测：", 13.0, True, C_PERI_DARK), ("ShanghaiTech Part A 182图 (P2PNet CPU 复跑一致)", 13.0, False, C_TEXT_DARK)],
                [("• 回放展示：", 13.0, True, C_PERI_DARK), ("CityStreet C3 60帧/13区派生点位 (无真值，禁报精度)", 13.0, False, C_TEXT_DARK)],
                [("• 安全隔离：", 13.0, True, C_PERI_DARK), ("回放与三阳底图不入规划；未标定置信<=0.35即降级", 13.0, False, C_TEXT_DARK)],
            ],
            268.0,
        ),
    ]
    for btitle, blines, by in blocks:
        add_rect(s, 496.0, by, 434.0, 32.0, fill=C_LAV_TRAP, rounded=True, radius_adj=0.25)
        add_textbox(s, 496.0, by, 434.0, 32.0, [(btitle, 15.0, True, C_PERI_DARK, "display")], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
        add_textbox(s, 498.0, by + 40.0, 430.0, 148.0, blines, line_spacing=1.34, space_after=8.0)

    add_bottom_bar(
        s,
        [
            ("坚持", False),
            ("“场景是数据，判定是代码”", True),
            ("原则，严守合成推演与真实场馆边界", False),
        ],
        font_size=22.5,
    )


def build_p10(prs: Presentation) -> None:
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_master_chrome(s, "数据分类与评测矩阵", 1)

    add_rect(s, 28.0, 70.0, 496.0, 68.0, fill=C_LAV_CARD, line_color=C_BORDER_SOFT, line_w=0.8, rounded=True, radius_adj=0.14)
    add_textbox(
        s,
        40.0,
        74.0,
        472.0,
        60.0,
        [
            [
                ("实验治理：", 13.0, True, C_INK),
                ("固定 30 个独立随机种子", 13.0, True, C_RED),
                ("，V7.2 基线 299 文件冻结，178/178 证据一致性校验通过，全部负向结果完整保留。", 13.0, False, C_TEXT_DARK),
            ]
        ],
        valign=MSO_ANCHOR.MIDDLE,
        line_spacing=1.28,
    )

    add_textbox(s, 28.0, 148.0, 232.0, 24.0, [("表1 声明式双拓扑配置", 13.5, True, C_INK, "display")], align=PP_ALIGN.CENTER)
    add_table_styled(
        s,
        28.0,
        174.0,
        232.0,
        334.0,
        ["拓扑配置", "规模与规则"],
        [
            ["venue-default", "6区 / 11道 / 4口\n微基准与故障注入"],
            ["hankou-mvp", "44区 / 78道 / 11口\n防汛+台阶+未知通道"],
            ["三阳广场底图", "12区 / 28机位\n只读展示不入规划"],
            ["CityStreet C3", "60帧 / 13区点位\n派生回放无真值"],
            ["合计声明特性", "零代码切换 · 保守排未知"],
        ],
        [98.0, 134.0],
        header_size=11.0,
        cell_size=10.0,
    )

    add_textbox(s, 272.0, 148.0, 252.0, 24.0, [("表2 核心定量评测矩阵", 13.5, True, C_INK, "display")], align=PP_ALIGN.CENTER)
    add_table_styled(
        s,
        272.0,
        174.0,
        252.0,
        334.0,
        ["评测任务", "样本与核心指标"],
        [
            ["VoI 公平对照", "30×40=1200对\n收益+0.1265, 降本53.9%"],
            ["路线稳定性", "30×8=240配对\n切换降42%–64%"],
            ["突增检测消融", "30种子×7机制\nF1=1.000, 延迟1–2步"],
            ["多传感器融合", "30种子×9条件\n危险融合0%, 可用74.97%"],
            ["ShanghaiTech", "182图(CPU官方权重)\nMAE 57.24, F1 0.7405"],
        ],
        [94.0, 158.0],
        header_size=11.0,
        cell_size=10.0,
    )

    add_framed_pic(
        s,
        GPT6_DIR / "sanyang-map-and-crowd-sim" / "demos" / "sanyang_24h_crowd_curve.png",
        540.0,
        70.0,
        392.0,
        180.0,
        crop_fill=False,
        pad=4.0,
        caption="三阳核心段 24h 分区模拟人流曲线 (合成客流推演)",
        cap_h=18.0,
        cap_size=9.2,
    )
    add_framed_pic(
        s,
        SHOT_DIR / "04-command-center-normal.png",
        540.0,
        258.0,
        392.0,
        176.0,
        crop_fill=False,
        pad=4.0,
        caption="汉口 44 区总览实拍 (含 ascend·unverified 与 14项校验明牌)",
        cap_h=18.0,
        cap_size=9.2,
    )

    add_rect(s, 540.0, 442.0, 392.0, 66.0, fill=C_LAV_CARD, line_color=C_BORDER_SOFT, line_w=0.8, rounded=True, radius_adj=0.14)
    add_textbox(
        s,
        552.0,
        445.0,
        368.0,
        60.0,
        [
            [
                ("数据溯源声明：", 11.8, True, C_RED),
                ("全部定量结果直读冻结 JSON 与本机实测输出，严禁将合成基准或公开数据集包装为真实场馆实测。", 11.8, False, C_TEXT_DARK),
            ]
        ],
        valign=MSO_ANCHOR.MIDDLE,
        line_spacing=1.24,
    )


def build_p11(prs: Presentation) -> None:
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_master_chrome(s, "核心算法选择", 1)

    add_rect(s, 28.0, 70.0, 608.0, 186.0, fill=C_WHITE, line_color=C_GRAY_ARROW, line_w=1.5, rounded=True, dash=True, radius_adj=0.06)
    steps = [
        ("可信观测输入", "置信 >= 0.6\n防过期时间戳", C_LAV_TRAP, 42.0),
        ("双向共享规划", "TEN-MCF /\n滚动 MPC", RGBColor(0xFD, 0xEC, 0xD9), 190.0),
        ("执行感知门控", "承诺稳定 +\n紧急状态机", RGBColor(0xE0, 0xF5, 0xF1), 338.0),
        ("独立安全校验", "14项硬约束\n绝不读plan.status", C_GREEN_BG, 486.0),
    ]
    for idx, (st, ss, sc, sx) in enumerate(steps):
        add_rect(s, sx, 94.0, 134.0, 138.0, fill=sc, line_color=C_PERI, line_w=0.9, rounded=True, radius_adj=0.12)
        add_textbox(s, sx + 4.0, 106.0, 126.0, 38.0, [(st, 13.0, True, C_NAVY_DARK, "display")], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
        add_textbox(s, sx + 4.0, 152.0, 126.0, 68.0, [(ss, 11.5, False, C_TEXT_DARK)], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
        if idx < 3:
            add_textbox(s, sx + 133.0, 146.0, 16.0, 30.0, [("→", 15.0, True, C_PERI_DARK, "display")], align=PP_ALIGN.CENTER)

    add_table_styled(
        s,
        28.0,
        270.0,
        352.0,
        244.0,
        ["规划策略", "未疏散", "完成(m)", "切换人数"],
        [
            ["执行感知门控 V7.4", "3.81", "10.49", "1838"],
            ["紧急释放恢复 V7.5", "0", "10.59", "2214"],
            ["自适应切换 V7.3", "0", "10.88", "1369"],
            ["标准滚动 MPC", "16.47", "9.92", "3821"],
            ["静态基准 Static", "953", "19.60", "0"],
        ],
        [144.0, 64.0, 70.0, 74.0],
        header_size=11.0,
        cell_size=10.2,
    )
    add_rect(s, 27.0, 310.0, 354.0, 80.0, fill=None, line_color=C_RED_BRIGHT, line_w=2.4)

    # Crisp Pareto scatter instead of squished multi-panel chart
    add_framed_pic(
        s,
        drv("fig4_pareto_left.png"),
        388.0,
        270.0,
        248.0,
        244.0,
        crop_fill=False,
        pad=4.0,
        caption="V7.5 切换人数-累计队列 Pareto 权衡",
        cap_h=20.0,
        cap_size=9.5,
    )

    pills = [
        ("滚动MPC vs 静态MCF\n(消除953人突发滞留)", 72.0),
        ("门控/恢复 vs 标准MPC\n(切换降42%–52%)", 130.0),
        ("双向容量共享 vs 最短路\n(严格保证零容量违规)", 188.0),
    ]
    for pt_txt, py in pills:
        add_rect(s, 654.0, py, 276.0, 48.0, fill=C_LAV_BG, line_color=C_BORDER_SOFT, line_w=0.6, rounded=True, radius_adj=0.24)
        add_textbox(s, 660.0, py + 2.0, 264.0, 44.0, [(pt_txt, 12.8, True, C_TEXT_DARK)], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    for ax in [680.0, 746.0, 812.0, 878.0]:
        da = s.shapes.add_shape(MSO_SHAPE.DOWN_ARROW, Pt(ax), Pt(250.0), Pt(24.0), Pt(38.0))
        da.fill.solid()
        da.fill.fore_color.rgb = C_ARROW_BLUE
        da.line.fill.background()

    add_rect(s, 654.0, 304.0, 276.0, 210.0, fill=C_GREEN_BG, line_color=C_GREEN_BD, line_w=1.2, rounded=True, radius_adj=0.09)
    s.shapes.add_picture(str(tpl("hand_pointer.png")), Pt(666.0), Pt(314.0), Pt(46.0), Pt(46.0))
    add_textbox(s, 718.0, 316.0, 204.0, 42.0, [("选择 TEN/MPC+门控", 16.5, True, C_INK, "display")], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    add_textbox(
        s,
        668.0,
        372.0,
        248.0,
        130.0,
        [("兼顾 0 容错容量合规、零滞留疏散与可控切换稳定性，所有输出均须经过 14 维独立安全校验（合成场景评测）。", 12.2, False, C_TEXT_DARK)],
        line_spacing=1.34,
    )


def build_p12(prs: Presentation) -> None:
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_master_chrome(s, "系统概述", 1)

    add_framed_pic(s, FIG_DIR / "fig3_safety_statemachine_and_reservation.png", 36.0, 72.0, 470.0, 286.0, crop_fill=False, pad=5.0)

    for tx, sp in [
        (36.0, SHOT_DIR / "04-command-center-normal.png"),
        (198.0, SHOT_DIR / "02-simulation-awaiting.png"),
        (360.0, SHOT_DIR / "03-audit-agent-trace.png"),
    ]:
        add_framed_pic(s, sp, tx, 370.0, 146.0, 86.0, crop_fill=False, pad=3.0)

    add_rect(s, 558.0, 88.0, 368.0, 368.0, fill=C_WHITE, line_color=C_NAVY_DARK, line_w=1.6, rounded=True, dash=True, radius_adj=0.06)
    s.shapes.add_picture(str(tpl("target_icon.png")), Pt(528.0), Pt(64.0), Pt(92.0), Pt(82.0))

    g1 = add_rect(s, 590.0, 92.0, 310.0, 44.0, fill=C_PERI, rounded=True, radius_adj=0.24)
    add_shadow_xml(g1)
    add_textbox(s, 594.0, 92.0, 302.0, 44.0, [("核心目标1：主动感知与确定性安全", 14.5, True, C_WHITE, "display")], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    for gi, gtxt in enumerate(["VoI 预算驱动调查，量化减盲", "四态降序仲裁，低置信即熔断", "14维硬约束独立复算，绝不自证"]):
        gy = 148.0 + gi * 40.0
        add_textbox(s, 566.0, gy + 2.0, 26.0, 26.0, [("➜", 14.0, True, C_ORANGE)], align=PP_ALIGN.CENTER)
        bar = add_rect(s, 610.0, gy, 286.0, 32.0, fill=C_LAV_BG, line_color=C_BORDER_SOFT, line_w=0.6, rounded=True, radius_adj=0.22)
        add_shadow_xml(bar)
        add_textbox(s, 614.0, gy, 278.0, 32.0, [(gtxt, 12.5, True, C_PERI_DARK)], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    g2 = add_rect(s, 590.0, 292.0, 310.0, 44.0, fill=C_PERI, rounded=True, radius_adj=0.24)
    add_shadow_xml(g2)
    add_textbox(s, 594.0, 292.0, 302.0, 44.0, [("核心目标2：AgentArts 协同与可信闭环", 14.0, True, C_WHITE, "display")], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    for gi, gtxt in enumerate(["6节点有界编排 + 15项 MCP 工具", "防过期审批锁 + 原子持久化闭环"]):
        gy = 350.0 + gi * 44.0
        add_textbox(s, 566.0, gy + 2.0, 26.0, 26.0, [("➜", 14.0, True, C_ORANGE)], align=PP_ALIGN.CENTER)
        bar = add_rect(s, 610.0, gy, 286.0, 34.0, fill=C_LAV_BG, line_color=C_BORDER_SOFT, line_w=0.6, rounded=True, radius_adj=0.22)
        add_shadow_xml(bar)
        add_textbox(s, 614.0, gy, 278.0, 34.0, [(gtxt, 12.5, True, C_PERI_DARK)], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    add_bottom_bar(
        s,
        [
            ("以", False),
            ("独立校验与人工审批", True),
            ("筑牢安全根基，用", False),
            ("主动感知与 AgentArts", True),
            ("突破可信协同", False),
        ],
        font_size=22.0,
    )


def build_p13(prs: Presentation) -> None:
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_master_chrome(s, "创新点1：多源感知门禁与低误报检测", 2)

    # Left panel: visual false-positive before/after + limitations
    add_rect(s, 26.0, 72.0, 366.0, 448.0, fill=C_LAV_CARD, line_color=C_BORDER_SOFT, line_w=0.8, rounded=True, radius_adj=0.05)
    add_rect(s, 46.0, 84.0, 174.0, 28.0, fill=C_LAV_TRAP, rounded=True, radius_adj=0.35)
    add_textbox(s, 46.0, 84.0, 174.0, 28.0, [("单源阈值与视觉误检痛点", 13.5, True, C_INK, "display")], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    add_framed_pic(
        s,
        drv("wildtrack_before_after_top2.png"),
        42.0,
        120.0,
        334.0,
        196.0,
        crop_fill=False,
        pad=3.5,
        caption="公开多机位头检几何过滤对比 (BEFORE vs AFTER，非实采)",
        cap_h=18.0,
        cap_size=9.0,
    )
    add_textbox(
        s,
        42.0,
        326.0,
        334.0,
        74.0,
        [
            [("• 传统 ", 12.0, True, C_INK), ("3σ / CUSUM / SPRT", 12.0, True, C_RED), (" 稳定段误报高达 27.8%–37.8%", 12.0, False, C_TEXT_DARK)],
            [("• 跨源冲突：", 12.0, True, C_INK), ("未标定视频与传感器冲突若直接融合将污染规划", 12.0, False, C_TEXT_DARK)],
        ],
        line_spacing=1.28,
        space_after=4.0,
    )

    for mi, (mt, mc) in enumerate([("单源噪波", C_WHITE), ("冲突偏移", C_WHITE), ("高频误报", C_LAV_BG), ("污染态势", C_LAV_BG)]):
        mx = 42.0 + mi * 85.0
        add_rect(s, mx, 408.0, 78.0, 38.0, fill=mc, line_color=C_BORDER_SOFT, line_w=0.75, rounded=True, radius_adj=0.14)
        add_textbox(s, mx, 408.0, 78.0, 38.0, [(mt, 11.0, True, C_TEXT_DARK)], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    for bi, bt in enumerate(["误报引发告警疲劳", "冲突偏移未拦截"]):
        bx = 42.0 + bi * 170.0
        add_rect(s, bx, 460.0, 162.0, 38.0, fill=C_LAV_TRAP, rounded=True, radius_adj=0.18)
        add_textbox(s, bx, 460.0, 162.0, 38.0, [(bt, 12.5, True, C_INK, "display")], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    add_rect(s, 400.0, 72.0, 1.5, 448.0, fill=None, line_color=C_BORDER_GRAY, line_w=1.2, dash=True)

    # Right top 4-step gate pipeline
    pipe = [
        ("多源观测输入", C_LAV_TRAP, 412.0),
        ("HMAC·标定\n与偏移门禁", RGBColor(0xFD, 0xEC, 0xD9), 544.0),
        ("双阈值+持续+多传感", RGBColor(0xE0, 0xF5, 0xF1), 676.0),
        ("Fail-Closed融合", C_LAV_BG, 808.0),
    ]
    for pt_t, pt_c, px in pipe:
        add_rect(s, px, 72.0, 124.0, 58.0, fill=pt_c, line_color=C_PERI, line_w=0.9, rounded=True, radius_adj=0.14)
        add_textbox(s, px + 4.0, 74.0, 116.0, 54.0, [(pt_t, 11.5, True, C_NAVY_DARK, "display")], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    # Right middle crisp 3-panel paper figure
    add_framed_pic(
        s,
        drv("fig5_det_fusion_ab.png"),
        412.0,
        140.0,
        520.0,
        176.0,
        crop_fill=False,
        pad=4.0,
    )

    # Right lower ablation & honest boundary card
    card = add_rect(s, 412.0, 336.0, 520.0, 116.0, fill=C_WHITE, line_color=C_BORDER_SOFT, line_w=0.8, rounded=True, radius_adj=0.06)
    add_shadow_xml(card)
    add_pill_text(s, 428.0, 322.0, 198.0, 26.0, "消融验证与诚实边界", fill=C_PERI, text_color=C_WHITE, size_pt=13.0, radius_adj=0.48)
    add_textbox(
        s,
        426.0,
        352.0,
        494.0,
        96.0,
        [
            [("• 合成多传感器：", 11.5, True, C_INK), ("F1 = 1.000, FPR = 0.000", 11.5, True, C_RED), ("；去持续性误报 +10.0%，去多传感器 +6.7%", 11.5, False, C_TEXT_DARK)],
            [("• Fail-Closed 融合：", 11.5, True, C_INK), ("危险融合 0% (0/2400)，决策准确 97.19% vs 基线 77.44%", 11.5, False, C_TEXT_DARK)],
            [("• 诚实边界：", 11.5, True, C_NAVY), ("可用率 74.97% 须接降级链路；持续偏置(MAE 13.33)无法仅靠融合消除", 11.0, False, C_MUTED)],
        ],
        line_spacing=1.24,
        space_after=3.0,
    )

    add_rect(s, 412.0, 462.0, 520.0, 54.0, fill=C_PERI, rounded=True, radius_adj=0.24)
    add_textbox(
        s,
        424.0,
        464.0,
        496.0,
        50.0,
        [
            [
                ("合成序列下实现", 14.5, True, C_WHITE, "display"),
                ("零危险融合与零稳定误报", 14.5, True, C_GOLD, "display"),
                ("，以 Fail-Closed 守住感知入口", 14.5, True, C_WHITE, "display"),
            ]
        ],
        align=PP_ALIGN.CENTER,
        valign=MSO_ANCHOR.MIDDLE,
    )


def build_p14(prs: Presentation) -> None:
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_master_chrome(s, "创新点2：预算约束 VoI 主动调查", 2)

    add_rect(s, 26.0, 72.0, 294.0, 448.0, fill=C_LAV_CARD, line_color=C_BORDER_SOFT, line_w=0.8, rounded=True, radius_adj=0.05)
    add_rect(s, 44.0, 86.0, 258.0, 68.0, fill=C_WHITE, line_color=C_BORDER_SOFT, line_w=0.8, rounded=True, radius_adj=0.14)
    add_textbox(
        s,
        52.0,
        90.0,
        242.0,
        60.0,
        [
            ("朴素预算校验漏洞", 13.0, True, C_NAVY, "display"),
            ("0.9 + 1.0 > 1.0 越界动作被放行", 12.5, True, C_RED),
        ],
        align=PP_ALIGN.CENTER,
        valign=MSO_ANCHOR.MIDDLE,
    )
    add_textbox(s, 36.0, 164.0, 274.0, 32.0, [("固定巡检耗时高且不区分信息增益", 12.5, True, C_INK)], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    add_framed_pic(s, PPT_ASSETS_DIR / "02-pillar1-uav-blindspot.jpg", 42.0, 202.0, 262.0, 170.0, crop_fill=True, pad=3.5)
    add_textbox(
        s,
        36.0,
        384.0,
        274.0,
        118.0,
        [
            ("孤立单区视角忽视相邻区域风险传播", 12.2, False, C_TEXT_DARK),
            [("固定巡检耗时 ", 12.5, False, C_TEXT_DARK), ("3.57 min", 12.5, True, C_RED), ("，代价高且覆盖慢", 12.5, False, C_TEXT_DARK)],
        ],
        align=PP_ALIGN.CENTER,
        valign=MSO_ANCHOR.MIDDLE,
        space_after=6.0,
    )

    # Right top formula card
    add_rect(s, 336.0, 90.0, 596.0, 126.0, fill=C_LAV_CARD, line_color=C_BORDER_SOFT, line_w=0.8, rounded=True, radius_adj=0.08)
    add_pill_text(s, 336.0, 72.0, 272.0, 30.0, "VoI 净收益建模与统一预算准入", fill=C_PERI, text_color=C_WHITE, size_pt=14.0, radius_adj=0.5)
    add_textbox(
        s,
        350.0,
        106.0,
        382.0,
        104.0,
        [
            [("VoI(a) = wr·ΔR + wi·IG − wt·Ct − wc·Cc − wf·Pf", 13.5, True, C_INK, "display")],
            [("统一预算守卫：", 12.2, True, C_PERI_DARK), ("used + reserved + candidate ≤ max", 12.2, True, C_NAVY)],
            ("覆盖传播权重：目标 1.0 · 邻居 0.5 · 全局 0.3（未标定启发式）", 11.0, False, C_MUTED),
        ],
        valign=MSO_ANCHOR.MIDDLE,
        space_after=4.0,
    )
    add_rect(s, 742.0, 106.0, 176.0, 98.0, fill=C_WHITE, line_color=C_PERI, line_w=1.0, rounded=True, radius_adj=0.10)
    add_textbox(
        s,
        748.0,
        110.0,
        164.0,
        90.0,
        [("后验贝叶斯更新\n+ 准入容差 1e-9\n拦截 0.9+1.0 越界", 12.0, True, C_NAVY)],
        align=PP_ALIGN.CENTER,
        valign=MSO_ANCHOR.MIDDLE,
    )

    # Right middle benchmark card with fig4a VoI scatter embedded on right!
    add_rect(s, 336.0, 236.0, 596.0, 204.0, fill=C_LAV_CARD, line_color=C_BORDER_SOFT, line_w=0.8, rounded=True, radius_adj=0.08)
    add_pill_text(s, 336.0, 220.0, 288.0, 30.0, "30种子公平对照实验 (1200配对)", fill=C_PERI, text_color=C_WHITE, size_pt=14.0, radius_adj=0.5)
    add_textbox(
        s,
        348.0,
        256.0,
        286.0,
        176.0,
        [
            [("• 总风险降低：", 11.8, True, C_INK), ("Multi 0.1711 vs Single 0.0446", 11.8, True, C_RED), ("（配对差 +0.1265, d_z=1.27）", 11.5, False, C_TEXT_DARK)],
            [("• 覆盖与降本：", 11.8, True, C_INK), ("覆盖 6.74 vs 1.62 区；单区 VoI 降本 53.9%（1.77 vs 3.57 min）", 11.5, False, C_TEXT_DARK)],
            [("• 诚实边界：", 11.8, True, C_NAVY), ("Multi 单位效率 0.297 < Random(0.343)/Heuristic(0.396)；同 2 次尝试下冷却重试不提成功率", 11.0, False, C_MUTED)],
        ],
        line_spacing=1.26,
        space_after=6.0,
    )
    add_framed_pic(s, drv("fig4a_panel_voi.png"), 642.0, 248.0, 278.0, 182.0, crop_fill=False, pad=3.5)

    hb = add_rect(s, 336.0, 452.0, 596.0, 62.0, fill=C_PERI, rounded=True, radius_adj=0.24)
    add_shadow_xml(hb)
    add_textbox(
        s,
        348.0,
        454.0,
        572.0,
        58.0,
        [
            [
                ("统一预算硬约束下实现风险降低 ", 16.0, True, C_WHITE, "display"),
                ("+0.1265 (d_z=1.27)", 16.0, True, C_GOLD, "kpi"),
                ("，单区调查成本下降 ", 16.0, True, C_WHITE, "display"),
                ("53.9%", 16.0, True, C_GOLD, "kpi"),
            ]
        ],
        align=PP_ALIGN.CENTER,
        valign=MSO_ANCHOR.MIDDLE,
    )


def build_p15(prs: Presentation) -> None:
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_master_chrome(s, "创新点3：双向容量修正与执行门控", 2)

    add_rect(s, 26.0, 72.0, 280.0, 448.0, fill=C_LAV_CARD, line_color=C_BORDER_SOFT, line_w=0.8, rounded=True, radius_adj=0.05)
    add_textbox(s, 38.0, 84.0, 256.0, 30.0, [("动态重规划的稳定-效率困境", 14.5, True, C_NAVY, "display")], align=PP_ALIGN.CENTER)
    add_framed_pic(s, PPT_ASSETS_DIR / "03-pillar2-capacity-routing.jpg", 38.0, 122.0, 256.0, 152.0, crop_fill=True, pad=3.5)
    add_textbox(
        s,
        38.0,
        290.0,
        256.0,
        210.0,
        [
            [("• 指令切换过高：", 12.2, True, C_INK), ("标准滚动 MPC 切换高达 ", 12.2, False, C_TEXT_DARK), ("3821 人", 12.2, True, C_RED), ("，现场难以频繁广播变阵", 12.2, False, C_TEXT_DARK)],
            [("• 双向容量超限：", 12.2, True, C_INK), ("按单向全额计算易造成执行期对冲超限", 12.2, False, C_TEXT_DARK)],
            [("• 承诺锁定滞留：", 12.2, True, C_INK), ("高需求下若承诺窗口不释放将引入拥堵滞留", 12.2, False, C_TEXT_DARK)],
        ],
        line_spacing=1.28,
        space_after=8.0,
    )

    # Right top card with left bullets + right Pareto figure
    add_rect(s, 320.0, 90.0, 612.0, 188.0, fill=C_LAV_CARD, line_color=C_BORDER_SOFT, line_w=0.8, rounded=True, radius_adj=0.08)
    add_pill_text(s, 320.0, 72.0, 266.0, 30.0, "双向共享容量 + 执行感知门控", fill=C_PERI, text_color=C_WHITE, size_pt=14.0, radius_adj=0.5)
    add_textbox(
        s,
        332.0,
        106.0,
        322.0,
        164.0,
        [
            [("• 物理容量共享：", 11.8, True, C_INK), ("f(u→v,t) + f(v→u,t) ≤ C_phys(e,t)", 11.5, True, C_PERI_DARK), ("，8轮分配+逐分钟复核(违规=0)", 11.5, False, C_TEXT_DARK)],
            [("• 同执行模型门控：", 11.8, True, C_INK), ("FIFO+BPR+出口衰减投影，切换由 3821 降至 ", 11.5, False, C_TEXT_DARK), ("1838 (-52%)", 11.8, True, C_RED)],
            [("• 自适应权衡：", 11.8, True, C_INK), ("切换降至 ", 11.5, False, C_TEXT_DARK), ("1369 (-64%)", 11.8, True, C_RED), ("，耗时 +0.96 min、队列 +3968 人·分", 11.5, False, C_TEXT_DARK)],
        ],
        line_spacing=1.26,
        space_after=6.0,
    )
    add_framed_pic(s, drv("fig4_pareto_left.png"), 662.0, 100.0, 258.0, 168.0, crop_fill=False, pad=3.5)

    # Right middle card
    add_rect(s, 320.0, 296.0, 612.0, 144.0, fill=C_LAV_CARD, line_color=C_BORDER_SOFT, line_w=0.8, rounded=True, radius_adj=0.08)
    add_pill_text(s, 320.0, 280.0, 250.0, 30.0, "紧急状态机与诚实负结果", fill=C_PERI, text_color=C_WHITE, size_pt=14.0, radius_adj=0.5)
    for si, (st_lbl, st_bg) in enumerate([
        ("NORMAL", C_WHITE),
        ("RISK_WARNING", RGBColor(0xFE, 0xF3, 0xC7)),
        ("EMERGENCY_OVERRIDE", C_PINK_SOFT),
        ("RECOVERY", C_GREEN_BG),
    ]):
        sx = 334.0 + si * 146.0
        add_pill_text(s, sx, 318.0, 138.0, 24.0, st_lbl, fill=st_bg, text_color=C_NAVY_DARK, size_pt=9.2, line_color=C_PERI, line_w=0.9, radius_adj=0.45, role="body")
    add_textbox(
        s,
        334.0,
        348.0,
        584.0,
        84.0,
        [
            [("• 紧急覆盖：", 12.0, True, C_INK), ("出口突发故障时承诺即时失效，使用故障出口路线 0 条（静态 1.13 条）；恢复须独立校验通过", 12.0, False, C_TEXT_DARK)],
            [("• 负结果保留：", 12.0, True, C_NAVY), ("0/0 零容差门控拒绝全部候选（无零代价稳定）；riskDiscount=0.9、区域选择性与容量承诺均留档", 11.2, False, C_MUTED)],
        ],
        line_spacing=1.24,
        space_after=4.0,
    )

    chev = s.shapes.add_shape(MSO_SHAPE.CHEVRON, Pt(320.0), Pt(450.0), Pt(612.0), Pt(60.0))
    chev.fill.solid()
    chev.fill.fore_color.rgb = C_PERI
    chev.line.fill.background()
    add_textbox(
        s,
        352.0,
        452.0,
        548.0,
        56.0,
        [
            [
                ("切换人数由 3821 降至 ", 16.5, True, C_WHITE, "display"),
                ("1369–2214 (-42% ~ -64%)", 16.5, True, C_GOLD, "kpi"),
                ("，量化稳定与效率权衡", 16.5, True, C_WHITE, "display"),
            ]
        ],
        align=PP_ALIGN.CENTER,
        valign=MSO_ANCHOR.MIDDLE,
    )


def build_p16(prs: Presentation) -> None:
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_master_chrome(s, "创新点4：AgentArts 编排与双层 RAG 隔离", 2)

    add_rect(s, 26.0, 72.0, 296.0, 344.0, fill=C_LAV_CARD, line_color=C_BORDER_SOFT, line_w=0.8, rounded=True, radius_adj=0.05)
    add_textbox(s, 40.0, 84.0, 268.0, 30.0, [("通用 Agent 与 RAG 的安全隐患", 14.5, True, C_NAVY, "display")], align=PP_ALIGN.CENTER)
    add_textbox(
        s,
        40.0,
        126.0,
        268.0,
        270.0,
        [
            [("1. 防死循环：", 12.8, True, C_RED), ("自由多轮循环易死循环，或因重试生成重复工单。", 12.8, False, C_TEXT_DARK)],
            [("2. 参数防污：", 12.8, True, C_RED), ("非结构化 RAG 检索文本混入数值易覆写通道容量与置信门槛。", 12.8, False, C_TEXT_DARK)],
            [("3. 权限隔离：", 12.8, True, C_RED), ("Agent 若具备直接审批或飞控权限将彻底突破安全底线。", 12.8, False, C_TEXT_DARK)],
        ],
        line_spacing=1.34,
        space_after=12.0,
    )

    hb = add_rect(s, 26.0, 428.0, 296.0, 86.0, fill=C_PERI, rounded=True, radius_adj=0.22)
    add_shadow_xml(hb)
    add_textbox(
        s,
        36.0,
        432.0,
        276.0,
        78.0,
        [
            [
                ("RAG 只读隔离 + 6节点有界编排\n", 14.5, True, C_GOLD, "display"),
                ("杜绝黑盒越权与参数幻觉", 14.5, True, C_WHITE, "display"),
            ]
        ],
        align=PP_ALIGN.CENTER,
        valign=MSO_ANCHOR.MIDDLE,
    )

    add_framed_pic(s, FIG_DIR / "fig5_rag_knowledge_workflow.png", 336.0, 72.0, 596.0, 318.0, crop_fill=False, pad=5.0)

    roles = [
        ("角色A · 双层知识硬隔离", "场馆物理容量与置信门槛经 MCP 直读(绕过 RAG)，仅只读召回防汛与台阶 SOP。", 336.0),
        ("角色B · 有界编排与遇批即断", "Condition 门禁限制 max_steps=4 防环熔断；输出 PENDING_APPROVAL 后挂起等待人工审批（LOCAL DEMO）。", 642.0),
    ]
    for rt, rb, rx in roles:
        add_rect(s, rx, 412.0, 290.0, 102.0, fill=C_LAV_CARD, line_color=C_BORDER_SOFT, line_w=0.8, rounded=True, radius_adj=0.10)
        add_pill_text(s, rx + 16.0, 398.0, 258.0, 26.0, rt, fill=C_PERI, text_color=C_WHITE, size_pt=13.0, radius_adj=0.5)
        add_textbox(s, rx + 12.0, 430.0, 266.0, 76.0, [(rb, 11.8, False, C_TEXT_DARK)], line_spacing=1.28)


def build_p17(prs: Presentation) -> None:
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_master_chrome(s, "性能评估与定量实验", 2)

    add_table_styled(
        s,
        30.0,
        70.0,
        502.0,
        196.0,
        ["核心模块 / 评测指标", "Mean / 数值", "P95 / 边界口径"],
        [
            ["14维独立校验器 (6区)", "0.037 ms", "0.060 ms (5/5 故障检出)"],
            ["TEN 疏散规划器 (6区)", "0.281 ms", "0.566 ms (单进程本机)"],
            ["端到端 decision.recompute", "0.806 ms", "1.600 ms (含审计追加)"],
            ["TEN 7×7 网格 (539节点)", "5.367 ms", "5.890 ms (地毯式压力)"],
            ["ShanghaiTech Part A", "MAE 57.24", "F1@8px 0.7405 (CPU权重)"],
        ],
        [204.0, 112.0, 186.0],
        header_size=11.5,
        cell_size=10.5,
    )

    add_framed_pic(
        s,
        drv("fig4a_panel_latency.png"),
        544.0,
        70.0,
        388.0,
        196.0,
        crop_fill=False,
        pad=4.0,
        caption="单进程微基准 + ShanghaiTech 182 图 CPU 一致（非实馆精度）",
        cap_h=18.0,
        cap_size=9.2,
    )

    add_pill_text(s, 30.0, 280.0, 344.0, 30.0, "多传感器融合与负结果保留", fill=C_PERI, text_color=C_WHITE, size_pt=14.0, radius_adj=0.45)
    add_rect(s, 30.0, 320.0, 366.0, 194.0, fill=C_LAV_CARD, line_color=C_BORDER_SOFT, line_w=0.8, rounded=True, radius_adj=0.08)
    add_textbox(
        s,
        44.0,
        328.0,
        338.0,
        178.0,
        [
            [("97.19%", 26.0, True, C_RED, "kpi"), ("  Fail-Closed 融合准确", 14.0, True, C_INK, "display")],
            [("• 基线对比：", 12.0, True, C_INK), ("基线 77.44%，严格条件危险融合 = ", 12.0, False, C_TEXT_DARK), ("0% (0/2400)", 12.0, True, C_RED)],
            [("• 诚实留档：", 12.0, True, C_NAVY), ("全部实验直读冻结 JSON，完整保留“无零代价稳定”等 6 项负向与混合结果", 11.2, False, C_MUTED)],
        ],
        valign=MSO_ANCHOR.MIDDLE,
        line_spacing=1.30,
        space_after=6.0,
    )

    add_framed_pic(s, FIG_DIR / "fig4b_stability_and_fusion.png", 408.0, 276.0, 524.0, 240.0, crop_fill=False, pad=4.0)


def build_p18(prs: Presentation) -> None:
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_master_chrome(s, "AgentArts 契约适配与 MCP 生态", 3)

    pills = [
        ("POST /runtimes/{name}/invocations", 30.0, 272.0),
        ("x-hw-agentarts-session-id + SSE 流 + 5xx 重试", 326.0, 314.0),
        ("本地 ToolRegistry 安全围栏", 664.0, 266.0),
    ]
    for idx, (ptxt, px, pw) in enumerate(pills):
        add_rect(s, px, 70.0, pw, 34.0, fill=C_LAV_TRAP, line_color=C_PERI, line_w=0.9, rounded=True, radius_adj=0.5)
        add_textbox(s, px + 4.0, 70.0, pw - 8.0, 34.0, [(ptxt, 11.2, True, C_NAVY, "mono" if idx == 0 else "display")], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
        if idx < 2:
            add_textbox(s, px + pw + 1.0, 72.0, 22.0, 30.0, [("→", 15.0, True, C_PERI_DARK, "display")], align=PP_ALIGN.CENTER)

    add_framed_pic(s, FIG_DIR / "fig2_agentarts_workflow.png", 30.0, 116.0, 622.0, 400.0, crop_fill=False, pad=5.0, bg=C_LAV_CARD)

    add_rect(s, 668.0, 116.0, 262.0, 400.0, fill=C_LAV_CARD, line_color=C_NAVY_DARK, line_w=1.4, rounded=True, dash=True, radius_adj=0.06)
    add_pill_text(s, 682.0, 128.0, 234.0, 30.0, "15 项统一 MCP 工具生态", fill=C_PERI, text_color=C_WHITE, size_pt=13.5, radius_adj=0.5)

    mcp_items = [
        ("官方协议栈与双传输", "MCP SDK v1.32.2，stdio 与 Streamable HTTP POST /mcp 共用 MvpService 单例", False),
        ("三层权限分级工具", "态势/场馆查询 · 预测与 VoI 分析 · 仅输出 PENDING_APPROVAL 工单提案", False),
        ("Schema 与全链路审计", "统一声明角色、Zod 校验、超时控制与 JSONL 审计留痕", False),
        ("越权拦截 & 诚实边界", "agent 调反馈接口返回 FORBIDDEN；官方契约与 Stub 已测，真实租户待接入", True),
    ]
    for mi, (mt, mb, is_warn) in enumerate(mcp_items):
        my = 172.0 + mi * 85.0
        add_rect(s, 682.0, my, 234.0, 75.0, fill=C_PEACH if is_warn else C_WHITE, line_color=C_RED if is_warn else C_BORDER_SOFT, line_w=1.1, rounded=True, radius_adj=0.10)
        add_textbox(
            s,
            690.0,
            my + 4.0,
            218.0,
            67.0,
            [(mt, 12.2, True, C_RED if is_warn else C_PURPLE, "display"), (mb, 10.5, False, C_TEXT_DARK)],
            line_spacing=1.22,
            space_after=2.0,
        )


def build_p19(prs: Presentation) -> None:
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_master_chrome(s, "安全护栏加固与昇腾边缘契约", 3)

    add_rect(s, 28.0, 72.0, 904.0, 218.0, fill=C_LAV_CARD, line_color=C_BORDER_SOFT, line_w=0.8, rounded=True, radius_adj=0.05)
    add_textbox(s, 46.0, 81.0, 440.0, 28.0, [("确定性安全防线与单实例持久化（已实测）", 15.5, True, C_INK, "display")])
    add_pill_text(s, 720.0, 79.0, 196.0, 26.0, "550测试与故障注入已验证", fill=C_GREEN_BG, text_color=C_TEAL, size_pt=11.0, line_color=C_GREEN_BD, line_w=1.0, radius_adj=0.5)

    c4 = [
        ("14 维独立校验器", "纯函数独立重建硬约束，绝不读取 plan.status。", "故障注入 5/5 · 0.037ms", PPT_ASSETS_DIR / "icons" / "validator-gate.jpg"),
        ("四态确定性状态机", "DEGRADED > REJECT > REROUTE > NORMAL。", "故障注入 6/6 · 0误发", PPT_ASSETS_DIR / "icons" / "safety-shield.jpg"),
        ("工单防过期与资源锁", "context_version 拦截(409) + 15m TTL + SHA-256幂等。", "同键异参 409 · 超时释放", PPT_ASSETS_DIR / "icons" / "human-approval.jpg"),
        ("单实例原子持久化", "MVP_STATE_FILE (.tmp→fsync→.bak + SHA-256)", "双损或超前版本拒启", PPT_ASSETS_DIR / "icons" / "audit-ledger.jpg"),
    ]
    for ci, (ct, cb, cm, ic_p) in enumerate(c4):
        cx = 44.0 + ci * 222.0
        add_rect(s, cx, 118.0, 208.0, 158.0, fill=C_WHITE, line_color=C_BORDER_SOFT, line_w=1.0, rounded=True, radius_adj=0.09)
        add_framed_pic(s, ic_p, cx + 10.0, 124.0, 28.0, 28.0, crop_fill=True, pad=1.5, shadow=False)
        add_textbox(s, cx + 44.0, 123.0, 156.0, 30.0, [(ct, 13.0, True, C_PURPLE, "display")], valign=MSO_ANCHOR.MIDDLE)
        add_textbox(s, cx + 10.0, 158.0, 188.0, 72.0, [(cb, 11.5, False, C_TEXT_DARK)], line_spacing=1.26)
        add_rect(s, cx + 10.0, 236.0, 188.0, 28.0, fill=C_LAV_BG, rounded=True, radius_adj=0.25)
        add_textbox(s, cx + 12.0, 236.0, 184.0, 28.0, [(cm, 10.5, True, C_PERI_DARK)], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    add_rect(s, 28.0, 304.0, 904.0, 214.0, fill=C_LAV_CARD, line_color=C_BORDER_SOFT, line_w=0.8, rounded=True, radius_adj=0.05)
    add_textbox(s, 46.0, 313.0, 460.0, 28.0, [("华为昇腾（Ascend）边缘推理适配契约", 15.5, True, C_INK, "display")])
    add_pill_text(s, 670.0, 311.0, 246.0, 26.0, "诚实分级：契约与CPU基准 · NPU待实机", fill=C_PEACH, text_color=C_RED, size_pt=10.5, line_color=C_ORANGE, line_w=1.0, radius_adj=0.5)

    add_rect(s, 44.0, 348.0, 428.0, 156.0, fill=C_WHITE, line_color=C_GREEN_BD, line_w=1.2, rounded=True, radius_adj=0.08)
    add_textbox(
        s,
        56.0,
        354.0,
        404.0,
        144.0,
        [
            ("✓ 已实现：环境探针、外部契约与 CPU ONNX 基准", 13.0, True, C_TEAL, "display"),
            ("• 4项探针：CANN toolkit / npu-smi / CMD / MODEL", 11.8, False, C_TEXT_DARK),
            ("• 推理契约：stdin/stdout JSON+Zod；/observations/ascend 缺失返回 503 fail-closed", 11.8, False, C_TEXT_DARK),
            ("• forecast_linear.onnx CPUExecutionProvider 实测：p50 0.0116 ms, p95 0.0324 ms, max_abs_diff=0", 11.8, True, C_NAVY),
        ],
        line_spacing=1.24,
        space_after=4.0,
    )

    add_rect(s, 488.0, 348.0, 428.0, 156.0, fill=C_WHITE, line_color=C_PINK_BD, line_w=1.2, rounded=True, radius_adj=0.08)
    add_textbox(
        s,
        500.0,
        354.0,
        404.0,
        144.0,
        [
            ("✗ 未实机：外部硬件条件阻塞（严禁夸大表述）", 13.0, True, C_RED, "display"),
            ("• 宿主机无物理 NPU / CANN / atc / .om 模型文件", 11.8, False, C_TEXT_DARK),
            [("• 接口恒返回 ", 11.8, False, C_TEXT_DARK), ("verified_on_this_host: false", 11.5, True, C_RED, "mono"), ("，严禁将 CPU 延迟表述为 NPU 性能", 11.8, True, C_INK)],
            ("• 已通过 CrowdInferenceProvider 预留平滑实机替换接口", 11.8, False, C_MUTED),
        ],
        line_spacing=1.26,
        space_after=5.0,
    )


def add_mountain_backdrop(s, with_polyline: bool = True, with_runner: bool = True) -> None:
    s.shapes.add_picture(str(tpl("mountain_bg.png")), Pt(-7.3), Pt(96.2), Pt(1041.3), Pt(443.8))
    if with_polyline:
        p1 = [(32.7, 505.3), (76.0, 496.7), (115.3, 496.7), (178.0, 483.3), (217.3, 482.7), (251.3, 471.3), (280.0, 489.3), (301.3, 479.3), (332.7, 472.0), (360.7, 456.7), (395.3, 465.3), (402.7, 446.0), (432.0, 426.0)]
        p2 = [(432.0, 426.0), (444.7, 432.7), (456.0, 418.0), (483.3, 400.0), (503.3, 369.3), (523.3, 360.7), (596.0, 410.7), (624.0, 386.7), (684.7, 366.0), (706.0, 358.7), (755.3, 314.7), (783.3, 335.3), (894.7, 250.0), (925.3, 210.7), (974.7, 241.3)]
        add_polyline(s, p1, color=C_LINE_BLUE, width_pt=2.8)
        add_polyline(s, p2, color=C_LINE_BLUE, width_pt=2.8)
    if with_runner:
        s.shapes.add_picture(str(tpl("small_runner.png")), Pt(15.5), Pt(407.5), Pt(124.3), Pt(97.8))


def build_p20(prs: Presentation) -> None:
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_master_chrome(s, "项目进展", 4)
    add_mountain_backdrop(s, with_polyline=True, with_runner=True)

    milestones = [
        (
            166.5,
            374.0,
            484.0,
            66.0,
            245.0,
            "Phase 1 · MVP – V6.2",
            [("构建 ", C_TEXT_DARK, False), ("4+1 安全内核", C_RED, True), ("、14维校验器与四态机；完成 ", C_TEXT_DARK, False), ("30 种子", C_RED, True), (" VoI 与 46 项证据冻结。", C_TEXT_DARK, False)],
        ),
        (
            412.5,
            334.0,
            444.0,
            302.0,
            190.0,
            "Phase 2 · V6.3 – V6.5",
            [("落地 ", C_TEXT_DARK, False), ("ShanghaiTech Part A", C_RED, True), (" 视觉评测与 CityStreet 回放；实现资源预留锁与单实例持久化。", C_TEXT_DARK, False)],
        ),
        (
            645.5,
            270.0,
            380.0,
            524.0,
            126.0,
            "Phase 3 · V7.0 – V7.5",
            [("多方法预测、共享容量 MPC、执行门控与 Fail-Closed 融合，通过 ", C_TEXT_DARK, False), ("178/178", C_RED, True), (" 核验。", C_TEXT_DARK, False)],
        ),
        (
            849.0,
            193.0,
            302.0,
            746.0,
            66.0,
            "Phase 4 · V7.6 – 2026.12",
            [("完成汉口 ", C_TEXT_DARK, False), ("44 区", C_RED, True), ("与三阳总览；通过 ", C_TEXT_DARK, False), ("550/550", C_RED, True), (" 全栈测试并推进论文专利。", C_TEXT_DARK, False)],
        ),
    ]
    for px, pin_top, pin_bot, bx, by, m_title, m_spans in milestones:
        add_rect(s, px, pin_top, 1.8, pin_bot - pin_top, fill=C_LINE_BLUE)
        dot = s.shapes.add_shape(MSO_SHAPE.OVAL, Pt(px - 3.6), Pt(pin_top - 4.0), Pt(9.0), Pt(9.0))
        dot.fill.solid()
        dot.fill.fore_color.rgb = C_LINE_BLUE
        dot.line.fill.background()

        rich = [(t, 12.2, b, col) for t, col, b in m_spans]
        add_textbox(
            s,
            bx,
            by,
            208.0,
            126.0,
            [(m_title, 14.5, True, C_INK, "display"), rich],
            align=PP_ALIGN.CENTER,
            line_spacing=1.26,
            space_after=4.0,
        )


def build_p21(prs: Presentation) -> None:
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_master_chrome(s, "需求分析，场景建模", 4)
    add_mountain_backdrop(s, with_polyline=True, with_runner=True)

    add_textbox(
        s,
        34.0,
        136.0,
        304.0,
        220.0,
        [
            ("Phase 1：场景建模与 4+1 内核", 16.5, True, C_INK, "display"),
            [("围绕大型活动散场需求，确立 ", 13.5, False, C_TEXT_DARK), ("“场景是数据，判定是代码”", 13.5, True, C_RED), (" 架构，完成汉口江滩 44 区四级高程拓扑与基础场馆 6 区声明式建模。", 13.5, False, C_TEXT_DARK)],
        ],
        line_spacing=1.34,
        space_after=10.0,
    )

    imgs = [
        (PPT_ASSETS_DIR / "01-cover-riverfront-hero.jpg", 346.0, 72.0, 286.0, 184.0, True),
        (drv("hankou_4tier_map_crop.png"), 646.0, 72.0, 286.0, 184.0, False),
        (SHOT_DIR / "01-live-overview.png", 442.0, 270.0, 434.0, 216.0, False),
    ]
    for ip, ix, iy, iw, ih, cf in imgs:
        add_framed_pic(s, ip, ix, iy, iw, ih, crop_fill=cf, pad=4.0)


def build_p22(prs: Presentation) -> None:
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_master_chrome(s, "现场攻坚，系统搭建", 4)
    add_mountain_backdrop(s, with_polyline=True, with_runner=True)

    add_textbox(
        s,
        34.0,
        176.0,
        300.0,
        210.0,
        [
            ("Phase 2–3：全栈闭环与 30 种子基准", 16.5, True, C_INK, "display"),
            [("搭建指挥白大屏与 ", 13.5, False, C_TEXT_DARK), ("/staff 移动端双端闭环", 13.5, True, C_RED), ("，接入 15 项 MCP 与原子持久化；完成 V7.0–V7.5 30 种子对比与 ", 13.5, False, C_TEXT_DARK), ("178/178", 13.5, True, C_RED), (" 证据核验。", 13.5, False, C_TEXT_DARK)],
        ],
        line_spacing=1.34,
        space_after=10.0,
    )

    imgs = [
        (SHOT_DIR / "02-simulation-awaiting.png", 346.0, 72.0, 342.0, 198.0),
        (SHOT_DIR / "03-audit-agent-trace.png", 404.0, 282.0, 330.0, 188.0),
        (RAW_SHOT_DIR / "03-staff-feedback.png", 704.0, 86.0, 226.0, 372.0),
    ]
    for ip, ix, iy, iw, ih in imgs:
        add_framed_pic(s, ip, ix, iy, iw, ih, crop_fill=False, pad=4.0)


def build_p23(prs: Presentation) -> None:
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_master_chrome(s, "全面开源，软著与专利成果", 4)
    add_mountain_backdrop(s, with_polyline=True, with_runner=False)

    # Top-left verification KPI card
    c1 = add_rect(s, 30.0, 72.0, 420.0, 148.0, fill=C_WHITE, line_color=C_BORDER_SOFT, line_w=0.9, rounded=True, radius_adj=0.05)
    add_shadow_xml(c1)
    add_textbox(s, 44.0, 78.0, 392.0, 24.0, [("全栈自动化测试实测：550/550 通过 (2026-12-12)", 13.5, True, C_TEAL, "display")])
    for ki, (k_num, k_lbl) in enumerate([("398/398", "后端 Vitest (14.2s)"), ("152/152", "前端 20文件 (8.1s)"), ("299 文件", "V7.2 SHA-256 冻结"), ("178/178", "证据一致性核验")]):
        kx = 44.0 + (ki % 2) * 196.0
        ky = 108.0 + (ki // 2) * 50.0
        add_rect(s, kx, ky, 186.0, 42.0, fill=C_LAV_CARD, line_color=C_BORDER_SOFT, line_w=0.6, rounded=True, radius_adj=0.16)
        add_textbox(s, kx + 8.0, ky + 3.0, 170.0, 36.0, [(k_num, 13.5, True, C_RED, "kpi"), (k_lbl, 10.2, False, C_MUTED)], line_spacing=1.12, space_after=0.0)

    # Software Copyright placeholder card
    c2 = add_rect(s, 54.0, 232.0, 412.0, 122.0, fill=C_LAV_CARD, line_color=C_PERI, line_w=1.6, rounded=True, dash=True, radius_adj=0.06)
    add_shadow_xml(c2)
    add_textbox(
        s,
        68.0,
        240.0,
        384.0,
        106.0,
        [
            ("软件著作权证明占位框（请替换为证书 / 受理书截图）", 13.0, True, C_PURPLE, "display"),
            ("作品名称：SkyGuard 主动感知与可信疏散辅助决策系统", 12.2, True, C_INK),
            ("涵盖：声明式场景引擎、14维安全校验器、RBAC 审批与全链路审计源码", 11.0, False, C_MUTED),
        ],
        align=PP_ALIGN.CENTER,
        valign=MSO_ANCHOR.MIDDLE,
        line_spacing=1.26,
        space_after=4.0,
    )

    # Core Invention Patent placeholder card
    c3 = add_rect(s, 236.0, 366.0, 412.0, 136.0, fill=C_WHITE, line_color=C_PERI, line_w=1.6, rounded=True, dash=True, radius_adj=0.06)
    add_shadow_xml(c3)
    add_textbox(
        s,
        250.0,
        374.0,
        384.0,
        120.0,
        [
            ("核心发明专利证明占位框（请替换为受理书 / 交底书首页）", 12.8, True, C_RED, "display"),
            ("技术方向：VoI 预算主动调查、14维物理校验与防越权编排", 12.0, True, C_INK),
            ("状态：核心发明专利申报推进中（待补充真实申请号截图）", 11.0, False, C_MUTED),
        ],
        align=PP_ALIGN.CENTER,
        valign=MSO_ANCHOR.MIDDLE,
        line_spacing=1.28,
        space_after=4.0,
    )

    add_textbox(
        s,
        486.0,
        80.0,
        444.0,
        240.0,
        [
            ("Phase 4 · 成果转化与壁垒建设", 17.5, True, C_INK, "display"),
            [
                ("系统已通过 ", 14.2, False, C_TEXT_DARK),
                ("550/550 全栈自动化测试", 14.2, True, C_RED),
                (" 与 299 文件基线冻结。围绕可信主动感知与防越权智能体核心技术，同步推进", 14.2, False, C_TEXT_DARK),
                ("软件著作权登记", 14.2, True, C_RED),
                ("及", 14.2, False, C_TEXT_DARK),
                ("发明专利申报", 14.2, True, C_RED),
                ("，构建完整 30 种子复现脚本与脱敏提交包。", 14.2, False, C_TEXT_DARK),
            ],
        ],
        line_spacing=1.38,
        space_after=10.0,
    )


def build_p24(prs: Presentation) -> None:
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_master_chrome(s, "以赛促用，论文与白皮书成果", 4)
    add_mountain_backdrop(s, with_polyline=True, with_runner=False)

    # Real IEEE-format paper page-01 render (back) + Real 20-page Whitepaper Cover (front)
    add_framed_pic(
        s,
        PAPER_DIR / ".aris" / "pages" / "page-01.png",
        28.0,
        72.0,
        244.0,
        326.0,
        crop_fill=False,
        pad=4.0,
        bg=C_WHITE,
        border=C_BORDER_SOFT,
    )
    add_pill_text(s, 36.0, 392.0, 198.0, 22.0, "研究稿件首页（投稿推进中）", fill=C_NAVY, text_color=C_WHITE, size_pt=9.5, radius_adj=0.45)

    add_framed_pic(
        s,
        drv("whitepaper_cover.png"),
        204.0,
        152.0,
        246.0,
        336.0,
        crop_fill=False,
        pad=4.0,
        bg=C_WHITE,
        border=C_PERI,
        line_w=1.4,
    )
    add_pill_text(s, 218.0, 482.0, 218.0, 24.0, "20 页技术白皮书（已定稿）", fill=C_PERI, text_color=C_WHITE, size_pt=10.0, radius_adj=0.45)

    add_textbox(
        s,
        472.0,
        82.0,
        460.0,
        310.0,
        [
            ("科研论文与工程白皮书双轨交付", 17.5, True, C_INK, "display"),
            [
                ("• 学术论文：", 13.8, True, C_INK),
                ("完成英文 IEEE 研究稿件 ", 13.8, False, C_TEXT_DARK),
                ("《Fail-Closed Under Uncertainty...》", 13.8, True, C_NAVY),
                (" 与中文稿件 ", 13.8, False, C_TEXT_DARK),
                ("《SkyGuard：面向大型活动散场的风险感知主动调查与可信人机协同》", 13.8, True, C_RED),
                ("（投稿推进中，完整披露负向消融与硬件边界）。", 13.8, False, C_TEXT_DARK),
            ],
            [
                ("• 技术白皮书：", 13.8, True, C_INK),
                ("定稿交付 20 页 ", 13.8, False, C_TEXT_DARK),
                ("《SkyGuard 项目技术设计说明书》", 13.8, True, C_PURPLE),
                ("，涵盖 1–7 章完整架构设计与冻结基准，通过事实红线全量审计（0 违规）。", 13.8, False, C_TEXT_DARK),
            ],
        ],
        line_spacing=1.36,
        space_after=12.0,
    )


def build_p25(prs: Presentation) -> None:
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_master_chrome(s, "商业前景", 4)

    cards = [
        (
            "大型体育场馆散场",
            PPT_ASSETS_DIR / "05-pillar4-field-stewards.jpg",
            True,
            [
                ("T1 利旧：", "接入现有摄像头，降低试点改造成本"),
                ("动态疏导：", "多闸口时间扩展流缓解赛后离场峰值"),
                ("安全兜底：", "人工审批闭环杜绝误报引发广播踩踏"),
            ],
            22.0,
        ),
        (
            "城市滨水开放景区",
            PPT_ASSETS_DIR / "01-cover-riverfront-hero.jpg",
            True,
            [
                ("零码复用：", "44区声明式拓扑配置快速适配新景区"),
                ("硬规则锁：", "内置防汛与台阶限流，强制排除未知"),
                ("协同补盲：", "无人机出箱观察缓解高密度视野盲区"),
            ],
            330.0,
        ),
        (
            "T1→T3 演进与交通枢纽",
            FIG_DIR / "fig6_commercial_roi.png",
            False,
            [
                ("平滑演进：", "从利旧网关逐步升级至边缘全栈架构"),
                ("冲突阻断：", "Fail-Closed 融合抵御时钟偏移与损坏"),
                ("监管追溯：", "全链路 JSONL 审计满足高可信运维规范"),
            ],
            638.0,
        ),
    ]
    for title, img_p, cf, bullets, cx in cards:
        outer = add_rect(s, cx + 6.0, 96.0, 294.0, 396.0, fill=C_PERI, rounded=True, radius_adj=0.06)
        add_shadow_xml(outer)
        add_rect(s, cx, 118.0, 294.0, 368.0, fill=C_WHITE, line_color=C_PERI, line_w=1.8, rounded=True, radius_adj=0.06)
        add_rect(s, cx, 84.0, 204.0, 44.0, fill=C_WHITE, line_color=C_PERI, line_w=1.4, rounded=True, radius_adj=0.28)
        add_rect(s, cx + 2.0, 112.0, 200.0, 22.0, fill=C_WHITE)
        add_textbox(s, cx + 6.0, 86.0, 192.0, 38.0, [(title, 15.5, True, C_PERI_DARK, "display")], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

        add_framed_pic(s, img_p, cx + 14.0, 142.0, 266.0, 174.0, crop_fill=cf, pad=3.0, shadow=False)
        add_rect(s, cx + 20.0, 326.0, 254.0, 1.4, fill=None, line_color=C_DASH_BLUE, line_w=1.2, dash=True)
        rich_b = [[(f"• {k}", 11.8, True, C_INK), (v, 11.8, False, C_TEXT_DARK)] for k, v in bullets]
        add_textbox(s, cx + 14.0, 336.0, 266.0, 142.0, rich_b, line_spacing=1.28, space_after=7.0)

    add_textbox(
        s,
        22.0,
        504.0,
        916.0,
        28.0,
        [("注：T1 软件利旧 / T2 云边端 / T3 昇腾边缘演进为工程估算规划（非实测财务 ROI）；T2 云租户与 T3 NPU/现场测绘待外部条件就绪后实测验证。", 10.5, False, C_MUTED)],
        align=PP_ALIGN.CENTER,
        valign=MSO_ANCHOR.MIDDLE,
    )


def build_p26(prs: Presentation) -> None:
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_master_chrome(s, "系统展示", 4)

    outer = add_rect(s, 108.0, 72.0, 744.0, 434.0, fill=C_INK, rounded=True, radius_adj=0.02)
    add_shadow_xml(outer)
    add_rect(s, 116.0, 80.0, 728.0, 418.0, fill=C_WHITE)
    add_pic_fit(s, SHOT_DIR / "04-command-center-normal.png", 120.0, 84.0, 720.0, 376.0, crop_fill=False)
    add_rect(s, 116.0, 464.0, 728.0, 34.0, fill=C_TEXT_DARK)
    add_textbox(
        s,
        124.0,
        464.0,
        712.0,
        34.0,
        [("System Demo · 实时闭环：DEGRADED → Agent 建单 → 人工审批 → 现场回写恢复 NORMAL (LOCAL DEMO)", 12.0, True, C_WHITE, "display")],
        align=PP_ALIGN.CENTER,
        valign=MSO_ANCHOR.MIDDLE,
    )


def build_p27(prs: Presentation) -> None:
    s = prs.slides.add_slide(prs.slide_layouts[6])
    s.shapes.add_picture(str(tpl("cover_bg.png")), Pt(0), Pt(0), Pt(SLIDE_W), Pt(SLIDE_H))
    s.shapes.add_picture(str(tpl("cover_wave.png")), Pt(0), Pt(183.9), Pt(SLIDE_W), Pt(356.1))
    s.shapes.add_picture(str(tpl("huawei_logo.png")), Pt(30.5), Pt(29.5), Pt(118.2), Pt(25.9))
    s.shapes.add_picture(str(tpl("ic_the_future.png")), Pt(811.1), Pt(497.1), Pt(119.5), Pt(13.4))
    s.shapes.add_picture(str(tpl("runner_wordcloud.png")), Pt(292.7), Pt(248.0), Pt(357.7), Pt(224.1))

    add_textbox(
        s,
        160.0,
        128.0,
        640.0,
        104.0,
        [
            ("THANKS", 52.0, True, C_PURPLE, "kpi"),
            ("SkyGuard：可信主动感知与安全受约束疏散决策智能体 · 敬请各位专家指正", 15.5, True, C_NAVY, "display"),
        ],
        align=PP_ALIGN.CENTER,
        valign=MSO_ANCHOR.MIDDLE,
        space_after=8.0,
    )


def export_pdf_via_powerpoint(pptx_path: Path, pdf_path: Path) -> None:
    import win32com.client

    abs_pptx = str(pptx_path.resolve())
    abs_pdf = str(pdf_path.resolve())
    ppt_app = win32com.client.Dispatch("PowerPoint.Application")
    pres = None
    try:
        pres = ppt_app.Presentations.Open(abs_pptx, ReadOnly=True, Untitled=False, WithWindow=False)
        pres.SaveAs(abs_pdf, 32)  # ppSaveAsPDF
        print(f"[COM PDF] Exported -> {pdf_path} ({pdf_path.stat().st_size} bytes)")
    finally:
        if pres is not None:
            pres.Close()
        ppt_app.Quit()


def build_all(export_pdf: bool = True) -> None:
    prepare_derived_assets()
    prs = Presentation()
    prs.slide_width = Pt(SLIDE_W)
    prs.slide_height = Pt(SLIDE_H)

    builders = [
        build_p01, build_p02, build_p03, build_p04, build_p05,
        build_p06, build_p07, build_p08, build_p09, build_p10,
        build_p11, build_p12, build_p13, build_p14, build_p15,
        build_p16, build_p17, build_p18, build_p19, build_p20,
        build_p21, build_p22, build_p23, build_p24, build_p25,
        build_p26, build_p27,
    ]
    for fn in builders:
        fn(prs)
    OUT_PPTX.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUT_PPTX))
    print(f"[PPTX] Saved {len(builders)} native slides -> {OUT_PPTX} ({OUT_PPTX.stat().st_size} bytes)")

    if export_pdf:
        export_pdf_via_powerpoint(OUT_PPTX, OUT_PDF)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build polished 27-slide SkyGuard PPTX & PDF.")
    parser.add_argument("--no-pdf", action="store_true", help="Only build PPTX without PowerPoint COM PDF export")
    args = parser.parse_args()
    build_all(export_pdf=not args.no_pdf)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
