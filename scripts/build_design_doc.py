#!/usr/bin/env python3
"""
Build the compact 20-26 page National-Award Technical Whitepaper for SkyGuard
(11th Huawei ICT Competition Innovation Track - Topic 2: AgentArts).

Outputs:
  - submission/SkyGuard_项目技术设计说明书.docx
  - submission/SkyGuard_项目技术设计说明书.pdf (via Word COM Repaginate + TOC/Fields Update + ExportAsFixedFormat)
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path
from typing import Iterable

import docx
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor


REPO_ROOT = Path(__file__).resolve().parent.parent
SUBMISSION_DIR = REPO_ROOT / "submission"
FIGURES_DIR = SUBMISSION_DIR / "figures"
ANNOTATED_DIR = SUBMISSION_DIR / "screenshots_annotated"

OUT_DOCX = SUBMISSION_DIR / "SkyGuard_项目技术设计说明书.docx"
OUT_PDF = SUBMISSION_DIR / "SkyGuard_项目技术设计说明书.pdf"

# Strict Academic Monochrome Palette (aligned with academic-docx-formatter)
HEX_BLACK = "000000"
HEX_RULE = "000000"
HEX_DARK = "1A1A1A"
HEX_MUTED = "595959"
HEX_TBL_HDR = "D9D9D9"
HEX_SUBTLE_BG = "F5F5F5"
HEX_CARD_BG = "FAFAFA"
HEX_PLACEHOLDER_BG = "EFEFEF"
HEX_CODE_BG = "F5F5F5"
HEX_BORDER = "BFBFBF"
HEX_INNER_H = "D9D9D9"

# Compatibility aliases mapped strictly to academic black & neutral grays
HEX_NAVY = HEX_BLACK
HEX_BLUE = HEX_MUTED
HEX_TEAL = HEX_MUTED
HEX_RED = HEX_BLACK
HEX_AMBER = HEX_TBL_HDR
HEX_SLATE = HEX_MUTED
HEX_SOFT_BLUE = HEX_SUBTLE_BG
HEX_SOFT_GRAY = HEX_SUBTLE_BG
HEX_SOFT_RED = HEX_SUBTLE_BG
HEX_SOFT_AMBER = HEX_CARD_BG
HEX_SOFT_TEAL = HEX_SUBTLE_BG

RGB_BLACK = RGBColor(0x00, 0x00, 0x00)
RGB_DARK = RGBColor(0x00, 0x00, 0x00)
RGB_MUTED = RGBColor(0x4D, 0x4D, 0x4D)
RGB_WHITE = RGBColor(0xFF, 0xFF, 0xFF)

RGB_NAVY = RGB_BLACK
RGB_BLUE = RGB_BLACK
RGB_TEAL = RGB_BLACK
RGB_RED = RGB_BLACK
RGB_AMBER = RGB_BLACK
RGB_SLATE = RGB_MUTED

FONT_HEADING = "黑体"
FONT_BODY = "宋体"
FONT_LATIN = "Times New Roman"
FONT_UI = FONT_BODY
FONT_CODE = "Consolas"
CONTENT_WIDTH_CM = 15.6

_BOOKMARK_ID = 1


# ---------------------------------------------------------------------------
# Low-level OpenXML helpers
# ---------------------------------------------------------------------------

def set_run_font(
    run: docx.text.run.Run,
    font_name: str = FONT_BODY,
    east_asia: str | None = None,
    latin: str | None = None,
) -> None:
    if font_name == FONT_CODE:
        ascii_font = FONT_CODE
        ea_font = east_asia or FONT_BODY
    else:
        ascii_font = latin or FONT_LATIN
        ea_font = east_asia or font_name
    run.font.name = ascii_font
    rPr = run._r.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    rFonts.set(qn("w:ascii"), ascii_font)
    rFonts.set(qn("w:hAnsi"), ascii_font)
    rFonts.set(qn("w:eastAsia"), ea_font)
    rFonts.set(qn("w:cs"), ascii_font)


def set_first_line_chars(p: docx.text.paragraph.Paragraph, chars: int = 200) -> None:
    """Enforce exact Chinese character first-line indentation (200 = 2 chars)."""
    pPr = p._p.get_or_add_pPr()
    ind = pPr.find(qn("w:ind"))
    if ind is None:
        ind = OxmlElement("w:ind")
        pPr.append(ind)
    ind.set(qn("w:firstLineChars"), str(chars))
    if chars == 0:
        ind.set(qn("w:firstLine"), "0")
    elif qn("w:firstLine") in ind.attrib:
        del ind.attrib[qn("w:firstLine")]


def add_multiline_cell_paragraphs(
    cell: docx.table._Cell,
    text: str,
    align: WD_ALIGN_PARAGRAPH = WD_ALIGN_PARAGRAPH.LEFT,
    font_size: float = 8.5,
    font_ea: str = FONT_BODY,
    color: RGBColor = RGB_BLACK,
    bold: bool = False,
    rich: bool = False,
    line_spacing: float = 1.15,
    keep_with_next: bool = False,
) -> None:
    """Split any newline into clean separate <w:p> elements (0 soft <w:br/> breaks)."""
    lines = text.split("\n")
    for idx, line in enumerate(lines):
        p = cell.paragraphs[0] if idx == 0 else cell.add_paragraph()
        p.alignment = align
        p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
        p.paragraph_format.line_spacing = line_spacing
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(1.0 if idx < len(lines) - 1 else 0)
        if keep_with_next:
            p.paragraph_format.keep_with_next = True
        if rich:
            add_rich_runs(p, line, font_size=font_size, base_color=color, bold_color=RGB_BLACK, base_bold=bold, font_ea=font_ea)
        else:
            r = p.add_run(line)
            set_run_font(r, font_ea)
            r.font.size = Pt(font_size)
            r.bold = bold
            r.font.color.rgb = color


def set_cell_shading(cell: docx.table._Cell, fill_hex: str) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    for old in tcPr.findall(qn("w:shd")):
        tcPr.remove(old)
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tcPr.append(shd)


def set_cell_margins(cell: docx.table._Cell, top: int = 80, bottom: int = 80, left: int = 110, right: int = 110) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    for old in tcPr.findall(qn("w:tcMar")):
        tcPr.remove(old)
    tcMar = OxmlElement("w:tcMar")
    for side, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def set_cell_borders(
    cell: docx.table._Cell,
    top: tuple[str, int, str] | None = None,
    bottom: tuple[str, int, str] | None = None,
    left: tuple[str, int, str] | None = None,
    right: tuple[str, int, str] | None = None,
) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    for old in tcPr.findall(qn("w:tcBorders")):
        tcPr.remove(old)
    tcBorders = OxmlElement("w:tcBorders")
    for side, spec in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        el = OxmlElement(f"w:{side}")
        if spec is None:
            el.set(qn("w:val"), "none")
        else:
            val, sz, color = spec
            el.set(qn("w:val"), val)
            el.set(qn("w:sz"), str(sz))
            el.set(qn("w:space"), "0")
            el.set(qn("w:color"), color)
        tcBorders.append(el)
    tcPr.append(tcBorders)


def set_table_borders(
    table: docx.table.Table,
    outer_color: str = HEX_BORDER,
    inner_color: str = HEX_BORDER,
    outer_sz: int = 6,
    inner_sz: int = 4,
    inner_v: bool = True,
) -> None:
    tblPr = table._tbl.tblPr
    for old in tblPr.findall(qn("w:tblBorders")):
        tblPr.remove(old)
    v_spec = f'<w:insideV w:val="single" w:sz="{inner_sz}" w:space="0" w:color="{inner_color}"/>' if inner_v else '<w:insideV w:val="none"/>'
    xml = (
        f'<w:tblBorders {nsdecls("w")}>'
        f'  <w:top w:val="single" w:sz="{outer_sz}" w:space="0" w:color="{outer_color}"/>'
        f'  <w:bottom w:val="single" w:sz="{outer_sz}" w:space="0" w:color="{outer_color}"/>'
        f'  <w:left w:val="single" w:sz="{outer_sz}" w:space="0" w:color="{outer_color}"/>'
        f'  <w:right w:val="single" w:sz="{outer_sz}" w:space="0" w:color="{outer_color}"/>'
        f'  <w:insideH w:val="single" w:sz="{inner_sz}" w:space="0" w:color="{inner_color}"/>'
        f'  {v_spec}'
        f'</w:tblBorders>'
    )
    tblPr.append(parse_xml(xml))


def enforce_table_header_and_splits(table: docx.table.Table) -> None:
    """Apply <w:tblHeader/> on row 0 and <w:cantSplit/> on every row."""
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    for r_idx, row in enumerate(table.rows):
        trPr = row._tr.get_or_add_trPr()
        if r_idx == 0:
            if trPr.find(qn("w:tblHeader")) is None:
                trPr.append(OxmlElement("w:tblHeader"))
        if trPr.find(qn("w:cantSplit")) is None:
            trPr.append(OxmlElement("w:cantSplit"))


def set_paragraph_shading(p: docx.text.paragraph.Paragraph, fill_hex: str) -> None:
    pPr = p._p.get_or_add_pPr()
    for old in pPr.findall(qn("w:shd")):
        pPr.remove(old)
    pPr.append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>'))


def set_paragraph_border(
    p: docx.text.paragraph.Paragraph,
    left: tuple[str, int, str] | None = None,
    bottom: tuple[str, int, str] | None = None,
    top: tuple[str, int, str] | None = None,
    right: tuple[str, int, str] | None = None,
    space: int = 6,
) -> None:
    pPr = p._p.get_or_add_pPr()
    for old in pPr.findall(qn("w:pBdr")):
        pPr.remove(old)
    pBdr = OxmlElement("w:pBdr")
    for side, spec in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        if spec is None:
            continue
        val, sz, color = spec
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:val"), val)
        el.set(qn("w:sz"), str(sz))
        el.set(qn("w:space"), str(space))
        el.set(qn("w:color"), color)
        pBdr.append(el)
    pPr.append(pBdr)


def set_three_line_table_borders(table: docx.table.Table) -> None:
    """Apply classic academic three-line table borders (1.5pt top/bottom, 0.5pt subtle innerH, no vertical lines)."""
    tblPr = table._tbl.tblPr
    for old in tblPr.findall(qn("w:tblBorders")):
        tblPr.remove(old)
    xml = (
        f'<w:tblBorders {nsdecls("w")}>'
        f'  <w:top w:val="single" w:sz="12" w:space="0" w:color="{HEX_RULE}"/>'
        f'  <w:bottom w:val="single" w:sz="12" w:space="0" w:color="{HEX_RULE}"/>'
        f'  <w:left w:val="none"/>'
        f'  <w:right w:val="none"/>'
        f'  <w:insideH w:val="single" w:sz="4" w:space="0" w:color="{HEX_INNER_H}"/>'
        f'  <w:insideV w:val="none"/>'
        f'</w:tblBorders>'
    )
    tblPr.append(parse_xml(xml))


def inject_east_asia_settings(doc: Document) -> None:
    settings = doc.settings.element
    csc = settings.find(qn("w:characterSpacingControl"))
    if csc is None:
        csc = OxmlElement("w:characterSpacingControl")
        settings.append(csc)
    csc.set(qn("w:val"), "compressPunctuation")

    compat = settings.find(qn("w:compat"))
    if compat is None:
        compat = OxmlElement("w:compat")
        settings.append(compat)
    if compat.find(qn("w:doNotExpandShiftReturn")) is None:
        compat.append(OxmlElement("w:doNotExpandShiftReturn"))

    # Default Normal style East Asian flags
    normal = doc.styles["Normal"]
    pPr = normal.element.get_or_add_pPr()
    for tag in ("w:kinsoku", "w:overflowPunct"):
        if pPr.find(qn(tag)) is None:
            pPr.append(OxmlElement(tag))
    for tag in ("w:autoSpaceDE", "w:autoSpaceDN"):
        el = pPr.find(qn(tag))
        if el is None:
            el = OxmlElement(tag)
            pPr.append(el)
        el.set(qn("w:val"), "1")


def add_field(
    p: docx.text.paragraph.Paragraph,
    instruction: str,
    placeholder: str = "...",
    font_size: float = 9.0,
    color: RGBColor = RGB_SLATE,
    bold: bool = False,
) -> None:
    def _mk_run(text: str | None = None) -> docx.text.run.Run:
        r = p.add_run(text or "")
        set_run_font(r, FONT_UI)
        r.font.size = Pt(font_size)
        r.font.color.rgb = color
        r.bold = bold
        return r

    r_begin = _mk_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    r_begin._r.append(fld_begin)

    r_instr = _mk_run()
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = f" {instruction} "
    r_instr._r.append(instr)

    r_sep = _mk_run()
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    r_sep._r.append(fld_sep)

    _mk_run(placeholder)

    r_end = _mk_run()
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    r_end._r.append(fld_end)


def wrap_paragraph_bookmark(p: docx.text.paragraph.Paragraph, name: str) -> None:
    global _BOOKMARK_ID
    bm_id = str(_BOOKMARK_ID)
    _BOOKMARK_ID += 1
    bm_start = OxmlElement("w:bookmarkStart")
    bm_start.set(qn("w:id"), bm_id)
    bm_start.set(qn("w:name"), name)
    bm_end = OxmlElement("w:bookmarkEnd")
    bm_end.set(qn("w:id"), bm_id)
    p._p.insert(0, bm_start)
    p._p.append(bm_end)


def set_section_page_number_format(section: docx.section.Section, fmt: str = "decimal", start: int | None = None) -> None:
    sectPr = section._sectPr
    for old in sectPr.findall(qn("w:pgNumType")):
        sectPr.remove(old)
    pgNumType = OxmlElement("w:pgNumType")
    pgNumType.set(qn("w:fmt"), fmt)
    if start is not None:
        pgNumType.set(qn("w:start"), str(start))
    sectPr.append(pgNumType)


def configure_a4_margins(section: docx.section.Section) -> None:
    """Exact academic-docx-formatter A4 geometry: 15.6 cm effective text width."""
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.54)
    section.bottom_margin = Cm(2.54)
    section.left_margin = Cm(2.79)
    section.right_margin = Cm(2.59)
    section.header_distance = Cm(1.5)
    section.footer_distance = Cm(1.5)


# ---------------------------------------------------------------------------
# High-level content builders (strict academic-docx-formatter monochrome style)
# ---------------------------------------------------------------------------

def add_rich_runs(
    p: docx.text.paragraph.Paragraph,
    text: str,
    font_size: float = 10.5,
    base_color: RGBColor = RGB_BLACK,
    bold_color: RGBColor | None = None,
    base_bold: bool = False,
    font_ea: str = FONT_BODY,
) -> None:
    """Parse **bold** into native <w:b/> runs with ZERO raw '**' or '`' left behind."""
    clean = text.replace("`", "")
    parts = re.split(r"(\*\*[^*]+\*\*)", clean)
    for part in parts:
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            r = p.add_run(part[2:-2])
            set_run_font(r, font_ea)
            r.font.size = Pt(font_size)
            r.bold = True
            r.font.color.rgb = bold_color or base_color
        else:
            r = p.add_run(part)
            set_run_font(r, font_ea)
            r.font.size = Pt(font_size)
            r.bold = base_bold
            r.font.color.rgb = base_color


def add_prose(
    doc: Document,
    text: str,
    space_after: float = 3.5,
    font_size: float = 12.0,
    keep_with_next: bool = False,
) -> docx.text.paragraph.Paragraph:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
    p.paragraph_format.line_spacing = 1.22
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.keep_with_next = keep_with_next
    set_first_line_chars(p, 200)
    add_rich_runs(p, text, font_size=font_size, base_color=RGB_BLACK, bold_color=RGB_BLACK, font_ea=FONT_BODY)
    return p


def add_chapter_heading(doc: Document, ch_num: int, title: str, bookmark: str) -> docx.text.paragraph.Paragraph:
    full_title = f"第 {ch_num} 章  {title}"
    p = doc.add_paragraph(style="Heading 1")
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(12 if ch_num == 1 else 16)
    p.paragraph_format.space_after = Pt(7)
    p.paragraph_format.keep_with_next = True
    set_first_line_chars(p, 0)
    r = p.add_run(full_title)
    set_run_font(r, FONT_HEADING)
    r.font.size = Pt(16.0)
    r.bold = True
    r.font.color.rgb = RGB_BLACK
    wrap_paragraph_bookmark(p, bookmark)
    return p


def add_section_heading(doc: Document, title: str) -> docx.text.paragraph.Paragraph:
    p = doc.add_paragraph(style="Heading 2")
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(4.5)
    p.paragraph_format.keep_with_next = True
    set_first_line_chars(p, 0)
    r = p.add_run(title)
    set_run_font(r, FONT_HEADING)
    r.font.size = Pt(14.0)
    r.bold = True
    r.font.color.rgb = RGB_BLACK
    return p


def add_core_guide_box(doc: Document, text: str) -> None:
    """Clean formal chapter overview paragraph (no guide tag, no shading, no vertical bar)."""
    add_prose(doc, text, space_after=4.0, font_size=12.0)


def add_chapter_bridge(doc: Document, text: str, is_final: bool = False) -> None:
    """Clean formal chapter transition / closing paragraph (no bracketed tag, no shading, no vertical bar)."""
    add_prose(doc, text, space_after=5.0, font_size=12.0)


def add_highlight_card(doc: Document, title: str, items: list[str], fill_hex: str = HEX_CARD_BG, border_hex: str = HEX_RULE) -> None:
    """Render boundary list as a standard 15.6 cm academic three-line table (no decorative box)."""
    rows: list[list[str]] = []
    for item in items:
        m = re.match(r"^\s*(\d+\.)\s*\*\*([^*]+)\*\*[：:]\s*(.+)$", item)
        if m:
            rows.append([m.group(1), f"**{m.group(2)}**", m.group(3)])
        else:
            rows.append(["•", "边界条目", item])
    add_styled_table(
        doc,
        caption=f"表 6-4  {title}",
        headers=["序号", "负向与混合边界项", "量化事实与工程护栏应对"],
        rows=rows,
        col_widths_cm=[1.0, 4.9, 9.7],
        font_size=8.6,
    )


def add_figure(doc: Document, img_path: Path, caption: str, width_cm: float = 15.2) -> None:
    """Insert image centered within 15.6 cm text width, with keep_with_next=True."""
    clamped_w = min(width_cm, 15.2)
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(4)
    p_img.paragraph_format.space_after = Pt(2)
    p_img.paragraph_format.keep_with_next = True
    set_first_line_chars(p_img, 0)
    r_img = p_img.add_run()
    r_img.add_picture(str(img_path), width=Cm(clamped_w))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_before = Pt(0)
    p_cap.paragraph_format.space_after = Pt(5)
    set_first_line_chars(p_cap, 0)
    r_cap = p_cap.add_run(caption)
    set_run_font(r_cap, FONT_HEADING)
    r_cap.font.size = Pt(10.0)
    r_cap.bold = True
    r_cap.font.color.rgb = RGB_BLACK


def add_styled_table(
    doc: Document,
    caption: str,
    headers: list[str],
    rows: list[list[str]],
    col_widths_cm: list[float],
    header_bg: str = HEX_TBL_HDR,
    font_size: float = 8.5,
    pageref_col: tuple[int, list[str]] | None = None,
) -> docx.table.Table:
    """Academic Three-Line Table (15.6 cm), #D9D9D9 gray header, <w:tblHeader/>, <w:cantSplit/>."""
    total_w = sum(col_widths_cm)
    scaled_widths = [round(w * CONTENT_WIDTH_CM / total_w, 3) for w in col_widths_cm]
    eff_font_size = font_size

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_before = Pt(4)
    p_cap.paragraph_format.space_after = Pt(2.5)
    p_cap.paragraph_format.keep_with_next = True
    set_first_line_chars(p_cap, 0)
    r_cap = p_cap.add_run(caption.replace("`", ""))
    set_run_font(r_cap, FONT_HEADING)
    r_cap.font.size = Pt(10.0)
    r_cap.bold = True
    r_cap.font.color.rgb = RGB_BLACK

    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    enforce_table_header_and_splits(tbl)
    set_three_line_table_borders(tbl)

    # Row 0 header (#D9D9D9 light gray + 0.75pt black bottom line)
    for c_idx, h_text in enumerate(headers):
        cell = tbl.cell(0, c_idx)
        cell.width = Cm(scaled_widths[c_idx])
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_shading(cell, HEX_TBL_HDR)
        set_cell_borders(
            cell,
            top=("single", 12, HEX_RULE),
            bottom=("single", 6, HEX_RULE),
            left=None,
            right=None,
        )
        set_cell_margins(cell, top=55, bottom=55, left=60, right=60)
        add_multiline_cell_paragraphs(
            cell,
            h_text,
            align=WD_ALIGN_PARAGRAPH.CENTER,
            font_size=8.6,
            font_ea=FONT_HEADING,
            color=RGB_BLACK,
            bold=True,
            rich=False,
            line_spacing=1.12,
            keep_with_next=bool(rows),
        )

    # Data rows (clean pure white, academic SimSun/Times New Roman)
    for r_idx, row_vals in enumerate(rows):
        is_last_row = (r_idx == len(rows) - 1)
        for c_idx, val in enumerate(row_vals):
            cell = tbl.cell(r_idx + 1, c_idx)
            cell.width = Cm(scaled_widths[c_idx])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            set_cell_shading(cell, "FFFFFF")
            if is_last_row:
                set_cell_borders(cell, bottom=("single", 12, HEX_RULE))
            set_cell_margins(cell, top=48, bottom=48, left=60, right=60)
            if pageref_col and c_idx == pageref_col[0]:
                p = cell.paragraphs[0]
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
                p.paragraph_format.line_spacing = 1.14
                p.paragraph_format.space_before = Pt(0)
                p.paragraph_format.space_after = Pt(0)
                bm_name = pageref_col[1][r_idx]
                add_rich_runs(p, "第 ", font_size=eff_font_size, base_color=RGB_BLACK, base_bold=True, font_ea=FONT_BODY)
                add_field(p, f"PAGEREF {bm_name} \\h", placeholder="?", font_size=eff_font_size, color=RGB_BLACK, bold=True)
                add_rich_runs(p, " 页", font_size=eff_font_size, base_color=RGB_BLACK, base_bold=True, font_ea=FONT_BODY)
            else:
                add_multiline_cell_paragraphs(
                    cell,
                    val,
                    align=WD_ALIGN_PARAGRAPH.LEFT,
                    font_size=eff_font_size,
                    font_ea=FONT_BODY,
                    color=RGB_BLACK,
                    bold=False,
                    rich=True,
                    line_spacing=1.15,
                    keep_with_next=False,
                )

    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_before = Pt(0)
    spacer.paragraph_format.space_after = Pt(2.5)
    return tbl


def add_code_block(
    doc: Document,
    header_title: str,
    lines: list[str],
    annotation: str | None = None,
) -> None:
    """
    Monochrome academic code listing (<=15 lines, Consolas 8.2pt, #F5F5F5 shading,
    dark gray left rule) with keep_with_next binding through judge annotation.
    NO zero-width characters allowed inside!
    """
    assert len([ln for ln in lines if ln.strip()]) <= 15, f"Code block exceeds 15 lines: {header_title}"

    p_hdr = doc.add_paragraph()
    p_hdr.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_hdr.paragraph_format.space_before = Pt(4)
    p_hdr.paragraph_format.space_after = Pt(1.5)
    p_hdr.paragraph_format.keep_with_next = True
    set_first_line_chars(p_hdr, 0)
    r_hdr = p_hdr.add_run(header_title)
    set_run_font(r_hdr, FONT_HEADING)
    r_hdr.font.size = Pt(9.2)
    r_hdr.bold = True
    r_hdr.font.color.rgb = RGB_BLACK

    for idx, ln in enumerate(lines):
        is_last = idx == len(lines) - 1
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(2 if is_last else 0)
        p.paragraph_format.left_indent = Cm(0.30)
        p.paragraph_format.right_indent = Cm(0.20)
        p.paragraph_format.keep_together = True
        p.paragraph_format.keep_with_next = (not is_last) or bool(annotation)
        set_paragraph_border(
            p,
            top=("single", 4, HEX_BORDER) if idx == 0 else None,
            bottom=("single", 4, HEX_BORDER) if is_last else None,
            space=3,
        )
        r = p.add_run(ln.replace("\u200b", ""))
        set_run_font(r, FONT_CODE, east_asia=FONT_BODY)
        r.font.size = Pt(8.5)
        r.font.color.rgb = RGB_BLACK

    if annotation:
        p_ann = doc.add_paragraph()
        p_ann.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p_ann.paragraph_format.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
        p_ann.paragraph_format.line_spacing = 1.22
        p_ann.paragraph_format.space_before = Pt(2)
        p_ann.paragraph_format.space_after = Pt(4.5)
        p_ann.paragraph_format.keep_together = True
        set_first_line_chars(p_ann, 200)
        r_lbl = p_ann.add_run("安全机制说明：")
        set_run_font(r_lbl, FONT_BODY)
        r_lbl.font.size = Pt(10.5)
        r_lbl.bold = True
        r_lbl.font.color.rgb = RGB_BLACK
        add_rich_runs(p_ann, annotation, font_size=10.5, base_color=RGB_BLACK, bold_color=RGB_BLACK, font_ea=FONT_BODY)


# ---------------------------------------------------------------------------
# Section 1: Cover Page (Physical Page 1 — Pure Academic Cover)
# ---------------------------------------------------------------------------

def build_cover_section(doc: Document) -> None:
    """Section 1: Strict academic-docx-formatter Cover Page (no header/footer, no colored/shaded cards)."""
    sec1 = doc.sections[0]
    configure_a4_margins(sec1)
    sec1.different_first_page_header_footer = False

    # 1. Competition Name (pure black centered text, no horizontal bar)
    p_top = doc.add_paragraph()
    p_top.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_top.paragraph_format.space_before = Pt(18)
    p_top.paragraph_format.space_after = Pt(6)
    set_first_line_chars(p_top, 0)
    r_b = p_top.add_run("第十一届华为 ICT 大赛中国创新赛 · 赛题二")
    set_run_font(r_b, FONT_HEADING)
    r_b.font.size = Pt(12.0)
    r_b.bold = True
    r_b.font.color.rgb = RGB_BLACK

    p_top2 = doc.add_paragraph()
    p_top2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_top2.paragraph_format.space_before = Pt(0)
    p_top2.paragraph_format.space_after = Pt(36)
    set_first_line_chars(p_top2, 0)
    r_b2 = p_top2.add_run("基于华为云 AgentArts 智能体开发平台的 Agent 设计和应用")
    set_run_font(r_b2, FONT_BODY)
    r_b2.font.size = Pt(11.0)
    r_b2.font.color.rgb = RGB_BLACK

    # 2. Main Title & Subtitle (pure black SimHei 20pt, 0 soft breaks)
    for t_idx, title_line in enumerate(("SkyGuard：面向大型公共活动的", "可信主动感知与安全受约束疏散决策智能体")):
        p_title = doc.add_paragraph()
        p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_title.paragraph_format.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
        p_title.paragraph_format.line_spacing = 1.25
        p_title.paragraph_format.space_before = Pt(0)
        p_title.paragraph_format.space_after = Pt(4 if t_idx == 0 else 12)
        set_first_line_chars(p_title, 0)
        r_t = p_title.add_run(title_line)
        set_run_font(r_t, FONT_HEADING)
        r_t.font.size = Pt(20.0)
        r_t.bold = True
        r_t.font.color.rgb = RGB_BLACK

    p_sub = doc.add_paragraph()
    p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sub.paragraph_format.space_before = Pt(0)
    p_sub.paragraph_format.space_after = Pt(28)
    set_first_line_chars(p_sub, 0)
    r_sub = p_sub.add_run("项目技术设计说明书（云端智能体编排与确定性物理安全内核隔离架构）")
    set_run_font(r_sub, FONT_HEADING)
    r_sub.font.size = Pt(12.0)
    r_sub.bold = False
    r_sub.font.color.rgb = RGB_BLACK

    # 3. Concise Core Positioning (clean academic paragraph, no box/shading/vertical bar)
    p_pos = doc.add_paragraph()
    p_pos.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_pos.paragraph_format.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
    p_pos.paragraph_format.line_spacing = 1.25
    p_pos.paragraph_format.space_before = Pt(0)
    p_pos.paragraph_format.space_after = Pt(28)
    set_first_line_chars(p_pos, 200)
    r_pl = p_pos.add_run("核心定位：")
    set_run_font(r_pl, FONT_BODY)
    r_pl.font.size = Pt(11.0)
    r_pl.bold = True
    r_pl.font.color.rgb = RGB_BLACK
    r_pt = p_pos.add_run(
        "让华为云 AgentArts 负责“主动问原因与工具编排”，让独立物理校验器与四态状态机死守“绝不发布未校验与不可信路线”的安全底线。"
        "全栈自动化测试 550/550 通过，14 维独立校验均值 0.037 ms，15 项标准 MCP 工具与 Fail-Closed 多传感器融合（决策准确率 97.19%，严格危险融合 0/2400）完整可复现。"
    )
    set_run_font(r_pt, FONT_BODY)
    r_pt.font.size = Pt(11.0)
    r_pt.font.color.rgb = RGB_BLACK

    # 4. 15.6 cm Academic Three-Line Metadata Table (NO silent blanks)
    meta_rows = [
        ("参赛院校", "[待填写：学校全称]", "队伍名称", "[待填写：队伍名称]"),
        ("队长及队员", "[待填写：队长及队员姓名（不超过3人）]", "指导教师", "[待填写：指导教师（1人）]"),
        ("联系方式", "[待填写：队长手机号 / 联系邮箱]", "提交日期", "2026 年 12 月"),
    ]
    tbl_meta = doc.add_table(rows=len(meta_rows), cols=4)
    enforce_table_header_and_splits(tbl_meta)
    set_three_line_table_borders(tbl_meta)
    meta_widths = [2.1, 6.0, 2.1, 5.4]
    for r_idx, (l1, v1, l2, v2) in enumerate(meta_rows):
        vals = [l1, v1, l2, v2]
        is_last_r = (r_idx == len(meta_rows) - 1)
        for c_idx, txt in enumerate(vals):
            cell = tbl_meta.cell(r_idx, c_idx)
            cell.width = Cm(meta_widths[c_idx])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            is_lbl = (c_idx % 2 == 0)
            is_placeholder = "[待填写" in txt
            set_cell_shading(cell, HEX_TBL_HDR if is_lbl else "FFFFFF")
            if r_idx == 0:
                set_cell_borders(cell, top=("single", 12, HEX_RULE))
            if is_last_r:
                set_cell_borders(cell, bottom=("single", 12, HEX_RULE))
            set_cell_margins(cell, top=90, bottom=90, left=75, right=75)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if is_lbl else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            r = p.add_run(txt)
            set_run_font(r, FONT_HEADING if is_lbl else FONT_BODY)
            r.font.size = Pt(9.5)
            r.bold = is_lbl or is_placeholder
            r.font.color.rgb = RGB_BLACK

    p_sp4 = doc.add_paragraph()
    p_sp4.paragraph_format.space_before = Pt(32)
    p_sp4.paragraph_format.space_after = Pt(0)

    # 5. Bottom Research Integrity Disclaimer (plain academic paragraph, no box/shading)
    p_d = doc.add_paragraph()
    p_d.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_d.paragraph_format.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
    p_d.paragraph_format.line_spacing = 1.25
    p_d.paragraph_format.space_before = Pt(0)
    p_d.paragraph_format.space_after = Pt(18)
    set_first_line_chars(p_d, 200)
    r_dl = p_d.add_run("科研诚信与适用边界声明：")
    set_run_font(r_dl, FONT_BODY)
    r_dl.font.size = Pt(10.0)
    r_dl.bold = True
    r_dl.font.color.rgb = RGB_BLACK
    r_dt = p_d.add_run(
        "本作品为公共安全辅助决策研究原型（非已认证应急指挥系统）。全篇场景容量均为合成估算数据；"
        "AgentArts 处于官方契约+本地 Stub 联调就绪状态（界面标注 LOCAL DEMO，无真实云租户 Trace）；宿主机无物理昇腾 NPU/CANN/.om 实机。"
    )
    set_run_font(r_dt, FONT_BODY)
    r_dt.font.size = Pt(10.0)
    r_dt.font.color.rgb = RGB_BLACK

    p_date = doc.add_paragraph()
    p_date.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_date.paragraph_format.space_before = Pt(24)
    p_date.paragraph_format.space_after = Pt(0)
    set_first_line_chars(p_date, 0)
    r_dt2 = p_date.add_run("二〇二六年十二月")
    set_run_font(r_dt2, FONT_BODY)
    r_dt2.font.size = Pt(11.0)
    r_dt2.font.color.rgb = RGB_BLACK


# ---------------------------------------------------------------------------
# Section 2: Executive Overview / Abstract (Page 2) + Clean Dynamic TOC (Page 3)
# ---------------------------------------------------------------------------

def build_front_matter_section(doc: Document) -> None:
    sec2 = doc.add_section(WD_SECTION.NEW_PAGE)
    configure_a4_margins(sec2)
    sec2.header.is_linked_to_previous = False
    sec2.footer.is_linked_to_previous = False
    set_section_page_number_format(sec2, fmt="upperRoman", start=1)

    # Header with 0.5pt thin black rule
    p_hdr = sec2.header.paragraphs[0]
    p_hdr.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p_hdr.paragraph_format.space_before = Pt(0)
    p_hdr.paragraph_format.space_after = Pt(2)
    set_paragraph_border(p_hdr, bottom=("single", 4, HEX_RULE), space=3)
    r_h = p_hdr.add_run("SkyGuard 技术设计说明书  |  执行摘要与目录")
    set_run_font(r_h, FONT_BODY)
    r_h.font.size = Pt(8.5)
    r_h.font.color.rgb = RGB_MUTED

    # Footer with centered Roman page number
    p_ftr = sec2.footer.paragraphs[0]
    p_ftr.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_ftr.paragraph_format.space_before = Pt(0)
    p_ftr.paragraph_format.space_after = Pt(0)
    add_field(p_ftr, "PAGE", placeholder="I", font_size=9.0, color=RGB_BLACK)

    # --- Page 2: Clean Formal Academic Executive Abstract (no judge rubric tables or meta-talk) ---
    p_eo_title = doc.add_paragraph()
    p_eo_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_eo_title.paragraph_format.space_before = Pt(0)
    p_eo_title.paragraph_format.space_after = Pt(14)
    set_first_line_chars(p_eo_title, 0)
    r_eot = p_eo_title.add_run("执 行 摘 要")
    set_run_font(r_eot, FONT_HEADING)
    r_eot.font.size = Pt(16.0)
    r_eot.bold = True
    r_eot.font.color.rgb = RGB_BLACK

    exec_bullets = [
        "**问题背景与安全痛点**：大型公共活动散场是高密度人群时空汇聚下的安全关键决策问题，现场普遍面临摄像头遮挡与未标定盲区滞后、突发封控下静态路线踩踏失配，以及通用大模型直接决策导致的幻觉与越权风险。",
        "**总体架构与 AgentArts 协同范式**：本作品设计并实现了 SkyGuard 主动感知与安全受约束疏散决策智能体研究原型，采用 4+1 单向解耦分层架构。在云端编排层，基于华为云 AgentArts 六节点工作流与双层知识库 RAG，负责多源冲突归因、应急规程向工具参数的精准翻译以及长周期人机审批断点续接；在本地安全内核层，将运筹路径规划、14 维纯函数独立安全校验器与四态安全状态机物理隔离于大模型推理链路之外，确保智能体仅输出待审批提案，严禁越权放行或绕过物理校验。",
        "**定量实证与可信边界**：截至 2026 年 12 月，系统全栈 550 项自动化测试全部通过；单进程微基准测得独立校验器均值 0.037 ms、故障注入 5/5 检出，四态仲裁故障注入 6/6 匹配且错误发布为 0。基于 30 组独立随机种子的合成压力实验表明，多区域信息价值主动调查较单区域配对风险降低提升 0.1265，执行感知门控在有界时间代价下将滚动规划路线切换人数降低 51.9%，Fail-Closed 多传感器融合将决策准确率提升至 97.19% 且严格冲突条件下危险融合率为 0。系统支持声明式场馆配置零代码复用，严格区分已验证逻辑、本地契约仿真与待实机验证边界。",
    ]
    for b_txt in exec_bullets:
        add_prose(doc, b_txt, space_after=8.0, font_size=12.0)

    p_note_eo = doc.add_paragraph()
    p_note_eo.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_note_eo.paragraph_format.space_before = Pt(10)
    p_note_eo.paragraph_format.space_after = Pt(0)
    set_first_line_chars(p_note_eo, 200)
    r_kw = p_note_eo.add_run("关键词：")
    set_run_font(r_kw, FONT_BODY)
    r_kw.font.size = Pt(12.0)
    r_kw.bold = True
    r_kw.font.color.rgb = RGB_BLACK
    r_neo = p_note_eo.add_run("华为云 AgentArts；神经-符号安全盾；主动感知；信息价值；双层知识库 RAG；MCP 工具服务；独立安全校验器；四态安全状态机。")
    set_run_font(r_neo, FONT_BODY)
    r_neo.font.size = Pt(12.0)
    r_neo.font.color.rgb = RGB_BLACK

    # Explicit Page Break -> Page 3
    doc.add_page_break()

    # --- Page 3: Clean Dynamic TOC (no underline rule) ---
    p_toc_title = doc.add_paragraph()
    p_toc_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_toc_title.paragraph_format.space_before = Pt(0)
    p_toc_title.paragraph_format.space_after = Pt(8)
    set_first_line_chars(p_toc_title, 0)
    r_tt = p_toc_title.add_run("目    录")
    set_run_font(r_tt, FONT_HEADING)
    r_tt.font.size = Pt(16.0)
    r_tt.bold = True
    r_tt.font.color.rgb = RGB_BLACK

    p_toc = doc.add_paragraph()
    p_toc.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_toc.paragraph_format.space_before = Pt(2)
    p_toc.paragraph_format.space_after = Pt(2)
    set_first_line_chars(p_toc, 0)
    add_field(p_toc, 'TOC \\o "1-2" \\h \\z \\u', placeholder="[目录将在 Word COM 更新后自动生成]", font_size=9.5, color=RGB_BLACK)

    # Configure TOC 1 and TOC 2 styles cleanly (monochrome SimHei / SimSun)
    for toc_style, ea_font, fsize, is_b, sb, sa in (
        ("TOC 1", FONT_HEADING, 10.0, True, 3.0, 1.0),
        ("TOC 2", FONT_BODY, 9.0, False, 0.5, 0.5),
    ):
        if toc_style in doc.styles:
            st = doc.styles[toc_style]
            st.font.name = FONT_LATIN
            st.font.size = Pt(fsize)
            st.font.bold = is_b
            st.font.color.rgb = RGB_BLACK
            st.paragraph_format.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
            st.paragraph_format.line_spacing = 1.10
            st.paragraph_format.space_before = Pt(sb)
            st.paragraph_format.space_after = Pt(sa)


# ---------------------------------------------------------------------------
# Section 3: Main Body Chapters 1-7 (Pages 4-25, Arabic 1..N)
# ---------------------------------------------------------------------------

def build_body_section(doc: Document) -> None:
    sec3 = doc.add_section(WD_SECTION.NEW_PAGE)
    configure_a4_margins(sec3)
    sec3.header.is_linked_to_previous = False
    sec3.footer.is_linked_to_previous = False
    set_section_page_number_format(sec3, fmt="decimal", start=1)

    # Header with 0.5pt thin black rule & right-aligned tag
    p_hdr = sec3.header.paragraphs[0]
    p_hdr.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p_hdr.paragraph_format.space_before = Pt(0)
    p_hdr.paragraph_format.space_after = Pt(2)
    set_paragraph_border(p_hdr, bottom=("single", 4, HEX_RULE), space=3)
    r_h = p_hdr.add_run("SkyGuard 技术设计说明书  |  4+1 可信主动感知与安全受约束疏散智能体")
    set_run_font(r_h, FONT_BODY)
    r_h.font.size = Pt(8.5)
    r_h.font.color.rgb = RGB_MUTED

    # Footer with centered Arabic page number
    p_ftr = sec3.footer.paragraphs[0]
    p_ftr.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_ftr.paragraph_format.space_before = Pt(0)
    p_ftr.paragraph_format.space_after = Pt(0)
    add_field(p_ftr, "PAGE", placeholder="1", font_size=9.0, color=RGB_BLACK)

    # =======================================================================
    # Chapter 1: 行业痛点与华为云 AgentArts 不可替代性论证
    # =======================================================================
    add_chapter_heading(doc, 1, "行业痛点与华为云 AgentArts 不可替代性论证", "ch_1")
    add_core_guide_box(
        doc,
        "高密度散场存在盲区滞后、静态失配与幻觉越权三大断层。本章阐明为何必须在确定性规划器之上引入华为云 AgentArts，并严格划定智能体与安全内核的能力边界。",
    )

    add_section_heading(doc, "1.1 高密度散场三类典型失稳痛点")
    add_prose(
        doc,
        "**感知盲区与置信度失真并发**：大型公共活动散场时，未标定镜头、遮挡粘连或网络抖动会导致局部区域人数缺失或置信度骤降，人工值守难以及时识别真伪异常。",
    )
    add_prose(
        doc,
        "**静态路线在动态瓶颈下引发二次踩踏**：传统预案按静态最短路分配客流，当防洪闸口封闭或梯道出现突发聚集时，既定路线会持续将人群推向拥堵节点。",
    )
    add_prose(
        doc,
        "**通用大模型直接决策存在幻觉与越权风险**：纯提示词智能体既可能捏造通道通行能力，也可能在缺乏人工确认时直接触发派单或路线发布，触碰公共安全红线。",
    )

    add_section_heading(doc, "1.2 主流方案五维能力对比")
    add_prose(
        doc,
        "**传统调度与通用智能体均存在结构性短板**：表 1-1 从主动核查、容量硬约束、独立校验、人机权限与安全降级五个维度对比五类技术路线的差异。",
    )
    add_styled_table(
        doc,
        caption="表 1-1  大型活动人群疏散决策五类主流技术路线对比",
        headers=["方案类别", "主动感知核查", "容量硬约束", "独立物理校验", "越权拦截与审批", "不可信数据降级"],
        rows=[
            ["传统 CCTV 人工轮巡", "人工轮巡响应滞后", "无量化容量模型", "无独立数学校验", "人工口头调度，无审计", "依赖人工发现故障"],
            ["静态 GIS 固定预案", "无主动问询闭环", "仅静态估算分配", "无动态闭环校验", "预案固化，缺弹性调整", "无法感知置信衰减"],
            ["硬编码 If-Else 脚本", "固定阈值浪费预算", "可嵌入基础规则", "常与规划器耦合", "缺乏多源归因能力", "易因单传感器误报"],
            ["通用 ReAct 大模型", "可调用工具易循环", "易忽略数值守恒", "无独立物理防线", "存在越权执行风险", "易幻觉补全缺失值"],
            ["**SkyGuard (本方案)**", "**VoI 预算驱动核查**", "**TEN/MPC 双向共享**", "**14 维纯函数校验**", "**RBAC 权限 + 遇批即断**", "**四态 DEGRADED 熔断**"],
        ],
        col_widths_cm=[2.9, 2.7, 2.4, 2.5, 2.5, 3.2],
        font_size=8.3,
    )

    add_section_heading(doc, "1.3 华为云 AgentArts 在安全关键调度中的不可替代性")
    add_prose(
        doc,
        "**确定性算法只解决结构化数学最优，无法处理非结构化态势归因**：时间扩展网络流与独立校验器要求输入精确的数值与约束版本，但现场异常往往源自多源矛盾与规则语义。",
    )
    add_prose(
        doc,
        "**任务一·非结构化多源冲突归因与核查规划**：当某区置信度跌破 0.6 或多传感器冲突时，AgentArts 结合实时风险、相机健康与预测趋势推理缺口成因，决定查旁路镜头还是派人巡检。",
    )
    add_prose(
        doc,
        "**任务二·应急 SOP 到结构化工具参数的精准翻译**：AgentArts 通过双层 RAG 召回防汛封闸与梯道单向规程，将其转化为符合 Zod Schema 与技能匹配条件的标准工单载荷。",
    )
    add_prose(
        doc,
        "**任务三·长周期人机审批暂停与异步续接**：现场核查常耗时数分钟，AgentArts 会话在建单后即进入等待态并释放连接，待工作人员回写现场证据后触发二次评估。",
    )
    add_prose(
        doc,
        "**能力剥离原则保证智能体受控运行**：SkyGuard 将运筹路径计算与安全放行权彻底剥离出大模型推理链路，AgentArts 仅输出有界工具选择且绝不能绕过独立校验器。",
    )
    add_chapter_bridge(doc, "明确 AgentArts 的三项不可替代职能与能力剥离红线后，第 2 章阐述支撑上述协同关系的 4+1 统一系统架构。")

    # =======================================================================
    # Chapter 2: 4+1 统一系统架构与声明式场馆解耦
    # =======================================================================
    add_chapter_heading(doc, 2, "4+1 统一系统架构与声明式场馆解耦", "ch_2")
    add_core_guide_box(
        doc,
        "全系统严格统一为 4 大核心纵列 + 1 底层可信基座的 4+1 架构，与图 2-1 一一对应；通过声明式场景 JSON 实现 6 区演示馆与 44 区汉口江滩零代码复用。",
    )

    add_section_heading(doc, "2.1 4+1 统一解耦总体架构")
    add_prose(
        doc,
        "**架构口径全面收口为 4 大核心纵列加 1 底层基座**：如图 2-1 与表 2-1 所示，系统摒弃冗杂的跨层交叉调用，自左向右依次划分四纵列职责，并由底层基座提供持久化、审计与边缘推理契约。",
    )
    add_figure(
        doc,
        FIGURES_DIR / "fig1_system_architecture.png",
        "图 2-1  SkyGuard 4+1 统一解耦总体架构（4 大核心纵列 + 1 底层可信基座 + 现场反馈环）",
        width_cm=15.8,
    )
    add_styled_table(
        doc,
        caption="表 2-1  SkyGuard 4+1 分层架构核心组件与源码边界映射",
        headers=["4+1 架构分区", "核心职责与关键组件", "对应后端源码路径", "安全隔离与诚实边界"],
        rows=[
            ["**纵列 ① 感知与场景**", "多源人群接入（模拟/本地视频/流适配）、HMAC 与置信>=0.6 门禁、声明式 JSON", "`safety/observations.ts`、`scenario.ts`", "未标定镜头强制降置信至 <=0.35，触发 DEGRADED"],
            ["**纵列 ② 编排与工具**", "AgentArts 有界运行时（<=4 步）、15 项 MCP 工具注册表、双层知识库与 LOCAL DEMO", "`mvp/agentarts-run.ts`、`mvp/tools.ts`", "本地 Stub 验证契约；界面明确标注 LOCAL DEMO"],
            ["**纵列 ③ 主动推理与安全内核**", "短时预测、VoI 主动调查、TEN/MPC 规划、14 维独立校验器与四态安全状态机", "`mvp/voi.ts`、`safety/validator.ts`、`state-machine.ts`", "validator.ts 纯函数严禁读取 plan.status"],
            ["**纵列 ④ 人机协同闭环**", "指挥大屏、管理员审批派发（防 Stale 409）、15m TTL 预留锁、/staff 移动端反馈", "`mvp/ops.ts`、`ops/reservations.ts`", "Agent 仅建待审单；现场回写递增版本并重算"],
            ["**底座 + 1 可信基座栏**", "单实例原子快照（fsync + SHA-256）、JSONL 审计日志、无人机出箱、昇腾推理契约", "`state/persistent-store.ts`、`drone-bridge.ts`", "双副本损坏 fail-closed；无物理 NPU 时返回不可用"],
        ],
        col_widths_cm=[3.0, 5.2, 3.8, 4.2],
        font_size=8.3,
    )

    add_section_heading(doc, "2.2 云-边-端硬件协同与昇腾边缘推理契约")
    add_prose(
        doc,
        "**云边端按 4+1 架构实现算力与安全解耦**：云端承接 AgentArts 多步编排与 RAG 检索，边缘端负责视频解码与人数推理，安全内核驻留本地以消除公网断连风险。",
    )
    add_prose(
        doc,
        "**昇腾适配层采用探针检测与进程隔离 JSON 契约**：`AscendCrowdProvider` 启动时依次核查 `CANN toolkit`、`npu-smi`、`SKYGUARD_ASCEND_CMD` 与 `SKYGUARD_ASCEND_MODEL` 四项条件。",
    )
    add_prose(
        doc,
        "**无物理 NPU 环境绝不伪造推理结果**：当探针缺失时系统直接返回 `verified_on_this_host: false` 并拒绝启用该路径；仅保留 `forecast_linear.onnx` 在 CPUExecutionProvider 下的参考基准（p50 0.0116 ms，p95 0.0324 ms，`max_abs_diff = 0.0`），不作为 NPU 实机性能。",
    )
    add_styled_table(
        doc,
        caption="表 2-2  4+1 云-边-端硬件协同映射与昇腾推理适配边界",
        headers=["部署层级", "4+1 对应分区", "承载组件与协议契约", "当前实机验证边界"],
        rows=[
            ["**云端智能层**", "纵列 ② 编排与工具", "华为云 AgentArts 6 节点工作流 + RAG 知识库", "官方契约与 Stub 已测；当前运行 `LOCAL DEMO`"],
            ["**边缘感知层**", "纵列 ① + 底座", "CPU OpenCV 视频流适配 + Ascend stdin/stdout 契约", "HTTP 网络流已测；宿主机无物理 NPU/CANN/.om"],
            ["**本地安全内核层**", "纵列 ③ + ④ + 底座", "TEN/MPC + 14 维校验 + 四态 + 原子快照持久化", "**本地实机 100% 闭环验证**（550/550 测试通过）"],
        ],
        col_widths_cm=[2.6, 3.0, 5.6, 5.0],
        font_size=8.3,
    )

    add_section_heading(doc, "2.3 声明式场馆解耦：6 区与 44 区拓扑零代码复用")
    add_prose(
        doc,
        "**场景是数据而判定是代码**：所有区域面积、通道方向、通行能力与应急规则均定义于 `data/scenarios/*.json`，经 Zod 引用完整性校验后注入同一套安全决策引擎。",
    )
    add_styled_table(
        doc,
        caption="表 2-3  同引擎零代码适配双合成场景拓扑规格对比",
        headers=["拓扑维度", "演示场馆 venue-default.json", "默认江滩场景 hankou-mvp.json", "工程验证意义"],
        rows=[
            ["场景标识与规模", "两层展厅与中庭示例场景", "汉口江滩多级防洪空间场景", "共用同一规划与校验内核"],
            ["拓扑节点数", "**6 区域 / 11 通道 / 4 出口**", "**44 区域 / 78 通道 / 11 出口**（含 4 级竖向防洪高程）", "验证拓扑规模扩展性"],
            ["保守未知边界", "含未标定相机校验用例", "含 `C_FLOOD_ESCAPE_UNKNOWN`（`status: unknown`, `capacity: null`）", "验证未知通道强制禁用"],
            ["场馆与调度配置", "基础阈值与默认疏散时限 8 分钟", "8 名分级技能人员、联合 VoI 参数、2 条强制规则、时限 10 分钟", "支持场馆规程声明式扩展"],
        ],
        col_widths_cm=[2.8, 4.4, 5.4, 3.6],
        font_size=8.4,
    )
    add_chapter_bridge(doc, "在 4+1 架构下，第 3 章聚焦核心纵列 ②，深入拆解 AgentArts 6 节点编排、双层 RAG 知识库隔离与 15 项 MCP 工具契约。")

    # =======================================================================
    # Chapter 3: AgentArts 6 节点编排、RAG 知识库与 15 项 MCP 工具
    # =======================================================================
    add_chapter_heading(doc, 3, "AgentArts 6 节点编排、RAG 与 15 项 MCP", "ch_3")
    add_core_guide_box(
        doc,
        "本章详述 AgentArts 三态诚实路由、4 泳道至 6 节点编排映射、双层知识库及 RAG 严禁覆写物理容量的硬隔离防线，并给出 15 项统一 MCP 工具矩阵。",
    )

    add_section_heading(doc, "3.1 AgentArts 三态运行模式与连通性/闭环分离")
    add_prose(
        doc,
        "**三态路由严格区分本地演示与云端接入**：系统依据 `AGENT_RUNTIME` 与健康探测结果显式切换为 `LOCAL_DEMO`、`AGENTARTS_CONNECTED` 或 `AGENTARTS_UNAVAILABLE`，并在界面同步展示对应状态徽标。",
    )
    add_prose(
        doc,
        "**连通性探测成功不等于业务闭环已验证**：`GET /api/v1/mvp/dashboard` 将 `connectivity` 与 `business_closure.verified` 物理拆字段存储；因当前无真实云租户凭证，系统诚实运行于 `LOCAL DEMO` 与本地 HTTP Stub 契约模式。",
    )

    add_section_heading(doc, "3.2 4 泳道有界循环与 AgentArts 6 节点控制台蓝图映射")
    add_prose(
        doc,
        "**官方运行时契约与本地安全围栏形成 4 泳道有界闭环**：如图 3-1 与表 3-1 所示，`agentarts.ts` 对接官方 `POST /runtimes/{runtime_name}/invocations` 路径与会话头，并支持 SSE 流式解析、5xx 退避重试与 4 步防环熔断。",
    )
    add_figure(
        doc,
        FIGURES_DIR / "fig2_agentarts_workflow.png",
        "图 3-1  AgentArts 云端有界编排与本地安全围栏 4 泳道运行闭环",
        width_cm=15.8,
    )
    add_styled_table(
        doc,
        caption="表 3-1  运行时 4 泳道闭环与 AgentArts 控制台 6 节点编排蓝图映射表",
        headers=["AgentArts 节点", "对应运行泳道", "核心输入 / 输出契约", "本地安全防线与熔断逻辑"],
        rows=[
            ["**1. Start（开始节点）**", "① 感知触发", "注入 `safety_state`、`versions`、相机健康、预测及 15 项工具列表", "仅传只读态势，不暴露写密钥"],
            ["**2. Knowledge / RAG**", "② 云端有界编排", "按 `region_type` 与 `incident_type` 召回 Top-K 应急 SOP 切片", "受硬隔离约束，严禁改容量门槛"],
            ["**3. LLM（推理节点）**", "② 云端有界编排", "多源冲突归因，结合 VoI 输出结构化 `{tool, arguments, reasoning}`", "纯文本返回转 `needs_human`"],
            ["**4. Condition（门禁）**", "② 云端有界编排", "校验 `step <= maxSteps(4)` 与签名 `tool:args:obs:con:pending`", "重复签名立即中止防环路"],
            ["**5. Plugin-MCP 工具**", "③ 本地安全围栏", "经 `ToolRegistry` 调度 15 项统一工具，执行 RBAC、Zod 与超时", "Agent 调反馈接口返 `FORBIDDEN`"],
            ["**6. End（结束输出）**", "④ 人工审批与回写", "创建 `PENDING_APPROVAL` 工单后立刻返回 `awaiting_approval`", "遇批即断待审批，不保活长连接"],
        ],
        col_widths_cm=[3.4, 3.0, 5.2, 4.6],
        font_size=8.3,
    )

    add_section_heading(doc, "3.3 双层知识库构建、RAG 检索硬隔离与 6 节点报文联动")
    add_prose(
        doc,
        "**双层知识架构确保物理参数零失真**：如图 3-2 所示，`① 结构化场馆库`经确定性参数直通路径绕过 RAG 直达 `5. Plugin-MCP`；`② AgentArts RAG 规程库`承载非结构化 SOP 语料，仅在 `③ AgentArts 6 节点编排`中作归因参考。",
    )
    add_figure(
        doc,
        FIGURES_DIR / "fig5_rag_knowledge_workflow.png",
        "图 3-2  双层知识库架构、RAG 硬隔离门禁与 AgentArts 6 节点编排联动",
        width_cm=15.8,
    )
    add_prose(
        doc,
        "**SOP 语料按标题边界切分并挂载五维检索元数据**：知识库文档按 Markdown 二/三级标题边界切分为 400–600 tokens 切片（重叠 80 tokens），绑定区域、事件、强制标志、来源与编号标签。",
    )
    add_code_block(
        doc,
        "代码清单 3-1  双层知识库 SOP Markdown 切片与五维元数据样例（对齐 RULE_FLOOD_PREVENTION / STAIR）",
        [
            "---",
            "doc_id: SOP-HANKOU-01 | source: hankou-marshland-v752-base.json",
            "region_type: river_and_stair | incident_type: flood_or_surge | mandatory: true",
            "---",
            "### 1. RULE_FLOOD_PREVENTION（防汛应急封闭硬隔离红线）",
            "长江水位超 25.0m 设防水位时自动封闭三级亲水平台；超警戒拼装防洪板。",
            "### 2. RULE_STAIR_CROWD_CONTROL（梯级爬升段防踩踏单向流线规则）",
            "竖向梯道通行能力折减 40%，密度超 2.0 人/m2 须单向爬升疏导，严禁对冲。",
            "<!-- RAG_ISOLATION: 仅作处置归因参考，物理容量以 get_venue_information 为准 -->",
        ],
        annotation="将防汛与台阶规则同时存为结构化字段和可读切片，既让 LLM 读懂处置逻辑，又杜绝自然语言截断导致的规则遗漏。",
    )
    add_prose(
        doc,
        "**RAG 检索执行严禁覆写物理参数的硬隔离约束**：RAG 召回文本仅用于解释成因与生成工单描述，严禁修改 `capacity_per_min`、降低 `min_confidence=0.6` 或跳过独立校验器。",
    )
    add_code_block(
        doc,
        "代码清单 3-2  AgentArts 6 节点单步调用请求与工具裁决响应报文样例（官方契约对齐）",
        [
            "// Request -> POST /runtimes/{runtime_name}/invocations (Session: RUN-4A91F02C)",
            "{ \"query\": \"为 R_GATE_04_PLAZA 选择下一步核查工具\",",
            "  \"inputs\": { \"scenario_id\": \"hankou-mvp-v1\", \"trace_id\": \"RUN-4A91F02C-S1\",",
            "    \"context\": { \"safety_state\": \"DEGRADED\", \"versions\": { \"obs\": 49, \"con\": 2 },",
            "      \"rag_rules\": [\"RULE_FLOOD_PREVENTION\", \"RULE_STAIR_CROWD_CONTROL\"] } } }",
            "// Response <- { \"event\": \"message\", \"data\": { \"node_type\": \"End\",",
            "  \"text\": \"{\\\"tool\\\":\\\"request_supplemental_observation\\\",",
            "    \\\"arguments\\\":{\\\"region_id\\\":\\\"R_GATE_04_PLAZA\\\",\\\"channel\\\":\\\"staff\\\"},",
            "    \\\"reasoning\\\":\\\"置信度 0.35 触发 DEGRADED，需派员核查\\\"}\" } }",
        ],
        annotation="平台仅输出携带工具名、区域与核查渠道的 JSON 提案，真正建单前仍须经过本地 ToolRegistry 与预算准入双重检查。",
    )

    add_section_heading(doc, "3.4 双传输协议 15 项 MCP 工具矩阵与刻意缺失能力")
    add_prose(
        doc,
        "**标准 MCP 与本地 Agent 共用一份 `ToolRegistry`**：后端通过 `@modelcontextprotocol/sdk`（v1.32.2）同时暴露 `stdio` 与 Streamable HTTP `/mcp` 端点，共享同一 `MvpService` 单例状态。",
    )
    add_styled_table(
        doc,
        caption="表 3-2  15 项标准化 MCP 工具权限矩阵与刻意屏蔽高危能力",
        headers=["能力域", "工具名称清单（共 15 项）", "允许角色", "超时与关键约束"],
        rows=[
            ["**态势感知（3 项）**", "`get_crowd_status`、`get_region_trend`、`get_camera_status`", "ALL_ROLES（含 viewer）", "3000 ms；必返 `source` 与 `confidence`"],
            ["**场馆风险（4 项）**", "`get_venue_information`、`get_venue_rules`、`predict_crowd_trend`、`evaluate_region_risk`", "ALL_ROLES", "2000–3000 ms；直读结构化场馆库规则门禁"],
            ["**主动核查（3 项）**", "`request_supplemental_observation`、`request_uav_observation`、`create_candidate_work_order`", "`agent / admin / safety_operator`", "5000 ms；仅建 `PENDING_APPROVAL` + 预留"],
            ["**规划推荐（3 项）**", "`recommend_staff`、`calculate_candidate_plan`、`validate_candidate_plan`", "推荐全员；规划限 `agent`/操作员；校验另含 `staff`", "3000–10000 ms；Agent 不自算不自审"],
            ["**工单反馈（2 项）**", "`get_work_order_status`、`submit_worker_feedback`", "查询全员；反馈 **仅限 staff**", "3000–5000 ms；Agent 调反馈返 `FORBIDDEN`"],
            ["**屏蔽高危能力（红线）**", "审批/派发工单、直接封闭出口、控制无人机起飞、发布疏散路线、任意文件/Shell 读写", "**无对应 MCP 工具**", "只能经受 RBAC 保护的 HTTP 管理端点执行"],
        ],
        col_widths_cm=[2.9, 5.9, 3.0, 4.4],
        font_size=8.2,
    )
    add_chapter_bridge(doc, "完成云端智能体编排与工具边界定义后，第 4 章聚焦纵列 ③ 上半区，解析 VoI 主动感知、短时预测门禁与时空容量规划核心算法。")

    # =======================================================================
    # Chapter 4: 主动感知 VoI、短时预测与时空容量规划
    # =======================================================================
    add_chapter_heading(doc, 4, "主动感知 VoI、短时预测与时空容量规划", "ch_4")
    add_core_guide_box(
        doc,
        "本章阐述支撑主动决策的三项定量算法：信念空间 VoI 预算准入、无泄漏滚动预测与突增检测门禁，以及基于时间扩展最小费用最大流的双向共享容量规划。",
    )

    add_section_heading(doc, "4.1 信念空间 VoI 主动调查与统一预算准入不等式")
    add_prose(
        doc,
        "**贝叶斯信念更新量化每项核查动作的信息价值**：`voi.ts` 严格读取场景配置的先验 `P(H_i)` 与似然 `P(o_j | H_i, a)`，严禁大模型生成概率，按综合目标 `VOI(a) = w_r·ΔR + w_i·IG - w_t·C_t - w_c·C_c - w_f·P_f` 排序动作。",
    )
    add_prose(
        doc,
        "**统一预算准入公式消除边界超支缺陷**：针对旧版只检查已用成本的漏洞，`budget.ts` 将所有调用入口统一收口为 `used + reserved + candidate <= max`（容差 `1e-9`），彻底拦截 `0.9 + 1.0 > 1.0` 的越界请求。",
    )

    add_section_heading(doc, "4.2 无泄漏滚动预测、突增检测与 Fail-Closed 多传感器融合")
    add_prose(
        doc,
        "**严格滚动时间窗验证与相对宽度门禁阻断不可靠预测**：`prediction.ts`（`adaptive-forecast-v3`）仅用历史窗口计算 EMA 与线性趋势，当区间相对宽度 `RelWidth > 0.5` 或样本不足时，立即阻断预测进入 VoI 与规划。",
    )
    add_prose(
        doc,
        "**双阈值与多传感器确认实现低误报突增检测**：双阈值可靠性检测器 `reliability_dual` 结合持续性约束（`persist > 1`）与多传感器加权确认，在合成 7 机制序列上实现无变化段 `0%` 误报，同时以 1–2 步延迟作为代价。",
    )
    add_prose(
        doc,
        "**多传感器融合在冲突或时钟偏移时坚持 Fail-Closed**：融合管线校验跨源差异、时钟偏移（`maxSkewMs=5000`）、过期与重复读数，一旦冲突即拒绝融合并交由安全状态机降级处置。",
    )
    add_styled_table(
        doc,
        caption="表 4-1  短时预测、突增检测与 Fail-Closed 融合核心门禁参数契约",
        headers=["防御模块", "核心判定条件与阈值", "触发后安全动作", "诚实研究边界"],
        rows=[
            ["滚动预测门禁 `prediction.ts`", "区间相对宽度 `RelWidth > 0.5` 或样本不足", "标记 `failed` 并阻断进入 VoI 与规划", "合成 surge 覆盖 74.8%–84.6%，禁作告警线"],
            ["双阈值检测 `reliability_dual`", "双阈值 + 持续性 `persist > 1` + 多传感器加权", "输出告警审计事件，不直接改四态", "合成无变化误报 0%，代价 1–2 步延迟"],
            ["多传感器融合 `fusion`", "`maxSkewMs=5000`、`staleMs=30000`、`conflictSigma=3`", "冲突或偏移率 100% 拒绝并转入降级", "可用率降至 74.97%，无法消除持续偏置"],
        ],
        col_widths_cm=[3.8, 4.6, 4.0, 3.8],
        font_size=8.2,
    )

    add_section_heading(doc, "4.3 时间扩展最小费用最大流与双向共享物理容量")
    add_prose(
        doc,
        "**时空网络流严格建模通道通过时间与出口接收瓶颈**：规划器将拓扑按分钟离散展开为时间扩展图，通过最小费用最大流求得吞吐分配方案；所有 `status: unknown` 或 `capacity_per_min: null` 的节点在建图阶段即被物理排除。",
    )
    add_prose(
        doc,
        "**双向通道共享同一物理容量而非双向各自满额**：求解器与执行模型统一按双向流量之和受同一物理上限约束，并通过迭代比例分配与逐分钟容量复核确保口径一致。",
    )
    add_prose(
        doc,
        "**执行感知门控在有界代价内抑制频繁换线**：滚动时域规划结合承诺窗口与执行门控，仅在完成时间与队列劣化不超预设护栏且切换严格下降时采纳稳定候选，否则回退标准滚动规划。",
    )
    add_chapter_bridge(doc, "智能预测与优化算法输出的所有候选方案均不具备直接发布权，第 5 章揭秘守住公共安全底线的确定性安全内核与核心代码防线。")

    # =======================================================================
    # Chapter 5: 确定性安全内核、三权分立与核心代码防线
    # =======================================================================
    add_chapter_heading(doc, 5, "确定性安全内核、三权分立与核心代码防线", "ch_5")
    add_core_guide_box(
        doc,
        "本章聚焦系统最硬核的防线：物理隔离的 14 维纯函数校验器、四态安全仲裁、RBAC 与 15m TTL 资源预留锁，以及 4 段 <=15 行实码防线深度解析。",
    )

    add_section_heading(doc, "5.1 14 维纯函数独立校验与四态安全状态机仲裁")
    add_prose(
        doc,
        "**独立校验器绝不信任规划器自报状态**：`validator.ts` 是无副作用纯函数，独立重建版本匹配、引用完整性、连通链、方向、通道/出口状态与逐分钟容量、逐区域流量守恒及观测可信度共 14 项硬约束。",
    )
    add_prose(
        doc,
        "**四态状态机严格遵守固定优先级公理**：如图 5-1(a) 所示，`state-machine.ts` 按 `DEGRADED > REJECT > REROUTE > NORMAL` 顺序裁决，当任何区域置信度不足或观测过期时直接进入 `DEGRADED`，禁止发布新路线。",
    )
    add_figure(
        doc,
        FIGURES_DIR / "fig3_safety_statemachine_and_reservation.png",
        "图 5-1  (a) 四态确定性安全仲裁与 (b) 工单资源预留及原子落盘全生命周期",
        width_cm=15.8,
    )

    add_section_heading(doc, "5.2 三权分立、防过期 Stale 409、15m TTL 预留与原子持久化")
    add_prose(
        doc,
        "**工单流转实行创建、审批、执行三权分立**：Agent 仅允许创建 `PENDING_APPROVAL` 候选工单，审批派发归属 `admin` / `safety_operator`，现场接单与证据回写严格限定为被指派的 `staff`。",
    )
    add_prose(
        doc,
        "**资源预留锁、幂等指纹与 Stale 拦截防止并发错配**：如图 5-1(b) 与表 5-1 所示，建单即创建 `HELD` 软预留（15m TTL），`context_version` 落后时派发拦截 409 重审，SHA-256 指纹阻止同键异参冲突。",
    )
    add_prose(
        doc,
        "**单实例原子持久化保证崩溃可恢复且双损拒启**：`PersistentStateStore` 采用 `.tmp → fsyncSync → .bak → renameSync` 写盘并附带 SHA-256 校验，主备副本均损坏或版本超前时 Fail-Closed 拒绝启动。",
    )
    add_styled_table(
        doc,
        caption="表 5-1  工单资源预留生命周期与三权分立防越权机制",
        headers=["生命周期阶段", "允许执行角色", "资源预留与版本校验状态", "异常拦截与 Fail-Closed 行为"],
        rows=[
            ["**建单（待审批态）**\n`PENDING_APPROVAL`", "`agent / admin / safety_operator`", "创建 `HELD` 软预留（15m TTL）并绑 `context_version`", "同键异参 SHA-256 冲突返回 HTTP 409"],
            ["**审批派发**\n`CONFIRMED`", "仅 `admin / safety_operator`", "核验预留未过期且观测/约束版本未变化", "上下文过期标 `stale`，派发强制拦截 409"],
            ["**完成回写**\n`COMPLETED`", "仅被指派 `staff`", "释放人员锁定并按声明值结算预算，递增观测版本", "Agent 调用反馈工具直接返回 `FORBIDDEN`"],
            ["**拒绝 / 取消 / 超时**", "管理员或系统到期回收", "状态置 `RELEASED` 或 `EXPIRED` 并即时释放资源", "防止僵尸工单长期锁死现场巡检人力"],
        ],
        col_widths_cm=[3.6, 3.5, 4.7, 4.4],
        font_size=8.2,
    )

    add_section_heading(doc, "5.3 核心安全防线源码解析")
    add_code_block(
        doc,
        "代码清单 5-1  独立安全校验器版本核验与未知容量硬拦截（backend/src/services/safety/validator.ts）",
        [
            "if (plan.constraint_version !== input.constraintVersion) {",
            "  push({ code: 'stale_constraints', severity: 'hard',",
            "    message: `方案约束版本 ${plan.constraint_version} 与当前 ${input.constraintVersion} 不一致` });",
            "}",
            "if (effective.status === 'closed' || effective.status === 'unknown') {",
            "  push({ code: effective.status === 'closed' ? 'closed_corridor_used' : 'unknown_corridor_used',",
            "    severity: 'hard', corridor_id: corridor.id, message: `禁止使用不可用通道 ${corridor.id}` });",
            "}",
            "if (corridor.capacity_per_min === null) {",
            "  push({ code: 'corridor_capacity_unknown', severity: 'hard',",
            "    corridor_id: corridor.id, message: `通道 ${corridor.id} 容量未知，不得按无限容量处理` });",
            "}",
        ],
        annotation="彻底防住“规划器自我认证”与“大模型/旧缓存误用关闭或未知容量通道”的风险，哪怕上游规划器自报 feasible 也会被硬拦截。",
    )

    add_code_block(
        doc,
        "代码清单 5-2  四态状态机优先级公理仲裁（backend/src/services/safety/state-machine.ts）",
        [
            "if (degradedReasons.length > 0) {",
            "  return { ...base, state: 'DEGRADED', headline: '感知降级 · 不得基于不可信数据发布新路线',",
            "    reasons: degradedReasons, publishable: false, validated_route_display_allowed: false,",
            "    candidate_route_display_allowed: false, requires_operator_action: true };",
            "}",
            "if (nonStaleHard.length > 0) {",
            "  return { ...base, state: 'REJECT', headline: '安全拒绝 · 不存在满足全部硬约束的方案',",
            "    reasons: nonStaleHard.map(v => ({ code: v.code, message: v.message, severity: 'critical' })),",
            "    publishable: false, validated_route_display_allowed: false,",
            "    candidate_route_display_allowed: true, requires_operator_action: true };",
            "}",
        ],
        annotation="规避观测缺失或不可信状态下错误下达可行或不可行结论的风险：只要存在不可信区域即先熔断为 DEGRADED 并禁用全部路线发布。",
    )

    add_code_block(
        doc,
        "代码清单 5-3  AgentArts 有界多步防环路与遇批即断（backend/src/services/mvp/agentarts-run.ts）",
        [
            "for (let step = 1; step <= maxSteps; step += 1) {",
            "  const decision = await source.agentArts.select({",
            "    scenarioId: source.scenario.scenario_id, regionId: options.regionId,",
            "    trigger: options.trigger, traceId: `${traceId}-S${step}`,",
            "    sessionId: traceId, context, tools: toolList });",
            "  const signature = `${decision.tool}:${JSON.stringify(decision.arguments)}`" ,
            "    + `:${versions.observation}:${versions.constraint}:${pendingIds.length}`;",
            "  if (!decision.tool) { runStatus = 'needs_human'; break; }",
            "  if (signature === lastSignature) { stoppedReason = 'no_progress_repeated_call'; break; }",
            "  lastSignature = signature;",
            "  const toolResult = await source.registry.invoke(decision.tool, toolArgs, actor);",
            "  if (!toolResult.ok) { runStatus = 'failed'; break; }",
            "  if (data?.work_order?.id) {",
            "    runStatus = 'awaiting_approval'; stoppedReason = 'awaiting_human_approval'; break; }",
            "}",
        ],
        annotation="防住云端智能体陷入“无限重试死循环”与“建单后继续越权自批”的风险，遇到重复签名或创建待审工单立即安全停机。",
    )

    add_code_block(
        doc,
        "代码清单 5-4  统一调查预算准入不等式（backend/src/services/mvp/budget.ts）",
        [
            "const actionsUsed = usage.used_actions + usage.reserved_actions;",
            "const costUsed = usage.used_cost + usage.reserved_cost;",
            "const timeUsed = usage.used_time_minutes + usage.reserved_time_minutes;",
            "if (actionsUsed + 1 > budget.max_actions + EPSILON) {",
            "  return { eligible: false, reason_code: 'ACTION_BUDGET_EXCEEDED', reason: '动作次数超限', remaining, context };",
            "}",
            "if (costUsed + action.resource_cost > budget.max_total_cost + EPSILON) {",
            "  return { eligible: false, reason_code: 'COST_BUDGET_EXCEEDED', reason: '资源成本将超限', remaining, context };",
            "}",
            "if (timeUsed + action.time_cost_minutes > budget.max_total_time_minutes + EPSILON) {",
            "  return { eligible: false, reason_code: 'TIME_BUDGET_EXCEEDED', reason: '时间预算将超限', remaining, context };",
            "}",
        ],
        annotation="防住“只查已用不查增量导致 0.9+1.0 越过 1.0 上限”的并发超支漏洞，将待审批软预留也一并纳入硬准入。",
    )
    add_chapter_bridge(doc, "确立四层代码安全防线后，第 6 章呈现 100% 源自仓库冻结 JSON 的 30 种子定量实验结果与科研诚信负向治理体系。")

    # =======================================================================
    # Chapter 6: 30 种子实证基准与工程级可信 AI 治理典范
    # =======================================================================
    add_chapter_heading(doc, 6, "定量实验评测与可信边界分析", "ch_6")
    add_core_guide_box(
        doc,
        "全篇量化数据 100% 源自仓库实测与冻结 JSON（已彻底清零旧版风险口径），全面展示 550/550 测试、30 种子四维实验并集中亮牌 6 项负向/混合结果。",
    )

    add_section_heading(doc, "6.1 全栈自动化测试与冻结证据校验总览")
    add_prose(
        doc,
        "**550 项自动化测试于 2026-12-12 实测全数通过**：后端 `npm test --prefix backend` 达成 398/398 通过（14.23s），前端 `npm test --prefix frontend` 达成 20 文件 152/152 通过（8.06s），0 失败。",
    )
    add_prose(
        doc,
        "**历史证据与基线快照通过完整性校验**：冻结基线快照共 299/299 文件完好（11,818,437 字节）；自动化证据校验脚本 `npm run verify:evidence` 覆盖全部 178 项一致性与 SHA-256 哈希检查并全部通过。",
    )

    add_section_heading(doc, "6.2 程序化冻结基准图谱与四维实证统计")
    add_prose(
        doc,
        "**核心定量基准图由脚本直读冻结 JSON 渲染**：图 6-1 呈现单进程微基准延迟与 30 种子 VoI 公平对照，图 6-2 呈现路线稳定性权衡及突增检测与融合防线，所有限定条件均已显式标出。",
    )
    add_figure(
        doc,
        FIGURES_DIR / "fig4a_latency_and_voi.png",
        "图 6-1  单进程计算延迟微基准与 30 种子 VoI 主动调查公平对照（源自冻结 JSON）",
        width_cm=15.6,
    )

    add_styled_table(
        doc,
        caption="表 6-1  单进程微基准延迟与故障注入检出实测汇总（AMD Ryzen 7 7745HX / Node v24.19.0）",
        headers=["测试项目与来源", "样本 / 规模", "Mean 延迟", "P95 延迟", "安全 / 正确性实测结果"],
        rows=[
            ["独立安全校验器 `validateSafetyPlan`", "150 次（6区/11通道）", "**0.037 ms**", "0.060 ms", "故障注入 **5/5** 硬检出"],
            ["四态安全状态机 `decideSafetyState`", "6 类注入工况", "亚毫秒级", "—", "状态匹配 **6/6**、错误发布 **0**"],
            ["TEN 规划器与端到端 `recompute`", "30 次（6区/11通道）", "0.281 / 0.806 ms", "0.566 / 1.600 ms", "含 JSONL 审计日志落盘"],
            ["TEN 扩展压力网格 `7x7` 拓扑", "7 次（539 节点, 时限 10m）", "5.367 ms", "5.890 ms", "保持 6 ms 内低延迟"],
            ["Agent 推演与 MVP 闭环", "10 次推演 / 20 次闭环", "2.708 / 26.6 ms", "3.677 / 41.0 ms", "闭环流转 **20/20** 正确（不含人工等待）"],
        ],
        col_widths_cm=[4.0, 3.2, 2.4, 2.8, 3.8],
        font_size=8.3,
    )

    add_styled_table(
        doc,
        caption="表 6-2  VoI 主动调查公平对照与 30 种子路线稳定性基准统计",
        headers=["实验体系与策略", "主要收益 / 风险降低", "调查成本 / 队列代价", "耗时 / 覆盖区域", "关键对比与边界限定"],
        rows=[
            ["VoI `multi`（联合多区域）", "**0.1711** [0.1655, 0.1768]", "0.5868（效率 **0.2971**）", "覆盖 6.74 区", "较 `single` 配对差 **+0.1265** (d_z = 1.27)"],
            ["VoI `single`（单区域基准）", "0.0446 [0.0429, 0.0464]", "0.2528（效率 0.2643）", "覆盖 1.6183 区", "1000 次实验较 fixed 降成本 **53.9%**"],
            ["VoI `random` / `heuristic`", "0.0909 / 0.0317", "效率 0.3433 / 0.3961", "覆盖 4.26 与 2.0 区", "Multi 总收益高但单位效率低于二者"],
            ["静态规划 `legacy_static`", "未疏散 **953.04** 人 · 违规 1.80", "队列 61,141.82 人·min", "19.625 min", "不响应动态封控与突发入流"],
            ["标准滚动 `mpc_standard`", "未疏散 16.47 · 违规 0.054", "队列 20,030.36 · 切换 **3820.75**", "9.9167 min", "频繁换线致高切换抖动"],
            ["执行门控 / 自适应稳定", "未疏散 3.81 / **0** · 违规 0.013 / **0**", "切换 **1837.66** / **1369.01**", "10.4917 / 10.8792 min", "门控拒绝均值 3.90 次；切换降伴随时间增"],
        ],
        col_widths_cm=[3.7, 3.2, 3.2, 2.8, 3.3],
        font_size=8.1,
    )

    add_prose(
        doc,
        "**路线稳定性权衡与突增检测消融直观呈现安全代价边界**：如图 6-2 与表 6-3 所示，动态滚动规划较静态基准消除 953 人未疏散风险，双阈值加多传感器确认将无变化误报压至 0%，Fail-Closed 融合实现 97.19% 准确与 0% 危险融合。",
    )
    add_figure(
        doc,
        FIGURES_DIR / "fig4b_stability_and_fusion.png",
        "图 6-2  30 种子路线稳定性权衡与突增检测融合防线（源自冻结 JSON）",
        width_cm=15.6,
    )

    add_styled_table(
        doc,
        caption="表 6-3  突增检测消融、Fail-Closed 多传感器融合与公开数据集计数基准",
        headers=["评测维度与数据源", "本方案 / 测试对象", "核心量化指标", "基线 / 消融对比", "严格适用限定与代价"],
        rows=[
            ["突增检测（30 种子×7 机制）", "`reliability_dual`", "Recall **1.000** · F1 **1.000** · FPR **0.000**", "`naive3sigma` F1 0.9057 / FPR 27.8%；`cusum` F1 0.8922", "消融 `persist=1` FPR 10.0%；单传感器 FPR 6.7%；代价 1–2 步延迟"],
            ["多传感器融合（2400 严格）", "`pipeline`（Fail-Closed）", "决策准确 **97.19%** · 危险融合 **0%**", "全部 4 基线准确 **77.44%** · 危险融合 **100%**", "可用率降至 **74.97%**（良性误降级 4.21%）；无法消除持续偏置"],
            ["公开人群计数（182 图, CPU）", "P2PNet 官方权重（SHTechA）", "MAE **57.24** · RMSE **96.04** · NAE 0.132", "F1@8px 0.7405 · 966.79 ms/图（1.03 FPS）", "二次复跑 182/182 一致；非自训练、非真实场馆，许可 UNVERIFIED"],
        ],
        col_widths_cm=[3.6, 2.9, 3.2, 3.0, 3.5],
        font_size=8.1,
    )

    add_section_heading(doc, "6.3 可信边界治理与负向混合实验分析")
    add_prose(
        doc,
        "**拒绝选择性报告正面数字是高可信工程系统的基本要求**：SkyGuard 完整记录并保留了全部失败实验与性能权衡，并将其转化为系统的硬性安全护栏。",
    )
    add_highlight_card(
        doc,
        "系统边界与六项负向及混合实验结果汇总",
        [
            "1. **零代价路线稳定性证伪**：`0/0` 容差门控拒绝全部候选并回退标准滚动规划，证明本执行模型下不存在“零完成时间代价”的换线抑制策略，已放弃无界调参。",
            "2. **风险敏感切换惩罚未触发**：`riskDiscount=0.9` 在 240/240 样本上与自适应策略逐指标完全相同，因承诺分支绕过惩罚比较，保留原状未强行调阈值。",
            "3. **区域选择性与容量感知承诺负结果**：区域选择性切换 `1623.7` 劣于全局 `1561.1`；容量感知 `headroom=0.9` 统计不显著（Holm p=0.075）且引入 13.74 未疏散人数。",
            "4. **突增预测区间覆盖不足与 ACI 权衡**：突增场景 95% 区间覆盖率仅 `74.8%–84.6%`，ACI 改善尾部却令周期机制覆盖由 `0.982` 降至 `0.833`，故物理隔离严禁其触发告警。",
            "5. **多传感器融合可用率与偏置边界**：Fail-Closed 融合将严格危险融合压至 `0%`，但代价是可用率降至 `74.97%`，且持续偏置下 MAE `13.33` 劣于 median `5.17`。",
            "6. **VoI 公平效率权衡与冷却重试边界**：同 2 次预算下冷却重试不提升成功率（`92% vs 92%`）；多区域 VoI 风险降低最高，但单位成本效率（`0.2971`）低于随机与启发式基线。",
        ],
        fill_hex=HEX_SOFT_AMBER,
        border_hex=HEX_AMBER,
    )
    add_chapter_bridge(doc, "完成定量实验与边界分析后，第 7 章展示最新前端控制台实拍、本地复现步骤及分档商业落地方案。")

    # =======================================================================
    # Chapter 7: 系统界面展示、本地复现与商业部署规划
    # =======================================================================
    add_chapter_heading(doc, 7, "系统界面展示、本地复现与商业部署规划", "ch_7")
    add_core_guide_box(
        doc,
        "本章通过 3 张最新全栈界面实拍展示现场总览、预案推演与审计闭环，提供 3 步复现指令，并给出场馆三档部署改造估算与参考文献。",
    )

    add_section_heading(doc, "7.1 全栈控制台最新界面实拍导览")
    add_prose(
        doc,
        "**现场总览页整合三阳广场空间底图与四态安全决断**：如图 7-1 所示，顶栏支持五模块切换、散场时段选择与主题色自定义并常驻`本地演示`标识；主区集成 28 机位纯 SVG 底图，同步呈现 58,020 人常态态势与 44/44 区独立校验通过。",
    )
    add_figure(
        doc,
        ANNOTATED_DIR / "01-live-overview.png",
        "图 7-1  现场总览页面实拍（三阳广场空间底图、58,020 人常态态势与 44/44 区独立校验通过）",
        width_cm=14.6,
    )
    add_prose(
        doc,
        "**预案推演工作台支持只读压力推演与容量边界提示**：如图 7-2 所示，顶部显式锁定四态优先级公理，左侧支持闸口失效与局部封控勾选，19 毫秒输出 8 情景全可行结论、113 条绿色已校验路线及 11 处出口分配明细。",
    )
    add_figure(
        doc,
        ANNOTATED_DIR / "02-plan-simulation.png",
        "图 7-2  预案推演工作台实拍（113 条绿色已校验路线、19 ms 推演结论与 160,800 人容量边界提示）",
        width_cm=14.6,
    )
    add_prose(
        doc,
        "**全链路审计页完整留痕智能体运行与建单不自批约束**：如图 7-3 所示，审计表记录 156 条持久化轨迹，清晰呈现 `agent.run` 的 `awaiting_evidence (LOCAL_DEMO)` 状态、13 次工具调用及两条待审批工单的完整 JSON 详情。",
    )
    add_figure(
        doc,
        ANNOTATED_DIR / "03-audit-agent-trace.png",
        "图 7-3  审计记录页面实拍（156 条留痕、LOCAL_DEMO 标识与待审批工单 JSON 详情）",
        width_cm=14.6,
    )

    add_section_heading(doc, "7.2 本地部署与复现步骤")
    add_prose(
        doc,
        "**三步命令均在仓库根目录直接复制执行**：以下命令已清除所有不可见断点字符，可在 Windows PowerShell 或 Linux Bash 中运行全栈测试、构建与双场景闭环演练。",
    )
    add_code_block(
        doc,
        "代码清单 7-1  本地全栈验证与演示启动命令",
        [
            "# Step 1: 安装前后端全部依赖（需 Node.js >= 22/24, npm >= 10/11）",
            "npm run setup",
            "# Step 2: 运行全栈 550 项自动化测试（后端 398 + 前端 152）与 TypeScript/Vite 构建",
            "npm test",
            "npm run build",
            "# Step 3: 运行安全内核 A/B/C 三场景、MVP 闭环演练及启动本地双端服务 (:8010 / :5173)",
            "npm run demo",
            "npm run demo:mvp",
            "npm run dev",
        ],
        annotation="运行 npm run dev 前可按需配置 SKYGUARD_ADMIN_PASSWORD 与 SECRET_KEY；启动后访问 http://localhost:5173/ 即可体验图 7-1 至图 7-3 完整闭环。",
    )

    add_section_heading(doc, "7.3 三档商业部署改造路径与工程估算")
    add_prose(
        doc,
        "**三档部署路径满足不同规模场馆渐进式平滑改造**：如图 7-4 与表 7-1 所示，项目提供从纯软件网关利旧到云边端 AgentArts 再到昇腾全栈演进的三档规划，严守工程估算定位而非实测财务 ROI。",
    )
    add_figure(
        doc,
        FIGURES_DIR / "fig6_commercial_roi.png",
        "图 7-4  SkyGuard 场馆三档部署改造路径与工程价值对比矩阵（工程估算规划）",
        width_cm=15.4,
    )
    add_styled_table(
        doc,
        caption="表 7-1  场馆三档改造路径、工程估算与当前验证成熟度矩阵",
        headers=["部署档位", "适用场馆与定位", "估算周期 / 硬件增量", "CCTV 利旧与核心价值", "当前验证状态与未满足前提"],
        rows=[
            ["**T1 软件安全网关利旧版**", "中小场馆 / 试点", "1–2 周 / 约 0 新增（利旧 NVR）", "利旧 ~95%；零代码导入 JSON 获得 14 维校验与四态护栏", "**已验证**：550 测试 + LOCAL DEMO"],
            ["**T2 云边端 AgentArts 标配版**", "大型体育场 / 滨江景区", "3–4 周 / 轻量边缘网关 + 云编排", "利旧 ~85%；获得 6 节点编排、双层 RAG 与 15 项 MCP", "**契约/Stub 已测**（待真实云租户联调）"],
            ["**T3 昇腾边缘全栈演进版**", "高并发枢纽 / 超大场馆", "6–10 周 / Atlas 算力箱 + 补盲相机", "利旧 ~70%；边缘视觉感知 + CANN/OM + 全闭环", "**CPU ONNX 基准**（待 NPU 与测绘）"],
        ],
        col_widths_cm=[3.5, 2.6, 3.2, 3.7, 3.2],
        font_size=8.2,
    )

    add_section_heading(doc, "7.4 核心参考文献与冻结证据索引")
    add_prose(
        doc,
        "**全篇技术主张与量化结论均可追溯至仓库冻结证据**：表 7-2 汇总本白皮书引用的华为官方接入规范、国家标准及仓库冻结实验目录。",
    )
    add_styled_table(
        doc,
        caption="表 7-2  核心技术标准、华为官方接入文档与仓库冻结证据索引",
        headers=["序号", "文献 / 标准 / 仓库文档名称", "精确来源或仓库路径"],
        rows=[
            ["[1]", "华为云 AgentArts 官方运行时调用与自定义 MCP 文档（2026-11）", "`docs/AGENTARTS_INTEGRATION.md` / `InvokeRuntime.html`"],
            ["[2]", "建筑设计防火规范 GB 50016-2014 与行人服务水平 E 级参考", "`data/scenarios/hankou-marshland-v752-base.json`"],
            ["[3]", "SkyGuard 技术主张登记簿与科研局限边界声明", "`research/CLAIMS.md` · `docs/LIMITATIONS.md`"],
            ["[4]", "30 种子冻结基准数据集（性能/主动调查/稳定性/公开视觉/ONNX）", "`evaluation/performance.json` · `evaluation/real-data/`"],
        ],
        col_widths_cm=[1.2, 8.2, 6.8],
        font_size=8.2,
    )

    add_chapter_bridge(
        doc,
        "SkyGuard 以华为云 AgentArts 赋能非结构化态势主动归因与人机协同，以物理隔离的 14 维校验器与四态状态机守住零越权安全底线；在取得真实云租户凭证、现场全站仪测绘与昇腾 NPU 实机复核后，可由当前高可信研究原型平稳演进为公共安全辅助决策落地系统。",
        is_final=True,
    )


# ---------------------------------------------------------------------------
# Word COM Repaginate + TOC/Fields Update + PDF Export
# ---------------------------------------------------------------------------

def export_pdf_via_word_com(docx_path: Path, pdf_path: Path) -> None:
    import win32com.client  # type: ignore

    word = win32com.client.DispatchEx("Word.Application")
    word.Visible = False
    word.DisplayAlerts = 0
    doc = None
    try:
        doc = word.Documents.Open(str(docx_path.resolve()))
        doc.Repaginate()
        if doc.TablesOfContents.Count >= 1:
            toc = doc.TablesOfContents(1)
            toc.Update()
            for style_name, ea_font, fsize, is_b, sb, sa, mult in (
                ("TOC 1", FONT_HEADING, 10.0, True, 3.0, 1.5, 1.15),
                ("TOC 2", FONT_BODY, 9.0, False, 0.5, 0.5, 1.12),
            ):
                try:
                    st = doc.Styles(style_name)
                    st.Font.Name = FONT_LATIN
                    st.Font.NameFarEast = ea_font
                    st.Font.Size = fsize
                    st.Font.Bold = -1 if is_b else 0
                    st.Font.Color = 0  # pure black
                    st.ParagraphFormat.SpaceBefore = sb
                    st.ParagraphFormat.SpaceAfter = sa
                    st.ParagraphFormat.LineSpacingRule = 5  # wdLineSpaceMultiple
                    st.ParagraphFormat.LineSpacing = word.LinesToPoints(mult)
                except Exception:
                    pass
            toc.Update()
        doc.Fields.Update()
        for sec in doc.Sections:
            for hdr in (sec.Headers(1), sec.Footers(1)):
                hdr.Range.Fields.Update()
        doc.Repaginate()
        doc.Save()
        doc.ExportAsFixedFormat(
            OutputFileName=str(pdf_path.resolve()),
            ExportFormat=17,  # wdExportFormatPDF
            OpenAfterExport=False,
            OptimizeFor=0,
            CreateBookmarks=1,
        )
    finally:
        if doc is not None:
            doc.Close(False)
        word.Quit()


def main() -> int:
    doc = Document()
    inject_east_asia_settings(doc)

    # Configure base Normal style (Preset A: SimSun / Times New Roman 12.0pt pure black)
    normal = doc.styles["Normal"]
    normal.font.name = FONT_LATIN
    normal.font.size = Pt(12.0)
    normal.font.color.rgb = RGB_BLACK
    n_rPr = normal.element.get_or_add_rPr()
    n_rFonts = n_rPr.find(qn("w:rFonts"))
    if n_rFonts is None:
        n_rFonts = OxmlElement("w:rFonts")
        n_rPr.insert(0, n_rFonts)
    n_rFonts.set(qn("w:ascii"), FONT_LATIN)
    n_rFonts.set(qn("w:hAnsi"), FONT_LATIN)
    n_rFonts.set(qn("w:eastAsia"), FONT_BODY)
    n_rFonts.set(qn("w:cs"), FONT_LATIN)

    build_cover_section(doc)
    build_front_matter_section(doc)
    build_body_section(doc)

    # Systemic guard: Row 0 (header) of EVERY multi-row table binds to Row 1
    for tbl in doc.tables:
        if len(tbl.rows) >= 2:
            for cell in tbl.rows[0].cells:
                for p in cell.paragraphs:
                    p.paragraph_format.keep_with_next = True

    OUT_DOCX.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(OUT_DOCX))

    # Apply academic-docx-formatter typography_patcher if installed
    patcher_dir = Path(r"C:\Users\32583\.gemini\config\skills\academic-docx-formatter\scripts")
    if (patcher_dir / "typography_patcher.py").exists():
        sys.path.insert(0, str(patcher_dir))
        from typography_patcher import patch_docx_typography  # type: ignore
        patch_docx_typography(str(OUT_DOCX))
    print(f"[OK] Saved DOCX (academic-docx-formatter): {OUT_DOCX}")

    export_pdf_via_word_com(OUT_DOCX, OUT_PDF)
    print(f"[OK] Exported PDF (TOC & PAGEREF updated): {OUT_PDF}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
