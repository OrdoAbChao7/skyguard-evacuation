#!/usr/bin/env python3
"""
1. Composite lossless high-res figures onto gflow-generated slides 12 and 17.
2. Render matching Huawei ICT Competition style slides 18-25 (with real project
   figures/screenshots + clean visual placeholder frames for patent/copyright/paper)
   via Playwright Chromium at exact 1376x768 PNG.
"""

from __future__ import annotations

import base64
import json
import shutil
import time
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright


REPO_ROOT = Path(__file__).resolve().parent.parent
SLIDES_DIR = REPO_ROOT / "submission" / "ppt_slides_gflow"
BACKUP_DIR = SLIDES_DIR / "raw_backup"
MANIFEST_PATH = SLIDES_DIR / "manifest.json"
TMP_DIR = REPO_ROOT / "tmp" / "pdfs"

FIGURES_DIR = REPO_ROOT / "submission" / "figures"
SCREENSHOTS_DIR = REPO_ROOT / "submission" / "screenshots_annotated"

SLIDE_W = 1376
SLIDE_H = 768

SECTIONS = [
    "项目背景",
    "总体设计",
    "技术创新",
    "平台适配与安全",
    "项目进展与展望",
]


def data_uri(path: Path) -> str:
    ext = path.suffix.lower().lstrip(".")
    mime = "image/jpeg" if ext in {"jpg", "jpeg"} else f"image/{ext}"
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def backup_raw(slide_path: Path) -> Path:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    dst = BACKUP_DIR / slide_path.name
    if not dst.exists():
        shutil.copy2(slide_path, dst)
    return dst


def paste_fit(canvas: Image.Image, asset_path: Path, box: tuple[int, int, int, int], pad: int = 4) -> None:
    x0, y0, x1, y1 = box
    draw = ImageDraw.Draw(canvas)
    draw.rectangle([x0, y0, x1, y1], fill=(255, 255, 255))

    avail_w = max(10, (x1 - x0) - 2 * pad)
    avail_h = max(10, (y1 - y0) - 2 * pad)
    with Image.open(asset_path) as raw_im:
        if raw_im.mode in ("RGBA", "LA") or (raw_im.mode == "P" and "transparency" in raw_im.info):
            bg = Image.new("RGBA", raw_im.size, (255, 255, 255, 255))
            rgba = raw_im.convert("RGBA")
            im = Image.alpha_composite(bg, rgba).convert("RGB")
        else:
            im = raw_im.convert("RGB")
        scale = min(avail_w / im.width, avail_h / im.height)
        nw = max(1, int(round(im.width * scale)))
        nh = max(1, int(round(im.height * scale)))
        resized = im.resize((nw, nh), Image.Resampling.LANCZOS)
        px = x0 + (x1 - x0 - nw) // 2
        py = y0 + (y1 - y0 - nh) // 2
        canvas.paste(resized, (px, py))


def composite_slides_12_and_17() -> None:
    # Slide 12: composite fig3 into left card area
    s12_path = SLIDES_DIR / "slide_12.png"
    raw12 = backup_raw(s12_path)
    with Image.open(raw12) as im12:
        canvas12 = im12.convert("RGB")
    paste_fit(canvas12, FIGURES_DIR / "fig3_safety_statemachine_and_reservation.png", (34, 146, 774, 650), pad=6)
    canvas12.save(s12_path, format="PNG")
    print(f"[Composite] Updated {s12_path.name} with fig3")

    # Slide 17: composite fig4a (top-left) and fig4b (bottom-right)
    s17_path = SLIDES_DIR / "slide_17.png"
    raw17 = backup_raw(s17_path)
    with Image.open(raw17) as im17:
        canvas17 = im17.convert("RGB")
    paste_fit(canvas17, FIGURES_DIR / "fig4a_latency_and_voi.png", (14, 122, 686, 444), pad=4)
    paste_fit(canvas17, FIGURES_DIR / "fig4b_stability_and_fusion.png", (612, 424, 1362, 758), pad=4)
    canvas17.save(s17_path, format="PNG")
    print(f"[Composite] Updated {s17_path.name} with fig4a + fig4b")


def header_html(title: str, active_section: str) -> str:
    nav_items = []
    for sec in SECTIONS:
        cls = "nav-item active" if sec == active_section else "nav-item"
        nav_items.append(f'<span class="{cls}">{sec}</span>')
    return f"""
    <header class="slide-header">
      <div class="slide-title">{title}</div>
      <nav class="slide-nav">{''.join(nav_items)}</nav>
    </header>
    <div class="header-rule"></div>
    """


def mountain_bg_svg() -> str:
    return """
    <svg class="mountain-bg" viewBox="0 0 1376 300" preserveAspectRatio="none">
      <defs>
        <linearGradient id="mGrad1" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#D4DDF6" stop-opacity="0.72"/>
          <stop offset="100%" stop-color="#EEF2FC" stop-opacity="0.22"/>
        </linearGradient>
        <linearGradient id="mGrad2" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#B9C7EF" stop-opacity="0.58"/>
          <stop offset="100%" stop-color="#E5EBF9" stop-opacity="0.16"/>
        </linearGradient>
      </defs>
      <polygon points="0,300 0,255 170,228 330,248 530,192 700,218 930,136 1120,178 1280,98 1376,125 1376,300" fill="url(#mGrad1)"/>
      <polygon points="0,300 0,275 210,256 410,264 620,212 810,236 1020,162 1210,196 1376,138 1376,300" fill="url(#mGrad2)"/>
      <polyline points="0,282 140,262 290,268 470,224 630,236 820,168 985,186 1175,112 1320,132 1376,118"
                fill="none" stroke="#5A8DEE" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round" opacity="0.75"/>
    </svg>
    """


def runner_emblem_svg(small: bool = False) -> str:
    cls = "runner-mini" if small else "runner-hero"
    return f"""
    <svg class="{cls}" viewBox="0 0 490 250" xmlns="http://www.w3.org/2000/svg">
      <defs>
        <linearGradient id="shieldGrad" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="#22D3EE"/>
          <stop offset="52%" stop-color="#3B82F6"/>
          <stop offset="100%" stop-color="#6366F1"/>
        </linearGradient>
        <linearGradient id="runnerGrad" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="#06B6D4"/>
          <stop offset="100%" stop-color="#4F46E5"/>
        </linearGradient>
      </defs>
      <!-- Geometric faceted shield -->
      <polygon points="118,24 195,46 188,142 118,208 48,142 41,46" fill="url(#shieldGrad)" opacity="0.18"/>
      <polygon points="118,32 186,52 180,138 118,196 56,138 50,52" fill="none" stroke="url(#shieldGrad)" stroke-width="3.5"/>
      <polygon points="118,32 118,196 56,138 50,52" fill="#06B6D4" opacity="0.14"/>
      <polygon points="118,32 186,52 180,138 118,196" fill="#3B82F6" opacity="0.12"/>
      <!-- Facet lines inside shield -->
      <polyline points="50,52 118,92 186,52" fill="none" stroke="#38BDF8" stroke-width="1.4" opacity="0.7"/>
      <polyline points="56,138 118,92 180,138" fill="none" stroke="#6366F1" stroke-width="1.4" opacity="0.6"/>
      <!-- Tech keywords inside shield -->
      <text x="118" y="64" text-anchor="middle" font-size="13" font-weight="800" fill="#1E3A8A">AgentArts</text>
      <text x="90" y="84" text-anchor="middle" font-size="11" font-weight="700" fill="#0369A1">MCP</text>
      <text x="145" y="86" text-anchor="middle" font-size="12" font-weight="800" fill="#4338CA">VoI</text>
      <text x="118" y="108" text-anchor="middle" font-size="13" font-weight="800" fill="#0F172A">TEN-MCF</text>
      <text x="88" y="128" text-anchor="middle" font-size="11" font-weight="700" fill="#1D4ED8">MPC</text>
      <text x="146" y="128" text-anchor="middle" font-size="10.5" font-weight="800" fill="#0F766E">Fail-Closed</text>
      <text x="98" y="149" text-anchor="middle" font-size="11" font-weight="800" fill="#3730A3">RBAC</text>
      <text x="144" y="150" text-anchor="middle" font-size="10.5" font-weight="700" fill="#0284C7">Ascend</text>
      <text x="118" y="172" text-anchor="middle" font-size="11" font-weight="800" fill="#1E40AF">RAG · Audit</text>
      <!-- Dynamic striding polygon silhouette -->
      <g fill="url(#runnerGrad)" opacity="0.9">
        <circle cx="236" cy="46" r="14"/>
        <polygon points="222,64 252,72 242,126 212,118"/>
        <polygon points="248,74 282,92 276,104 242,88"/>
        <polygon points="218,74 188,96 196,106 225,86"/>
        <polygon points="214,120 184,174 198,180 228,128"/>
        <polygon points="236,124 268,176 254,184 224,132"/>
        <polygon points="184,174 166,216 178,220 198,180"/>
        <polygon points="256,180 278,222 266,226 246,184"/>
      </g>
      <!-- Right stacked motto -->
      <text x="304" y="96" font-size="22" font-weight="900" fill="#06B6D4" letter-spacing="0.5">CONNECTION</text>
      <text x="304" y="130" font-size="24" font-weight="900" fill="#4F46E5" letter-spacing="0.8">SAFETY</text>
      <text x="304" y="164" font-size="24" font-weight="900" fill="#6D28D9" letter-spacing="0.8">FUTURE</text>
    </svg>
    """


def build_slides_18_25_html() -> str:
    fig2_uri = data_uri(FIGURES_DIR / "fig2_agentarts_workflow.png")
    fig6_uri = data_uri(FIGURES_DIR / "fig6_commercial_roi.png")
    shot_live_uri = data_uri(SCREENSHOTS_DIR / "01-live-overview.png")
    shot_plan_uri = data_uri(SCREENSHOTS_DIR / "02-plan-simulation.png")
    shot_audit_uri = data_uri(SCREENSHOTS_DIR / "03-audit-agent-trace.png")

    css = """
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      background: #CBD5E1;
      font-family: "Microsoft YaHei", "PingFang SC", "SimHei", "Segoe UI", sans-serif;
      color: #1E293B;
      -webkit-font-smoothing: antialiased;
    }
    .slide {
      width: 1376px;
      height: 768px;
      background: #FFFFFF;
      position: relative;
      overflow: hidden;
      display: flex;
      flex-direction: column;
      margin: 0 auto 24px auto;
    }
    .slide-header {
      height: 78px;
      padding: 14px 44px 6px 44px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex-shrink: 0;
    }
    .slide-title {
      font-size: 34px;
      font-weight: 800;
      color: #6E73E8;
      letter-spacing: -0.3px;
    }
    .slide-nav {
      display: flex;
      align-items: center;
      gap: 18px;
    }
    .nav-item {
      font-size: 17px;
      font-weight: 700;
      color: #6E73E8;
      padding: 6px 14px;
      border-radius: 999px;
      white-space: nowrap;
    }
    .nav-item.active {
      background: #6E73E8;
      color: #FFFFFF;
    }
    .header-rule {
      margin: 0 44px;
      height: 3px;
      background: #6E73E8;
      border-radius: 2px;
      flex-shrink: 0;
    }
    .body {
      flex: 1;
      min-height: 0;
      padding: 18px 44px 22px 44px;
      position: relative;
      display: flex;
      flex-direction: column;
      z-index: 2;
      overflow: hidden;
    }
    .mono { font-family: "Consolas", "Courier New", monospace; }
    .red { color: #D92626; font-weight: 800; }
    .indigo { color: #5E3A9B; font-weight: 800; }
    .teal { color: #0F766E; font-weight: 800; }
    .bottom-bar {
      height: 54px;
      background: #6E73E8;
      color: #FFFFFF;
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 23px;
      font-weight: 800;
      letter-spacing: 0.3px;
      flex-shrink: 0;
      padding: 0 32px;
    }
    .gold { color: #FFD147; }

    /* Slide 18 */
    .p18-strip {
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 12px;
      margin-bottom: 14px;
    }
    .p18-pill {
      background: #EEF1FC;
      border: 1.5px solid #C7CEFA;
      color: #1E293B;
      padding: 7px 16px;
      border-radius: 999px;
      font-size: 15px;
      font-weight: 700;
    }
    .p18-arrow {
      color: #6E73E8;
      font-size: 20px;
      font-weight: 900;
    }
    .p18-main {
      flex: 1;
      display: grid;
      grid-template-columns: 67% 31%;
      gap: 2%;
      min-height: 0;
    }
    .img-card {
      background: #FFFFFF;
      border: 1.5px solid #D8DEF8;
      border-radius: 16px;
      padding: 10px;
      box-shadow: 0 6px 18px rgba(100, 110, 220, 0.08);
      display: flex;
      align-items: center;
      justify-content: center;
      overflow: hidden;
    }
    .img-card img {
      max-width: 100%;
      max-height: 100%;
      object-fit: contain;
      display: block;
    }
    .mcp-stack {
      border: 2px dashed #6E73E8;
      background: #F7F8FE;
      border-radius: 16px;
      padding: 16px 16px;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
    }
    .mcp-title {
      background: #6E73E8;
      color: #FFFFFF;
      text-align: center;
      font-size: 18px;
      font-weight: 800;
      padding: 8px 14px;
      border-radius: 999px;
      margin-bottom: 6px;
    }
    .mcp-badge {
      background: #FFFFFF;
      border: 1px solid #D7DDF8;
      border-left: 5px solid #6E73E8;
      border-radius: 10px;
      padding: 11px 13px;
      box-shadow: 0 3px 10px rgba(30, 41, 59, 0.05);
    }
    .mcp-badge.warn {
      border-left-color: #D92626;
      background: #FFF9F7;
    }
    .mcp-badge h4 {
      font-size: 15px;
      font-weight: 800;
      color: #312E81;
      margin-bottom: 4px;
    }
    .mcp-badge.warn h4 { color: #B91C1C; }
    .mcp-badge p {
      font-size: 13.5px;
      line-height: 1.45;
      color: #334155;
      font-weight: 600;
    }

    /* Slide 19 */
    .p19-wrap {
      flex: 1;
      display: flex;
      flex-direction: column;
      gap: 16px;
    }
    .p19-section {
      background: #F0F2FC;
      border: 1.5px solid #D7DEF9;
      border-radius: 18px;
      padding: 16px 20px;
      flex: 1;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
    }
    .p19-sec-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 10px;
    }
    .p19-sec-title {
      font-size: 20px;
      font-weight: 800;
      color: #1E293B;
    }
    .tag-ok {
      background: #DCFCE7;
      color: #166534;
      border: 1px solid #86EFAC;
      padding: 4px 12px;
      border-radius: 999px;
      font-size: 13.5px;
      font-weight: 800;
    }
    .tag-honest {
      background: #FEF3C7;
      color: #92400E;
      border: 1px solid #FCD34D;
      padding: 4px 12px;
      border-radius: 999px;
      font-size: 13.5px;
      font-weight: 800;
    }
    .p19-grid-4 {
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      gap: 14px;
      flex: 1;
    }
    .p19-card {
      background: #FFFFFF;
      border: 1px solid #DCE2FA;
      border-radius: 12px;
      padding: 14px 14px;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      box-shadow: 0 3px 10px rgba(30, 41, 59, 0.04);
    }
    .p19-card-top {
      display: flex;
      align-items: center;
      gap: 8px;
      margin-bottom: 6px;
    }
    .p19-num {
      width: 26px;
      height: 26px;
      border-radius: 7px;
      background: #6E73E8;
      color: #FFFFFF;
      font-weight: 800;
      font-size: 14px;
      display: flex;
      align-items: center;
      justify-content: center;
      flex-shrink: 0;
    }
    .p19-card h4 { font-size: 16px; font-weight: 800; color: #1E293B; }
    .p19-card p { font-size: 13.5px; line-height: 1.5; color: #334155; font-weight: 500; }
    .p19-metric {
      margin-top: 8px;
      background: #F4F6FD;
      border-radius: 8px;
      padding: 5px 9px;
      font-size: 13px;
      font-weight: 700;
      color: #4338CA;
    }
    .p19-grid-2 {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 18px;
      flex: 1;
    }
    .ascend-box {
      background: #FFFFFF;
      border-radius: 14px;
      padding: 14px 18px;
      border: 1.5px solid #DCE2FA;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
    }
    .ascend-box.blocked {
      border-color: #FCA5A5;
      background: #FFFCFB;
    }
    .ascend-box h4 {
      font-size: 17px;
      font-weight: 800;
      margin-bottom: 8px;
      display: flex;
      align-items: center;
      gap: 8px;
    }
    .ascend-list {
      list-style: none;
      display: flex;
      flex-direction: column;
      gap: 7px;
      font-size: 14px;
      line-height: 1.45;
      color: #1E293B;
      font-weight: 600;
    }

    /* Slide 20 */
    .mountain-bg {
      position: absolute;
      left: 0;
      bottom: 0;
      width: 1376px;
      height: 300px;
      z-index: 1;
      pointer-events: none;
    }
    .p20-timeline {
      position: relative;
      flex: 1;
      z-index: 2;
    }
    .ms-item {
      position: absolute;
      width: 286px;
      background: rgba(255, 255, 255, 0.9);
      border: 1.5px solid #D7DDF8;
      border-radius: 14px;
      padding: 14px 16px;
      box-shadow: 0 6px 16px rgba(90, 110, 210, 0.08);
    }
    .ms-date {
      font-size: 16px;
      font-weight: 900;
      color: #5E3A9B;
      margin-bottom: 6px;
    }
    .ms-desc {
      font-size: 14px;
      line-height: 1.5;
      color: #1E293B;
      font-weight: 600;
    }
    .ms-pin {
      position: absolute;
      width: 2px;
      background: #5A8DEE;
    }
    .ms-dot {
      position: absolute;
      width: 11px;
      height: 11px;
      border-radius: 50%;
      background: #5A8DEE;
      border: 2px solid #FFFFFF;
      box-shadow: 0 0 0 2px #5A8DEE;
      left: -4.5px;
      top: -5px;
    }

    /* Slide 21 & 22 */
    .p21-grid {
      flex: 1;
      display: grid;
      grid-template-columns: 37% 60%;
      gap: 3%;
      align-items: center;
      z-index: 2;
    }
    .p21-left h3 {
      font-size: 25px;
      font-weight: 900;
      color: #1E293B;
      margin-bottom: 14px;
      line-height: 1.35;
    }
    .p21-left p {
      font-size: 16.5px;
      line-height: 1.7;
      color: #334155;
      font-weight: 600;
      margin-bottom: 16px;
    }
    .stat-chips {
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
    }
    .stat-chip {
      background: #EEF1FC;
      border: 1.5px solid #C7CEFA;
      color: #312E81;
      padding: 7px 14px;
      border-radius: 10px;
      font-size: 14px;
      font-weight: 800;
    }
    .p21-right {
      display: flex;
      flex-direction: column;
      gap: 14px;
    }
    .proof-card {
      background: rgba(255, 255, 255, 0.96);
      border: 1.5px solid #D5DCF8;
      border-radius: 14px;
      padding: 14px 18px;
      box-shadow: 0 6px 18px rgba(30, 41, 59, 0.06);
      display: grid;
      grid-template-columns: 1fr 220px;
      gap: 16px;
      align-items: center;
    }
    .proof-card.wide-only {
      grid-template-columns: 1fr;
    }
    .proof-card h4 {
      font-size: 17px;
      font-weight: 800;
      color: #312E81;
      margin-bottom: 6px;
    }
    .proof-card p {
      font-size: 13.8px;
      line-height: 1.52;
      color: #334155;
      font-weight: 600;
    }
    .placeholder-slot {
      height: 112px;
      border: 2px dashed #7B7EE8;
      background: #F4F6FE;
      border-radius: 10px;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      text-align: center;
      padding: 8px 10px;
      color: #4338CA;
    }
    .placeholder-slot .ph-tag {
      font-size: 11.5px;
      font-weight: 800;
      background: #E0E4FC;
      padding: 2px 8px;
      border-radius: 999px;
      margin-bottom: 5px;
    }
    .placeholder-slot .ph-title {
      font-size: 13px;
      font-weight: 800;
      line-height: 1.35;
    }
    .placeholder-slot .ph-sub {
      font-size: 11px;
      color: #64748B;
      margin-top: 3px;
      font-weight: 600;
    }

    /* Slide 22 */
    .p22-grid {
      flex: 1;
      display: grid;
      grid-template-columns: 44% 53%;
      gap: 3%;
      align-items: center;
      z-index: 2;
    }
    .doc-stack {
      position: relative;
      height: 550px;
    }
    .doc-sheet {
      position: absolute;
      background: #FFFFFF;
      border: 1.5px solid #CBD5E1;
      border-radius: 10px;
      box-shadow: 0 10px 26px rgba(15, 23, 42, 0.11);
      padding: 18px 20px;
    }
    .doc-back {
      top: 6px;
      left: 0;
      width: 350px;
      height: 455px;
      z-index: 1;
    }
    .doc-front {
      bottom: 8px;
      right: 0;
      width: 355px;
      height: 445px;
      z-index: 2;
      border-color: #A5B4FC;
    }
    .doc-badge {
      display: inline-block;
      font-size: 11.5px;
      font-weight: 800;
      padding: 3px 9px;
      border-radius: 6px;
      background: #EEF2FF;
      color: #4338CA;
      margin-bottom: 8px;
    }
    .doc-badge.ph {
      background: #FEF3C7;
      color: #92400E;
      border: 1px dashed #F59E0B;
    }
    .doc-title {
      font-size: 15.5px;
      font-weight: 800;
      color: #0F172A;
      line-height: 1.38;
      margin-bottom: 8px;
    }
    .doc-cols {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 10px;
      font-size: 11px;
      line-height: 1.45;
      color: #475569;
    }
    .doc-line {
      height: 7px;
      background: #E2E8F0;
      border-radius: 3px;
      margin-bottom: 5px;
    }
    .p22-right {
      display: flex;
      flex-direction: column;
      gap: 18px;
    }
    .p22-card {
      background: rgba(255, 255, 255, 0.96);
      border: 1.5px solid #D5DCF8;
      border-radius: 16px;
      padding: 18px 22px;
      box-shadow: 0 6px 18px rgba(30, 41, 59, 0.06);
    }
    .p22-card h3 {
      font-size: 20px;
      font-weight: 900;
      color: #5E3A9B;
      margin-bottom: 10px;
    }
    .p22-card ul {
      padding-left: 18px;
      display: flex;
      flex-direction: column;
      gap: 7px;
      font-size: 15px;
      line-height: 1.55;
      color: #1E293B;
      font-weight: 600;
    }

    /* Slide 23 */
    .p23-main {
      flex: 1;
      height: 100%;
      display: grid;
      grid-template-columns: 67% 31%;
      gap: 2%;
      min-height: 0;
    }
    .p23-shots {
      display: grid;
      grid-template-columns: 1fr 1fr;
      grid-template-rows: calc(52% - 6px) calc(48% - 6px);
      gap: 12px;
      height: 100%;
      min-height: 0;
    }
    .shot-box {
      background: #FFFFFF;
      border: 1.5px solid #D5DCF8;
      border-radius: 14px;
      padding: 7px;
      box-shadow: 0 5px 16px rgba(30, 41, 59, 0.06);
      display: flex;
      flex-direction: column;
      min-height: 0;
      overflow: hidden;
    }
    .shot-box.wide {
      grid-column: 1 / span 2;
    }
    .shot-img-wrap {
      flex: 1;
      min-height: 0;
      display: flex;
      align-items: center;
      justify-content: center;
      overflow: hidden;
      border-radius: 8px;
      background: #F8FAFC;
    }
    .shot-img-wrap img {
      max-width: 100%;
      max-height: 100%;
      object-fit: contain;
    }
    .shot-cap {
      margin-top: 5px;
      background: #EEF1FC;
      color: #312E81;
      font-size: 12.5px;
      font-weight: 800;
      text-align: center;
      padding: 4px 10px;
      border-radius: 8px;
      flex-shrink: 0;
    }
    .p23-loop {
      background: #F0F2FC;
      border: 1.5px solid #D5DCF8;
      border-radius: 16px;
      padding: 12px 14px;
      height: 100%;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      min-height: 0;
    }
    .loop-title {
      background: #6E73E8;
      color: #FFFFFF;
      text-align: center;
      font-size: 16px;
      font-weight: 800;
      padding: 7px 12px;
      border-radius: 999px;
      flex-shrink: 0;
    }
    .loop-step {
      background: #FFFFFF;
      border: 1px solid #D7DDF8;
      border-radius: 10px;
      padding: 8px 11px;
      font-size: 12.6px;
      line-height: 1.42;
      color: #1E293B;
      font-weight: 600;
    }
    .loop-step strong { color: #4338CA; font-weight: 800; }
    .loop-arrow {
      text-align: center;
      color: #6E73E8;
      font-size: 13px;
      font-weight: 900;
      line-height: 0.9;
    }
    .loop-note {
      background: #FFFBEB;
      border: 1px solid #FDE68A;
      color: #92400E;
      border-radius: 9px;
      padding: 7px 9px;
      font-size: 11.8px;
      line-height: 1.38;
      font-weight: 700;
    }

    /* Slide 24 */
    .p24-top {
      height: 318px;
      background: #FFFFFF;
      border: 1.5px solid #D5DCF8;
      border-radius: 16px;
      padding: 8px 14px;
      box-shadow: 0 4px 14px rgba(30, 41, 59, 0.05);
      display: flex;
      align-items: center;
      justify-content: center;
      margin-bottom: 12px;
      flex-shrink: 0;
    }
    .p24-top img {
      max-width: 100%;
      max-height: 100%;
      object-fit: contain;
    }
    .p24-cards {
      flex: 1;
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 22px;
      min-height: 0;
    }
    .folder-card {
      position: relative;
      background: #FFFFFF;
      border: 3px solid #7B7EE8;
      border-radius: 16px;
      padding: 40px 18px 10px 18px;
      box-shadow: 0 8px 20px rgba(100, 110, 220, 0.12);
      display: flex;
      flex-direction: column;
      justify-content: center;
    }
    .folder-tab {
      position: absolute;
      top: -3px;
      left: -3px;
      background: #7B7EE8;
      color: #FFFFFF;
      font-size: 18px;
      font-weight: 800;
      padding: 7px 20px 7px 16px;
      border-radius: 14px 0 18px 0;
    }
    .folder-card ul {
      padding-left: 18px;
      display: flex;
      flex-direction: column;
      gap: 7px;
      font-size: 13.8px;
      line-height: 1.42;
      color: #1E293B;
      font-weight: 600;
    }
    .p24-disclaimer {
      margin-top: 10px;
      background: #F1F5F9;
      border-radius: 8px;
      padding: 6px 14px;
      font-size: 13px;
      color: #475569;
      font-weight: 700;
      text-align: center;
    }

    /* Slide 25: Thanks */
    .slide-thanks {
      background: #F6F7FC;
      align-items: center;
      justify-content: space-between;
      padding: 36px 52px 28px 52px;
    }
    .wave-bg {
      position: absolute;
      inset: 0;
      width: 100%;
      height: 100%;
      z-index: 1;
      pointer-events: none;
    }
    .thanks-top {
      position: relative;
      z-index: 2;
      width: 100%;
      display: flex;
      justify-content: space-between;
      align-items: center;
    }
    .thanks-tag {
      font-size: 18px;
      font-weight: 800;
      color: #5E3A9B;
      background: rgba(255, 255, 255, 0.78);
      border: 1.5px solid #D8CEFA;
      padding: 6px 16px;
      border-radius: 999px;
    }
    .thanks-center {
      position: relative;
      z-index: 2;
      text-align: center;
      margin-top: 10px;
    }
    .thanks-big {
      font-size: 76px;
      font-weight: 900;
      color: #5E3A9B;
      letter-spacing: 5px;
      line-height: 1.05;
    }
    .thanks-sub {
      margin-top: 10px;
      font-size: 22px;
      font-weight: 700;
      color: #4338CA;
    }
    .thanks-pill {
      margin-top: 10px;
      display: inline-block;
      background: #E4E7FA;
      color: #3730A3;
      font-size: 14.5px;
      font-weight: 700;
      padding: 5px 16px;
      border-radius: 999px;
    }
    .runner-hero {
      position: relative;
      z-index: 2;
      width: 590px;
      height: 290px;
    }
    .runner-mini {
      position: absolute;
      left: 24px;
      bottom: 18px;
      width: 150px;
      height: 95px;
      z-index: 3;
      opacity: 0.92;
    }
    .ic-future {
      position: absolute;
      right: 40px;
      bottom: 24px;
      z-index: 3;
      font-size: 24px;
      font-weight: 900;
      letter-spacing: 0.3px;
    }
    """

    # Slide 18
    s18 = f"""
    <section class="slide" id="slide-18">
      {header_html("AgentArts 契约适配与 MCP 生态", "平台适配与安全")}
      <div class="body">
        <div class="p18-strip">
          <div class="p18-pill mono">POST /runtimes/{{runtime_name}}/invocations</div>
          <span class="p18-arrow">→</span>
          <div class="p18-pill">x-hw-agentarts-session-id + SSE 流式解析 + 5xx 有界重试</div>
          <span class="p18-arrow">→</span>
          <div class="p18-pill">本地 ToolRegistry 安全围栏（遇批即断 · 绝不越权）</div>
        </div>
        <div class="p18-main">
          <div class="img-card"><img src="{fig2_uri}" alt="AgentArts Workflow"></div>
          <div class="mcp-stack">
            <div class="mcp-title">15 项统一 MCP 工具生态</div>
            <div class="mcp-badge">
              <h4>官方协议栈与双传输</h4>
              <p><span class="mono">@modelcontextprotocol/sdk v1.32.2</span>，支持 <span class="mono">stdio</span> 与 Streamable HTTP <span class="mono">POST /mcp</span> 共用 <span class="mono">MvpService</span> 单例</p>
            </div>
            <div class="mcp-badge">
              <h4>三层权限分级工具</h4>
              <p>态势/场馆查询 · 预测与 VoI 分析 · 仅输出 <span class="mono">PENDING_APPROVAL</span> 待审批工单提案</p>
            </div>
            <div class="mcp-badge">
              <h4>Schema 与幂等防护</h4>
              <p>全部工具统一声明角色、Zod 参数校验、执行超时与 JSONL 全链路审计留痕</p>
            </div>
            <div class="mcp-badge warn">
              <h4>越权拦截 & 诚实接入边界</h4>
              <p><span class="mono">agent</span> 调 <span class="mono">submit_worker_feedback</span> 返回 <span class="mono">FORBIDDEN</span>；已完成官方契约与本地 Stub 测试，真实云租户待接入</p>
            </div>
          </div>
        </div>
      </div>
    </section>
    """

    # Slide 19
    s19 = f"""
    <section class="slide" id="slide-19">
      {header_html("安全护栏加固与昇腾推理契约", "平台适配与安全")}
      <div class="body">
        <div class="p19-wrap">
          <div class="p19-section">
            <div class="p19-sec-head">
              <div class="p19-sec-title">确定性安全防线与单实例持久化</div>
              <span class="tag-ok">✓ 本机全量测试与故障注入已实测验证</span>
            </div>
            <div class="p19-grid-4">
              <div class="p19-card">
                <div>
                  <div class="p19-card-top"><span class="p19-num">1</span><h4>14 维独立校验器</h4></div>
                  <p>纯函数独立重建容量与拓扑硬约束，严禁读取规划器 <span class="mono">plan.status</span>，彻底杜绝规划器自我认证。</p>
                </div>
                <div class="p19-metric">故障注入 5/5 检出 · 均值 0.037ms</div>
              </div>
              <div class="p19-card">
                <div>
                  <div class="p19-card-top"><span class="p19-num">2</span><h4>四态确定性状态机</h4></div>
                  <p>固定优先级 <span class="mono">DEGRADED &gt; REJECT &gt; REROUTE &gt; NORMAL</span>，数据不可信时绝对禁止发布路线。</p>
                </div>
                <div class="p19-metric">故障注入 6/6 匹配 · 0 错误发布</div>
              </div>
              <div class="p19-card">
                <div>
                  <div class="p19-card-top"><span class="p19-num">3</span><h4>工单防过期与资源锁</h4></div>
                  <p>绑定 <span class="mono">context_version</span> 防 Stale（409 拦截重审），<span class="mono">15m TTL</span> 软预留，SHA-256 请求指纹防重试重复。</p>
                </div>
                <div class="p19-metric">并发抢占 · 超时释放 · 同键异参 409</div>
              </div>
              <div class="p19-card">
                <div>
                  <div class="p19-card-top"><span class="p19-num">4</span><h4>统一原子持久化</h4></div>
                  <p><span class="mono">MVP_STATE_FILE</span> 覆盖观测/工单/预留/Agent/审计，<span class="mono">.tmp→fsync→.bak</span> 原子提交。</p>
                </div>
                <div class="p19-metric">双副本损坏或版本超前拒绝启动</div>
              </div>
            </div>
          </div>

          <div class="p19-section">
            <div class="p19-sec-head">
              <div class="p19-sec-title">华为昇腾（Ascend）边缘推理适配契约</div>
              <span class="tag-honest">⚠ 诚实分级：契约与 CPU 基准就绪 · 物理 NPU 待实机</span>
            </div>
            <div class="p19-grid-2">
              <div class="ascend-box">
                <h4 class="teal">✓ 已实现：环境探针、外部契约与 CPU ONNX 基准</h4>
                <ul class="ascend-list">
                  <li>• 四项探针：<span class="mono">CANN toolkit / npu-smi / SKYGUARD_ASCEND_CMD / MODEL</span></li>
                  <li>• 推理契约：<span class="mono">stdin/stdout JSON + Zod</span> 强校验；<span class="mono">POST /observations/ascend</span> 缺失返回 <span class="mono">503 fail-closed</span></li>
                  <li>• <span class="mono">forecast_linear.onnx</span> <strong>CPUExecutionProvider</strong> 实测：<span class="mono">p50 = 0.0116 ms</span>，<span class="mono">p95 = 0.0324 ms</span>，<span class="mono">max_abs_diff = 0.0</span></li>
                </ul>
              </div>
              <div class="ascend-box blocked">
                <h4 class="red">✗ 未实机：外部硬件条件阻塞（严禁夸大表述）</h4>
                <ul class="ascend-list">
                  <li>• 当前宿主机无物理 NPU / CANN / <span class="mono">atc</span> / <span class="mono">.om</span> 模型文件</li>
                  <li>• 接口恒返回 <span class="mono">verified_on_this_host: false</span>，严禁将 CPU ONNX 延迟表述为昇腾 NPU 性能</li>
                  <li>• 已通过 <span class="mono">CrowdInferenceProvider</span> 统一入口预留平滑实机替换路径</li>
                </ul>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
    """

    # Slide 20
    s20 = f"""
    <section class="slide" id="slide-20">
      {header_html("项目研发里程碑总览", "项目进展与展望")}
      <div class="body">
        <div class="p20-timeline">
          <div class="ms-item" style="left: 14px; top: 195px;">
            <div class="ms-date">Phase 1 · MVP – V6.2</div>
            <div class="ms-desc">构建 <span class="red">4+1 安全内核</span>、14 维独立校验器与四态状态机；完成 <span class="red">30 种子</span> VoI 基准与 <span class="red">46 项</span> 证据冻结。</div>
            <div class="ms-pin" style="height: 278px; left: 140px; top: 100%;"><div class="ms-dot" style="top: 273px;"></div></div>
          </div>
          <div class="ms-item" style="left: 344px; top: 130px;">
            <div class="ms-date">Phase 2 · V6.3 – V6.5</div>
            <div class="ms-desc">落地 <span class="red">ShanghaiTech Part A</span> 视觉评测与 CityStreet 回放；实现工单资源预留锁与单实例原子持久化。</div>
            <div class="ms-pin" style="height: 300px; left: 140px; top: 100%;"><div class="ms-dot" style="top: 295px;"></div></div>
          </div>
          <div class="ms-item" style="left: 676px; top: 65px;">
            <div class="ms-date">Phase 3 · V7.0 – V7.5</div>
            <div class="ms-desc">突破多方法预测、双向共享容量 MPC、执行门控、低误报检测与 Fail-Closed 融合，通过 <span class="red">178/178</span> 证据核验。</div>
            <div class="ms-pin" style="height: 315px; left: 140px; top: 100%;"><div class="ms-dot" style="top: 310px;"></div></div>
          </div>
          <div class="ms-item" style="left: 1006px; top: 8px;">
            <div class="ms-date">Phase 4 · V7.6 – 2026.12</div>
            <div class="ms-desc">落地汉口江滩 <span class="red">44 区</span>拓扑、三阳广场总览与无人机出箱桥接；通过 <span class="red">550/550</span> 全栈测试，推进论文、软著、专利与白皮书成果转化。</div>
            <div class="ms-pin" style="height: 312px; left: 140px; top: 100%;"><div class="ms-dot" style="top: 307px;"></div></div>
          </div>
        </div>
      </div>
      {mountain_bg_svg()}
      <svg style="position:absolute;left:28px;bottom:22px;width:94px;height:86px;z-index:3;" viewBox="0 0 120 110">
        <g fill="#2563EB" opacity="0.88">
          <circle cx="66" cy="20" r="9"/>
          <polygon points="56,32 76,38 68,68 48,62"/>
          <polygon points="72,38 96,50 90,58 68,46"/>
          <polygon points="52,38 30,54 36,62 56,48"/>
          <polygon points="50,64 28,96 38,100 60,68"/>
          <polygon points="66,66 88,96 78,102 58,72"/>
        </g>
      </svg>
    </section>
    """

    # Slide 21
    s21 = f"""
    <section class="slide" id="slide-21">
      {header_html("工程验证与知识产权成果", "项目进展与展望")}
      <div class="body">
        <div class="p21-grid">
          <div class="p21-left">
            <h3>全栈实测验证与核心知识产权沉淀</h3>
            <p>围绕主动感知、安全受约束规划与 AgentArts 人机协同，项目已完成全栈 <span class="red">550/550</span> 自动化测试与 <span class="red">299 文件</span> 基线冻结，并同步推进<span class="red">软件著作权</span>、<span class="red">发明专利</span>与开源复现体系建设，筑牢工程与学术技术壁垒。</p>
            <div class="stat-chips">
              <span class="stat-chip">后端 398/398 通过</span>
              <span class="stat-chip">前端 152/152 通过</span>
              <span class="stat-chip">基线 299 文件零漂移</span>
              <span class="stat-chip">证据核验 178/178</span>
            </div>
          </div>
          <div class="p21-right">
            <div class="proof-card wide-only">
              <h4>① 全栈自动化测试与冻结基线实测（2026-12-12 本机实测）</h4>
              <p>后端 Vitest <span class="red">398/398</span>（14.23s）+ 前端 <span class="red">20 文件 / 152/152</span>（8.06s），总计 <strong>550/550（0 失败）</strong>；<span class="mono">demo</span> / <span class="mono">demo:mvp</span> / <span class="mono">tsc &amp; vite build</span> 全通过；V7.2 基线 <span class="mono">299/299</span> 文件（11.82 MB）SHA-256 零漂移，全量主张登记于 <span class="mono">research/CLAIMS.md (C01–C86)</span>。</p>
            </div>
            <div class="proof-card">
              <div>
                <h4>② 软件著作权成果登记推进</h4>
                <p>围绕 <strong>SkyGuard 主动感知与可信疏散辅助决策系统</strong> 推进软件著作权登记，完整沉淀场景声明式引擎、14 维安全校验器、三权分立审批与全链路审计源码资产。</p>
              </div>
              <div class="placeholder-slot">
                <span class="ph-tag">占位图 · 待替换实拍</span>
                <div class="ph-title">软著登记证书 / 受理通知书</div>
                <div class="ph-sub">（答辩前替换为扫描件截图）</div>
              </div>
            </div>
            <div class="proof-card">
              <div>
                <h4>③ 核心发明专利申报 &amp; 开源复现体系</h4>
                <p>围绕 <strong>VoI 预算驱动主动调查、14 维独立物理校验与防越权智能体编排</strong> 推进发明专利申报；配套公开 30 种子基准复现脚本、冻结评估数据集与脱敏参赛提交包。</p>
              </div>
              <div class="placeholder-slot">
                <span class="ph-tag">占位图 · 待替换实拍</span>
                <div class="ph-title">发明专利受理书 / 交底书首页</div>
                <div class="ph-sub">（答辩前替换为申请证明截图）</div>
              </div>
            </div>
          </div>
        </div>
      </div>
      {mountain_bg_svg()}
    </section>
    """

    # Slide 22
    s22 = f"""
    <section class="slide" id="slide-22">
      {header_html("学术论文与技术白皮书成果", "项目进展与展望")}
      <div class="body">
        <div class="p22-grid">
          <div class="doc-stack">
            <div class="doc-sheet doc-back">
              <span class="doc-badge ph">占位示意 · 待替换论文首页/投稿系统截图</span>
              <div class="doc-title">《SkyGuard：面向大型活动散场的风险感知主动调查与可信人机协同》</div>
              <div style="font-size:11.5px;color:#475569;font-weight:700;margin-bottom:10px;">研究论文稿件 · 合成评测与可信安全架构实证</div>
              <div class="doc-cols">
                <div>
                  <div style="font-weight:800;color:#1E293B;margin-bottom:4px;">Abstract</div>
                  <div class="doc-line"></div><div class="doc-line" style="width:90%"></div><div class="doc-line" style="width:95%"></div>
                  <div class="doc-line" style="width:82%"></div><div class="doc-line" style="width:88%"></div>
                  <div style="margin-top:10px;padding:6px;background:#F1F5F9;border-radius:6px;font-size:10.5px;">
                    <b>Method:</b> VoI(a) + TEN-MCF + 14-Constraint Validator
                  </div>
                </div>
                <div>
                  <div style="font-weight:800;color:#1E293B;margin-bottom:4px;">Experiments</div>
                  <div class="doc-line"></div><div class="doc-line" style="width:86%"></div><div class="doc-line" style="width:94%"></div>
                  <div style="margin-top:10px;border:1px solid #CBD5E1;border-radius:6px;padding:6px;font-size:10px;">
                    <div>• 30 seeds × 40 trials</div>
                    <div>• Paired ΔRisk +0.1265</div>
                    <div>• Fault Injection 6/6</div>
                  </div>
                </div>
              </div>
            </div>
            <div class="doc-sheet doc-front">
              <span class="doc-badge">已交付定稿 · 20 页白皮书</span>
              <div class="doc-title">《SkyGuard 项目技术设计说明书》（第十一届华为ICT大赛赛题2）</div>
              <div style="font-size:11.5px;color:#0F766E;font-weight:800;margin-bottom:10px;">✓ 学术排版与事实红线审计 0 违规（2026-12-13）</div>
              <div style="background:#F8FAFC;border:1px solid #E2E8F0;border-radius:8px;padding:10px;font-size:11.5px;line-height:1.65;color:#334155;font-weight:600;">
                <div>第1章  项目背景与 AgentArts 协同价值</div>
                <div>第2章  4+1 解耦总体架构与双拓扑</div>
                <div>第3章  AgentArts 六节点编排与双层 RAG</div>
                <div>第4章  VoI 主动调查与双向容量 MPC</div>
                <div>第5章  14 维独立校验、四态与原子持久化</div>
                <div>第6章  冻结基准评测与诚信边界披露</div>
                <div>第7章  全栈系统实拍与三档部署规划</div>
              </div>
              <div style="margin-top:14px;display:flex;gap:8px;flex-wrap:wrap;">
                <span class="doc-badge">PDF 20 页完备导出</span>
                <span class="doc-badge">JUDGE_META_HITS = 0</span>
              </div>
            </div>
          </div>
          <div class="p22-right">
            <div class="p22-card">
              <h3>① 学术论文撰稿与研究沉淀</h3>
              <ul>
                <li>基于仓库冻结实验完成 <span class="red">《SkyGuard：面向大型活动散场的风险感知主动调查与可信人机协同》</span> 学术论文撰写（<span class="mono">docs/PAPER_DRAFT.md</span>），系统论证 VoI 主动调查、时间扩展流规划、独立校验与四态状态机协同机理。</li>
                <li>严守科研诚信准则，文中完整披露<strong>突增场景区间覆盖率不足、单位成本效率权衡、负向消融结果</strong>与外部硬件未实机边界，不选择性报喜。</li>
              </ul>
            </div>
            <div class="p22-card">
              <h3>② 20 页高标准技术设计白皮书交付</h3>
              <ul>
                <li>完成《SkyGuard 项目技术设计说明书》（20 页），覆盖 1–7 章完整工程架构、AgentArts 六节点蓝图、15 项 MCP 工具契约与全量冻结实验基准。</li>
                <li>全篇通过 <span class="mono">academic-docx-formatter</span> 与 <span class="mono">audit_submission_doc.py</span> 自动化渲染与事实红线核查，<strong>关键排版与合规红线违规项全数为 0</strong>。</li>
              </ul>
            </div>
          </div>
        </div>
      </div>
      {mountain_bg_svg()}
    </section>
    """

    # Slide 23
    s23 = f"""
    <section class="slide" id="slide-23">
      {header_html("系统展示：实机界面与人机闭环", "项目进展与展望")}
      <div class="body">
        <div class="p23-main">
          <div class="p23-shots">
            <div class="shot-box">
              <div class="shot-img-wrap"><img src="{shot_live_uri}" alt="Live Overview"></div>
              <div class="shot-cap">现场总览 /live：三阳广场底图 + 44区热点与四态徽章</div>
            </div>
            <div class="shot-box">
              <div class="shot-img-wrap"><img src="{shot_plan_uri}" alt="Plan Simulation"></div>
              <div class="shot-cap">预案推演 /plan：8情景只读推演矩阵 + 11出口容量上限</div>
            </div>
            <div class="shot-box wide">
              <div class="shot-img-wrap"><img src="{shot_audit_uri}" alt="Audit Trace"></div>
              <div class="shot-cap">全链路审计 /audit：agent.run 与 15项 MCP 工具调用轨迹及 Trace 详情</div>
            </div>
          </div>
          <div class="p23-loop">
            <div class="loop-title">端到端人机闭环演示路径</div>
            <div class="loop-step"><strong>① 注入低置信观测（&lt;0.6）：</strong>系统立即触发 <span class="red">DEGRADED</span> 感知降级，收起全部疏散路线并禁止自动发布。</div>
            <div class="loop-arrow">↓</div>
            <div class="loop-step"><strong>② Agent VoI 主动建单：</strong>按净信息价值排序与统一预算约束，创建 <span class="mono">PENDING_APPROVAL</span> 工单并软预留资源。</div>
            <div class="loop-arrow">↓</div>
            <div class="loop-step"><strong>③ 管理员防过期审批派发：</strong>校验 <span class="mono">context_version</span>（过期返回 409 重审）后派发给持证人员。</div>
            <div class="loop-arrow">↓</div>
            <div class="loop-step"><strong>④ 现场回写恢复 NORMAL：</strong>移动端 <span class="mono">/staff</span> 回传高置信核查证据，触发独立重算恢复常态并全量留痕。</div>
            <div class="loop-note">边界声明：界面永久标注「本地演示 / LOCAL DEMO」，采用合成演示数据与本地 Stub，真实云租户与现场演练待后续接入。</div>
          </div>
        </div>
      </div>
    </section>
    """

    # Slide 24
    s24 = f"""
    <section class="slide" id="slide-24">
      {header_html("商业前景与三档演进路径", "项目进展与展望")}
      <div class="body">
        <div class="p24-top"><img src="{fig6_uri}" alt="Commercial ROI"></div>
        <div class="p24-cards">
          <div class="folder-card">
            <div class="folder-tab">大型体育场馆散场</div>
            <ul>
              <li><span class="indigo">T1/T2 利旧部署：</span>无缝对接现有安防视频网关，大幅降低改造成本与试点门槛</li>
              <li><span class="indigo">多闸口容量约束：</span>以时间扩展流与双向容量共享护栏应对赛后瞬时峰值疏导</li>
              <li><span class="indigo">防误报广播踩踏：</span>人工审批闭环杜绝大模型直出错误引导指令</li>
            </ul>
          </div>
          <div class="folder-card">
            <div class="folder-tab">城市滨水开放景区</div>
            <ul>
              <li><span class="indigo">44区零代码复用：</span>声明式场景 JSON 拓扑已在本机适配汉口江滩 44 区场景</li>
              <li><span class="indigo">行业强规则约束：</span>内置防汛与台阶限流规则，遇未知状态通道自动强制排除</li>
              <li><span class="indigo">无人机观察协同：</span>通过人工审批后出箱桥接补充高密度视野盲区核查</li>
            </ul>
          </div>
          <div class="folder-card">
            <div class="folder-tab">高并发交通枢纽</div>
            <ul>
              <li><span class="indigo">T3 昇腾边缘演进：</span>预留 <span class="mono">CrowdInferenceProvider</span> 契约平滑对接 Atlas 算力箱</li>
              <li><span class="indigo">Fail-Closed 融合：</span>多传感器时钟偏移与冲突自动拒止，阻断脏数据入规划</li>
              <li><span class="indigo">全链路合规审计：</span>JSONL 全流程留痕满足公共安全高可信监管追溯需求</li>
            </ul>
          </div>
        </div>
        <div class="p24-disclaimer">注：三档部署周期与利旧比例为工程估算规划（非实测财务 ROI）；T2 云租户与 T3 昇腾 NPU / 现场测绘须外部条件就绪后实测验证。</div>
      </div>
    </section>
    """

    # Slide 25
    s25 = f"""
    <section class="slide slide-thanks" id="slide-25">
      <svg class="wave-bg" viewBox="0 0 1376 768" preserveAspectRatio="none">
        <defs>
          <linearGradient id="wPink" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stop-color="#F9A8D4" stop-opacity="0.38"/>
            <stop offset="50%" stop-color="#C084FC" stop-opacity="0.32"/>
            <stop offset="100%" stop-color="#67E8F9" stop-opacity="0.42"/>
          </linearGradient>
          <linearGradient id="wCyan" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stop-color="#C4B5FD" stop-opacity="0.28"/>
            <stop offset="50%" stop-color="#60A5FA" stop-opacity="0.30"/>
            <stop offset="100%" stop-color="#22D3EE" stop-opacity="0.38"/>
          </linearGradient>
        </defs>
        <path d="M0,450 C280,350 520,620 880,470 C1120,370 1260,410 1376,360 L1376,768 L0,768 Z" fill="url(#wPink)"/>
        <path d="M0,530 C340,630 620,400 980,520 C1180,585 1290,500 1376,465 L1376,768 L0,768 Z" fill="url(#wCyan)"/>
        <path d="M0,480 C310,395 600,645 940,495 C1150,405 1270,455 1376,410" fill="none" stroke="#FFFFFF" stroke-width="2.5" opacity="0.55"/>
      </svg>
      <div class="thanks-top">
        <div class="thanks-tag">第十一届华为ICT大赛中国创新赛 · 赛题2（AgentArts）</div>
        <div class="thanks-tag">研究原型 · 辅助决策</div>
      </div>
      <div class="thanks-center">
        <div class="thanks-big">THANKS</div>
        <div class="thanks-sub">SkyGuard：可信主动感知与安全受约束疏散决策智能体</div>
        <div class="thanks-pill">敬请各位评委专家批评指正</div>
      </div>
      {runner_emblem_svg(small=False)}
      <div class="ic-future">
        <span style="color:#06B6D4;">I. C. </span><span style="color:#DC2626;">The </span><span style="color:#2563EB;">Future</span>
      </div>
    </section>
    """

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>SkyGuard Slides 18-25</title>
<style>{css}</style>
</head>
<body>
{s18}
{s19}
{s20}
{s21}
{s22}
{s23}
{s24}
{s25}
</body>
</html>
"""


def render_slides_18_25() -> None:
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    html_path = TMP_DIR / "slides_18_25.html"
    html_path.write_text(build_slides_18_25_html(), encoding="utf-8")

    slide_meta = [
        (18, "平台适配与安全", "AgentArts 契约适配与 MCP 生态"),
        (19, "平台适配与安全", "安全护栏加固与昇腾推理契约"),
        (20, "项目进展与展望", "项目研发里程碑总览"),
        (21, "项目进展与展望", "工程验证与知识产权成果"),
        (22, "项目进展与展望", "学术论文与技术白皮书成果"),
        (23, "项目进展与展望", "系统展示：实机界面与人机闭环"),
        (24, "项目进展与展望", "商业前景与三档演进路径"),
        (25, "致谢", "THANKS"),
    ]

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8")) if MANIFEST_PATH.exists() else {"slides": {}}

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": SLIDE_W, "height": SLIDE_H}, device_scale_factor=2)
        page.goto(html_path.as_uri(), wait_until="load")
        page.wait_for_timeout(300)

        for num, sec, title in slide_meta:
            out_file = SLIDES_DIR / f"slide_{num:02d}.png"
            tmp_shot = TMP_DIR / f"raw_s{num:02d}.png"
            el = page.locator(f"#slide-{num}")
            el.screenshot(path=str(tmp_shot))
            with Image.open(tmp_shot) as im:
                im.convert("RGB").resize((SLIDE_W, SLIDE_H), Image.Resampling.LANCZOS).save(out_file, format="PNG")
            manifest["slides"][f"{num:02d}"] = {
                "num": num,
                "section": sec,
                "title": title,
                "model": "html_placeholder_matched",
                "refs": [],
                "file": str(out_file.relative_to(REPO_ROOT)).replace("\\", "/"),
                "size": f"{SLIDE_W}x{SLIDE_H}",
                "bytes": out_file.stat().st_size,
                "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            }
            print(f"[Render {num:02d}] OK -> {out_file.name} ({SLIDE_W}x{SLIDE_H}, {out_file.stat().st_size} bytes)")
        browser.close()

    MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> int:
    composite_slides_12_and_17()
    render_slides_18_25()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
