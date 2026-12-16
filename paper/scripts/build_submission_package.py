#!/usr/bin/env python3
"""Assemble complete submission package in paper/submission_package/ for Junjie Chen's review before submission."""
import hashlib
import json
import re
import shutil
import zipfile
from pathlib import Path

from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn

ROOT = Path(r"e:\Projects\skyguard-evacuation")
PAPER = ROOT / "paper"
PKG = PAPER / "submission_package"


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_bib(bib_path: Path):
    """Parse BibTeX entries preserving citation key order from first appearance in sections/*.tex."""
    txt = bib_path.read_text(encoding="utf-8")
    raw_entries = re.split(r"(?=@\w+\{)", txt)
    entries = {}
    for blk in raw_entries:
        blk = blk.strip()
        if not blk.startswith("@"):
            continue
        m_head = re.match(r"@(\w+)\{([^,]+),", blk)
        if not m_head:
            continue
        etype, key = m_head.group(1).lower(), m_head.group(2).strip()
        fields = {}
        for m_f in re.finditer(r"(\w+)\s*=\s*(\{(?:[^{}]|\{[^{}]*\})*\}|\"[^\"]*\"|\d+)", blk):
            fk = m_f.group(1).lower()
            fv = m_f.group(2).strip()
            if (fv.startswith("{") and fv.endswith("}")) or (fv.startswith('"') and fv.endswith('"')):
                fv = fv[1:-1]
            fv = re.sub(r"[{}]", "", fv)
            fv = re.sub(r"\s+", " ", fv).strip()
            fields[fk] = fv
        entries[key] = (etype, fields)

    # Collect citation order from main.tex section order
    cite_order = []
    seen = set()
    sec_files = [
        PAPER / "sections" / f
        for f in [
            "0_abstract.tex", "1_intro.tex", "2_related.tex", "3_architecture.tex",
            "4_safety_kernel.tex", "5_methodology.tex", "6_results.tex", "7_discussion.tex", "8_conclusion.tex"
        ]
    ]
    for sf in sec_files:
        stxt = sf.read_text(encoding="utf-8")
        for m in re.finditer(r"\\cite\{([^}]+)\}", stxt):
            for k in m.group(1).split(","):
                k = k.strip()
                if k and k not in seen:
                    seen.add(k)
                    cite_order.append(k)
    return cite_order, entries


def tex_to_plain(s: str, cite_idx_map: dict) -> str:
    """Convert LaTeX inline markup into clean readable Word text without leaving broken TeX braces."""
    def repl_cite(m):
        nums = [str(cite_idx_map.get(k.strip(), k.strip())) for k in m.group(1).split(",")]
        return "[" + ", ".join(nums) + "]"

    s = re.sub(r"\\cite\{([^}]+)\}", repl_cite, s)
    s = re.sub(r"\\ref\{fig:arch\}", "1", s)
    s = re.sub(r"\\ref\{fig:topo\}", "2", s)
    s = re.sub(r"\\ref\{fig:kernel\}", "3", s)
    s = re.sub(r"\\ref\{fig:ctm\}", "4", s)
    s = re.sub(r"\\ref\{fig:lfour\}", "5", s)
    s = re.sub(r"\\ref\{fig:pareto\}", "6", s)
    s = re.sub(r"\\ref\{fig:fusion\}", "7", s)
    s = re.sub(r"\\ref\{fig:voi\}", "8", s)
    s = re.sub(r"\\ref\{tab:validator_taxonomy\}", "I", s)
    s = re.sub(r"\\ref\{tab:e1_hankou\}", "II", s)
    s = re.sub(r"\\ref\{tab:v75_stability\}", "III", s)
    s = re.sub(r"\\ref\{tab:negatives\}", "IV", s)
    s = re.sub(r"\\ref\{tab:perception_fusion\}", "V", s)
    s = re.sub(r"\\ref\{tab:voi_fair\}", "VI", s)
    s = re.sub(r"\\ref\{alg:kernel\}", "1", s)
    s = re.sub(r"\\ref\{thm:unknown\}", "1", s)
    s = re.sub(r"\\ref\{thm:dominance\}", "2", s)
    s = re.sub(r"\\ref\{thm:fusion\}", "3", s)
    s = re.sub(r"\\ref\{prop:cost_stability\}", "4", s)
    s = re.sub(r"\\ref\{eq:weidmann\}", "(2)", s)
    s = re.sub(r"\\ref\{eq:fusion_bound\}", "(1)", s)
    sec_map = {
        "sec:intro": "I", "sec:related": "II", "sec:arch": "III",
        "sec:arch_graph": "III-A", "sec:arch_pipeline": "III-B", "sec:arch_hitl": "III-C",
        "sec:kernel": "IV", "sec:kernel_val": "IV-A", "sec:kernel_sm": "IV-B", "sec:kernel_proofs": "IV-C",
        "sec:method": "V", "sec:method_hankou": "V-A", "sec:method_v75": "V-B", "sec:method_e2": "V-C", "sec:method_voi": "V-D",
        "sec:results": "VI", "sec:res_hankou": "VI-A", "sec:res_stability": "VI-B", "sec:res_perception": "VI-C", "sec:res_voi_latency": "VI-D",
        "sec:discussion": "VII", "sec:disc_threats": "VII-A", "sec:disc_blockers": "VII-B",
        "sec:conclusion": "VIII",
    }
    for k, v in sec_map.items():
        s = s.replace(f"\\ref{{{k}}}", v)

    # Replace custom macros from math_commands.tex cleanly with Unicode typography
    repls = [
        (r"\\Degraded", "DEGRADED"),
        (r"\\Reject", "REJECT"),
        (r"\\Reroute", "REROUTE"),
        (r"\\Normal", "NORMAL"),
        (r"\\calG", "G"),
        (r"\\calR", "R"),
        (r"\\calC", "C"),
        (r"\\calX", "X"),
        (r"\\calO", "O"),
        (r"\\calI", "I"),
        (r"\\calA", "A"),
        (r"\\calU", "U"),
        (r"\\calV", "V"),
        (r"\\calS", "S"),
        (r"\\succ", " \u227b "),
        (r"\\times", "\u00d7"),
        (r"\\le", "\u2264"),
        (r"\\ge", "\u2265"),
        (r"\\neq", "\u2260"),
        (r"\\approx", "\u2248"),
        (r"\\emptyset", "\u2205"),
        (r"\\varnothing", "\u2205"),
        (r"\\in", " \u2208 "),
        (r"\\subseteq", " \u2286 "),
        (r"\\cup", " \u222a "),
        (r"\\cap", " \u2229 "),
        (r"\\setminus", " \\ "),
        (r"\\land", " \u2227 "),
        (r"\\lor", " \u2228 "),
        (r"\\neg", "\u00ac"),
        (r"\\forall", "\u2200"),
        (r"\\exists", "\u2203"),
        (r"\\to", "\u2192"),
        (r"\\leftarrow", "\u2190"),
        (r"\\gets", "\u2190"),
        (r"\\dots", "\u2026"),
        (r"\\ldots", "\u2026"),
        (r"\\rho", "\u03c1"),
        (r"\\tau", "\u03c4"),
        (r"\\epsilon", "\u03b5"),
        (r"\\sigma", "\u03c3"),
        (r"\\eta", "\u03b7"),
        (r"\\gamma", "\u03b3"),
        (r"\\alpha", "\u03b1"),
        (r"\\Delta", "\u0394"),
        (r"\\pi", "\u03c0"),
        (r"\\bot", "\u22a5"),
        (r"\\pm", "\u00b1"),
        (r"\\cdot", "\u00b7"),
        (r"\\mathbb\{R\}", "R"),
        (r"\\mathbb\{N\}_0", "N\u2080"),
        (r"\\mathbb\{E\}_y", "E_y"),
        (r"\\textasciicircum\{\}", "^"),
        (r"\\allowbreak", ""),
        (r"\\-", ""),
        (r"\\&", "&"),
        (r"\\%", "%"),
        (r"\\_", "_"),
        (r"---", " \u2014 "),
        (r"--", "\u2013"),
        (r"~", " "),
        (r"\\,", " "),
        (r"\\!", ""),
        (r"\\ ", " "),
        (r"\\", ""),
        (r"``", '"'),
        (r"''", '"'),
        (r"\^2", "\u00b2"),
        (r"\^\{-1\}", "\u207b\u00b9"),
    ]
    for pat, rep in repls:
        s = re.sub(pat, rep, s)
    for _ in range(4):
        s = re.sub(r"\\(?:textbf|emph|texttt|textup|textsc|text|path|operatorname|needspace)\{([^{}]*)\}", r"\1", s)
        s = re.sub(r"\^\{([^{}]*)\}", r"^\1", s)
        s = re.sub(r"_\{([^{}]*)\}", r"_\1", s)
    s = s.replace("$", "")
    s = re.sub(r"[{}]", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def style_booktabs_table(tbl):
    """Apply clean academic three-line booktabs borders, header shading, and split protection."""
    tblPr = tbl._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="single" w:sz="12" w:space="0" w:color="1F2937"/>'
        '<w:bottom w:val="single" w:sz="12" w:space="0" w:color="1F2937"/>'
        '<w:left w:val="none"/><w:right w:val="none"/>'
        '<w:insideH w:val="none"/><w:insideV w:val="none"/>'
        '</w:tblBorders>'
    )
    tblPr.append(borders)
    cell_mar = parse_xml(
        f'<w:tblCellMar {nsdecls("w")}>'
        '<w:top w:w="55" w:type="dxa"/><w:bottom w:w="55" w:type="dxa"/>'
        '<w:left w:w="80" w:type="dxa"/><w:right w:w="80" w:type="dxa"/>'
        '</w:tblCellMar>'
    )
    tblPr.append(cell_mar)
    for r_i, row in enumerate(tbl.rows):
        trPr = row._tr.get_or_add_trPr()
        trPr.append(OxmlElement("w:cantSplit"))
        if r_i == 0:
            trPr.append(OxmlElement("w:tblHeader"))
            for cell in row.cells:
                tcPr = cell._tc.get_or_add_tcPr()
                tcPr.append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="EEF2F6"/>'))
                tcPr.append(parse_xml(
                    f'<w:tcBorders {nsdecls("w")}>'
                    '<w:bottom w:val="single" w:sz="6" w:space="0" w:color="334155"/>'
                    '</w:tcBorders>'
                ))


def add_page_number(run):
    fldChar1 = parse_xml(r'<w:fldChar %s w:fldCharType="begin"/>' % nsdecls('w'))
    instrText = parse_xml(r'<w:instrText %s xml:space="preserve"> PAGE </w:instrText>' % nsdecls('w'))
    fldChar2 = parse_xml(r'<w:fldChar %s w:fldCharType="separate"/>' % nsdecls('w'))
    fldChar3 = parse_xml(r'<w:fldChar %s w:fldCharType="end"/>' % nsdecls('w'))
    run._r.append(fldChar1)
    run._r.append(instrText)
    run._r.append(fldChar2)
    run._r.append(fldChar3)


def build_docx(cite_order, bib_entries, out_docx: Path):
    cite_idx = {k: i + 1 for i, k in enumerate(cite_order)}
    doc = Document()
    for sec in doc.sections:
        sec.top_margin = Inches(0.85)
        sec.bottom_margin = Inches(0.85)
        sec.left_margin = Inches(0.85)
        sec.right_margin = Inches(0.85)
        sec.different_first_page_header_footer = True
        hdr = sec.header.paragraphs[0]
        hdr.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        r_h = hdr.add_run("Chen et al.: Fail-Closed Safety-Governed Crowd Evacuation Decision Support")
        r_h.font.name = "Times New Roman"
        r_h.font.size = Pt(8.5)
        r_h.font.color.rgb = RGBColor(100, 116, 139)
        ftr = sec.footer.paragraphs[0]
        ftr.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r_f = ftr.add_run("Page ")
        r_f.font.name = "Times New Roman"
        r_f.font.size = Pt(8.5)
        r_pg = ftr.add_run()
        r_pg.font.name = "Times New Roman"
        r_pg.font.size = Pt(8.5)
        add_page_number(r_pg)

    style = doc.styles["Normal"]
    style.font.name = "Times New Roman"
    style.font.size = Pt(10.5)
    style.paragraph_format.line_spacing = 1.15
    style.paragraph_format.space_after = Pt(4)

    for lvl, sz in [(1, 12.5), (2, 11.0), (3, 10.5)]:
        hs = doc.styles[f"Heading {lvl}"]
        hs.font.name = "Times New Roman"
        hs.font.size = Pt(sz)
        hs.font.bold = True
        hs.font.color.rgb = RGBColor(15, 23, 42)
        hs.paragraph_format.keep_with_next = True
        hs.paragraph_format.space_before = Pt(8 if lvl == 1 else 6)
        hs.paragraph_format.space_after = Pt(3)

    # Title
    p_title = doc.add_heading(
        "Fail-Closed Under Uncertainty: Research Architecture and Multi-Testbed Validation for Safety-Governed Urban Crowd Evacuation Decision Support",
        level=0,
    )
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER

    p_auth = doc.add_paragraph()
    p_auth.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_a = p_auth.add_run("Junjie Chen*, Ziming Gao, and Siyi Tian\n")
    r_a.bold = True
    r_a.font.size = Pt(12)
    p_auth.add_run(
        "School of Physics and Mechanics (Optoelectronic Information Science and Engineering), "
        "Wuhan University of Technology, Wuhan 430070, China\n"
        "*Corresponding author: Junjie Chen, E-mail: 364633@whut.edu.cn\n"
        "Notice: Research prototype and decision-support architecture; not a field-certified emergency command system."
    ).font.size = Pt(9.5)

    # Abstract & Keywords
    abs_txt = tex_to_plain(
        (PAPER / "sections" / "0_abstract.tex").read_text(encoding="utf-8")
        .replace("\\begin{abstract}", "").replace("\\end{abstract}", "")
        .split("\\begin{IEEEkeywords}")[0],
        cite_idx,
    )
    doc.add_heading("Abstract", level=1)
    doc.add_paragraph(abs_txt)
    doc.add_paragraph(
        "Keywords: Crowd evacuation; fail-closed safety architecture; Cell Transmission Model; "
        "model predictive control; multi-sensor fusion; Value of Information; human-in-the-loop autonomy."
    ).runs[0].bold = True

    def add_figure_block(fig_file: Path, caption: str, width_in=6.4):
        p_img = doc.add_paragraph()
        p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_img.paragraph_format.keep_with_next = True
        p_img.paragraph_format.space_before = Pt(6)
        p_img.paragraph_format.space_after = Pt(2)
        p_img.add_run().add_picture(str(fig_file), width=Inches(width_in))
        p_cap = doc.add_paragraph(caption)
        p_cap.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p_cap.paragraph_format.keep_together = True
        p_cap.paragraph_format.space_after = Pt(6)
        p_cap.runs[0].italic = True
        p_cap.runs[0].font.size = Pt(9.0)

    def add_word_table(caption: str, headers: list, rows: list):
        p_cap = doc.add_paragraph(caption)
        p_cap.paragraph_format.keep_with_next = True
        p_cap.paragraph_format.space_before = Pt(6)
        p_cap.paragraph_format.space_after = Pt(2)
        p_cap.runs[0].bold = True
        p_cap.runs[0].font.size = Pt(9.5)
        tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        for c_i, h in enumerate(headers):
            cell = tbl.rows[0].cells[c_i]
            cell.text = h
            for run in cell.paragraphs[0].runs:
                run.bold = True
                run.font.name = "Times New Roman"
                run.font.size = Pt(8.5)
        for r_i, row in enumerate(rows, 1):
            for c_i, val in enumerate(row):
                cell = tbl.rows[r_i].cells[c_i]
                cell.text = str(val)
                for run in cell.paragraphs[0].runs:
                    run.font.name = "Times New Roman"
                    run.font.size = Pt(8.5)
        style_booktabs_table(tbl)
        doc.add_paragraph("")

    # Helper to stream LaTeX sections cleanly into Word
    sec_files = [
        ("1_intro.tex", "I. Introduction"),
        ("2_related.tex", "II. Related Work"),
        ("3_architecture.tex", "III. System Architecture and Problem Formulation"),
        ("4_safety_kernel.tex", "IV. Independent Safety Kernel and Formal Guarantees"),
        ("5_methodology.tex", "V. Experimental Methodology and Provenance Boundaries"),
        ("6_results.tex", "VI. Experimental Results"),
        ("7_discussion.tex", "VII. Threats to Validity, Negative Results, and External Deployment Blockers"),
        ("8_conclusion.tex", "VIII. Conclusion"),
    ]

    fig_inserted = set()
    fig_map = {
        "fig:arch": (PAPER / "figures" / "fig1_architecture.jpg", "Fig. 1. "),
        "fig:topo": (PAPER / "figures" / "fig2_hankou_topology.jpg", "Fig. 2. "),
        "fig:kernel": (PAPER / "figures" / "fig3_safety_lifecycle.jpg", "Fig. 3. "),
        "fig:ctm": (PAPER / "figures" / "fig4_hankou_stochastic_ctm.png", "Fig. 4. "),
        "fig:lfour": (PAPER / "figures" / "fig5_l4_spatiotemporal_ctm.png", "Fig. 5. "),
        "fig:pareto": (PAPER / "figures" / "fig6_pareto_stability.png", "Fig. 6. "),
        "fig:fusion": (PAPER / "figures" / "fig7_detection_fusion_perception.png", "Fig. 7. "),
        "fig:voi": (PAPER / "figures" / "fig8_voi_and_latency.png", "Fig. 8. "),
    }

    for fname, sec_title in sec_files:
        raw = (PAPER / "sections" / fname).read_text(encoding="utf-8")
        # Extract captions before stripping environments
        caps = {}
        for m_fig in re.finditer(r"\\begin\{figure\*?\}.*?\\caption\{(.*?)\}.*?\\label\{(.*?)\}.*?\\end\{figure\*?\}", raw, re.S):
            caps[m_fig.group(2).strip()] = tex_to_plain(m_fig.group(1), cite_idx)

        # Remove table & figure blocks (tables will be rendered structurally below)
        body = re.sub(r"\\begin\{figure\*?\}.*?\\end\{figure\*?\}", "", raw, flags=re.S)
        body = re.sub(r"\\begin\{table\*?\}.*?\\end\{table\*?\}", "", body, flags=re.S)
        body = re.sub(r"\\section\{[^}]+\}(?:\\label\{[^}]+\})?", "", body)

        doc.add_heading(sec_title, level=1)

        # Strip leftover LaTeX preamble commands (\needspace, \noindent) cleanly
        body = re.sub(r"\\needspace\{[^}]+\}", "", body)
        # Parse blocks linearly
        chunks = re.split(r"(\\(?:subsection|paragraph)\{[^}]+\}(?:\\label\{[^}]+\})?|\\begin\{algorithm\}.*?\\end\{algorithm\}|\\begin\{theorem\}.*?\\end\{theorem\}|\\begin\{proposition\}.*?\\end\{proposition\}|\\begin\{proof\}.*?\\end\{proof\}|\\begin\{equation\}.*?\\end\{equation\})", body, flags=re.S)
        for ch in chunks:
            ch = ch.strip()
            if not ch:
                continue
            m_sub = re.match(r"\\subsection\{([^}]+)\}(?:\\label\{[^}]+\})?", ch)
            if m_sub:
                doc.add_heading(tex_to_plain(m_sub.group(1), cite_idx), level=2)
                continue
            m_par = re.match(r"\\paragraph\{([^}]+)\}", ch)
            if m_par:
                p = doc.add_paragraph()
                r = p.add_run(tex_to_plain(m_par.group(1), cite_idx))
                r.bold = True
                continue
            if ch.startswith("\\begin{algorithm}"):
                doc.add_heading("Algorithm 1: Decoupled Production vs. Dynamic Safety Entrypoints", level=3)
                lines = [l.strip() for l in ch.splitlines() if l.strip().startswith(("\\REQUIRE", "\\ENSURE", "\\STATE", "\\FORALL", "\\RETURN"))]
                for i_l, l in enumerate(lines, 1):
                    doc.add_paragraph(tex_to_plain(re.sub(r"^\\(?:REQUIRE|ENSURE|STATE|FORALL|RETURN)\s*", "", l), cite_idx))
                continue
            m_thm = re.match(r"\\begin\{(theorem|proposition)\}(?:\[([^\]]+)\])?(?:\\label\{[^}]+\})?(.*?)\\end\{\1\}", ch, re.S)
            if m_thm:
                kind = m_thm.group(1).title()
                ttl = f" ({m_thm.group(2)})" if m_thm.group(2) else ""
                p = doc.add_paragraph()
                r = p.add_run(f"{kind}{ttl}: ")
                r.bold = True
                p.add_run(tex_to_plain(m_thm.group(3), cite_idx))
                continue
            m_prf = re.match(r"\\begin\{proof\}(.*?)\\end\{proof\}", ch, re.S)
            if m_prf:
                p = doc.add_paragraph()
                r = p.add_run("Proof: ")
                r.italic = True
                p.add_run(tex_to_plain(m_prf.group(1), cite_idx) + " [QED]")
                continue
            m_eq = re.match(r"\\begin\{equation\}.*?\\end\{equation\}", ch, re.S)
            if m_eq:
                p = doc.add_paragraph(tex_to_plain(ch, cite_idx))
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                continue

            # Regular prose + itemize/enumerate lines
            ch_clean = re.sub(r"\\begin\{(?:itemize|enumerate)\}|\\end\{(?:itemize|enumerate)\}", "", ch)
            for para in re.split(r"\n\s*\n|\\item\s+", ch_clean):
                para = para.strip()
                if not para:
                    continue
                txt = tex_to_plain(para, cite_idx)
                if txt:
                    doc.add_paragraph(txt)

        # Append section figures in order
        for fk, (fpath, prefix) in fig_map.items():
            if fk in caps and fk not in fig_inserted:
                add_figure_block(fpath, prefix + caps[fk], width_in=6.2 if "fig1" not in fk else 6.3)
                fig_inserted.add(fk)

        # Insert key Tables in their exact corresponding sections
        if fname == "4_safety_kernel.tex":
            add_word_table(
                "Table I: Exact 14 Check Families (CHECK_NAMES) and 33 Hard Violation Codes Verified in validator.ts",
                ["#", "Check Family", "Count", "Verified Hard Violation Codes (severity = 'hard')"],
                [
                    [1, "version_match", 3, "stale_scenario, stale_constraints, stale_observations"],
                    [2, "reference_integrity", 6, "duplicate_route_id, unknown_region, unknown_exit, invalid_persons, invalid_time_order, unknown_corridor"],
                    [3, "corridor_direction", 1, "corridor_direction_violation"],
                    [4, "path_chain", 5, "path_broken_chain, step_time_inconsistent, step_duration_mismatch, path_does_not_reach_exit, route_arrival_mismatch"],
                    [5, "corridor_status", 2, "closed_corridor_used, unknown_corridor_used"],
                    [6, "corridor_capacity", 2, "corridor_capacity_unknown, corridor_capacity_exceeded"],
                    [7, "exit_status", 2, "closed_exit_used, unknown_exit_used"],
                    [8, "exit_capacity", 3, "exit_capacity_unknown, exit_capacity_exceeded, exit_total_capacity_exceeded"],
                    [9, "flow_conservation", 1, "flow_conservation_violation"],
                    [10, "demand_completeness", 1, "unresolved_demand"],
                    [11, "totals_consistency", 1, "totals_inconsistent"],
                    [12, "demand_matches_observations", 1, "demand_mismatch"],
                    [13, "observation_trust", 4, "observation_missing, observation_invalid, observation_stale, observation_low_confidence"],
                    [14, "horizon_bounds", 1, "horizon_exceeded"],
                ],
            )
        elif fname == "6_results.tex":
            add_word_table(
                "Table II: Hankou 44-Zone Results Across Frozen V7.5.2 (60-Min Horizon) and Colab E1 (180-Min Horizon, n=30 Seeds/Cell; *E1 Right-Censored Proxy)",
                ["Suite / Scenario", "Strategy", "Completed", "Unserved", "Makespan (min)", "Peak rho", "Switches", "Queue (k p*min)"],
                [
                    ["V7.5.2 ST-02", "STATIC_SHORTEST_PATH", "59,300.0", "60,700.0", "60.00", "1.391", "0.0", "5,136.2"],
                    ["V7.5.2 ST-02", "GREEDY_DYNAMIC", "63,984.9", "56,015.1", "60.00", "1.975", "510.0", "4,896.3"],
                    ["V7.5.2 ST-02", "V73_STABILITY", "63,629.7", "56,370.3", "60.00", "1.720", "354.3", "4,881.4"],
                    ["V7.5.2 ST-02", "V74_COMMITMENT (neg.)", "53,165.0", "66,835.0", "60.00", "2.461", "75.3", "4,926.9"],
                    ["E1 SC-1 (Peak)", "STATIC_SHORTEST (30/30 cens.)", "102,785.3", "31,578.3", "180.00*", "1.171", "0.0", "11,273.3"],
                    ["E1 SC-1 (Peak)", "GREEDY_DYNAMIC", "134,363.6", "0.0", "151.05", "1.275", "749.8", "7,949.6"],
                    ["E1 SC-1 (Peak)", "MPC_V73_STABILITY", "134,363.6", "0.0", "160.13", "1.469", "436.1", "8,096.6"],
                    ["E1 SC-1 (Peak)", "MPC_V74_COMMITMENT (2/30 cens.)", "134,333.4", "30.2", "163.41*", "1.525", "415.1", "8,216.4"],
                    ["E1 SC-1 (Peak)", "MPC_PARETO_GATED", "134,363.6", "0.0", "156.03", "1.383", "560.6", "8,019.4"],
                    ["E1 SC-2 (Block)", "STATIC_SHORTEST", "65,745.2", "0.0", "64.88", "0.244", "0.0", "1,380.3"],
                    ["E1 SC-2 (Block)", "GREEDY_DYNAMIC", "65,745.2", "0.0", "62.74", "0.233", "19.2", "1,169.9"],
                    ["E1 SC-2 (Block)", "MPC_V73_STABILITY (trap)", "65,745.2", "0.0", "135.28", "0.378", "6.0", "2,013.1"],
                    ["E1 SC-2 (Block)", "MPC_V74_COMMITMENT (trap)", "65,745.2", "0.0", "136.86", "0.383", "6.0", "2,037.6"],
                    ["E1 SC-2 (Block)", "MPC_PARETO_GATED", "65,745.2", "0.0", "64.82", "0.233", "8.5", "1,245.2"],
                    ["E1 SC-3 / SC-4", "All 5 strategies identical", "95,165.2 / 48,716.6", "0.0", "90.11 / 42.29", "0.361 / 0.124", "0.0", "2,353.9 / 474.5"],
                ],
            )
            add_word_table(
                "Table III: V7.5 8-Region Route Stability Trade-Offs (n=240 Instances; Solve = Cumulative Run Time)",
                ["Policy", "Unserved", "Makespan (min)", "Queue (p*min)", "Peak rho", "Switch Pers.", "Switch Ev.", "Viol.", "Solve (ms/run)"],
                [
                    ["legacy_static", "953.04", "19.625", "61,141.8", "1.952", "0.00 (-100.0%)", "0.00", "1.8042", "0.538"],
                    ["mpc_standard", "16.47", "9.917", "20,030.4", "2.145", "3,820.75 (base)", "8.00", "0.0542", "9.021"],
                    ["mpc_capacity_aware (neg.)", "13.74", "10.113", "20,004.1", "2.146", "3,757.55 (-1.7%, ns)", "6.79", "0.0458", "12.367"],
                    ["mpc_emergency_release", "2.87", "10.250", "20,383.4", "2.146", "3,577.60 (-6.4%)", "7.13", "0.0083", "9.788"],
                    ["mpc_risk_adaptive_commit", "2.87", "10.579", "21,214.2", "2.158", "3,100.66 (-18.8%)", "6.00", "0.0083", "11.154"],
                    ["mpc_emergency_recovery", "0.00", "10.592", "22,820.4", "2.339", "2,214.45 (-42.0%)", "4.60", "0.0000", "13.542"],
                    ["mpc_pareto_gate", "3.81", "10.492", "20,892.3", "2.186", "1,837.66 (-51.9%)", "3.60", "0.0125", "40.967"],
                    ["mpc_global_commitment", "0.00", "10.592", "23,714.5", "2.441", "1,561.14 (-59.1%)", "3.55", "0.0000", "16.038"],
                    ["mpc_region_selective (neg.)", "0.00", "10.975", "23,904.6", "2.468", "1,623.70 (-57.5%)", "2.99", "0.0000", "16.658"],
                    ["mpc_adaptive_v73", "0.00", "10.879", "23,998.6", "2.441", "1,369.01 (-64.2%)", "3.05", "0.0000", "16.046"],
                    ["Offline pareto_stability (bound)", "0.00", "10.929", "24,182.8", "2.440", "1,206.58 (-68.4%)", "---", "---", "---"],
                ],
            )
            add_word_table(
                "Table IV: Summary of Unredacted Negative Findings Across Benchmarks",
                ["Track", "Claim / Mechanism", "Preserved Negative Outcome"],
                [
                    ["V7.4", "Zero-tolerance gate (0/0)", "Rejects all candidates (V74_EXPERIMENT_REPORT.md:66-72)"],
                    ["V7.4", "risk_sensitive (0.9)", "Sample-identical to mpc_adaptive_v73"],
                    ["V7.5", "mpc_region_selective", "1,623.70 > 1,561.14 person-switches (NOT_SUPPORTED)"],
                    ["V7.5", "mpc_capacity_aware", "p_holm=0.0752, 13.74 unserved (NOT_SUPPORTED)"],
                    ["V7.5.2", "V74_COMMITMENT ST-02", "-10,464.8 evacuees vs. V73 (29/30 seeds)"],
                    ["Track E", "Fail-closed fusion", "-24.70 pp avail.; rotating bias MAE=13.3338"],
                    ["V6.4", "Fair multi-region VoI", "Efficiency 0.2971 < heuristic 0.3961"],
                ],
            )
            add_word_table(
                "Table V: Detection (Track A), Fusion (Track E), and E2 Sweep (tau_c=0.60, 52,800 Obs.)",
                ["Track", "Method / Policy", "Recall / Avail.", "FPR / Strict Fail", "Unsafe / MAE", "Med. Delay / Acc."],
                [
                    ["A", "naive3sigma", "120/120", "25/90 (0.278)", "---", "0 step"],
                    ["A", "cusum / sprt", "120/120", "29-34/90", "---", "0-1 step"],
                    ["A", "dual_persist1 (abl.)", "120/120", "9/90 (0.100)", "---", "0 step"],
                    ["A", "dual_no_multisensor", "120/120", "6/90 (0.067)", "---", "1-3 step"],
                    ["A", "reliability_dual", "120/120", "0/90 (0.000)", "---", "1-2 step"],
                    ["E", "median baseline", "0.9967", "2,400/2,400", "MAE=4.677 (all)", "0.7744"],
                    ["E", "reliability_weighted", "0.9967", "2,400/2,400", "MAE=11.989 (all)", "0.7744"],
                    ["E", "pipeline (SkyGuard)", "0.7497", "0/2,400", "5.538 / 13.334 (bias)", "0.9719"],
                    ["E2", "UNCALIBRATED_SINGLE", "52,800/52,800", "---", "259/52,800", "err 0.1255"],
                    ["E2", "NAIVE_MEDIAN_FUSION", "52,800/52,800", "---", "58/52,800", "err 0.0811"],
                    ["E2", "SKYGUARD (tau_c=0.60)", "34,621/52,800", "18,179 degr.", "10/52,800 (25.9x)", "err 0.0711"],
                ],
            )
            add_word_table(
                "Table VI: Fair Multi-Region VoI Comparison (V6.4, 1,200 Pairs, Shared Coverage)",
                ["Strategy", "Risk Red. (95% CI)", "Cost", "Efficiency", "Zones Cov."],
                [
                    ["heuristic", "0.0317 [0.0305,0.0329]", "0.0800", "0.3961", "2.00"],
                    ["random", "0.0909 [0.0858,0.0961]", "0.3943", "0.3433", "4.26"],
                    ["fixed", "0.0448 [0.0432,0.0465]", "0.4000", "0.1121", "2.00"],
                    ["single", "0.0446 [0.0429,0.0464]", "0.2528", "0.2643", "1.62"],
                    ["multi (V6.4)", "0.1711 [0.1655,0.1768]", "0.5868", "0.2971", "6.74"],
                ],
            )

    # CRediT & Declarations in DOCX
    doc.add_heading("CRediT Authorship Contribution Statement", level=1)
    doc.add_paragraph(
        "Junjie Chen: Conceptualization, Methodology, Software, Formal analysis, Writing – original draft. "
        "Ziming Gao: Validation, Investigation, Writing – review & editing. "
        "Siyi Tian: Data curation, Visualization, Writing – review & editing."
    )
    doc.add_heading("Declaration of Competing Interest", level=1)
    doc.add_paragraph(
        "The authors declare that they have no known competing financial interests or personal relationships "
        "that could have appeared to influence the work reported in this paper."
    )

    # References
    doc.add_heading("References", level=1)
    for i, k in enumerate(cite_order, 1):
        _, flds = bib_entries[k]
        parts = [f"[{i}]"]
        if flds.get("author"):
            parts.append(flds["author"] + ",")
        if flds.get("title"):
            parts.append(f'"{flds["title"]},"')
        venue = flds.get("journal") or flds.get("booktitle") or flds.get("publisher") or flds.get("howpublished") or ""
        if venue:
            parts.append(venue + ",")
        if flds.get("volume"):
            parts.append(f"vol. {flds['volume']},")
        if flds.get("number"):
            parts.append(f"no. {flds['number']},")
        if flds.get("pages"):
            parts.append(f"pp. {flds['pages']},")
        if flds.get("year"):
            parts.append(flds["year"] + ".")
        doc.add_paragraph(" ".join(parts))

    doc.save(out_docx)
    print(f"Saved editable DOCX -> {out_docx} ({out_docx.stat().st_size:,} bytes)")


def main():
    PKG.mkdir(parents=True, exist_ok=True)

    # 1. Final PDF
    shutil.copy2(PAPER / "main.pdf", PAPER / "main_final.pdf")
    shutil.copy2(PAPER / "main.pdf", PKG / "SkyGuard_Manuscript.pdf")

    # 2. Clean LaTeX Source Bundle + ZIP
    src_dir = PKG / "SkyGuard_Source_LaTeX"
    if src_dir.exists():
        shutil.rmtree(src_dir)
    (src_dir / "sections").mkdir(parents=True)
    (src_dir / "figures").mkdir(parents=True)
    for f in ["main.tex", "math_commands.tex", "references.bib"]:
        shutil.copy2(PAPER / f, src_dir / f)
    for sf in (PAPER / "sections").glob("*.tex"):
        shutil.copy2(sf, src_dir / "sections" / sf.name)
    shutil.copy2(PAPER / "figures" / "latex_includes.tex", src_dir / "figures" / "latex_includes.tex")
    for ff in ["fig1_architecture.jpg", "fig2_hankou_topology.jpg", "fig3_safety_lifecycle.jpg",
               "fig4_hankou_stochastic_ctm.pdf", "fig5_l4_spatiotemporal_ctm.pdf",
               "fig6_pareto_stability.pdf", "fig7_detection_fusion_perception.pdf", "fig8_voi_and_latency.pdf"]:
        shutil.copy2(PAPER / "figures" / ff, src_dir / "figures" / ff)

    zip_path = PKG / "SkyGuard_Source_LaTeX.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(src_dir.rglob("*")):
            if p.is_file():
                zf.write(p, p.relative_to(PKG))

    # 3. Editable Word DOCX
    cite_order, bib_entries = parse_bib(PAPER / "references.bib")
    build_docx(cite_order, bib_entries, PKG / "SkyGuard_Manuscript.docx")

    # 4. Cover Letter
    cover = """# Submission Cover Letter

**Date:** December 13, 2026  
**From:** Junjie Chen (Corresponding Author), Ziming Gao, and Siyi Tian  
**Affiliation:** School of Physics and Mechanics (Optoelectronic Information Science and Engineering), Wuhan University of Technology, Wuhan 430070, China  
**E-mail (Corresponding Author):** 364633@whut.edu.cn  

**To:** Editor-in-Chief and Associate Editors  
**Target Venue:** *IEEE Transactions on Intelligent Transportation Systems* (current IEEEtran PDF layout)  
*(Note: If submitting via Elsevier Editorial Manager to **Simulation Modelling Practice and Theory (SIMPAT)**, adapt the salutation and upload the accompanying editable `SkyGuard_Manuscript.docx` together with standalone high-resolution figure files from `SkyGuard_Source_LaTeX/figures/`.)*

Dear Editor-in-Chief,

Please find enclosed our original research manuscript titled:

**"Fail-Closed Under Uncertainty: Research Architecture and Multi-Testbed Validation for Safety-Governed Urban Crowd Evacuation Decision Support"**

Large-scale open waterfront and stadium crowd management systems increasingly couple crowd-counting predictors, agentic orchestration tools, and receding-horizon route optimizers. However, when observations become stale, conflicting, or uncalibrated, or when mid-event gate closures invalidate temporal route commitments, optimistic coupling can publish hazardous routes into closed exits, unknown links, or saturated bottlenecks.

This manuscript introduces **SkyGuard**, a *research prototype and fail-closed decision-support architecture*—explicitly scoped as a laboratory decision-support research system rather than a field-certified operational emergency command platform—that enforces strict architectural separation between untrusted estimation/planning modules and deterministic verification:
1. **Deterministic Safety Kernel & Proofs:** An independent 14-family, 33-code constraint validator (`validateSafetyPlan`, reading zero planner self-certification flags) paired with a four-state priority dominance machine (`DEGRADED > REJECT > REROUTE > NORMAL`, Theorems 1–2) and convex error-bound guarantees for conflict-, skew-, and staleness-gated multi-sensor fusion (Theorem 3).
2. **Bounded-Agency Human-in-the-Loop (HITL) Dispatch:** A unified 15-tool Model Context Protocol (MCP) boundary capping autonomous agent execution at `PENDING_APPROVAL`, holding atomic soft resource reservations, enforcing `context_version` staleness locks prior to `assignStaff`, and checking conditional SHA-256 request-fingerprinted idempotency.
3. **Multi-Testbed Reproducibility & Preserved Negative Results:** Across an estimated 44-zone, 78-corridor, 11-exit Hankou Riverfront topology (`verified: false`, 600 frozen V7.5.2 runs + 600 Colab E1 Weidmann flow runs + 120 `SC-5` fault-injection trials + endpoint-parity-verified E3-A replay + 20,000-permutation CUDA L4 Holm audit E3-B), V7.5 8-region stress suites, P2PNet ShanghaiTech Part A empirical residual resampling (540 E2 sweeps + 4.4M-draw / 110M-evaluation CUDA L4 surface E3-C), and 1,200 fair V6.4 Value of Information pairs, SkyGuard quantifies both effective protections and six unredacted negative results—including conditional optimality separation (Proposition 4), `V74_COMMITMENT` `ST-02` regression, fusion availability cost, and unverified external blockers.

We confirm that this manuscript is original, has not been published previously, and is not currently under consideration for publication elsewhere. All authors have read and approved the final manuscript for submission and declare no competing financial or personal interests. All fixed random seeds, SHA-256 hashes, and reproduction instructions are documented in the accompanying `Data_Code_Availability.txt`.

Thank you for your time and consideration.

Sincerely,  
**Junjie Chen** (Corresponding Author), **Ziming Gao**, and **Siyi Tian**  
School of Physics and Mechanics (Optoelectronic Information Science and Engineering)  
Wuhan University of Technology  
Wuhan 430070, China  
E-mail: 364633@whut.edu.cn
"""
    (PKG / "Cover_Letter.md").write_text(cover, encoding="utf-8")

    # 5. Highlights, Keywords & Declarations (Programmatically validated <= 85 chars per Highlight for SIMPAT Guide)
    highlights = [
        "Decouples crowd routing from a 14-family, 33-code fail-closed safety kernel.",
        "Proves unknown-asset exclusion, four-state dominance, and fusion error bounds.",
        "Caps autonomous MCP agents at PENDING_APPROVAL with atomic staff holds.",
        "GPU audits verify 100/100 Holm parity and cut unsafe density error by 25.9x.",
        "Preserves negative stability, VoI efficiency, and rotating-bias findings.",
    ]
    for h in highlights:
        assert len(h) <= 85, f"Highlight exceeds 85 chars ({len(h)}): {h}"

    hl_lines = "\n".join(f"- `{len(h):2d}/85 chars` — {h}" for h in highlights)
    hl_clean = "\n".join(f"- {h}" for h in highlights)

    decl_md = f"""# Highlights, Keywords, and Author Declarations (SIMPAT Guide Verified)

## 1. Research Highlights (Verbatim Upload Copy — Every Bullet Strictly <= 85 Characters Including Spaces)

{hl_clean}

### Character-Count Audit Table
{hl_lines}

---

## 2. Keywords (6 Concise Index Terms)
Crowd evacuation; Fail-closed safety architecture; Cell Transmission Model; Model predictive control; Multi-sensor fusion; Human-in-the-loop autonomy

---

## 3. CRediT Authorship Contribution Statement
- **Junjie Chen:** Conceptualization, Methodology, Software, Formal analysis, Writing – original draft.
- **Ziming Gao:** Validation, Investigation, Writing – review & editing.
- **Siyi Tian:** Data curation, Visualization, Writing – review & editing.

---

## 4. Declaration of Competing Interest
The authors declare that they have no known competing financial interests or personal relationships that could have appeared to influence the work reported in this paper.

---

## 5. Declaration of Generative AI and AI-Assisted Technologies in the Writing Process
During the preparation of this work, the authors used generative AI and large language model coding assistants (including Gemini, Claude, and Codex CLI verification passes) to assist with structural editing of LaTeX text, formatting of publication figure scripts, and automated consistency checking between manuscript claims, proofs, and frozen experimental artifacts. After using these tools, the authors reviewed, verified, and edited the content as needed and take full responsibility for the accuracy, integrity, and originality of the published article. All quantitative findings, statistical permutation audits, and proofs are grounded strictly in executed repository code and verifiable SHA-256-locked data artifacts; no experimental results were fabricated or extrapolated by AI tools.

---

## 6. Funding Statement
This research did not receive any specific grant from funding agencies in the public, commercial, or not-for-profit sectors.

---

## 7. Research Prototype & Non-Certification Scope Notice
All modeled Hankou venue parameters carry `verified: false` (geographically anchored *estimated* topology rather than municipal physical field surveying). The SkyGuard software suite and simulations constitute a research prototype and fail-closed decision-support architecture, **not** an operationally certified emergency command system. External dependencies (AgentArts cloud live tenant, Huawei Ascend NPU/CANN hardware execution, live UAV flight control, live RTSP cameras, and multi-instance container clusters) remain unverified external blockers and are explicitly documented as such.

---

## 8. Pre-Submission Target Format Check (`IEEE T-ITS` vs. `Elsevier SIMPAT`)
- **If submitting to *IEEE Transactions on Intelligent Transportation Systems***: Upload `SkyGuard_Manuscript.pdf` (14-page double-column IEEEtran PDF, 0 errors, 0 overfull warnings, 39/39 cited BibTeX references) or `SkyGuard_Source_LaTeX.zip`, plus `Cover_Letter.md` and `Data_Code_Availability.txt`.
- **If submitting to *Simulation Modelling Practice and Theory (SIMPAT, Elsevier)***:
  - Highlights: **5 bullets, max length `{max(len(h) for h in highlights)}/85` characters** (passes Elsevier SIMPAT strict 3–5 bullets, <= 85 chars/bullet including spaces rule).
  - Manuscript upload: Upload editable `SkyGuard_Manuscript.docx` (complete editable tables, equations, embedded figures, and CRediT section) alongside standalone figure files from `SkyGuard_Source_LaTeX/figures/` (note: if submitting to a strictly single-blind or double-blind SIMPAT track, confirm anonymized vs. non-anonymized cover page preference before uploading).
  - Required standalone declarations included above: CRediT Authorship Statement, Competing Interest, Generative AI Disclosure, Funding, and Data & Code Availability.
"""
    (PKG / "Highlights_Keywords_Declarations.md").write_text(decl_md, encoding="utf-8")

    # 6. Data_Code_Availability.txt (including exact SHA-256 checksums of frozen bundles)
    frozen_e = sorted((ROOT / "evaluation" / "paper_tits_2026").glob("*"))
    frozen_l4 = sorted((ROOT / "evaluation" / "paper_tits_2026_l4").glob("*"))
    e_hashes = "\n".join(f"  {p.name:42s} sha256={sha256_file(p)}" for p in frozen_e if p.is_file())
    l4_hashes = "\n".join(f"  {p.name:42s} sha256={sha256_file(p)}" for p in frozen_l4 if p.is_file())

    dca = f"""================================================================================
SKYGUARD DATA, CODE, RANDOM SEEDS & REPRODUCIBILITY STATEMENT
Manuscript: Fail-Closed Under Uncertainty: Research Architecture and
            Multi-Testbed Validation for Safety-Governed Urban Crowd Evacuation
            Decision Support
Authors:    Junjie Chen (Corresponding Author, 364633@whut.edu.cn),
            Ziming Gao, and Siyi Tian
            School of Physics and Mechanics (Optoelectronic Information Science
            and Engineering), Wuhan University of Technology, Wuhan 430070, China
================================================================================

1. SOURCE CODE & REPOSITORY LINEAGE
--------------------------------------------------------------------------------
- Git Commit Lineage (documented in manuscript & frozen artifacts):
  * V6.4 VoI fair archive anchor:     4025ac1 (stadium-evacuation-v1 scenario)
  * V7.5.2 frozen benchmark anchor:   25c1283
  * Current paper reproduction anchor: 394aee7
- Core Safety Kernel & Bounded-Agency HITL TypeScript Sources:
  * Validator (14 CHECK_NAMES, 33 hard codes): backend/src/services/safety/validator.ts
  * Effective Network Snapshot:                backend/src/services/safety/network.ts
  * Four-State Dominance Machine:              backend/src/services/safety/state-machine.ts
  * Production Request & Snapshot Service:     backend/src/services/safety/decision-service.ts
  * Multi-Sensor Fusion Gate:                  backend/src/services/safety/fusion/fusion.ts
  * Shared 15-Tool MCP Registry & HITL Ops:    backend/src/services/mvp/{{tools.ts,ops.ts,ops/model.ts,agent.ts,budget.ts}}
  * Dynamic Simulator Gate (Hankou V7.5.2):    scripts/simulation/v752/safety.ts

2. SCENARIO PROVENANCE & FIXED RANDOM SEEDS
--------------------------------------------------------------------------------
- Hankou 44-Zone Base Scenario: data/scenarios/hankou-marshland-v752-base.json
  * sha256: {sha256_file(ROOT / "data" / "scenarios" / "hankou-marshland-v752-base.json")}
  * verified: false (estimated 733,600 m^2 floor area, 78 corridors incl. 1 unknown,
    11 exits totaling 8,040 p/min; not municipal field survey data)
- Hankou Stress Overrides: data/scenarios/hankou-v752-stress.json
  * sha256: {sha256_file(ROOT / "data" / "scenarios" / "hankou-v752-stress.json")}
- Fixed Random Seeds & Statistical Parameters:
  * E1 & E3-A Hankou 30-Seed Grid:   seeds 20261201..20261230 (180-min horizon, dt=0.25 min)
  * E1 / E3-B Bootstrap Resamples:   seed=42 (2,000 per-strategy resamples);
                                     seed=99 (2,000 paired diff resamples)
  * E1 / E3-B Permutation Tests:     seed=99 (frozen 2,000) & CUDA L4 20,000 sign-flip
                                     permutations across 100-test Holm family (alpha=0.05)
  * E1 SC-5 Fault Location Note:     seed ^ hash(fcls) in Python; per-node positions vary by
                                     PYTHONHASHSEED while total 120/120 blocks remain invariant
  * E3-C GPU Monte Carlo Grid:       4,400,000 empirical-residual draws (176,000 x 25 p_fault)
                                     reused across 25 nested confidence thresholds (110M evals)
  * V6.4 Fair VoI Cluster Bootstrap: 1,200 paired trials (30x40), 2-stage cluster bootstrap
                                     (1,000 iterations, seed=29)

3. SHA-256 VERIFIED EXPERIMENT ARTIFACTS
--------------------------------------------------------------------------------
[Frozen Core & Colab E1/E2 Bundle: evaluation/paper_tits_2026/]
{e_hashes}

[Colab Host & NVIDIA L4 Supplementary Audit: evaluation/paper_tits_2026_l4/]
{l4_hashes}

[Additional Frozen Repository Archives Cited]
  * evaluation/realworld_hankou/v752/benchmark-summary.json
  * evaluation/v75/v75-final-20261110/{{detection,stability,multiobjective,fusion}}_summary.json
  * evaluation/v75/v75-final-20261110/ascend/onnx_cpu_benchmark.json
  * evaluation/real-data/RESULTS.json
  * evaluation/voi-v2/2026-11-08T17-00-16-896Z/experiment_a_fair.json
  * evaluation/v62/experiment_a_multi_region_30seeds.json

4. EXACT REPRODUCTION COMMANDS
--------------------------------------------------------------------------------
- Safety Kernel & MVP Regression Suites:
    npm test
    npm run build
- Supplementary E1 / E2 Execution & E3 NVIDIA L4 Audit:
    python evaluation/paper_tits_2026/run_colab_e1_hankou_ctm.py
    python evaluation/paper_tits_2026_l4/run_colab_l4_supplementary.py
- Publication Figure & Manuscript Build Pipeline:
    python paper/figures/build_fig2_hybrid.py
    python paper/figures/patch_fig1_fig3.py
    python paper/figures/generate_paper_figures.py
    python paper/scripts/build_claim_evidence_map.py
    python paper/scripts/check_compile.py

5. COMPUTE PROVENANCE & THIRD-PARTY DATASET EXCLUSIONS
--------------------------------------------------------------------------------
- Local Host: Windows, Node.js v24.19.0, AMD Ryzen 7 7745HX, Python 3.13.7, PyTorch 2.14.0+cpu
- Colab L4 VM: NVIDIA L4 (23,034 MiB), CUDA 13.0, Driver 580.82.07, Intel Xeon 2.20 GHz,
               Python 3.13.18, PyTorch 2.14.1+cu130, NumPy 2.4.6
- Colab E1/E2 CPU VM: colab2 session skyguard-tits (CPU SKU not recorded in metadata)
- Dataset Redistribution Note: ShanghaiTech Part A raw images (182 test images, license
  UNVERIFIED) and third-party official P2PNet weights (SHTechA.pth) are not redistributed
  in this repository; only summarized relative-residual tables and test metrics are included.
- Unverified External Subsystems: AgentArts cloud live tenant (not_configured), Ascend
  NPU/CANN hardware (npu-smi/atc absent), live UAV flight, live RTSP cameras, Docker daemon.
================================================================================
"""
    (PKG / "Data_Code_Availability.txt").write_text(dca, encoding="utf-8")

    # 7. README checklist
    items = [
        PKG / "SkyGuard_Manuscript.pdf",
        PKG / "SkyGuard_Manuscript.docx",
        PKG / "SkyGuard_Source_LaTeX.zip",
        PKG / "Cover_Letter.md",
        PKG / "Data_Code_Availability.txt",
        PKG / "Highlights_Keywords_Declarations.md",
    ]
    inv = "\n".join(f"- `{p.name}` ({p.stat().st_size:,} bytes, sha256 `{sha256_file(p)[:12]}...`)" for p in items)
    readme = f"""# SkyGuard Submission Package (Ready for Author Confirmation)

**Authors:** Junjie Chen (Corresponding Author, `364633@whut.edu.cn`), Ziming Gao, and Siyi Tian  
**Affiliation:** School of Physics and Mechanics (Optoelectronic Information Science and Engineering), Wuhan University of Technology, Wuhan 430070, China

## Package Inventory
{inv}
- `SkyGuard_Source_LaTeX/` (uncompressed LaTeX sources + high-res Fig. 1–3 JPG & Fig. 4–8 PDF)

## Pre-Upload Author Confirmation Checklist
1. Confirm co-author details (`Junjie Chen`, `Ziming Gao`, `Siyi Tian`, shared affiliation above, corresponding email `364633@whut.edu.cn`; Ziming Gao and Siyi Tian do not need pre-registered portal accounts or ORCIDs—simply enter their names, shared affiliation, and contact emails when adding co-authors in the portal form).
2. Choose target journal track:
   - **IEEE T-ITS:** Upload `SkyGuard_Manuscript.pdf` (14p, 0 errors, 0 overfull warnings) or `SkyGuard_Source_LaTeX.zip` + `Cover_Letter.md` + `Data_Code_Availability.txt`.
   - **Elsevier SIMPAT:** Upload `SkyGuard_Manuscript.docx` + separate figure files (`SkyGuard_Source_LaTeX/figures/`) + copy the 5 Highlights (`<= 85` chars each), CRediT statement, and Declarations from `Highlights_Keywords_Declarations.md`.
"""
    (PKG / "README_SUBMISSION_CHECKLIST.md").write_text(readme, encoding="utf-8")
    print("Submission package successfully built at:", PKG)


if __name__ == "__main__":
    main()
