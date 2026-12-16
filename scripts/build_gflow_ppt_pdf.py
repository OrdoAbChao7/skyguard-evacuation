#!/usr/bin/env python3
"""
Generate a 25-page 16:9 defense PPT PDF (`submission/SkyGuard_项目答辩汇报PPT.pdf`)
for SkyGuard (11th Huawei ICT Competition China Innovation Track — Topic 2: AgentArts).

Every slide image is generated via `gflow` (`--model nano3` by default) in the exact
visual style of the Huawei ICT Competition reference deck, strictly obeying all
factual and honesty boundaries in AGENTS.md / docs/LIMITATIONS.md / research/CLAIMS.md.

Usage:
  python scripts/build_gflow_ppt_pdf.py --slides 1,3 --model nano3
  python scripts/build_gflow_ppt_pdf.py --all --model nano3
  python scripts/build_gflow_ppt_pdf.py --assemble
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pymupdf
from PIL import Image


REPO_ROOT = Path(__file__).resolve().parent.parent
SUBMISSION_DIR = REPO_ROOT / "submission"
SLIDES_DIR = SUBMISSION_DIR / "ppt_slides_gflow"
MANIFEST_PATH = SLIDES_DIR / "manifest.json"
OUT_PDF = SUBMISSION_DIR / "SkyGuard_项目答辩汇报PPT.pdf"
OUT_PPTX = SUBMISSION_DIR / "SkyGuard_项目答辩汇报PPT.pptx"

FIGURES_DIR = SUBMISSION_DIR / "figures"
SCREENSHOTS_DIR = SUBMISSION_DIR / "screenshots_annotated"

DEFAULT_PROJECT_ID = "ebfab748-ba27-4551-85d7-2fdac1d76092"
DEFAULT_MODEL = "nano3"

SECTIONS = [
    "项目背景",
    "总体设计",
    "技术创新",
    "平台适配与安全",
    "项目进展与展望",
]

CHROME_STYLE = (
    "A clean 16:9 widescreen Chinese presentation slide on a pure white background (#FFFFFF), "
    "flat modern corporate Huawei ICT Competition slide design, crisp bold sans-serif Chinese typography, "
    "no slide number, high legibility, sharp vector-like layout, generous margins."
)


def nav_header_spec(title: str, active_section: str) -> str:
    inactive = [s for s in SECTIONS if s != active_section]
    return (
        f'At the top left is a bold periwinkle-indigo (#7B7EE8) title reading "{title}". '
        f"At the top right is a horizontal 5-item navigation bar containing: "
        f'"项目背景", "总体设计", "技术创新", "平台适配与安全", "项目进展与展望", '
        f'where ONLY "{active_section}" is inside a solid rounded periwinkle-indigo (#7B7EE8) pill with crisp white text, '
        f"and the other four labels ({', '.join(inactive)}) are plain periwinkle-indigo (#7B7EE8) text. "
        "Directly below the header spans a crisp full-width horizontal periwinkle-indigo (#7B7EE8) divider line."
    )


@dataclass
class SlideSpec:
    num: int
    section: str
    title: str
    prompt: str
    ref_keys: list[str] = field(default_factory=list)


def build_slide_specs() -> list[SlideSpec]:
    slides: list[SlideSpec] = [
        # P01: Cover
        SlideSpec(
            num=1,
            section="封面",
            title="封面",
            ref_keys=[],
            prompt=(
                "A clean 16:9 widescreen presentation cover slide imitating a modern Huawei ICT Competition template. "
                "Background: soft pearl-white (#F6F7FC) with flowing translucent pastel pink, lavender, and cyan light-wave ribbons sweeping across the lower half. "
                "Top-center stacked bold deep royal purple (#5E3A9B) Chinese sans-serif text: "
                'Line 1 large bold: "第十一届华为ICT大赛中国创新赛"; '
                'Line 2 medium purple-blue: "赛题2：基于华为云AgentArts智能体开发平台的Agent设计和应用"; '
                'Line 3 bold purple: "[参赛院校 + 队伍名称]"; '
                'Line 4 large bold: "SkyGuard：可信主动感知与安全受约束疏散决策智能体"; '
                'Line 5 small rounded light-lavender pill badge reading "研究原型 · 辅助决策（非真实应急指挥系统）". '
                "Below the text in the lower center is a vibrant dynamic cyan-and-blue geometric mosaic illustration of a futuristic tech shield and forward-striding digital figure filled with sharp English tech keywords: "
                '"AgentArts", "MCP", "VoI", "TEN-MCF", "MPC", "Fail-Closed", "RBAC", "Ascend", "RAG", "Audit". '
                'To the right of the illustration is stacked bold cyan-purple text: "CONNECTION", "SAFETY", "FUTURE". '
                'At the bottom right corner is clean text "I. C. The Future" where "I. C." is cyan, "The" is red, and "Future" is blue. '
                "Sharp, balanced, crisp Chinese characters, zero overlapping text."
            ),
        ),
        # P02: TOC
        SlideSpec(
            num=2,
            section="目录",
            title="目录 CONTENTS",
            ref_keys=["slide:1"],
            prompt=(
                "A clean 16:9 widescreen presentation table-of-contents slide matching the cover slide's exact Huawei ICT Competition aesthetic. "
                "Left 32% of the slide is a soft lavender-gray (#E4E7FA) slanted trapezoid panel with a subtle angled right edge, containing centered bold deep royal purple (#5E3A9B) text: "
                '"目录" above "CONTENTS". '
                "Right 68% has a soft pearl-white background with subtle pastel lavender-cyan light waves near the bottom, containing 5 vertically stacked horizontal white rounded-rectangle cards with a small chamfered top-right corner and thin gray border. "
                "Each card has a raised periwinkle-indigo (#7B7EE8) folded-ribbon square badge on its left with white bold numerals 1 to 5, and bold deep purple (#5E3A9B) Chinese chapter titles centered in the white bar: "
                'Card 1: "1" and "项目背景"; '
                'Card 2: "2" and "总体设计"; '
                'Card 3: "3" and "技术创新"; '
                'Card 4: "4" and "平台适配与安全"; '
                'Card 5: "5" and "项目进展与展望". '
                'Bottom right corner shows "I. C. The Future" (cyan, red, blue). Clean spacing, crisp Chinese fonts.'
            ),
        ),
        # P03: 行业痛点
        SlideSpec(
            num=3,
            section="项目背景",
            title="行业痛点",
            ref_keys=[],
            prompt=(
                f"{CHROME_STYLE} {nav_header_spec('行业痛点', '项目背景')} "
                "Main body is a clean two-column comparison layout separated by generous whitespace: "
                'Left column top has a rounded periwinkle-indigo (#7B7EE8) pill label reading "传统人工与静态预案". '
                "Below it sit two clean flat vector illustration cards side by side: card 1 shows stadium CCTV cameras with red blind-spot cones over a crowded plaza; card 2 shows a static paper evacuation map blocked by a red barrier gate. "
                "Below the two cards on the left are crisp dark bullet points: "
                '"复杂场馆与滨水空间存在大量视野盲区" / "未标定监控与孤立传感器易导致态势失真" / "静态疏散预案无法动态应对突发封控与拥堵", '
                'and beside those bullets sits a giant bold crimson-red Chinese character "盲". '
                'Right column top has a rounded periwinkle-indigo (#7B7EE8) pill label reading "通用大模型直接决策风险". '
                "Below it sit two clean flat vector illustration cards side by side: card 1 shows a glowing LLM chat bubble issuing unverified dispatch orders directly; card 2 shows overcrowded bottleneck corridors with red warning triangles. "
                "Below the two cards on the right are crisp dark bullet points: "
                '"大模型幻觉易触发越权审批或重复派单" / "忽略通道物理容量约束易引发二次踩踏" / "黑盒推理缺乏可追溯审计与安全熔断底线", '
                'and beside those bullets sits a giant bold crimson-red Chinese character "险". '
                "Full-width solid periwinkle-indigo (#7B7EE8) bottom takeaway bar with bold white text and golden-yellow (#FFD147) highlights reading: "
                '"大型活动散场疏散 感知盲区大、大模型越权险，亟需可信受约束智能体方案"'
            ),
        ),
        # P04: 发展趋势
        SlideSpec(
            num=4,
            section="项目背景",
            title="发展趋势",
            ref_keys=["slide:3", "shot:live"],
            prompt=(
                f"{CHROME_STYLE} {nav_header_spec('发展趋势', '项目背景')} "
                "Match the header style and typography of the reference slide. "
                "Upper half shows 3 equal horizontal flat-illustration cards side by side with crisp captions underneath in bold periwinkle-indigo (#7B7EE8): "
                'Card 1: modern stadium crowd dispersal with thermal crowd-flow overlay, caption "大型体育场馆常态化散场"; '
                'Card 2: open riverfront plaza with multi-camera coverage and crowd density map, caption "开放滨水空间大客流管控"; '
                'Card 3: sudden gate closure rerouting green safe paths around a red blocked corridor, caption "突发封控与闸口失效重构". '
                "Lower half is a wide rounded dashed-border container (#334155 dashed stroke) containing from left to right: "
                "a clean isometric stadium/control icon, then 4 stacked bold dark-red/navy trait phrases: "
                '"主动调查补盲" / "确定性约束校验" / "人工审批闭环" / "全链路可审计", '
                'then a bold orange right-pointing arrow leading to a soft gray rounded badge reading "可信安全决策智能体", '
                "and on the right two small framed UI monitor thumbnails inspired by the second reference image showing the clean white/green SkyGuard live command dashboard. "
                "Full-width solid periwinkle-indigo (#7B7EE8) bottom takeaway bar with bold white text and golden-yellow (#FFD147) highlight: "
                '"“主动感知 + 独立校验 + 人工授权”正成为公共安全辅助决策的 重要技术趋势"'
            ),
        ),
        # P05: 政策与赛题契合
        SlideSpec(
            num=5,
            section="项目背景",
            title="政策与赛题契合",
            ref_keys=["slide:3"],
            prompt=(
                f"{CHROME_STYLE} {nav_header_spec('政策与赛题契合', '项目背景')} "
                "Match the exact header style of the reference slide. "
                "Upper row features three bold periwinkle-blue (#6B72E8) headings connected by two smooth curved blue right-pointing arrows: "
                'Left heading: "“人工智能+”公共安全"; Middle heading: "智慧城市数字化转型"; Right heading: "华为云 AgentArts 生态". '
                "Directly beneath each heading is a crisp white bordered document card with light-blue header strip, red highlight callout box, and clean structured Chinese summary points (no unreadable tiny screenshot blobs): "
                'Card 1 (under 人工智能+): red-bordered tag "国务院《人工智能+行动意见》", bullets: "推动AI与公共安全深度融合 / 强调安全可控、辅助研判与人机协同"; '
                'Card 2 (under 智慧城市): red-bordered tag "国家数据局《全域数字化转型指导意见》", bullets: "构建城市级韧性安全监测体系 / 多源感知融合与动态应急推演能力"; '
                'Card 3 (under 华为云 AgentArts): red-bordered tag "第十一届华为ICT大赛 · 赛题2", bullets: "基于 AgentArts 平台完成智能体设计与编排 / 集成知识库RAG、MCP工具链与可视化闭环Demo". '
                "Full-width solid periwinkle-indigo (#7B7EE8) bottom takeaway bar with bold white text and golden-yellow (#FFD147) highlights: "
                '"政策引领与赛题要求双轮驱动，推动智能体从 对话问答 向 高可信受约束执行 深化。"'
            ),
        ),
        # P06: 核心问题剖析
        SlideSpec(
            num=6,
            section="项目背景",
            title="核心问题剖析",
            ref_keys=["slide:3"],
            prompt=(
                f"{CHROME_STYLE} {nav_header_spec('核心问题剖析', '项目背景')} "
                "Match the header and color palette of the reference slide. "
                "Body displays 3 tall soft lavender-gray (#EEF1FC) rounded vertical cards side by side, each topped by a centered floating periwinkle-indigo (#7B7EE8) rounded pill header, containing clean text + a crisp mini vector diagram in the middle, and anchored at the bottom by a crimson exclamation triangle icon next to a soft peach (#FDEEE6) warning pill: "
                'Column 1 pill: "感知失真与盲区". Text: "未标定摄像机、多传感器冲突与时钟偏移导致观测失真，置信度低于 0.6 即丧失规划依据"; clean mini diagram showing noisy/conflicting camera signals with a red warning triangle; bottom peach box: "不可信数据直接入规划易引发错误疏散指引". '
                'Column 2 pill: "路线震荡与容量冲突". Text: "静态规划面对突发封控留滞高达 953 人；单纯高频滚动重规划则导致路线切换高达 3821 人"; clean mini diagram showing oscillating arrows across a congested corridor; bottom peach box: "现场广播与引导指令频繁翻转难以执行". '
                'Column 3 pill: "智能体越权与黑盒". Text: "通用大模型无法复算物理容量，工具重试易重复建单，场景版本变化后旧审批工单过期"; clean mini diagram showing a blocked LLM loop next to an unverified order; bottom peach box: "缺乏独立物理校验与人工最终授权底线".'
            ),
        ),
        # P07: 竞品与方案对比
        SlideSpec(
            num=7,
            section="项目背景",
            title="竞品与方案对比",
            ref_keys=["slide:3"],
            prompt=(
                f"{CHROME_STYLE} {nav_header_spec('竞品与方案对比', '项目背景')} "
                "Match the header and color palette of the reference slide. "
                "Left panel (35% width) is a soft lavender card topped with a full-width periwinkle-indigo (#7B7EE8) header reading "
                '"现有传统预案与通用 Agent", showing a clean diagram of an isolated CCTV/LLM black-box dashboard and two shadowed white text boxes below: '
                'Box 1: "依赖静态预案，无法应对未知通道与突发封控"; '
                'Box 2: "大模型黑盒直出调度，缺少独立校验与防越权机制". '
                "In the middle, a solid light-blue arrow points right into a large rounded dashed-border container (60% width) topped with a centered rounded periwinkle-indigo pill reading "
                '"我们的可信受约束智能体方案（SkyGuard 4+1）". '
                "Inside the dashed container are 3 pale lavender vertical sub-cards topped with periwinkle headers and clean vector icons: "
                'Sub-card 1 header "云端编排层", text "AgentArts 6节点工作流 + 15项统一MCP工具"; '
                'Sub-card 2 header "主动推理层", text "VoI 预算驱动调查 + TEN-MCF / MPC 规划"; '
                'Sub-card 3 header "安全内核层", text "14维纯函数独立校验 + 四态熔断状态机". '
                "At the bottom of the right dashed container are 3 crisp white shadowed badges: "
                '"零越权人机协同 · 遇批即断绝不自审" | "确定性安全门禁 · 绝不复用规划标志" | "全证据可复现 · 30种子冻结与550测试". '
                "Full-width solid periwinkle-indigo (#7B7EE8) bottom takeaway bar reading: "
                '"守住公共安全辅助决策底线，打造 主动感知、独立校验、人工授权 的闭环研究原型。"'
            ),
        ),
        # P08: 系统总体架构设计
        SlideSpec(
            num=8,
            section="总体设计",
            title="系统总体架构设计",
            ref_keys=["slide:3", "fig:1"],
            prompt=(
                f"{CHROME_STYLE} {nav_header_spec('系统总体架构设计', '总体设计')} "
                "Use the header style from reference image 1 and faithfully preserve the 4+1 layered architecture diagram from reference image 2 cleanly inside a large centered white rounded card. "
                "The diagram shows 4 horizontal columns from left to right connected by clean arrows, plus a dark-navy foundation bar at the bottom: "
                'Column 1 dark-navy header "① 感知与场景": "多源人群感知 (视频流·模拟)", "感知质量门禁 (HMAC·置信>=0.6)", "声明式场景 JSON (6区/44区解耦)"; '
                'Column 2 blue header "② 编排与工具": "AgentArts 运行时 (<=4步·遇批即断 · 契约+Stub已测)", "MCP 15项工具 (RBAC+Zod · 单实例已测)", "知识库与本地兜底 (LOCAL DEMO)"; '
                'Column 3 crimson-red double-bordered core header "③ 主动推理与安全内核": top teal box "主动感知与规划" ("短时预测 -> VoI调查 -> TEN/MPC规划"), bottom red fortress box "确定性安全门禁" ("独立校验器: 14项硬约束不读plan.status" -> "四态安全状态机: DEGRADED > REJECT > REROUTE > NORMAL"); '
                'Column 4 purple header "④ 人机协同闭环": "指挥大屏与审批 (防过期 Stale)", "资源预留锁 (HELD 15m TTL)", "移动端 /staff (执行与证据回写)". '
                'A green dashed feedback arrow loops along the bottom reading "现场证据回写 -> 版本递增 -> 重算闭环". '
                'Bottom dark-navy bar reads: "原子持久化 (fsync + SHA-256) | JSONL 审计与无人机出箱 | 昇腾推理契约 (待实机)".'
            ),
        ),
        # P09: 场景拓扑与多源数据体系
        SlideSpec(
            num=9,
            section="总体设计",
            title="场景拓扑与多源数据体系",
            ref_keys=["slide:3"],
            prompt=(
                f"{CHROME_STYLE} {nav_header_spec('场景拓扑与多源数据体系', '总体设计')} "
                "Match the header and color palette of the reference slide. "
                "Left half (48% width) displays a clean 2x2 grid of 4 rounded lavender-bordered data showcase cards with crisp isometric schematic icons and exact labels: "
                'Card 1: "hankou-mvp.json 汉口江滩主场景", "44区域 / 78通道 / 11出口 + 1条未知通道 (合成估算·未现场标定)"; '
                'Card 2: "venue-default.json 基础测试场馆", "6区域 / 11通道 / 4出口 (零代码声明式切换)"; '
                'Card 3: "ShanghaiTech Part A 公开评测", "182张人群密度图 · P2PNet官方权重(CPU) · 非真实场馆"; '
                'Card 4: "CityStreet C3 派生回放展示", "60帧 / 13区域点位 · 无真值标注 · 严禁进入规划校验". '
                "Right half (48% width) shows two clean soft-lavender structured specification panels each with a full-width light-periwinkle header bar: "
                'Panel 1 header "声明式合成场景数据集", bullets: '
                '"几何与规则: 含防汛 RULE_FLOOD_PREVENTION 与台阶规则" / '
                '"保守语义: C_FLOOD_ESCAPE_UNKNOWN 强制排除在规划外" / '
                '"数据边界: 面积、通道容量与 VoI 成本均为未标定合成估算"; '
                'Panel 2 header "公开视觉评测与回放隔离链路", bullets: '
                '"计数评测: ShanghaiTech Part A 182图复跑一致，许可未核验不分发" / '
                '"只读隔离: 三阳广场 12区模拟与 CityStreet 回放仅作只读展示" / '
                '"质量门禁: 未标定视频置信度压至 <=0.35，自动触发 DEGRADED". '
                "Full-width solid periwinkle-indigo (#7B7EE8) bottom takeaway bar reading: "
                '"坚持 “场景是数据，判定是代码” 原则，严守合成推演与真实场馆边界"'
            ),
        ),
        # P10: 双拓扑参数与评测实验矩阵
        SlideSpec(
            num=10,
            section="总体设计",
            title="双拓扑参数与评测实验矩阵",
            ref_keys=["slide:3", "shot:live"],
            prompt=(
                f"{CHROME_STYLE} {nav_header_spec('双拓扑参数与评测实验矩阵', '总体设计')} "
                "Match the header style of reference image 1. "
                "Left side (58% width) contains a rounded soft-gray summary pill at top reading: "
                '"实验治理: 固定30个独立随机种子 · V7.2基线299文件冻结 · 178/178证据一致性校验通过 · 全部负结果完整留档", '
                "followed below by two side-by-side clean tables with periwinkle-indigo (#7B7EE8) header rows and alternating white/lavender rows: "
                'Left Table titled "表1 声明式双拓扑配置": columns "拓扑文件 | 规模 | 核心特性", rows: '
                '"venue-default | 6区/11道/4口 | 基线微基准与故障注入" / '
                '"hankou-mvp | 44区/78道/11口 | 防汛/台阶规则+1未知通道" / '
                '"三阳广场 | 12区/28机位 | 纯只读底图(不入规划)"; '
                'Right Table titled "表2 核心定量评测矩阵 (冻结JSON)": columns "评测任务 | 样本规模 | 核心口径", rows: '
                '"VoI公平对照 | 30种子x40=1200对 | 收益+0.1265, 单区降本53.9%" / '
                '"路线稳定性 | 30种子x8=240配对 | 切换降42%-64% vs 耗时权衡" / '
                '"突增检测 | 30种子x7机制 | F1=1.000, 延迟1-2步" / '
                '"多源融合 | 30种子x9条件 | 危险融合0%, 可用率74.97%" / '
                '"视觉计数 | 182图 (CPU) | MAE 57.24, F1@8px 0.7405". '
                "Right side (38% width) shows a crisp framed screenshot preview inspired by reference image 2 (SkyGuard live dashboard showing Sanyang Plaza map and 44-zone KPIs) at top, "
                'and a soft rounded card below reading: "数据溯源声明: 全部定量结果直读仓库冻结 JSON 与本机实测输出，严禁将合成基准或公开数据集包装为真实场馆实测。"'
            ),
        ),
        # P11: 核心规划算法选型与对比
        SlideSpec(
            num=11,
            section="总体设计",
            title="核心规划算法选型与对比",
            ref_keys=["slide:3"],
            prompt=(
                f"{CHROME_STYLE} {nav_header_spec('核心规划算法选型与对比', '总体设计')} "
                "Match the header style of the reference slide. "
                "Top-left dashed rounded frame (62% width) shows a clean horizontal 4-block architecture pipeline with colorful pastel boxes and arrows: "
                '"可信观测输入 (置信>=0.6)" -> "双向共享容量 TEN-MCF / 滚动 MPC" -> "执行感知承诺门控 + 紧急状态机" -> "14维纯函数独立校验器 (绝不读plan.status)". '
                "Bottom-left (42% width) displays a crisp comparison table with periwinkle-indigo (#7B7EE8) header row and a bold red highlight border around the top balanced rows: "
                'Columns: "规划策略 | 未疏散 | 完成(m) | 队列 | 切换人数". '
                'Rows: "执行感知门控 (V7.4) | 3.81 | 10.49 | 20.9k | 1838"; '
                '"紧急释放恢复 (V7.5) | 0 | 10.59 | 22.8k | 2214"; '
                '"自适应切换 (V7.3) | 0 | 10.88 | 24.0k | 1369"; '
                '"标准滚动 MPC | 16.47 | 9.92 | 20.0k | 3821"; '
                '"静态基准 Static MCF | 953 | 19.6 | 61.1k | 0". '
                "Bottom-middle (22% width) shows a clean small radar-style qualitative comparison chart across 4 axes: 零未疏散 / 路线稳定性 / 吞吐完成时间 / 容量合规性. "
                "Right column (32% width) has 3 stacked soft-blue comparison pills: "
                '"滚动MPC vs 静态MCF (消除953人滞留)" / "门控与紧急恢复 vs 标准MPC (切换降42%-52%)" / "双向容量共享 vs 传统最短路 (零容量违规)", '
                "followed by downward gray arrows pointing to a soft light-green rounded conclusion box reading: "
                '"选型结论: 采用 TEN-MCF 时间扩展流 + 有界稳定控制 + 14维独立校验，在零容量违规下实现高吞吐与可解释稳定性权衡（合成场景实测）。"'
            ),
        ),
        # P12: 系统核心目标与安全仲裁
        SlideSpec(
            num=12,
            section="总体设计",
            title="系统核心目标与安全仲裁",
            ref_keys=["slide:3", "fig:3"],
            prompt=(
                f"{CHROME_STYLE} {nav_header_spec('系统核心目标与安全仲裁', '总体设计')} "
                "Use the header style from reference image 1. "
                "Left half (54% width) cleanly frames the two-panel technical diagram from reference image 2 inside a white shadowed card: "
                'Left sub-panel "(a) 四态确定性安全仲裁" showing priority chain "DEGRADED > REJECT > REROUTE > NORMAL" with 4 stacked rounded status bars: "1. DEGRADED 感知降级 (禁止发布)", "2. REJECT 安全拒绝 (禁止发布)", "3. REROUTE 动态重构 (警示发布)", "4. NORMAL 常态运行 (绿灯发布)", plus bottom rule "validator.ts 严禁读取 plan.status". '
                'Right sub-panel "(b) 工单资源预留与原子落盘" showing "Agent建单 PENDING+HELD (15m TTL)" -> "CONFIRMED派发 (Stale拦截409)" / "RELEASED释放" -> "COMPLETED结算" -> "统一原子持久化 MVP_STATE_FILE (fsync + SHA-256)". '
                "Right half (42% width) is a rounded dashed-border container with a bullseye target icon at top-left and two stacked soft-gray cards with solid periwinkle-indigo (#7B7EE8) header banners and orange dashed sub-arrows: "
                'Goal 1 header "核心目标1：主动感知与确定性安全", 3 white item bars: "VoI 预算驱动调查，量化减盲成本" / "四态严格降序仲裁，低置信即熔断" / "14项硬约束独立复算，绝不自我认证"; '
                'Goal 2 header "核心目标2：AgentArts 协同与可信闭环", 2 white item bars: "6节点有界编排 + 15项标准化 MCP" / "工单防过期锁 + 人工审批闭环". '
                "Bottom full-width gently arched periwinkle-indigo (#7B7EE8) banner with bold white text and golden-yellow (#FFD147) highlights: "
                '"以 独立校验与人工审批 筑牢安全根基，用 主动感知与 AgentArts 实现可信协同"'
            ),
        ),
        # P13: 创新点1：多源感知门禁与低误报检测
        SlideSpec(
            num=13,
            section="技术创新",
            title="创新点1：多源感知门禁与低误报检测",
            ref_keys=["slide:3"],
            prompt=(
                f"{CHROME_STYLE} {nav_header_spec('创新点1：多源感知门禁与低误报检测', '技术创新')} "
                "Match the header style and 2-column innovation layout of the reference slide. "
                "Left column (42% width) is a soft gray-lavender rounded panel topped by a light pill "
                '"传统单源感知与阈值法局限". Inside are clean mini visual blocks comparing noisy sensor spikes vs missed conflicts, with bold Chinese text: '
                '"传统 3σ / CUSUM / SPRT 在稳定段误报高达 27.8% - 37.8%" / "未标定视频与跨传感器冲突若静默均值融合，将直接污染疏散态势", '
                'and two bottom pale-lavender alert tags: "高频误报引发告警疲劳" and "冲突偏移未拦截污染规划". '
                "Right column (54% width) shows at top a crisp horizontal flow diagram with clean vector boxes: "
                '"多源观测输入" -> "HMAC/标定/时钟偏移门禁" -> "双阈值 + 持续性(persist) + 多传感器可靠性确认" -> "Fail-Closed 融合管线". '
                'Below it sits a floating periwinkle-indigo (#7B7EE8) pill header "消融分析与诚实边界" overlapping a clean white card containing 3 crisp bullet rows: '
                '"• 合成多传感器 30种子x7机制：F1 = 1.000, 无变化误报 FPR = 0.000（代价：检出延迟 1-2 步）" / '
                '"• 关键消融：去掉持续性 (persist=1) 引入 10.0% 误报；去掉多传感器确认引入 6.7% 冲突误报" / '
                '"• Fail-Closed 融合：严格条件危险融合 unsafe fuse = 0% (0/2400)，决策准确率 97.19% vs 基线 77.44%；诚实边界：可用率 74.97% 须接降级链路，持续偏置 (MAE 13.33) 无法单靠融合消除". '
                "Bottom-right solid periwinkle-indigo (#7B7EE8) rounded summary box with white text and golden-yellow highlights: "
                '"合成序列下实现 零危险融合与零稳定误报，严格 Fail-Closed 守住感知入口"'
            ),
        ),
        # P14: 创新点2：预算约束多区域 VoI 主动调查
        SlideSpec(
            num=14,
            section="技术创新",
            title="创新点2：预算约束多区域 VoI 主动调查",
            ref_keys=["slide:3"],
            prompt=(
                f"{CHROME_STYLE} {nav_header_spec('创新点2：预算约束多区域 VoI 主动调查', '技术创新')} "
                "Match the header style and layout grammar of the reference slide. "
                "Left column (36% width) is a soft lavender rounded panel showing: "
                'Top mini box: "固定巡检耗时高且不区分信息增益"; '
                'Middle mini comparison table showing naive budget check passing 0.9 + 1.0 > 1.0 over-budget action with bold red "越界风险"; '
                'Bottom mini graph showing isolated single-zone view missing neighbor crowd propagation, labeled "盲目巡检与预算越界". '
                "Right column (60% width) features two stacked sections with floating periwinkle-indigo (#7B7EE8) pill headers: "
                'Top section pill "VoI 净收益建模与统一预算准入": inside a soft gray card shows clean math formulas on the left: '
                '"VoI(a) = w_r ΔR + w_i IG - w_t C_t - w_c C_c - w_f P_f" '
                'and "Budget Guard: used + reserved + candidate <= max (tol 1e-9)", '
                "with a clean mini bayesian-update network diagram on the right showing target + neighbor propagation (0.5 / 0.3 weights). "
                'Middle section pill "30种子公平对照实验 (1200配对, voi-v2)": inside a soft card shows 4 crisp metric badges: '
                '"Multi 风险降低 0.1711 [0.1655, 0.1768] vs Single 0.0446" / '
                '"配对差 +0.1265 (d_z = 1.27)，覆盖 6.74 vs 1.62 区" / '
                '"单区 VoI 较固定巡检降本 53.9% (1.77 vs 3.57 min)" / '
                '"诚实披露: Multi 单位效率 0.297 低于 Random(0.343) 与 Heuristic(0.396)；同2次预算重试不提成功率 (92% vs 92%)". '
                "Bottom-right solid periwinkle-indigo (#7B7EE8) summary box with white text and golden-yellow highlights: "
                '"统一预算硬约束下实现风险降低 +0.1265 (d_z=1.27)，单区调查成本下降 53.9%"'
            ),
        ),
        # P15: 创新点3：双向容量修正与执行感知门控
        SlideSpec(
            num=15,
            section="技术创新",
            title="创新点3：双向容量修正与执行感知门控",
            ref_keys=["slide:3"],
            prompt=(
                f"{CHROME_STYLE} {nav_header_spec('创新点3：双向容量修正与执行感知门控', '技术创新')} "
                "Match the header style and layout grammar of the reference slide. "
                "Left column (34% width) is a soft lavender rounded panel showing: "
                'Top simple trade-off curve graphic labeled "切换 vs 耗时权衡" and text "标准滚动 MPC 切换高达 3821 人，且双向通道容量未共享易超物理上限"; '
                'Bottom simple corridor graphic with opposing red/orange arrows labeled "未共享容量导致对冲拥堵与指令反复". '
                "Right column (62% width) features two stacked sections with floating periwinkle-indigo (#7B7EE8) pill headers: "
                'Top section pill "双向共享容量修正 + 执行感知门控": shows clean equation "f_{u->v}(t) + f_{v->u}(t) <= C_phys(e, t)" '
                'and 3 concise bullets: "8轮迭代比例分配物理容量 + 逐分钟复核（违规 = 0）" / "同 FIFO + BPR + 出口衰减执行模型下评估候选与标准方案，切换由 3821 降至 1838（-52%）" / "自适应模式切换降至 1369（-64%），代价是完成时间 +0.96m 与队列 +3968". '
                'Middle section pill "紧急状态机与诚实负结果": shows 4-stage horizontal state chips "NORMAL -> RISK_WARNING -> EMERGENCY_OVERRIDE -> RECOVERY" '
                'and crisp honesty bullets: "出口突发故障时承诺即时失效，故障后使用故障出口路线 0 条（静态基线 1.13 条），恢复须独立校验通过" / "诚实保留负结果：0/0 零容差门控拒绝全部候选（本模型无零时间代价稳定）；riskDiscount=0.9、区域选择性与容量感知承诺均为负结果留档". '
                "Bottom-right chevron-accented periwinkle-indigo (#7B7EE8) banner with white text and golden-yellow highlight: "
                '"切换人数由 3821 降至 1369 - 2214 (-42% ~ -64%)，量化稳定与效率权衡"'
            ),
        ),
        # P16: 创新点4：AgentArts 六节点编排与双层 RAG 隔离
        SlideSpec(
            num=16,
            section="技术创新",
            title="创新点4：AgentArts 六节点编排与双层 RAG 隔离",
            ref_keys=["slide:3", "fig:5"],
            prompt=(
                f"{CHROME_STYLE} {nav_header_spec('创新点4：AgentArts 六节点编排与双层 RAG 隔离', '技术创新')} "
                "Use the header style from reference image 1. "
                "Left column (32% width) is a soft lavender rounded panel titled "
                '"通用 Agent 与 RAG 的安全隐患" with warning icon and 3 crisp bullet items: '
                '"• 自由多轮循环易死循环或重复创建重复工单" / '
                '"• RAG 非结构化文本混入数值易覆写物理容量或置信门槛" / '
                '"• Agent 直接派发工单或控场将绕过人工安全底线". '
                "Right area (64% width) cleanly presents the 3-column workflow from reference image 2: "
                'Column 1 "① 结构化场馆库" (JSON 6区/44区 + min_confidence=0.6 + 确定性 MCP 直读 get_venue_information/rules, with green dashed bypass line directly into Plugin-MCP); '
                'Column 2 "② AgentArts RAG 规程库" (Markdown 400-600 tokens + 5维元数据 + 红色警告框: 硬隔离门禁·RAG只读，严禁覆写容量与置信门槛，仅辅助归因 RULE_FLOOD_PREVENTION / RULE_STAIR_CROWD_CONTROL); '
                'Column 3 "③ AgentArts 6节点编排" (1.Start -> 2.Knowledge/RAG -> 3.LLM推理 -> 4.Condition防环熔断 max_steps=4 -> 5.Plugin-MCP 15项工具 -> 6.End 仅输出待审批工单). '
                "Below the diagram are 2 compact rounded periwinkle-pill cards: "
                'Left card "角色A · 确定性参数硬隔离": "物理参数直读绕过 RAG，ToolRegistry 强校验"; '
                'Right card "角色B · 有界编排与遇批即断": "max_steps=4 熔断 + awaiting_approval 挂起 · 标明 LOCAL DEMO". '
                "Bottom-left solid periwinkle-indigo (#7B7EE8) rounded takeaway box with golden-yellow highlights: "
                '"以 RAG只读隔离 + 6节点有界编排 实现可控智能体归因，杜绝黑盒越权"'
            ),
        ),
        # P17: 性能评估与综合实验结果
        SlideSpec(
            num=17,
            section="技术创新",
            title="性能评估与定量实验结果",
            ref_keys=["slide:3", "fig:4a", "fig:4b"],
            prompt=(
                f"{CHROME_STYLE} {nav_header_spec('性能评估与定量实验结果', '技术创新')} "
                "Use the header style from reference image 1. "
                "Arrange the body as a clean, balanced 2x2 grid: "
                "Top-left (52% width): cleanly frame the two charts from reference image 2 (fig4a): "
                '(a) single-process latency microbenchmark bar chart ("独立校验器 0.037ms / TEN规划器 0.281ms / recompute 0.806ms / Agent本地 2.71ms / 7x7网格 5.37ms / MVP闭环 26.6ms") and '
                '(b) VoI 1200-pair scatter plot ("Multi (0.59, 0.171) vs Single (0.25, 0.045), +0.1265, d_z=1.27"). '
                "Top-right (44% width): a soft lavender rounded card with floating periwinkle-indigo pill "
                '"计算实时性与公开视觉评测" and concise crisp text: '
                '"• 单进程核心延迟：14项校验均值 0.037ms (P95 0.060ms)，6区规划 0.281ms，端到端重算 0.806ms" / '
                '"• ShanghaiTech Part A 评测：P2PNet 官方权重(CPU, 182图) MAE 57.24 / RMSE 96.04 / NAE 0.1319 / F1@8px 0.7405，182/182复跑一致（非自训练、非真实场馆）". '
                "Bottom-left (44% width): a soft lavender rounded card with floating periwinkle-indigo pill "
                '"诚信边界与负向结果保留" and crisp red-highlighted key metric: '
                '"• 全部定量图直读仓库冻结 JSON，完整保留 6 项负向/混合结果" / '
                '"• 0/0 零容差门控拒绝全部候选（无零代价稳定）" / '
                '"• 融合管线决策准确率 97.19% vs 基线 77.44%，危险融合 0%（合成序列，可用率 74.97%）". '
                "Bottom-right (52% width): cleanly frame the two charts from reference image 3 (fig4b): "
                '(a) 30-seed route stability trade-off bars (static 953 unserved vs MPC 3821 switches vs Global 1561 / Adaptive 1369 / Emergency 2214 / Gate 1838) and '
                '(b) surge detection ablation F1 vs FPR bars ("3σ 27.8% / CUSUM 32.2% / SPRT 37.8% / Persist=1 10.0% / 单传感器 6.7% / 本方案 F1=100%, FPR=0%").'
            ),
        ),
        # P18: AgentArts 契约适配与 MCP 生态
        SlideSpec(
            num=18,
            section="平台适配与安全",
            title="AgentArts 契约适配与 MCP 生态",
            ref_keys=["slide:3", "fig:2"],
            prompt=(
                f"{CHROME_STYLE} {nav_header_spec('AgentArts 契约适配与 MCP 生态', '平台适配与安全')} "
                "Use the header style from reference image 1. "
                "Top strip below the divider shows a concise 3-step horizontal contract flow: "
                '"POST /runtimes/{runtime_name}/invocations" -> "x-hw-agentarts-session-id + SSE流 + 5xx有界重试" -> "本地 ToolRegistry 安全围栏". '
                "Main left panel (66% width) cleanly frames the 4-column workflow diagram from reference image 2 inside a rounded light-gray border: "
                'Column 1 "① 感知触发" ("异常观测置信<0.6 -> DEGRADED", "上下文装配", "诚实模式路由 AgentArts / LOCAL DEMO"); '
                'Column 2 "② 云端有界编排 (<=4步)" ("调用运行时 API (SSE流·5xx重试)", "防环路与停止门禁", "只读刷新 max_steps=4"); '
                'Column 3 red-framed "③ 本地安全围栏" ("ToolRegistry RBAC+Zod校验", "VoI预算与14项校验", "建待审批工单 PENDING+HELD"); '
                'Column 4 "④ 人工审批与回写" ("遇批即断 awaiting_approval", "管理员非Stale核验派发", "现场执行回写脱离 DEGRADED"). '
                "Main right panel (31% width) is a tall dashed-border rounded box containing 4 stacked crisp white badges under title "
                '"15项统一 MCP 工具生态": '
                'Badge 1: "MCP 官方 SDK v1.32.2 标准协议栈"; '
                'Badge 2: "stdio 与 Streamable HTTP POST /mcp 共用 MvpService 单例"; '
                'Badge 3: "三层工具权限隔离：态势查询 / 预测VoI / 待审提案"; '
                'Badge 4 red/orange accent: "越权硬拦截：agent 调 submit_worker_feedback 返回 FORBIDDEN；官方契约与本地 Stub 已测，真实租户待接入".'
            ),
        ),
        # P19: 安全护栏加固与昇腾推理契约
        SlideSpec(
            num=19,
            section="平台适配与安全",
            title="安全护栏加固与昇腾推理契约",
            ref_keys=["slide:3"],
            prompt=(
                f"{CHROME_STYLE} {nav_header_spec('安全护栏加固与昇腾推理契约', '平台适配与安全')} "
                "Match the header style and 2-tier horizontal card architecture of the reference slide. "
                "Upper half is a wide soft-lavender (#F0F2FC) rounded container titled "
                '"确定性安全防线与工程持久化（本机已实测验证）" containing 4 equal crisp white sub-cards with small vector icons side by side: '
                'Card 1: "14维纯函数独立校验器", "绝不读 plan.status / 故障注入 5/5 检出 / 均值 0.037ms"; '
                'Card 2: "四态确定性状态机", "DEGRADED > REJECT > REROUTE > NORMAL / 故障注入 6/6 零误发"; '
                'Card 3: "工单防过期与资源锁", "context_version Stale拦截 409 / 15m TTL 软预留 / SHA-256 幂等指纹"; '
                'Card 4: "单实例原子持久化", "MVP_STATE_FILE (.tmp -> fsync -> .bak + SHA-256) / 双损拒启". '
                "Lower half is a wide soft-lavender (#F0F2FC) rounded container titled "
                '"华为昇腾 (Ascend) 边缘推理适配契约（诚实分级状态）" divided into two clear white sub-cards connected by a clean schema arrow: '
                'Left sub-card with green checkmarks "已实现：契约与 CPU 基准": '
                '"✓ 4项环境探针 (CANN / npu-smi / CMD / MODEL)" / '
                '"✓ stdin/stdout JSON + Zod 外部推理契约 & POST /observations/ascend (缺失返回 503 fail-closed)" / '
                '"✓ forecast_linear.onnx CPUExecutionProvider 基准: p50 0.0116ms, p95 0.0324ms, max_abs_diff = 0.0"; '
                'Right sub-card with amber/red honest badges "未实机：外部硬件阻塞": '
                '"✗ 宿主机无物理 NPU / CANN / atc / .om 模型" / '
                '"✗ 接口恒返回 verified_on_this_host: false，严禁将 CPU 基准表述为 NPU 性能" / '
                '"→ 通过 CrowdInferenceProvider 契约预留平滑硬件替换接口".'
            ),
        ),
        # P20: 项目研发里程碑总览
        SlideSpec(
            num=20,
            section="项目进展与展望",
            title="项目研发里程碑总览",
            ref_keys=["slide:3"],
            prompt=(
                f"{CHROME_STYLE} {nav_header_spec('项目研发里程碑总览', '项目进展与展望')} "
                "Match the header style of the reference slide, and imitate a clean timeline climbing across a pale silver-blue snow-mountain ridge silhouette along the bottom third of the slide, with a crisp rising blue polyline and 4 vertical blue pin markers ascending from left to right. "
                "At the bottom-left sits a small dynamic cyan-blue digital forward-striding silhouette icon. "
                "Above the 4 ascending pins sit 4 crisp text blocks (no box clutter, bold dates with crimson-red key highlights): "
                'Milestone 1 (far left, lowest): "Phase 1 · MVP - V6.2" | "构建 4+1 安全内核、14维独立校验器与四态状态机；完成 30 种子 VoI 基准与 46 项证据冻结。"; '
                'Milestone 2 (mid-left, higher): "Phase 2 · V6.3 - V6.5" | "完成 ShanghaiTech Part A 视觉评测与 CityStreet 回放接入；落地工单资源预留锁与单实例原子持久化。"; '
                'Milestone 3 (mid-right, higher): "Phase 3 · V7.0 - V7.5" | "突破多方法预测、双向共享容量 MPC、执行感知门控、低误报检测与 Fail-Closed 融合，通过 178/178 证据核验。"; '
                'Milestone 4 (far right, peak): "Phase 4 · V7.6 - 2026.12" | "落地汉口江滩 44 区拓扑、三阳广场总览与无人机出箱桥接；通过 550/550 全栈测试，推进论文、软著、专利与白皮书转化。"'
            ),
        ),
        # P21: 工程验证、开源与知识产权成果
        SlideSpec(
            num=21,
            section="项目进展与展望",
            title="工程验证与知识产权成果",
            ref_keys=["slide:3"],
            prompt=(
                f"{CHROME_STYLE} {nav_header_spec('工程验证与知识产权成果', '项目进展与展望')} "
                "Match the header style of the reference slide, with the subtle pale silver-blue snow-mountain ridge silhouette and climbing blue line across the bottom background. "
                "Left side (38% width) has bold black narrative text with crimson-red highlights: "
                'Heading: "全栈实测验证与核心知识产权沉淀"; '
                'Body: "围绕主动感知、安全受约束规划与 AgentArts 人机协同，已完成全栈 550/550 自动化测试与 299 文件基线冻结，并同步推进发明专利、软件著作权与开源可复现体系建设，筑牢技术壁垒。". '
                "Right side (58% width) displays 3 cleanly layered shadowed white cards imitating an authentic proof showcase: "
                'Card 1 (top-left): clean green-badged terminal verification card titled "全栈自动化测试 550/550 通过 (2026-12-12)" showing: '
                '"后端测试: 398/398 通过 (14.23s) | 前端测试: 20文件 152/152 通过 (8.06s)" / '
                '"构建与演示: demo + demo:mvp + tsc/vite build 全通过 | V7.2 基线 299 文件零漂移"; '
                'Card 2 (top-right): clean official certificate-style document card titled "软件著作权登记申报" showing: '
                '"作品名称: SkyGuard 主动感知与可信疏散辅助决策系统" / '
                '"状态: 登记申报推进中（含完整源码、权限闭环与审计模块）"; '
                'Card 3 (bottom overlapping wide card): clean formal patent & open-source card titled "核心发明专利申报 & 可复现开源体系" showing: '
                '"发明专利布局: 聚焦 VoI 预算驱动主动调查、14维独立物理校验与防越权智能体编排方法（申报推进中）" / '
                '"开源复现资产: 全量 30 种子基准复现脚本 + 178/178 证据哈希清单 + 脱敏竞赛提交包".'
            ),
        ),
        # P22: 学术论文与技术白皮书成果
        SlideSpec(
            num=22,
            section="项目进展与展望",
            title="学术论文与技术白皮书成果",
            ref_keys=["slide:3"],
            prompt=(
                f"{CHROME_STYLE} {nav_header_spec('学术论文与技术白皮书成果', '项目进展与展望')} "
                "Match the header style of the reference slide, with the subtle pale silver-blue snow-mountain ridge silhouette across the bottom background. "
                "Left side (44% width) shows two clean overlapping crisp white academic document cover mockups with subtle shadows: "
                'Back sheet titled "《SkyGuard：面向大型活动散场的风险感知主动调查与可信人机协同》" showing clean two-column IEEE/academic paper layout with abstract, VoI formula, and benchmark table; '
                'Front sheet titled "《SkyGuard 项目技术设计说明书》（20页白皮书）" showing formal cover metadata, 4+1 architecture summary, and 0-violation audit badge. '
                "Right side (52% width) presents crisp structured highlights with crimson-red key terms: "
                'Block 1 heading: "学术论文研究与成果发表推进"; '
                'Bullets: "• 基于仓库冻结实验撰写《SkyGuard：面向大型活动散场的风险感知主动调查与可信人机协同》论文" / '
                '"• 系统论证 VoI 主动调查、时间扩展流规划、独立校验与四态状态机协同机理" / '
                '"• 坚持科研诚信，完整披露突增区间覆盖不足、负向实验与未实机硬件边界"; '
                'Block 2 heading: "20 页高标准技术设计白皮书交付"; '
                'Bullets: "• 覆盖 1-7 章完整工程架构、AgentArts 6节点蓝图、15项 MCP 与定量实测基准" / '
                '"• 通过学术排版审计与事实红线全量核查，关键红线违规项全数为 0".'
            ),
        ),
        # P23: 系统展示：实机界面与人机闭环
        SlideSpec(
            num=23,
            section="项目进展与展望",
            title="系统展示：实机界面与人机闭环",
            ref_keys=["slide:3", "shot:live", "shot:plan", "shot:audit"],
            prompt=(
                f"{CHROME_STYLE} {nav_header_spec('系统展示：实机界面与人机闭环', '项目进展与展望')} "
                "Use the header style from reference image 1. "
                "Left/center area (65% width) cleanly showcases the three real SkyGuard Daylight Civic Operations UI screenshots from reference images 2, 3, and 4 arranged cleanly inside crisp shadowed browser frames with light-lavender caption pills: "
                'Top-left large frame (from ref 2): SkyGuard /live overview showing Sanyang Plaza map heatmap and 44-zone KPIs, caption "现场总览 /live：三阳广场底图 + 44区实时负载与四态徽章"; '
                'Top-right frame (from ref 3): SkyGuard /plan simulation workbench showing 8-scenario matrix and 11-exit capacity bounds, caption "预案推演 /plan：8情景只读推演矩阵"; '
                'Bottom wide frame (from ref 4): SkyGuard /audit trace drawer showing agent.run and MCP tool call ledger, caption "审计轨迹 /audit：Agent 调用链与权限拦截留痕". '
                "Right column (31% width) is a clean soft-lavender card titled "
                '"端到端人机闭环演示路径" with 4 numbered steps connected by downward arrows: '
                '"① 注入低置信观测 (<0.6) -> 系统熔断进入 DEGRADED，收起全部路线" / '
                '"② Agent 按 VoI 排序建单 -> 生成 PENDING_APPROVAL 并预留资源" / '
                '"③ 管理员核对 context_version 审批派发（Stale 过期返回 409）" / '
                '"④ 现场 /staff 回写高置信证据 -> 独立重算恢复 NORMAL 并审计留痕". '
                'Bottom note inside card: "界面永久标注 LOCAL DEMO · 合成演示数据，真实云租户与现场演练待后续接入".'
            ),
        ),
        # P24: 商业前景与三档演进路径
        SlideSpec(
            num=24,
            section="项目进展与展望",
            title="商业前景与三档演进路径",
            ref_keys=["slide:3", "fig:6"],
            prompt=(
                f"{CHROME_STYLE} {nav_header_spec('商业前景与三档演进路径', '项目进展与展望')} "
                "Use the header style from reference image 1. "
                "Upper half (45% height) cleanly frames the three-tier deployment evolution diagram from reference image 2: "
                '"① T1·软件安全网关利旧版 (1-2周 / CCTV利旧约95% / 550测试+LOCAL DEMO已验证)" -> "平滑升级" -> '
                '"② T2·云边端 AgentArts 标配版 (3-4周 / 6节点编排+双层RAG+15项MCP / 契约Stub已测待云租户)" -> "全栈演进" -> '
                '"③ T3·昇腾边缘全栈演进版 (6-10周 / 测绘+CANN/OM演进 / CPU ONNX基准·待NPU与测绘)". '
                "Lower half (44% height) imitates a 3-card folder-tab layout with rounded periwinkle-indigo (#7B7EE8) top-left folder tabs on white shadowed cards: "
                'Card 1 tab "大型体育场馆散场", bullets: "• T1/T2 利旧现有监控网关，低改造门槛" / "• 多闸口容量硬约束与赛后峰值分级疏导" / "• 审批闭环杜绝误报引发广播踩踏"; '
                'Card 2 tab "城市滨水开放景区", bullets: "• 汉口江滩 44区声明式零代码拓扑复用" / "• 防汛规则与台阶通道阈值物理约束" / "• 无人机观察出箱协同补盲视野盲区"; '
                'Card 3 tab "高并发交通枢纽", bullets: "• 面向 T3 昇腾边缘算力平滑接入演进" / "• 多传感器 Fail-Closed 融合防冲突偏移" / "• 人工授权底线保障枢纽应急可控". '
                'Bottom narrow note bar reading: "注：三档部署周期与利旧比例为工程估算规划（非实测财务 ROI）；T2 云租户与 T3 昇腾 NPU/现场测绘须外部条件就绪后实测验证。"'
            ),
        ),
        # P25: Thanks
        SlideSpec(
            num=25,
            section="致谢",
            title="THANKS",
            ref_keys=["slide:1"],
            prompt=(
                "A clean 16:9 widescreen closing slide matching the cover slide's exact Huawei ICT Competition aesthetic (from reference image 1). "
                "Soft pearl-white background (#F6F7FC) with flowing translucent pastel pink, lavender, and cyan light-wave ribbons across the lower half. "
                'Top-left small clean text: "第十一届华为ICT大赛中国创新赛 · 赛题2 (AgentArts)". '
                'Upper-center large bold deep royal purple (#5E3A9B) heading: "THANKS", '
                'and directly below it clean medium purple Chinese subtitle: "SkyGuard：可信主动感知与安全受约束疏散决策智能体 · 敬请各位专家批评指正". '
                "Lower center displays the same vibrant cyan-and-blue geometric mosaic illustration of a futuristic tech shield and forward-striding digital figure with sharp tech keywords "
                '("AgentArts", "MCP", "VoI", "TEN-MCF", "MPC", "Fail-Closed", "RBAC", "Ascend", "RAG", "Audit") '
                'and stacked text "CONNECTION", "SAFETY", "FUTURE" to its right. '
                'Bottom-right corner displays "I. C. The Future" (cyan, red, blue).'
            ),
        ),
    ]
    return slides


def resolve_refs(ref_keys: list[str]) -> list[Path]:
    mapping = {
        "slide:1": SLIDES_DIR / "slide_01.png",
        "slide:3": SLIDES_DIR / "slide_03.png",
        "fig:1": FIGURES_DIR / "fig1_system_architecture.png",
        "fig:2": FIGURES_DIR / "fig2_agentarts_workflow.png",
        "fig:3": FIGURES_DIR / "fig3_safety_statemachine_and_reservation.png",
        "fig:4a": FIGURES_DIR / "fig4a_latency_and_voi.png",
        "fig:4b": FIGURES_DIR / "fig4b_stability_and_fusion.png",
        "fig:5": FIGURES_DIR / "fig5_rag_knowledge_workflow.png",
        "fig:6": FIGURES_DIR / "fig6_commercial_roi.png",
        "shot:live": SCREENSHOTS_DIR / "01-live-overview.png",
        "shot:plan": SCREENSHOTS_DIR / "02-plan-simulation.png",
        "shot:audit": SCREENSHOTS_DIR / "03-audit-agent-trace.png",
    }
    paths: list[Path] = []
    for k in ref_keys:
        p = mapping[k]
        if not p.exists():
            raise FileNotFoundError(f"Missing reference asset for {k}: {p}")
        paths.append(p)
    return paths


def load_manifest() -> dict[str, Any]:
    if MANIFEST_PATH.exists():
        return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    return {"slides": {}}


def save_manifest(data: dict[str, Any]) -> None:
    SLIDES_DIR.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def extract_json_payload(stdout: str) -> dict[str, Any] | None:
    text = stdout.strip()
    if not text:
        return None
    # Find last JSON object in output
    idx = text.rfind("{")
    while idx != -1:
        candidate = text[idx:]
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            idx = text.rfind("{", 0, idx)
    return None


def find_newest_image_in_downloads(since_ts: float) -> Path | None:
    downloads_root = Path.home() / "Downloads" / "gflow-cli" / "images"
    if not downloads_root.exists():
        return None
    candidates = [
        p
        for p in downloads_root.rglob("*")
        if p.is_file() and p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"} and p.stat().st_mtime >= since_ts - 5
    ]
    if not candidates:
        return None
    candidates.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return candidates[0]


def generate_single_slide(
    spec: SlideSpec,
    model: str,
    project_id: str,
    force: bool = False,
    transport: str = "",
) -> Path:
    SLIDES_DIR.mkdir(parents=True, exist_ok=True)
    out_file = SLIDES_DIR / f"slide_{spec.num:02d}.png"
    if out_file.exists() and not force and out_file.stat().st_size > 20_000:
        print(f"[Slide {spec.num:02d}] Exists ({out_file.stat().st_size} bytes), skipping.")
        return out_file

    refs = resolve_refs(spec.ref_keys)
    subcmd = "i2i" if refs else "t2i"
    cmd = [
        "gflow",
        "image",
        subcmd,
        spec.prompt,
        "--model",
        model,
        "--aspect",
        "16:9",
        "-n",
        "1",
        "--project",
        project_id,
        "--out-file",
        str(out_file),
        "--json",
    ]
    if transport:
        cmd.extend(["--transport", transport])
    for r in refs:
        cmd.extend(["--ref", str(r)])

    env = os.environ.copy()
    env["GFLOW_CLI_UPDATE_CHECK"] = "0"

    print(f"[Slide {spec.num:02d}] Generating ({subcmd}, model={model}, refs={len(refs)}): {spec.title}")
    start_ts = time.time()
    proc = subprocess.run(cmd, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=360)

    payload = extract_json_payload(proc.stdout)
    saved_path: Path | None = None

    jpg_fallback = out_file.with_suffix(".jpg")
    if out_file.exists() and out_file.stat().st_size > 20_000:
        saved_path = out_file
    elif jpg_fallback.exists() and jpg_fallback.stat().st_size > 20_000:
        saved_path = jpg_fallback
    elif payload:
        images = payload.get("images") or []
        if isinstance(images, list) and images and isinstance(images[0], dict):
            lp = images[0].get("local_path")
            if lp and Path(str(lp)).exists() and Path(str(lp)).stat().st_size > 20_000:
                saved_path = Path(str(lp))
        if saved_path is None:
            files = payload.get("files") or payload.get("outputs") or []
            if isinstance(files, list) and files:
                first = Path(str(files[0]))
                if first.exists() and first.stat().st_size > 20_000:
                    saved_path = first

    if saved_path is None:
        newest = find_newest_image_in_downloads(start_ts)
        if newest and newest.stat().st_size > 20_000:
            saved_path = newest

    if proc.returncode != 0 and saved_path is None:
        raise RuntimeError(
            f"gflow failed for slide {spec.num:02d} (exit={proc.returncode}):\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )

    if saved_path is None:
        raise RuntimeError(f"gflow produced no output file for slide {spec.num:02d}.\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}")

    if saved_path.resolve() != out_file.resolve():
        with Image.open(saved_path) as im:
            im.convert("RGB").save(out_file, format="PNG")
        if saved_path.resolve() == jpg_fallback.resolve():
            jpg_fallback.unlink(missing_ok=True)
    else:
        # Ensure PNG format and verify readable
        with Image.open(out_file) as im:
            w, h = im.size
            if im.format != "PNG":
                im.convert("RGB").save(out_file, format="PNG")

    with Image.open(out_file) as im:
        w, h = im.size
        ratio = w / h
        if not (1.65 <= ratio <= 1.90):
            raise RuntimeError(f"Slide {spec.num:02d} aspect ratio unexpected: {w}x{h} ({ratio:.2f})")

    manifest = load_manifest()
    manifest["slides"][f"{spec.num:02d}"] = {
        "num": spec.num,
        "section": spec.section,
        "title": spec.title,
        "model": model,
        "refs": spec.ref_keys,
        "file": str(out_file.relative_to(REPO_ROOT)).replace("\\", "/"),
        "size": f"{w}x{h}",
        "bytes": out_file.stat().st_size,
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    save_manifest(manifest)
    print(f"[Slide {spec.num:02d}] OK -> {out_file.name} ({w}x{h}, {out_file.stat().st_size} bytes)")
    return out_file


def assemble_pdf(specs: list[SlideSpec]) -> Path:
    missing = [s.num for s in specs if not (SLIDES_DIR / f"slide_{s.num:02d}.png").exists()]
    if missing:
        raise FileNotFoundError(f"Cannot assemble PDF, missing slides: {missing}")

    doc = pymupdf.open()
    page_w, page_h = 960.0, 540.0  # Exact 16:9 (13.3333in x 7.5in)
    for s in specs:
        img_path = SLIDES_DIR / f"slide_{s.num:02d}.png"
        page = doc.new_page(width=page_w, height=page_h)
        page.insert_image(pymupdf.Rect(0, 0, page_w, page_h), filename=str(img_path), keep_proportion=False)

    OUT_PDF.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(OUT_PDF), deflate=True, garbage=3)
    doc.close()
    print(f"[PDF] Assembled {len(specs)} pages -> {OUT_PDF} ({OUT_PDF.stat().st_size} bytes)")
    return OUT_PDF


def assemble_pptx(specs: list[SlideSpec]) -> Path:
    from pptx import Presentation
    from pptx.util import Inches

    missing = [s.num for s in specs if not (SLIDES_DIR / f"slide_{s.num:02d}.png").exists()]
    if missing:
        raise FileNotFoundError(f"Cannot assemble PPTX, missing slides: {missing}")

    prs = Presentation()
    prs.slide_width = Inches(13.3333)
    prs.slide_height = Inches(7.5)
    blank_layout = prs.slide_layouts[6]

    for s in specs:
        img_path = SLIDES_DIR / f"slide_{s.num:02d}.png"
        slide = prs.slides.add_slide(blank_layout)
        slide.shapes.add_picture(
            str(img_path),
            0,
            0,
            width=prs.slide_width,
            height=prs.slide_height,
        )

    OUT_PPTX.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUT_PPTX))
    print(f"[PPTX] Assembled {len(specs)} slides -> {OUT_PPTX} ({OUT_PPTX.stat().st_size} bytes)")
    return OUT_PPTX


def parse_slide_list(arg: str) -> list[int]:
    result: list[int] = []
    for part in arg.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            result.extend(range(int(a), int(b) + 1))
        else:
            result.append(int(part))
    return sorted(set(result))


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate SkyGuard 25-page PPT PDF using gflow.")
    parser.add_argument("--slides", type=str, default="", help="Comma/range list of slide numbers, e.g. 1,3 or 4-10")
    parser.add_argument("--all", action="store_true", help="Generate all 25 slides sequentially (skipping existing unless --force)")
    parser.add_argument("--force", action="store_true", help="Regenerate even if target PNG exists")
    parser.add_argument("--assemble", action="store_true", help="Assemble slide_01.png..slide_25.png into final PDF")
    parser.add_argument("--assemble-pptx", action="store_true", help="Assemble slide_01.png..slide_25.png into final 16:9 PPTX")
    parser.add_argument("--model", type=str, default=DEFAULT_MODEL, help="gflow image model (default: nano3)")
    parser.add_argument("--transport", type=str, default="", help="Optional gflow transport override (ui_automation or direct_http)")
    parser.add_argument("--project", type=str, default=DEFAULT_PROJECT_ID, help="Flow project ID")
    parser.add_argument("--sleep", type=float, default=3.0, help="Seconds to pause between sequential gflow calls")
    args = parser.parse_args()

    specs = build_slide_specs()
    spec_map = {s.num: s for s in specs}

    target_nums: list[int] = []
    if args.slides:
        target_nums = parse_slide_list(args.slides)
    elif args.all:
        target_nums = [s.num for s in specs]

    for idx, num in enumerate(target_nums):
        if num not in spec_map:
            raise ValueError(f"Unknown slide number: {num}")
        generate_single_slide(
            spec_map[num],
            model=args.model,
            project_id=args.project,
            force=args.force,
            transport=args.transport,
        )
        if idx < len(target_nums) - 1:
            time.sleep(args.sleep)

    if args.assemble:
        assemble_pdf(specs)

    if args.assemble_pptx:
        assemble_pptx(specs)

    if not target_nums and not args.assemble and not args.assemble_pptx:
        parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
