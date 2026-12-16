#!/usr/bin/env python3
"""
Deterministic Gate 1 Audit Harness for SkyGuard Submission Documentation.

Validates:
1. DOCX XML & content integrity (tables tblHeader/cantSplit, keep_with_next bindings,
   raw Markdown leakage, zero-width chars in code/CLI, SPEC §1.2 blocklist,
   prose paragraph length/Lead-in Bold/chapter summary boxes, cover placeholders).
2. Rendered PDF geometric & visual checks via PyMuPDF + pdftoppm:
   - Page count in [20, 26]
   - Golden 3-page physical page lock (Page 1 Cover, Page 2 Executive Overview,
     Page 3 TOC, Page 4 Chapter 1 start)
   - Zero Word field errors
   - Zero mid-token ASCII/URL/file-path breaks across consecutive lines
   - Zero trailing single-character Chinese widows
   - Zero cross-page splits (figure/caption, table caption/top row, code header/body)
   - Full PNG rasterization via `pdftoppm -png -r 150` & non-blank verification

Usage:
    python scripts/audit_submission_doc.py
    python scripts/audit_submission_doc.py --png-dir tmp/png --out-json tmp/audit.json
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import docx
import pymupdf
from lxml import etree
from PIL import Image, ImageStat

# OpenXML namespaces
NS = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
}

W_NS = f"{{{NS['w']}}}"

ZERO_WIDTH_CHARS = ("\u200b", "\u200c", "\u200d", "\ufeff")

FIELD_ERROR_PATTERNS = [
    re.compile(r"Error!", re.IGNORECASE),
    re.compile(r"未定义书签"),
    re.compile(r"错误[！!]"),
    re.compile(r"Bookmark not defined", re.IGNORECASE),
    re.compile(r"Reference source not found", re.IGNORECASE),
]

# SPEC.md §1.2 Zero-Tolerance Blocklist
# Each entry: (rule_id, description, compiled_regex, negation_guarded)
BLOCKLIST_PATTERNS: list[tuple[str, str, re.Pattern[str], bool]] = [
    ("BLK_REALWORLD_HANKOU", "Forbidden benchmark name 'realworld_hankou'", re.compile(r"realworld_hankou", re.IGNORECASE), False),
    ("BLK_ST_SCENARIO", "Forbidden scenario ID ST-01..ST-05", re.compile(r"\bST-0[1-5]\b"), False),
    ("BLK_ALG_ID", "Forbidden algorithm ID ALG-1..ALG-5", re.compile(r"\bALG-[1-5]\b"), False),
    ("BLK_V74_DAMPED", "Forbidden identifier V74_STABILITY_DAMPED", re.compile(r"\bV74_STABILITY_DAMPED\b"), False),
    ("BLK_STATIC_SP", "Forbidden identifier STATIC_SHORTEST_PATH", re.compile(r"\bSTATIC_SHORTEST_PATH\b"), False),
    ("BLK_TIME_EXP", "Forbidden identifier TIME_EXPANDED_FLOW", re.compile(r"\bTIME_EXPANDED_FLOW\b"), False),
    ("BLK_DYN_REACTIVE", "Forbidden identifier DYNAMIC_REACTIVE", re.compile(r"\bDYNAMIC_REACTIVE\b"), False),
    ("BLK_15_ZONES", "Forbidden topology '15 物理区域'", re.compile(r"15\s*个?物理区域"), False),
    ("BLK_42_CORRIDORS", "Forbidden corridor count '42 条'", re.compile(r"(?<!\d)42\s*条(?:通道)?"), False),
    ("BLK_NUM_4697", "Forbidden number 46.97%", re.compile(r"46\.97\s*%"), False),
    ("BLK_NUM_6741", "Forbidden number 67.41%", re.compile(r"67\.41\s*%"), False),
    ("BLK_NUM_7885", "Forbidden number (-)78.85%", re.compile(r"-?78\.85\s*%"), False),
    ("BLK_NUM_1456", "Forbidden number 145.6", re.compile(r"(?<![\d.])145\.6(?![\d.])"), False),
    ("BLK_NUM_308", "Forbidden number 30.8", re.compile(r"(?<![\d.])30\.8(?![\d.])"), False),
    ("BLK_NUM_103153", "Forbidden number 103,153", re.compile(r"103,153"), False),
    ("BLK_NUM_33622", "Forbidden number 33,622", re.compile(r"33,622"), False),
    ("BLK_NUM_7867958", "Forbidden number 7,867,958", re.compile(r"7,867,958"), False),
    ("BLK_NUM_3966437", "Forbidden number 3,966,437", re.compile(r"3,966,437"), False),
    ("BLK_NUM_38758", "Forbidden number 38,758", re.compile(r"38,758"), False),
    ("BLK_NUM_184315", "Forbidden number 184,315", re.compile(r"184,315"), False),
    ("BLK_NUM_069", "Forbidden number +0.69%", re.compile(r"\+0\.69\s*%"), False),
    ("BLK_STADIUM_V1", "Forbidden old scenario ID stadium-evacuation-v1", re.compile(r"stadium-evacuation-v1", re.IGNORECASE), False),
    ("BLK_8_ZONES", "Forbidden old 8-zone topology ('8区'/'8区域', distinct from '6区'/'44区')", re.compile(r"(?<!\d)8\s*(?:个)?(?:物理)?区域|(?<!\d)8\s*区"), False),
    ("BLK_FIVE_LAYERS", "Forbidden architecture term '五层' (must use 4+1)", re.compile(r"五层(?:单向|解耦|架构)?"), False),
    # Scientific integrity redlines (guarded against explicit negation disclaimers)
    ("BLK_CLAIM_AGENTARTS_LIVE", "Forbidden claim of live AgentArts tenant/Trace", re.compile(r"(?:已完成|已接入|已实现)华为云\s*AgentArts\s*(?:实机|真实租户|云端\s*Trace)|已产生云端平台\s*Trace"), True),
    ("BLK_CLAIM_NPU_LIVE", "Forbidden claim of live Ascend NPU/CANN/.om deployment", re.compile(r"(?:已完成|已实现)昇腾\s*NPU\s*(?:实机|部署|性能实测)|已完成\s*CANN\s*/?\s*\.om\s*实机"), True),
    ("BLK_CLAIM_SURVEYED", "Forbidden claim of real total-station venue survey", re.compile(r"真实场馆全站仪测绘|已完成真实场馆(?:标定|测绘)"), True),
    ("BLK_CLAIM_CERTIFIED", "Forbidden claim of safety certification / live emergency command", re.compile(r"已通过(?:消防|公共安全)认证|可用于真实应急指挥"), True),
    ("BLK_CLAIM_COUNT_ACC", "Forbidden crowd-counting accuracy % claim", re.compile(r"人群计数准确率\s*(?:达到|为|约)?\s*\d+(?:\.\d+)?\s*%"), True),
    ("BLK_CLAIM_EVAC_TIME", "Forbidden real average evacuation time claim", re.compile(r"平均疏散时间\s*(?:为|约)?\s*\d+\s*分\s*\d+\s*秒"), True),
    ("BLK_CLAIM_REALTIME_SLA", "Forbidden real-time latency guarantee claim for emergency FSM", re.compile(r"紧急状态机具备实时系统时延保证"), True),
    ("BLK_CLAIM_FORECAST_ALERT", "Forbidden claim that forecast accuracy can trigger safety alert threshold", re.compile(r"预测精度可用于安全告警阈值"), True),
    ("BLK_CLAIM_FIRST_PRIZE", "Forbidden claim of guaranteed national first prize", re.compile(r"可获全国一等奖|必获全国一等奖"), True),
]

NEGATION_PREFIX_RE = re.compile(r"(?:绝不|严禁|不得|并非|禁止|不能|不具备|不可|尚未|未曾|不声称|禁止声称|严禁声称|未|非)[“\"'：:\s]{0,16}$")

CLI_LINE_RE = re.compile(r"^\s*(?:\$\s*)?(?:npm|cd|git|python|npx|powershell|curl|docker)\s+", re.IGNORECASE)


@dataclass
class Issue:
    gate: str
    severity: str  # "FAIL" | "WARN"
    location: str
    message: str
    snippet: str = ""


@dataclass
class AuditReport:
    docx_path: str
    pdf_path: str
    png_dir: str
    passed: bool
    hard_failures: int
    warnings: int
    metrics: dict[str, Any] = field(default_factory=dict)
    gate_results: dict[str, str] = field(default_factory=dict)
    issues: list[dict[str, Any]] = field(default_factory=list)


def _xml_bool_attr(el: etree._Element | None) -> bool | None:
    if el is None:
        return None
    val = el.get(f"{W_NS}val")
    if val is None:
        return True
    return val.lower() not in ("0", "false", "off")


def effective_keep_with_next(paragraph: docx.text.paragraph.Paragraph) -> bool:
    """Check effective keepNext on a paragraph (direct pPr or inherited style)."""
    pPr = paragraph._p.find(f"{W_NS}pPr")
    if pPr is not None:
        kn = pPr.find(f"{W_NS}keepNext")
        if kn is not None:
            return bool(_xml_bool_attr(kn))
    style = paragraph.style
    seen: set[str] = set()
    while style is not None and style.name not in seen:
        seen.add(style.name)
        val = style.paragraph_format.keep_with_next
        if val is not None:
            return bool(val)
        style = getattr(style, "base_style", None)
    return False


def is_run_bold(run: docx.text.run.Run) -> bool:
    if run.bold is True:
        return True
    if run.bold is False:
        return False
    rPr = run._r.find(f"{W_NS}rPr")
    if rPr is not None:
        b = rPr.find(f"{W_NS}b")
        if b is not None:
            return bool(_xml_bool_attr(b))
    return False


def is_code_paragraph(paragraph: docx.text.paragraph.Paragraph) -> bool:
    """Detect whether a DOCX paragraph is part of a code block."""
    style_name = (paragraph.style.name if paragraph.style else "").lower()
    if "code" in style_name or "listing" in style_name:
        return True
    runs = [r for r in paragraph.runs if r.text.strip()]
    if runs:
        mono_fonts = {"consolas", "courier new", "cascadia mono", "fira code", "jetbrains mono", "source code pro"}
        mono_runs = 0
        for r in runs:
            fname = (r.font.name or "").lower()
            if not fname:
                rPr = r._r.find(f"{W_NS}rPr")
                if rPr is not None:
                    rFonts = rPr.find(f"{W_NS}rFonts")
                    if rFonts is not None:
                        fname = (rFonts.get(f"{W_NS}ascii") or rFonts.get(f"{W_NS}cs") or "").lower()
            if fname in mono_fonts:
                mono_runs += 1
        if mono_runs == len(runs):
            return True
    return False


def has_paragraph_shading(paragraph: docx.text.paragraph.Paragraph) -> bool:
    pPr = paragraph._p.find(f"{W_NS}pPr")
    if pPr is None:
        return False
    return pPr.find(f"{W_NS}shd") is not None


def has_paragraph_left_border(paragraph: docx.text.paragraph.Paragraph) -> bool:
    pPr = paragraph._p.find(f"{W_NS}pPr")
    if pPr is None:
        return False
    pBdr = pPr.find(f"{W_NS}pBdr")
    if pBdr is None:
        return False
    return pBdr.find(f"{W_NS}left") is not None


def count_chinese_chars(text: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fff]", text))


def check_blocklist_in_text(
    text: str,
    location: str,
    issues: list[Issue],
    gate_name: str,
) -> None:
    if not text:
        return
    for rule_id, desc, pattern, neg_guarded in BLOCKLIST_PATTERNS:
        for m in pattern.finditer(text):
            start, end = m.span()
            if neg_guarded:
                prefix = text[max(0, start - 20) : start]
                if NEGATION_PREFIX_RE.search(prefix):
                    continue
            ctx = text[max(0, start - 20) : min(len(text), end + 20)].replace("\n", " ")
            issues.append(
                Issue(
                    gate=gate_name,
                    severity="FAIL",
                    location=location,
                    message=f"{rule_id}: {desc}",
                    snippet=ctx.strip(),
                )
            )


def check_raw_markdown(text: str, location: str, issues: list[Issue]) -> None:
    if not text or not text.strip():
        return
    if "**" in text:
        issues.append(
            Issue(
                gate="docx_markdown_leakage",
                severity="FAIL",
                location=location,
                message="Unparsed Markdown bold '**' found outside code block",
                snippet=text.strip()[:100],
            )
        )
    if "```" in text:
        issues.append(
            Issue(
                gate="docx_markdown_leakage",
                severity="FAIL",
                location=location,
                message="Unparsed Markdown code fence '```' found",
                snippet=text.strip()[:100],
            )
        )
    if "`" in text:
        issues.append(
            Issue(
                gate="docx_markdown_leakage",
                severity="FAIL",
                location=location,
                message="Unparsed inline backtick '`' found outside code block",
                snippet=text.strip()[:100],
            )
        )
    for line in text.splitlines():
        if re.match(r"^\s*#{1,6}\s+\S", line):
            issues.append(
                Issue(
                    gate="docx_markdown_leakage",
                    severity="FAIL",
                    location=location,
                    message="Unparsed Markdown heading '#' found outside code block",
                    snippet=line.strip()[:100],
                )
            )


def extract_docx_table_cell_texts(tbl_el: etree._Element) -> list[list[str]]:
    rows_out: list[list[str]] = []
    for tr in tbl_el.findall(f"{W_NS}tr"):
        row_cells: list[str] = []
        for tc in tr.findall(f"{W_NS}tc"):
            p_texts = []
            for p in tc.findall(f"{W_NS}p"):
                t_parts = [t.text or "" for t in p.xpath(".//w:t")]
                p_texts.append("".join(t_parts))
            row_cells.append("\n".join(p_texts))
        rows_out.append(row_cells)
    return rows_out


def audit_docx(docx_path: Path, max_body_chars: int) -> tuple[list[Issue], dict[str, Any], dict[str, Any]]:
    issues: list[Issue] = []
    doc = docx.Document(str(docx_path))

    # Build lookup from XML element to python-docx Paragraph
    para_map = {p._p: p for p in doc.paragraphs}

    # Walk body elements in exact document order
    body = doc.element.body
    body_children = list(body)

    # Track sections: Section 1 (Cover) ends at the first paragraph containing <w:sectPr>
    section_idx = 1
    in_chapter_7_2 = False
    chapters: list[dict[str, Any]] = []
    current_chapter: dict[str, Any] | None = None

    # Metadata extracted to assist PDF cross-page checks
    fig_captions: list[str] = []
    table_captions: list[dict[str, Any]] = []
    code_blocks_meta: list[dict[str, Any]] = []
    multi_row_tables_meta: list[dict[str, Any]] = []

    # Counters / metrics
    total_tables = 0
    tables_missing_tblHeader = 0
    rows_missing_cantSplit = 0
    image_para_count = 0
    image_missing_keepNext = 0
    table_caption_count = 0
    table_caption_missing_keepNext = 0
    code_para_runs: list[tuple[int, docx.text.paragraph.Paragraph]] = []
    body_prose_count = 0
    body_prose_over_limit = 0
    body_prose_with_lead_bold = 0
    cover_placeholder_count = 0
    cover_empty_label_fields = 0

    def flush_code_run(
        run_list: list[tuple[int, docx.text.paragraph.Paragraph]],
        header_info: tuple[int, docx.text.paragraph.Paragraph] | None = None,
        judge_note_para: tuple[int, docx.text.paragraph.Paragraph] | None = None,
    ) -> None:
        if not run_list and header_info is None:
            return
        # Validate header + non-final code lines have keep_with_next
        all_lines = ([header_info] if header_info else []) + run_list
        if len(all_lines) >= 2:
            for idx_pos, (p_idx, p_obj) in enumerate(all_lines[:-1]):
                if not effective_keep_with_next(p_obj):
                    issues.append(
                        Issue(
                            gate="docx_keep_with_next",
                            severity="FAIL",
                            location=f"DOCX Para[{p_idx}]",
                            message="Code block header or non-final code line missing keep_with_next=True",
                            snippet=p_obj.text.strip()[:80],
                        )
                    )
        # If immediately followed by a '评委批注' paragraph, the final code line must also bind with keep_with_next=True
        if judge_note_para is not None and run_list:
            last_idx, last_p = run_list[-1]
            if not effective_keep_with_next(last_p):
                issues.append(
                    Issue(
                        gate="docx_keep_with_next",
                        severity="FAIL",
                        location=f"DOCX Para[{last_idx}]",
                        message="Final code line before '评委批注' missing keep_with_next=True",
                        snippet=f"{last_p.text.strip()[:40]} -> {judge_note_para[1].text.strip()[:40]}",
                    )
                )
        # Check zero-width chars and code line count
        code_texts = [p_obj.text for _, p_obj in run_list]
        for p_idx, p_obj in all_lines:
            for zw in ZERO_WIDTH_CHARS:
                if zw in p_obj.text:
                    issues.append(
                        Issue(
                            gate="docx_zero_width_in_code",
                            severity="FAIL",
                            location=f"DOCX Para[{p_idx}]",
                            message=f"Zero-width char {repr(zw)} found inside code block",
                            snippet=p_obj.text.strip()[:80],
                        )
                    )
        if header_info is not None and code_texts:
            nonempty_lines = [ln.strip() for ln in code_texts if ln.strip()]
            first_code_line = nonempty_lines[0] if nonempty_lines else ""
            last_nontrivial = next((ln for ln in reversed(nonempty_lines) if len(ln) >= 8), first_code_line)
            code_blocks_meta.append(
                {
                    "header": header_info[1].text.strip(),
                    "first_line": first_code_line,
                    "last_line": last_nontrivial,
                    "line_count": len(nonempty_lines),
                    "judge_note": judge_note_para[1].text.strip() if judge_note_para is not None else "",
                }
            )
            if len(nonempty_lines) > 15 and "代码清单" in header_info[1].text:
                # Warn if code block > 15 lines (SPEC §3.2) except CLI blocks if any
                issues.append(
                    Issue(
                        gate="docx_code_length",
                        severity="WARN",
                        location=f"DOCX Para[{header_info[0]}]",
                        message=f"Code block exceeds 15 lines ({len(code_texts)} lines)",
                        snippet=header_info[1].text.strip()[:80],
                    )
                )

    pending_code_header: tuple[int, docx.text.paragraph.Paragraph] | None = None

    p_counter = -1
    t_counter = -1

    for elem_idx, elem in enumerate(body_children):
        tag = elem.tag.split("}")[-1]

        if tag == "p":
            p_counter += 1
            p = para_map.get(elem)
            if p is None:
                continue
            txt = p.text
            stripped = txt.strip()
            style_name = p.style.name if p.style else ""

            # Track chapters (Heading 1 matching 第 X 章)
            if style_name == "Heading 1" or re.match(r"^第\s*[1-9]\d*\s*章", stripped):
                if re.match(r"^第\s*[1-9]\d*\s*章", stripped) and "toc" not in style_name.lower():
                    current_chapter = {
                        "title": stripped,
                        "has_summary_box": False,
                        "para_idx": p_counter,
                    }
                    chapters.append(current_chapter)

            if re.match(r"^7\.2\b", stripped):
                in_chapter_7_2 = True
            elif re.match(r"^7\.3\b|^第\s*8\s*章", stripped) or (style_name == "Heading 1" and "第 7 章" not in stripped and "第7章" not in stripped and in_chapter_7_2):
                in_chapter_7_2 = False

            # Track Section 1 Cover placeholders
            if section_idx == 1:
                cover_placeholder_count += len(re.findall(r"\[待填写：", txt))

            # Check chapter summary box
            if current_chapter is not None and ("本章核心导读" in stripped):
                current_chapter["has_summary_box"] = True

            # Check blocklist on paragraph
            check_blocklist_in_text(txt, f"DOCX Para[{p_counter}]", issues, "blocklist_docx")

            # Check image paragraphs (<a:blip>)
            blips = elem.xpath(".//a:blip")
            if blips:
                image_para_count += 1
                if not effective_keep_with_next(p):
                    image_missing_keepNext += 1
                    issues.append(
                        Issue(
                            gate="docx_keep_with_next",
                            severity="FAIL",
                            location=f"DOCX Para[{p_counter}]",
                            message="Image paragraph (<a:blip>) missing keep_with_next=True",
                            snippet=f"next={body_children[elem_idx+1].xpath('string()').strip()[:50] if elem_idx+1 < len(body_children) else ''}",
                        )
                    )

            # Check figure captions
            if re.match(r"^图\s*\d+-\d+(?:\s|：|:)", stripped) and len(stripped) < 120 and not stripped.endswith("。"):
                fig_captions.append(stripped)

            # Check table captions
            is_table_cap = False
            if re.match(r"^表\s*\d+-\d+(?:\s|：|:)", stripped) and len(stripped) < 120 and not stripped.endswith("。"):
                # Confirm next non-empty body element is a table, or it is explicitly a caption
                next_tag = None
                for ne in body_children[elem_idx + 1 : elem_idx + 4]:
                    nt = ne.tag.split("}")[-1]
                    if nt == "tbl":
                        next_tag = "tbl"
                        break
                    if nt == "p" and ne.xpath("string()").strip():
                        break
                if next_tag == "tbl" or not re.search(r"汇总了|展示了|列出了|如下表|可见", stripped):
                    is_table_cap = True
                    table_caption_count += 1
                    if not effective_keep_with_next(p):
                        table_caption_missing_keepNext += 1
                        issues.append(
                            Issue(
                                gate="docx_keep_with_next",
                                severity="FAIL",
                                location=f"DOCX Para[{p_counter}]",
                                message="Table caption missing keep_with_next=True",
                                snippet=stripped[:80],
                            )
                        )
                    # Find first two rows (header + first data row) of following table if present
                    first_row_cells: list[str] = []
                    second_row_cells: list[str] = []
                    for ne in body_children[elem_idx + 1 : elem_idx + 4]:
                        if ne.tag.split("}")[-1] == "tbl":
                            rows = extract_docx_table_cell_texts(ne)
                            if rows:
                                first_row_cells = [c.strip() for c in rows[0] if c.strip()]
                            if len(rows) >= 2:
                                second_row_cells = [c.strip() for c in rows[1] if c.strip()]
                            break
                    table_captions.append(
                        {
                            "caption": stripped,
                            "row0_cells": first_row_cells,
                            "row1_cells": second_row_cells,
                        }
                    )

            # Check code block headers & code lines
            is_code_hdr = bool(re.match(r"^代码清单\s*\d+-\d+", stripped))
            is_code_ln = is_code_paragraph(p)

            if is_code_hdr:
                if code_para_runs:
                    flush_code_run(code_para_runs, pending_code_header)
                    code_para_runs = []
                pending_code_header = (p_counter, p)
                # Check if next element is a table-based code block
                next_nonempty = None
                for ne in body_children[elem_idx + 1 : elem_idx + 3]:
                    if ne.tag.split("}")[-1] == "tbl":
                        next_nonempty = ne
                        break
                    if ne.tag.split("}")[-1] == "p" and ne.xpath("string()").strip():
                        break
                if next_nonempty is not None:
                    if not effective_keep_with_next(p):
                        issues.append(
                            Issue(
                                gate="docx_keep_with_next",
                                severity="FAIL",
                                location=f"DOCX Para[{p_counter}]",
                                message="Code header before code table missing keep_with_next=True",
                                snippet=stripped[:80],
                            )
                        )
                    rows = extract_docx_table_cell_texts(next_nonempty)
                    flat = "\n".join(c for r in rows for c in r).strip()
                    nonempty_lines = [ln.strip() for ln in flat.splitlines() if ln.strip()]
                    first_line = nonempty_lines[0] if nonempty_lines else ""
                    last_nontrivial = next((ln for ln in reversed(nonempty_lines) if len(ln) >= 8), first_line)
                    code_blocks_meta.append(
                        {
                            "header": stripped,
                            "first_line": first_line,
                            "last_line": last_nontrivial,
                            "line_count": len(nonempty_lines),
                        }
                    )
                    pending_code_header = None
            elif is_code_ln:
                code_para_runs.append((p_counter, p))
            else:
                if code_para_runs:
                    jn_para = (p_counter, p) if stripped.startswith("评委批注") else None
                    # If blank spacer paragraph sits between code block and 评委批注, peek ahead
                    if jn_para is None and not stripped:
                        for ne in body_children[elem_idx + 1 : elem_idx + 3]:
                            if ne.tag.split("}")[-1] == "p":
                                ne_txt = ne.xpath("string()").strip()
                                if ne_txt:
                                    if ne_txt.startswith("评委批注") and ne in para_map:
                                        jn_para = (p_counter + 1, para_map[ne])
                                    break
                            elif ne.tag.split("}")[-1] == "tbl":
                                break
                    flush_code_run(code_para_runs, pending_code_header, jn_para)
                    code_para_runs = []
                    pending_code_header = None
                elif pending_code_header is not None and stripped:
                    # Header followed by non-code paragraph (unexpected, reset)
                    pending_code_header = None

            # Check raw Markdown leakage outside code blocks
            if not is_code_ln and not is_code_hdr:
                check_raw_markdown(txt, f"DOCX Para[{p_counter}]", issues)

            # Check zero-width chars in CLI commands (Section 7.2 or any CLI line)
            if (in_chapter_7_2 and stripped) or any(CLI_LINE_RE.match(ln) for ln in txt.splitlines()):
                for zw in ZERO_WIDTH_CHARS:
                    if zw in txt:
                        issues.append(
                            Issue(
                                gate="docx_zero_width_in_cli",
                                severity="FAIL",
                                location=f"DOCX Para[{p_counter}]",
                                message=f"Zero-width char {repr(zw)} found in CLI command / Chapter 7.2",
                                snippet=stripped[:80],
                            )
                        )

            # Check body prose paragraph length & Lead-in Bold (only in Section 3 after Chapter 1 starts)
            if (
                section_idx >= 3
                and current_chapter is not None
                and stripped
                and style_name not in ("Heading 1", "Heading 2", "Heading 3", "toc 1", "toc 2", "toc 3")
                and not is_code_ln
                and not is_code_hdr
                and not is_table_cap
                and not blips
                and not re.match(r"^图\s*\d+-\d+", stripped)
                and not re.match(r"^第\s*[1-9]\d*\s*章", stripped)
                and not re.match(r"^\d+\.\d+\s+", stripped)
                and not has_paragraph_shading(p)
                and not has_paragraph_left_border(p)
                and not stripped.startswith(("《本章核心导读》", "【本节承接】", "【全篇收束】", "评委批注", "注：", "注:", "["))
            ):
                body_prose_count += 1
                zh_len = count_chinese_chars(stripped)
                if zh_len > max_body_chars:
                    body_prose_over_limit += 1
                    issues.append(
                        Issue(
                            gate="docx_prose_length",
                            severity="WARN",
                            location=f"DOCX Para[{p_counter}]",
                            message=f"Body prose paragraph has {zh_len} Chinese chars (> {max_body_chars})",
                            snippet=stripped[:80],
                        )
                    )
                non_empty_runs = [r for r in p.runs if r.text.strip()]
                if non_empty_runs and is_run_bold(non_empty_runs[0]):
                    body_prose_with_lead_bold += 1
                else:
                    issues.append(
                        Issue(
                            gate="docx_lead_in_bold",
                            severity="WARN",
                            location=f"DOCX Para[{p_counter}]",
                            message="Body prose paragraph missing Lead-in Bold on first phrase",
                            snippet=stripped[:80],
                        )
                    )

            # Advance section counter if this paragraph ends a Word section
            pPr = elem.find(f"{W_NS}pPr")
            if pPr is not None and pPr.find(f"{W_NS}sectPr") is not None:
                section_idx += 1

        elif tag == "tbl":
            t_counter += 1
            total_tables += 1
            if code_para_runs:
                flush_code_run(code_para_runs, pending_code_header)
                code_para_runs = []
                pending_code_header = None

            trs = elem.findall(f"{W_NS}tr")
            if trs:
                # Row 0 must have <w:tblHeader/>
                tr0_pr = trs[0].find(f"{W_NS}trPr")
                has_tbl_hdr = False
                if tr0_pr is not None:
                    th = tr0_pr.find(f"{W_NS}tblHeader")
                    if th is not None and _xml_bool_attr(th) is not False:
                        has_tbl_hdr = True
                if not has_tbl_hdr:
                    tables_missing_tblHeader += 1
                    issues.append(
                        Issue(
                            gate="docx_table_headers_and_splits",
                            severity="FAIL",
                            location=f"DOCX Table[{t_counter}]",
                            message="Table row 0 missing <w:tblHeader/>",
                            snippet=" | ".join(extract_docx_table_cell_texts(elem)[0])[:80],
                        )
                    )

                for r_idx, tr in enumerate(trs):
                    tr_pr = tr.find(f"{W_NS}trPr")
                    has_cant_split = False
                    if tr_pr is not None:
                        cs = tr_pr.find(f"{W_NS}cantSplit")
                        if cs is not None and _xml_bool_attr(cs) is not False:
                            has_cant_split = True
                    if not has_cant_split:
                        rows_missing_cantSplit += 1
                        issues.append(
                            Issue(
                                gate="docx_table_headers_and_splits",
                                severity="FAIL",
                                location=f"DOCX Table[{t_counter}] Row[{r_idx}]",
                                message="Table row missing <w:cantSplit/>",
                            )
                        )

            cell_rows = extract_docx_table_cell_texts(elem)
            flat_tbl_text = "\n".join(c for r in cell_rows for c in r)

            # Check ALL multi-row tables (len(trs) >= 2): Row 0 paragraphs must have keep_with_next=True
            # so header row never orphans at page bottom separated from Row 1.
            if len(trs) >= 2 and cell_rows:
                row0_cells_clean = [c.strip() for c in cell_rows[0] if c.strip()]
                row1_cells_clean = [c.strip() for c in cell_rows[1] if c.strip()]
                if row0_cells_clean and row1_cells_clean:
                    for r0_p in trs[0].xpath(".//w:p"):
                        r0_p_txt = "".join(t.text or "" for t in r0_p.xpath(".//w:t")).strip()
                        if not r0_p_txt:
                            continue
                        pPr_r0 = r0_p.find(f"{W_NS}pPr")
                        kn_r0 = pPr_r0.find(f"{W_NS}keepNext") if pPr_r0 is not None else None
                        if kn_r0 is None or _xml_bool_attr(kn_r0) is False:
                            issues.append(
                                Issue(
                                    gate="docx_keep_with_next",
                                    severity="FAIL",
                                    location=f"DOCX Table[{t_counter}] Row[0]",
                                    message="Multi-row table Row 0 paragraph missing keep_with_next=True (risks orphaned header)",
                                    snippet=r0_p_txt[:80],
                                )
                            )
                    multi_row_tables_meta.append(
                        {
                            "table_idx": t_counter,
                            "row_count": len(trs),
                            "row0_cells": row0_cells_clean,
                            "row1_cells": row1_cells_clean,
                        }
                    )

            # Check cover placeholders & blank cover fields
            if section_idx == 1:
                cover_placeholder_count += len(re.findall(r"\[待填写：", flat_tbl_text))
                for r_idx, row in enumerate(cell_rows):
                    for c_idx in range(0, len(row) - 1, 2):
                        lbl = row[c_idx].strip()
                        val = row[c_idx + 1].strip()
                        if lbl and not val:
                            cover_empty_label_fields += 1
                            issues.append(
                                Issue(
                                    gate="docx_cover_placeholders",
                                    severity="FAIL",
                                    location=f"DOCX Cover Table[{t_counter}] Row[{r_idx}]",
                                    message=f"Silent blank value field for cover label '{lbl}'",
                                )
                            )

            # Check chapter summary box inside callout table
            if current_chapter is not None and "本章核心导读" in flat_tbl_text:
                current_chapter["has_summary_box"] = True

            # Check if this table is a 2x1 (or N-row) code listing table
            is_code_tbl = False
            if cell_rows and len(cell_rows[0]) == 1 and re.match(r"^代码清单\s*\d+-\d+", cell_rows[0][0].strip()):
                is_code_tbl = True
                code_body = "\n".join(cell_rows[1]) if len(cell_rows) > 1 else ""
                nonempty_lines = [ln.strip() for ln in code_body.splitlines() if ln.strip()]
                first_line = nonempty_lines[0] if nonempty_lines else ""
                last_nontrivial = next((ln for ln in reversed(nonempty_lines) if len(ln) >= 8), first_line)
                code_blocks_meta.append(
                    {
                        "header": cell_rows[0][0].strip(),
                        "first_line": first_line,
                        "last_line": last_nontrivial,
                        "line_count": len(nonempty_lines),
                    }
                )
                for zw in ZERO_WIDTH_CHARS:
                    if zw in flat_tbl_text:
                        issues.append(
                            Issue(
                                gate="docx_zero_width_in_code",
                                severity="FAIL",
                                location=f"DOCX Table[{t_counter}]",
                                message=f"Zero-width char {repr(zw)} found inside code table",
                                snippet=cell_rows[0][0].strip()[:80],
                            )
                        )
            else:
                # Also check if any cell is a CLI block or monospace code cell
                for r_idx, row in enumerate(cell_rows):
                    for c_idx, cell_txt in enumerate(row):
                        if (in_chapter_7_2 and cell_txt.strip()) or any(CLI_LINE_RE.match(ln) for ln in cell_txt.splitlines()):
                            for zw in ZERO_WIDTH_CHARS:
                                if zw in cell_txt:
                                    issues.append(
                                        Issue(
                                            gate="docx_zero_width_in_cli",
                                            severity="FAIL",
                                            location=f"DOCX Table[{t_counter}] R{r_idx}C{c_idx}",
                                            message=f"Zero-width char {repr(zw)} found in CLI command table cell",
                                            snippet=cell_txt.strip()[:80],
                                        )
                                    )

            # Check images inside table cells (<a:blip>)
            for tc_p in elem.xpath(".//w:tc//w:p"):
                if tc_p.xpath(".//a:blip"):
                    image_para_count += 1
                    pPr_tc = tc_p.find(f"{W_NS}pPr")
                    kn_tc = pPr_tc.find(f"{W_NS}keepNext") if pPr_tc is not None else None
                    if kn_tc is None or _xml_bool_attr(kn_tc) is False:
                        image_missing_keepNext += 1
                        issues.append(
                            Issue(
                                gate="docx_keep_with_next",
                                severity="FAIL",
                                location=f"DOCX Table[{t_counter}] image para",
                                message="Image paragraph inside table (<a:blip>) missing keep_with_next=True",
                            )
                        )

            # Check blocklist & raw Markdown in table cells
            for r_idx, row in enumerate(cell_rows):
                for c_idx, cell_txt in enumerate(row):
                    loc = f"DOCX Table[{t_counter}] R{r_idx}C{c_idx}"
                    check_blocklist_in_text(cell_txt, loc, issues, "blocklist_docx")
                    if not is_code_tbl:
                        check_raw_markdown(cell_txt, loc, issues)

    if code_para_runs:
        flush_code_run(code_para_runs, pending_code_header)

    # Check Headers & Footers across all sections
    for s_idx, sec in enumerate(doc.sections):
        hf_list = [
            ("header", sec.header),
            ("first_page_header", sec.first_page_header),
            ("even_page_header", sec.even_page_header),
            ("footer", sec.footer),
            ("first_page_footer", sec.first_page_footer),
            ("even_page_footer", sec.even_page_footer),
        ]
        for hf_name, hf in hf_list:
            if hf is None:
                continue
            hf_text = "\n".join(p.text for p in hf.paragraphs)
            for t in hf.tables:
                hf_text += "\n" + "\n".join(c.text for r in t.rows for c in r.cells)
            if hf_text.strip():
                loc = f"DOCX Section[{s_idx+1}] {hf_name}"
                check_blocklist_in_text(hf_text, loc, issues, "blocklist_docx")
                check_raw_markdown(hf_text, loc, issues)

    # Verify cover placeholders exist
    if cover_placeholder_count == 0:
        issues.append(
            Issue(
                gate="docx_cover_placeholders",
                severity="FAIL",
                location="DOCX Section[1] Cover",
                message="No '[待填写：' placeholders found on Cover page",
            )
        )

    # Verify 《本章核心导读》 per chapter
    chapters_missing_summary = [c["title"] for c in chapters if not c["has_summary_box"]]
    for ch_title in chapters_missing_summary:
        issues.append(
            Issue(
                gate="docx_chapter_summary_box",
                severity="FAIL",
                location=f"DOCX Chapter '{ch_title}'",
                message="Chapter missing '《本章核心导读》' summary box",
            )
        )
    if not chapters:
        issues.append(
            Issue(
                gate="docx_chapter_summary_box",
                severity="FAIL",
                location="DOCX Body",
                message="No chapters ('第 X 章') detected in DOCX",
            )
        )

    metrics = {
        "docx_paragraphs": len(doc.paragraphs),
        "docx_tables": total_tables,
        "docx_sections": len(doc.sections),
        "tables_missing_tblHeader": tables_missing_tblHeader,
        "rows_missing_cantSplit": rows_missing_cantSplit,
        "image_paragraphs": image_para_count,
        "image_missing_keep_with_next": image_missing_keepNext,
        "table_captions": table_caption_count,
        "table_caption_missing_keep_with_next": table_caption_missing_keepNext,
        "cover_placeholders": cover_placeholder_count,
        "cover_empty_label_fields": cover_empty_label_fields,
        "chapters_detected": len(chapters),
        "chapters_missing_summary_box": len(chapters_missing_summary),
        "body_prose_paragraphs": body_prose_count,
        "body_prose_over_max_chars": body_prose_over_limit,
        "body_prose_with_lead_in_bold": body_prose_with_lead_bold,
        "lead_in_bold_ratio": round(body_prose_with_lead_bold / body_prose_count, 4) if body_prose_count else 0.0,
    }

    meta = {
        "fig_captions": fig_captions,
        "table_captions": table_captions,
        "code_blocks": code_blocks_meta,
        "multi_row_tables": multi_row_tables_meta,
    }
    return issues, metrics, meta


def _columns_aligned(b1: tuple[float, float, float, float], b2: tuple[float, float, float, float]) -> bool:
    """True if two PDF line bounding boxes belong to the same vertical text flow/column."""
    dy = b2[1] - b1[1]
    line_h = max(8.0, b1[3] - b1[1])
    max_dy = min(24.0, 1.65 * line_h)
    if not (3.0 < dy <= max_dy):
        return False
    # Same left margin (allowing ~28pt first-line indent) and any positive horizontal overlap
    # (critical so 1-char continuation lines like 's' at ~4-6pt width are not skipped)
    overlap = min(b1[2], b2[2]) - max(b1[0], b2[0])
    return abs(b2[0] - b1[0]) < 42.0 and overlap > 0.0


def audit_pdf(
    pdf_path: Path,
    docx_meta: dict[str, Any],
    min_pages: int = 20,
    max_pages: int = 26,
) -> tuple[list[Issue], dict[str, Any]]:
    issues: list[Issue] = []
    pdf = pymupdf.open(str(pdf_path))
    page_count = len(pdf)

    # 1. Total page count gate
    if not (min_pages <= page_count <= max_pages):
        issues.append(
            Issue(
                gate="pdf_page_count",
                severity="FAIL",
                location="PDF Document",
                message=f"PDF page count {page_count} outside allowed range [{min_pages}, {max_pages}]",
            )
        )

    # 2. Golden 3-page physical page lock + Ch 1 on Page 4
    def page_txt(idx: int) -> str:
        return pdf[idx].get_text("text") if 0 <= idx < page_count else ""

    p1 = page_txt(0)
    if "SkyGuard" not in p1 or "[待填写：" not in p1:
        issues.append(
            Issue(
                gate="pdf_golden_3pages",
                severity="FAIL",
                location="PDF Page 1",
                message="Page 1 missing Cover title 'SkyGuard' or '[待填写：' placeholder",
                snippet=p1.strip()[:120].replace("\n", " "),
            )
        )

    p2 = page_txt(1)
    p2_has_exec = ("Executive" in p2) or ("执行总览" in p2) or ("执行摘要" in p2)
    p2_has_nav = "赛题二评委速查导航表" in p2
    if not (p2_has_exec and p2_has_nav):
        issues.append(
            Issue(
                gate="pdf_golden_3pages",
                severity="FAIL",
                location="PDF Page 2",
                message="Page 2 missing Executive Overview ('Executive'/'执行总览') or '赛题二评委速查导航表'",
                snippet=p2.strip()[:120].replace("\n", " "),
            )
        )

    p3 = page_txt(2)
    p3_nospace = re.sub(r"\s+", "", p3)
    if "目录" not in p3_nospace:
        issues.append(
            Issue(
                gate="pdf_golden_3pages",
                severity="FAIL",
                location="PDF Page 3",
                message="Page 3 missing Table of Contents ('目 录' / '目录')",
                snippet=p3.strip()[:120].replace("\n", " "),
            )
        )

    p4 = page_txt(3)
    # Chapter 1 heading on Page 4 (not a TOC dotted line)
    p4_lines = [ln.strip() for ln in p4.splitlines() if ln.strip()]
    p4_has_ch1 = any(re.match(r"^第\s*1\s*章\b", ln) and "...." not in ln and "…" not in ln for ln in p4_lines)
    if not p4_has_ch1:
        issues.append(
            Issue(
                gate="pdf_golden_3pages",
                severity="FAIL",
                location="PDF Page 4",
                message="Page 4 does not start Chapter 1 ('第 1 章' heading without TOC dots)",
                snippet=" | ".join(p4_lines[:4])[:120],
            )
        )

    # Per-page scans
    mid_token_splits = 0
    chinese_widows = 0
    field_errors = 0
    cross_page_splits = 0

    # Prepare normalized caption/header matchers from DOCX
    fig_caps = [re.sub(r"\s+", " ", c).strip() for c in docx_meta.get("fig_captions", [])]
    tbl_caps = docx_meta.get("table_captions", [])
    code_metas = docx_meta.get("code_blocks", [])
    multi_row_tables = docx_meta.get("multi_row_tables", [])

    pages_lines: list[list[tuple[tuple[float, float, float, float], str]]] = []
    pages_image_bboxes: list[list[tuple[float, float, float, float]]] = []
    pages_full_text: list[str] = []

    for pi in range(page_count):
        page = pdf[pi]
        p_height = page.rect.height
        txt = page.get_text("text")
        pages_full_text.append(txt)

        # 3. Word field errors
        for pat in FIELD_ERROR_PATTERNS:
            for m in pat.finditer(txt):
                field_errors += 1
                s, e = m.span()
                issues.append(
                    Issue(
                        gate="pdf_field_errors",
                        severity="FAIL",
                        location=f"PDF Page {pi+1}",
                        message=f"Word field error pattern '{pat.pattern}' detected",
                        snippet=txt[max(0, s - 20) : min(len(txt), e + 20)].replace("\n", " "),
                    )
                )

        # 4. Blocklist on PDF text
        check_blocklist_in_text(txt, f"PDF Page {pi+1}", issues, "blocklist_pdf")

        # Extract lines and images
        d = page.get_text("dict")
        lines: list[tuple[tuple[float, float, float, float], str]] = []
        img_boxes: list[tuple[float, float, float, float]] = []

        for b in d["blocks"]:
            if b["type"] == 1:
                img_boxes.append(tuple(b["bbox"]))
            elif b["type"] == 0:
                for ln in b["lines"]:
                    # Split merged multi-column table lines when non-whitespace spans have >= 8pt gap
                    spans = ln["spans"]
                    if not spans:
                        continue
                    groups: list[list[dict[str, Any]]] = [[spans[0]]]
                    last_nonws_x1 = spans[0]["bbox"][2] if spans[0]["text"].strip() else None
                    for sp in spans[1:]:
                        sp_txt = sp["text"]
                        if sp_txt.strip() and last_nonws_x1 is not None and (sp["bbox"][0] - last_nonws_x1) >= 8.0:
                            while groups[-1] and not groups[-1][-1]["text"].strip():
                                groups[-1].pop()
                            groups.append([sp])
                            last_nonws_x1 = sp["bbox"][2]
                        else:
                            groups[-1].append(sp)
                            if sp_txt.strip():
                                last_nonws_x1 = sp["bbox"][2]
                    for grp in groups:
                        # Drop leading/trailing pure whitespace separator spans between groups
                        while grp and not grp[0]["text"].strip() and len(groups) > 1:
                            grp = grp[1:]
                        if not grp:
                            continue
                        raw = "".join(sp["text"] for sp in grp)
                        x0 = min(sp["bbox"][0] for sp in grp)
                        y0 = min(sp["bbox"][1] for sp in grp)
                        x1 = max(sp["bbox"][2] for sp in grp)
                        y1 = max(sp["bbox"][3] for sp in grp)
                        bbox = (x0, y0, x1, y1)
                        if bbox[3] < 58.0 or bbox[1] > p_height - 52.0:
                            continue
                        lines.append((bbox, raw))

        # Also include get_image_info() bboxes (handles XObject images missed by dict blocks)
        for info in page.get_image_info(xrefs=False):
            ib = tuple(info["bbox"])
            if ib not in img_boxes:
                img_boxes.append(ib)

        pages_lines.append(lines)
        pages_image_bboxes.append(img_boxes)

        # 5. Mid-token ASCII/URL/file-path breaks across consecutive lines
        for i in range(len(lines)):
            b1, raw1 = lines[i]
            if not raw1.strip():
                continue
            # Find closest subsequent line in the same vertical column (smallest positive dy)
            best_j = None
            best_dy = 1e9
            for j in range(len(lines)):
                if j == i:
                    continue
                b2, raw2 = lines[j]
                if not raw2.strip():
                    continue
                if _columns_aligned(b1, b2):
                    dy = b2[1] - b1[1]
                    if dy < best_dy:
                        best_dy = dy
                        best_j = j
            if best_j is None:
                continue

            b2, raw2 = lines[best_j]
            # Strip trailing \u200b only if any, but preserve trailing ASCII space!
            s1_keep_space = raw1.rstrip("\r\n")
            s2_keep_space = raw2.lstrip("\r\n")
            # If line 1 ends with explicit space, Word wrapped at a space -> NOT a mid-token break
            if s1_keep_space.endswith((" ", "\t")) or s2_keep_space.startswith((" ", "\t")):
                # Wait: in code blocks, line 2 might start with indentation spaces if it's a NEW statement,
                # so skipping when line 1 ends with space or line 2 starts with indentation is also safe.
                continue

            s1 = s1_keep_space.strip()
            s2 = s2_keep_space.strip()
            if not s1 or not s2:
                continue

            # Ignore TOC dot leaders
            if "...." in s1 or "……" in s1 or "...." in s2 or "……" in s2:
                continue

            is_mid_split = False
            # Case A: [A-Za-z0-9_] | [A-Za-z0-9_] without space (e.g. ascen|d, observ|ation, runtime_|name, En|d)
            if re.search(r"[A-Za-z0-9_]$", s1) and re.match(r"^[A-Za-z0-9_]", s2):
                # Avoid flagging single-letter bullet/list items or pure CJK-adjacent tokens?
                # Both end and start are ASCII identifier chars with NO space between them -> true mid-token split!
                is_mid_split = True
            # Case B: identifier/filename ending with '.' followed by lowercase continuation (e.g. state-machine.|test.ts)
            elif re.search(r"[A-Za-z0-9_-]+\.$", s1) and re.match(r"^[a-z0-9_]+", s2):
                is_mid_split = True
            # Case C: identifier ending with [A-Za-z0-9_-] followed by '.ext' (e.g. reservations.test|.ts)
            elif re.search(r"[A-Za-z0-9_-]$", s1) and re.match(r"^\.[A-Za-z0-9_]+", s2):
                is_mid_split = True

            if is_mid_split:
                tok1 = re.search(r"([A-Za-z0-9_./:-]+)$", s1)
                tok2 = re.match(r"^([A-Za-z0-9_./:-]+)", s2)
                t1_str = tok1.group(1) if tok1 else s1[-20:]
                t2_str = tok2.group(1) if tok2 else s2[:20]
                mid_token_splits += 1
                issues.append(
                    Issue(
                        gate="pdf_mid_token_breaks",
                        severity="FAIL",
                        location=f"PDF Page {pi+1} y={b1[1]:.0f}->{b2[1]:.0f}",
                        message=f"Mid-token ASCII/path break: '{t1_str}' | '{t2_str}'",
                        snippet=f"{s1[-35:]}  ||  {s2[:35]}",
                    )
                )

        # 6. Trailing single-character Chinese widows
        for i, (bbox, raw) in enumerate(lines):
            s = raw.strip()
            if not re.match(r"^[\u4e00-\u9fff][。，、；：！？）》」】\.\,\;\:\!\?\)\]]*$", s):
                continue
            # Find closest preceding line in the same column (smallest positive dy)
            prev_line = None
            best_dy = 1e9
            for k in range(len(lines)):
                if k == i:
                    continue
                pb, praw = lines[k]
                if not praw.strip():
                    continue
                if _columns_aligned(pb, bbox):
                    dy = bbox[1] - pb[1]
                    if dy < best_dy:
                        best_dy = dy
                        prev_line = (pb, praw.strip())
            if prev_line is None:
                continue
            pb, ps = prev_line
            if len(ps) >= 8 and not ps.endswith(("。", "！", "？")):
                chinese_widows += 1
                issues.append(
                    Issue(
                        gate="pdf_chinese_widows",
                        severity="FAIL",
                        location=f"PDF Page {pi+1} y={bbox[1]:.0f}",
                        message=f"Trailing single-character Chinese widow: '{s}'",
                        snippet=f"...{ps[-25:]} -> {s}",
                    )
                )

    # 7. Cross-page split checks (Figure/Caption, Table Caption/Row0, Code Header/Body)
    # 7a. Figure captions: must sit on the same page as an image above it
    for pi, lines in enumerate(pages_lines):
        img_boxes = pages_image_bboxes[pi]
        # Also include large vector drawings (e.g. if SVG/vector diagram has >=10 drawing paths)
        has_vector_graphic = len(pdf[pi].get_drawings()) >= 15
        for bbox, raw in lines:
            norm = re.sub(r"\s+", " ", raw.strip())
            matched_fig = any(norm.startswith(fc[:16]) or fc.startswith(norm[:16]) for fc in fig_caps if len(norm) >= 8)
            if not matched_fig and re.match(r"^图\s*\d+-\d+\s+\S", norm) and not norm.endswith("。") and len(norm) < 100:
                # Fallback regex if not in fig_caps
                if not re.search(r"展示了|如下|所示|可见|对应", norm):
                    matched_fig = True
            if matched_fig:
                # Check if any image bbox is above this caption on the same page
                img_above = [ib for ib in img_boxes if ib[1] < bbox[1] and ib[3] <= bbox[3] + 15.0]
                if not img_above and not has_vector_graphic:
                    cross_page_splits += 1
                    issues.append(
                        Issue(
                            gate="pdf_cross_page_splits",
                            severity="FAIL",
                            location=f"PDF Page {pi+1}",
                            message="Figure caption has no preceding image on the same PDF page",
                            snippet=norm[:80],
                        )
                    )

    # 7b. Table captions: must sit on the same page as Row 0 AND Row 1 (first data row) of that table
    for t_meta in tbl_caps:
        cap = re.sub(r"\s+", " ", t_meta["caption"]).strip()
        row0_cells = t_meta["row0_cells"]
        row1_cells = t_meta.get("row1_cells", [])
        if not row0_cells:
            continue
        anchor_r0 = re.sub(r"\s+", "", row0_cells[0])
        anchor_r1 = re.sub(r"\s+", "", row1_cells[0]) if row1_cells else ""
        if not anchor_r0:
            continue
        cap_prefix = cap[:18]
        probe_r0 = anchor_r0[: min(12, len(anchor_r0))]
        probe_r1 = anchor_r1[: min(16, len(anchor_r1))] if anchor_r1 else ""
        for pi, lines in enumerate(pages_lines):
            for idx_l, (bbox, raw) in enumerate(lines):
                norm = re.sub(r"\s+", " ", raw.strip())
                if norm.startswith(cap_prefix):
                    below_compact = "".join(
                        re.sub(r"\s+", "", r2)
                        for b2, r2 in lines
                        if b2[1] > bbox[1] + 2.0
                    )
                    if probe_r0 not in below_compact:
                        cross_page_splits += 1
                        issues.append(
                            Issue(
                                gate="pdf_cross_page_splits",
                                severity="FAIL",
                                location=f"PDF Page {pi+1}",
                                message="Table caption separated from table header row across page boundary",
                                snippet=f"{cap[:50]} (expected row0 '{probe_r0}')",
                            )
                        )
                    elif probe_r1 and probe_r1 not in below_compact:
                        cross_page_splits += 1
                        issues.append(
                            Issue(
                                gate="pdf_cross_page_splits",
                                severity="FAIL",
                                location=f"PDF Page {pi+1}",
                                message="Table caption + header row orphaned without Row 1 (first data row) on same page",
                                snippet=f"{cap[:50]} (expected row1 '{probe_r1}')",
                            )
                        )
                    break

    # 7c. Code block headers: must sit on the same page as code block body (and <=15 line blocks + 评委批注 must stay together)
    for c_meta in code_metas:
        hdr = re.sub(r"\s+", " ", c_meta["header"]).strip()
        first_ln = re.sub(r"\s+", " ", c_meta["first_line"]).strip()
        last_ln = re.sub(r"\s+", " ", c_meta.get("last_line", "")).strip()
        judge_note = re.sub(r"\s+", "", c_meta.get("judge_note", ""))
        if not first_ln:
            continue
        hdr_prefix = hdr[:18]
        probe = first_ln[: min(20, len(first_ln))]
        probe_last = last_ln[: min(20, len(last_ln))] if last_ln else ""
        jn_probe = judge_note[: min(28, len(judge_note))] if judge_note else ""
        for pi, lines in enumerate(pages_lines):
            for bbox, raw in lines:
                norm = re.sub(r"\s+", " ", raw.strip())
                if norm.startswith(hdr_prefix):
                    below_lines = [r2.strip() for b2, r2 in lines if b2[1] > bbox[1] + 2.0]
                    below_text = " ".join(re.sub(r"\s+", " ", x) for x in below_lines)
                    below_compact = re.sub(r"\s+", "", below_text)
                    if probe not in below_text:
                        cross_page_splits += 1
                        issues.append(
                            Issue(
                                gate="pdf_cross_page_splits",
                                severity="FAIL",
                                location=f"PDF Page {pi+1}",
                                message="Code block header separated from code body across page boundary",
                                snippet=f"{hdr[:50]} (expected '{probe}')",
                            )
                        )
                    elif c_meta.get("line_count", 0) <= 15 and probe_last and probe_last not in below_text:
                        cross_page_splits += 1
                        issues.append(
                            Issue(
                                gate="pdf_cross_page_splits",
                                severity="FAIL",
                                location=f"PDF Page {pi+1}",
                                message="Code block splits across page boundary",
                                snippet=f"{hdr[:50]} (missing tail '{probe_last}')",
                            )
                        )
                    if jn_probe and jn_probe not in below_compact:
                        cross_page_splits += 1
                        issues.append(
                            Issue(
                                gate="pdf_cross_page_splits",
                                severity="FAIL",
                                location=f"PDF Page {pi+1}",
                                message="Code block separated from following '评委批注' across page boundary",
                                snippet=f"{hdr[:45]} (missing '{jn_probe}')",
                            )
                        )
                    break

    # 7d. Generalized multi-row table / card orphaned header check:
    # For EVERY multi-row table, if Row 0 appears on page pi while Row 1 is NOT below it on page pi
    # AND Row 1 starts on page pi+1, Row 0 was orphaned at the bottom of page pi.
    pages_compact = [
        "".join(re.sub(r"\s+", "", r) for _, r in lines)
        for lines in pages_lines
    ]
    for tbl in multi_row_tables:
        r0_probes = [
            re.sub(r"\s+", "", c)[:16]
            for c in tbl["row0_cells"][:2]
            if re.sub(r"\s+", "", c)
        ]
        r1_probes = [
            re.sub(r"\s+", "", c)[:16]
            for c in tbl["row1_cells"][:2]
            if re.sub(r"\s+", "", c)
        ]
        if not r0_probes or not r1_probes:
            continue
        r0_lead = r0_probes[0]
        r1_lead = r1_probes[0]
        for pi in range(page_count - 1):
            # Confirm all r0_probes (col0 + col1 if any) are on page pi, and locate r0_lead y-coord
            if not all(p in pages_compact[pi] for p in r0_probes):
                continue
            r0_y = None
            for bbox, raw in pages_lines[pi]:
                if r0_lead in re.sub(r"\s+", "", raw):
                    r0_y = bbox[1]
                    break
            if r0_y is None:
                continue
            below_compact = "".join(
                re.sub(r"\s+", "", r2)
                for b2, r2 in pages_lines[pi]
                if b2[1] > r0_y + 2.0
            )
            # Flag if Row 1 is missing below Row 0 on page pi AND Row 1 appears on page pi+1
            if not all(p in below_compact for p in r1_probes) and all(p in pages_compact[pi + 1] for p in r1_probes):
                cross_page_splits += 1
                issues.append(
                    Issue(
                        gate="pdf_cross_page_splits",
                        severity="FAIL",
                        location=f"PDF Page {pi+1}->{pi+2}",
                        message=f"Multi-row table[{tbl['table_idx']}] Row 0 header orphaned on Page {pi+1} while Row 1 starts on Page {pi+2}",
                        snippet=f"row0='{r0_lead}' | row1='{r1_lead}'",
                    )
                )

    # Also keep exact bottom==top repeated header detector as a belt-and-suspenders guard
    for pi in range(page_count - 1):
        cur_nonempty = [re.sub(r"\s+", "", r) for _, r in pages_lines[pi] if r.strip()]
        nxt_nonempty = [re.sub(r"\s+", "", r) for _, r in pages_lines[pi + 1] if r.strip()]
        if cur_nonempty and nxt_nonempty:
            bot = cur_nonempty[-1]
            top = nxt_nonempty[0]
            if len(bot) >= 10 and bot == top:
                cross_page_splits += 1
                issues.append(
                    Issue(
                        gate="pdf_cross_page_splits",
                        severity="FAIL",
                        location=f"PDF Page {pi+1}->{pi+2}",
                        message="Orphaned table/card header repeated at top of next page with zero body rows on previous page",
                        snippet=bot[:60],
                    )
                )

    metrics = {
        "pdf_pages": page_count,
        "pdf_field_errors": field_errors,
        "pdf_mid_token_splits": mid_token_splits,
        "pdf_chinese_widows": chinese_widows,
        "pdf_cross_page_splits": cross_page_splits,
    }
    return issues, metrics


def render_and_verify_pngs(pdf_path: Path, png_dir: Path, expected_pages: int) -> tuple[list[Issue], dict[str, Any]]:
    issues: list[Issue] = []
    png_dir.mkdir(parents=True, exist_ok=True)
    # Remove stale page-*.png in png_dir to avoid false count
    for old in png_dir.glob("page-*.png"):
        old.unlink()

    prefix = png_dir / "page"
    cmd = ["pdftoppm", "-png", "-r", "150", str(pdf_path), str(prefix)]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        issues.append(
            Issue(
                gate="pdf_png_render",
                severity="FAIL",
                location="pdftoppm",
                message=f"pdftoppm failed with exit code {proc.returncode}: {proc.stderr.strip()}",
            )
        )
        return issues, {"rendered_png_count": 0, "blank_pngs": 0}

    png_files = sorted(png_dir.glob("page-*.png"))
    if len(png_files) != expected_pages:
        issues.append(
            Issue(
                gate="pdf_png_render",
                severity="FAIL",
                location=str(png_dir),
                message=f"Rendered PNG count ({len(png_files)}) != PDF page count ({expected_pages})",
            )
        )

    blank_count = 0
    for pf in png_files:
        try:
            with Image.open(pf) as im:
                rgb = im.convert("RGB")
                if rgb.width < 100 or rgb.height < 100:
                    blank_count += 1
                    issues.append(
                        Issue(
                            gate="pdf_png_render",
                            severity="FAIL",
                            location=pf.name,
                            message=f"Rendered PNG too small ({rgb.width}x{rgb.height})",
                        )
                    )
                    continue
                stat = ImageStat.Stat(rgb)
                max_stddev = max(stat.stddev)
                if max_stddev < 1.0:
                    blank_count += 1
                    issues.append(
                        Issue(
                            gate="pdf_png_render",
                            severity="FAIL",
                            location=pf.name,
                            message=f"Rendered PNG appears blank (max channel stddev={max_stddev:.3f})",
                        )
                    )
        except Exception as exc:
            blank_count += 1
            issues.append(
                Issue(
                    gate="pdf_png_render",
                    severity="FAIL",
                    location=pf.name,
                    message=f"Failed to inspect PNG: {exc}",
                )
            )

    return issues, {"rendered_png_count": len(png_files), "blank_pngs": blank_count}


def main() -> int:
    repo_root = Path(__file__).resolve().parent.parent
    default_docx = repo_root / "submission" / "SkyGuard_项目技术设计说明书.docx"
    default_pdf = repo_root / "submission" / "SkyGuard_项目技术设计说明书.pdf"

    parser = argparse.ArgumentParser(description="Gate 1 Audit Harness for SkyGuard Technical Design Document")
    parser.add_argument("--docx", type=Path, default=default_docx, help="Path to target .docx file")
    parser.add_argument("--pdf", type=Path, default=default_pdf, help="Path to target .pdf file")
    parser.add_argument("--png-dir", type=Path, default=None, help="Directory for pdftoppm PNG output (defaults to temp dir)")
    parser.add_argument("--out-json", type=Path, default=None, help="Optional JSON report output path")
    parser.add_argument("--max-body-chars", type=int, default=120, help="Max Chinese chars per body prose paragraph (default: 120)")
    parser.add_argument("--min-pages", type=int, default=20, help="Minimum allowed PDF page count (default: 20)")
    parser.add_argument("--max-pages", type=int, default=26, help="Maximum allowed PDF page count (default: 26)")
    args = parser.parse_args()

    if not args.docx.exists():
        print(f"[FATAL] DOCX not found: {args.docx}", file=sys.stderr)
        return 2
    if not args.pdf.exists():
        print(f"[FATAL] PDF not found: {args.pdf}", file=sys.stderr)
        return 2

    cleanup_png_dir = False
    if args.png_dir is None:
        png_dir = Path(tempfile.mkdtemp(prefix="skyguard_audit_png_"))
        cleanup_png_dir = True
    else:
        png_dir = args.png_dir

    try:
        docx_issues, docx_metrics, docx_meta = audit_docx(args.docx, args.max_body_chars)
        pdf_issues, pdf_metrics = audit_pdf(args.pdf, docx_meta, args.min_pages, args.max_pages)
        png_issues, png_metrics = render_and_verify_pngs(args.pdf, png_dir, pdf_metrics["pdf_pages"])

        all_issues = docx_issues + pdf_issues + png_issues
        hard_failures = [i for i in all_issues if i.severity == "FAIL"]
        warnings = [i for i in all_issues if i.severity == "WARN"]

        gate_names = [
            "docx_table_headers_and_splits",
            "docx_keep_with_next",
            "docx_markdown_leakage",
            "docx_zero_width_in_code",
            "docx_zero_width_in_cli",
            "docx_cover_placeholders",
            "docx_chapter_summary_box",
            "blocklist_docx",
            "blocklist_pdf",
            "pdf_page_count",
            "pdf_golden_3pages",
            "pdf_field_errors",
            "pdf_mid_token_breaks",
            "pdf_chinese_widows",
            "pdf_cross_page_splits",
            "pdf_png_render",
        ]
        gate_results: dict[str, str] = {}
        for g in gate_names:
            g_fails = [i for i in hard_failures if i.gate == g]
            gate_results[g] = f"FAIL ({len(g_fails)})" if g_fails else "PASS"

        combined_metrics = {**docx_metrics, **pdf_metrics, **png_metrics}
        report = AuditReport(
            docx_path=str(args.docx),
            pdf_path=str(args.pdf),
            png_dir=str(png_dir),
            passed=(len(hard_failures) == 0),
            hard_failures=len(hard_failures),
            warnings=len(warnings),
            metrics=combined_metrics,
            gate_results=gate_results,
            issues=[asdict(i) for i in all_issues],
        )

        # Print structured console summary
        print("=" * 72)
        print("SkyGuard Submission Document Audit Summary")
        print("=" * 72)
        print(f"DOCX : {args.docx}")
        print(f"PDF  : {args.pdf}")
        print(f"PNGs : {png_dir} ({png_metrics['rendered_png_count']} pages)")
        print("-" * 72)
        for g, res in gate_results.items():
            print(f"  [{res:10s}] {g}")
        print("-" * 72)
        print(
            f"Stats: PDF pages={pdf_metrics['pdf_pages']} | Tables={docx_metrics['docx_tables']} | "
            f"Chapters={docx_metrics['chapters_detected']} | BodyProse={docx_metrics['body_prose_paragraphs']} "
            f"(>{args.max_body_chars}zh: {docx_metrics['body_prose_over_max_chars']}, "
            f"LeadBold: {docx_metrics['body_prose_with_lead_in_bold']}/{docx_metrics['body_prose_paragraphs']})"
        )
        print(f"Result: {'PASS' if report.passed else 'FAIL'} | Hard Failures: {report.hard_failures} | Warnings: {report.warnings}")

        if all_issues:
            print("-" * 72)
            print("Sample Issues (first 40):")
            for idx, iss in enumerate(all_issues[:40], 1):
                snip = f" | {iss.snippet}" if iss.snippet else ""
                print(f"  {idx:2d}. [{iss.severity}][{iss.gate}] {iss.location}: {iss.message}{snip}")
            if len(all_issues) > 40:
                print(f"  ... ({len(all_issues) - 40} more issues; use --out-json to inspect all)")
        print("=" * 72)

        if args.out_json is not None:
            args.out_json.parent.mkdir(parents=True, exist_ok=True)
            args.out_json.write_text(json.dumps(asdict(report), ensure_ascii=False, indent=2), encoding="utf-8")

        return 0 if report.passed else 1
    finally:
        if cleanup_png_dir and png_dir.exists():
            shutil.rmtree(png_dir, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
