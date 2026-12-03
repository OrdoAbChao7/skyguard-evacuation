---
name: SkyGuard
description: Daylight Civic Operations Folio for trustworthy crowd monitoring and evacuation assistance
colors:
  civic-forest: "#1b4332"
  alabaster-sage: "#f2f5f3"
  porcelain-surface: "#ffffff"
  mist-surface: "#f6f9f7"
  botanical-border: "#dce6e0"
  botanical-border-strong: "#bfd1c7"
  pine-ink: "#16241d"
  sage-muted: "#4d6558"
  sage-faint: "#677e71"
  safety-normal: "#059669"
  safety-reroute: "#b45309"
  safety-reject: "#dc2626"
  safety-degraded: "#7c3aed"
  safety-info: "#0284c7"
typography:
  display:
    fontFamily: "'Public Sans', 'PingFang SC', 'Microsoft YaHei', sans-serif"
    fontSize: "2.25rem"
    fontWeight: 800
    lineHeight: 1.05
    letterSpacing: "-0.02em"
  headline:
    fontFamily: "'Public Sans', 'PingFang SC', 'Microsoft YaHei', sans-serif"
    fontSize: "1.0625rem"
    fontWeight: 700
    lineHeight: 1.3
    letterSpacing: "-0.01em"
  title:
    fontFamily: "'Public Sans', 'PingFang SC', 'Microsoft YaHei', sans-serif"
    fontSize: "0.90625rem"
    fontWeight: 700
    lineHeight: 1.35
  body:
    fontFamily: "'Public Sans', 'PingFang SC', 'Microsoft YaHei', 'Noto Sans SC', sans-serif"
    fontSize: "0.8125rem"
    fontWeight: 400
    lineHeight: 1.55
  label:
    fontFamily: "'JetBrains Mono', 'Cascadia Code', 'SFMono-Regular', Consolas, monospace"
    fontSize: "0.71875rem"
    fontWeight: 600
    lineHeight: 1.3
    letterSpacing: "0.04em"
rounded:
  control: "10px"
  inner: "12px"
  card: "16px"
  pill: "999px"
spacing:
  xs: "6px"
  sm: "10px"
  md: "14px"
  lg: "16px"
  xl: "20px"
components:
  button-primary:
    backgroundColor: "{colors.civic-forest}"
    textColor: "{colors.porcelain-surface}"
    rounded: "{rounded.control}"
    padding: "0 14px"
    height: "36px"
  button-secondary:
    backgroundColor: "{colors.porcelain-surface}"
    textColor: "{colors.pine-ink}"
    rounded: "{rounded.control}"
    padding: "0 14px"
    height: "36px"
  surface-card:
    backgroundColor: "{colors.porcelain-surface}"
    textColor: "{colors.pine-ink}"
    rounded: "{rounded.card}"
    padding: "16px"
  nav-rail-active:
    backgroundColor: "{colors.porcelain-surface}"
    textColor: "{colors.pine-ink}"
    rounded: "{rounded.inner}"
    padding: "0 12px"
    height: "42px"
  state-pill:
    backgroundColor: "{colors.porcelain-surface}"
    textColor: "{colors.pine-ink}"
    rounded: "{rounded.pill}"
    padding: "5px 12px"
---

# Design System: SkyGuard

## Overview

**Creative North Star: "Daylight Civic Operations Folio"**

SkyGuard's visual system replaces generic near-black, 90-degree boxy AI command screens with a calm, daylight-legible municipal operations folio. A committed deep civic-forest top navigation bar anchors the shell (customizable via global theme color swatches, presets, or free Hex/color picker with automatic WCAG luminance contrast), while pure porcelain rounded sheets float over an alabaster-sage ground so the Sanyang Plaza map and venue heatmap immediately dominate visual attention.

Every surface earns its place by answering a single operational question—where the crowd is right now, which zone faces peak load, how total headcount tracks against holding capacity, and whether the backend safety state allows evacuation route publication. High-saturation color is strictly quarantined to the spatial thermal layer, four-state safety badges, and the horizontal capacity ceiling line.

**Key Characteristics:**
- Committed civic-forest top navigation bar anchoring a daylight alabaster-sage workspace, with full global theme color customization (`ThemeSettings`) and optional dark presets while keeping four-state safety semantics strictly isolated.
- Soft, deliberate corner radii across all cards, map frames, controls, and pills—zero harsh 90-degree boxy chrome.
- Map-first five-region `/live` overview placing Sanyang Plaza (`SanyangMap`) at center stage with one-click toggle to the 44-region evacuation topology; secondary detail panels live in an organized below-the-fold tab deck and topbar routes (`/plan`, `/sanyang`, `/replay`, `/audit`).
- Strictly decoupled four-state safety semantics (`NORMAL`, `REROUTE`, `REJECT`, `DEGRADED`) paired with text and non-color patterns.

## Colors

A restrained daylight neutral palette anchored by one deep civic-forest structural rail and strictly reserved safety semantics.

### Primary
- **Civic Forest** (`civic-forest`): Deep municipal forest green anchoring the left navigation rail, primary action buttons, and active trend line. Never collides with safety-normal emerald.

### Neutral
- **Alabaster Sage** (`alabaster-sage`): Subtle daylight-tinted workspace background that separates white sheets without heavy shadows.
- **Porcelain Surface** (`porcelain-surface`): Elevated card and topbar background carrying primary maps, telemetry, and lists.
- **Mist Surface** (`mist-surface`): Recessed inner wells for map backdrops, gate throughput pills, and ranked zone rows.
- **Botanical Border** (`botanical-border`) & **Strong Border** (`botanical-border-strong`): 1px structural hairlines separating surfaces cleanly.
- **Pine Ink** (`pine-ink`), **Sage Muted** (`sage-muted`), **Sage Faint** (`sage-faint`): Three-step WCAG AA text contrast hierarchy.

### Semantic Safety Palette
- **Safety Normal** (`safety-normal`): Certified `NORMAL` state and validated evacuation routes only.
- **Safety Reroute** (`safety-reroute`): `REROUTE` state and watch-level crowd density.
- **Safety Reject** (`safety-reject`): `REJECT` state, hard constraint violations, closed corridors, and the horizontal max-capacity ceiling line.
- **Safety Degraded** (`safety-degraded`): Highest-priority `DEGRADED` state and unverified candidate routes (always dashed).
- **Safety Info** (`safety-info`): Neutral informational highlights.

### Named Rules
- **The Quarantined Chroma Rule.** Saturated hues appear only inside the heatmap layer, safety four-state badges, risk indicators, and the capacity ceiling line—never as decorative chrome or multi-colored KPI tiles.
- **The Non-Color Safety Rule.** Every safety state, closed corridor, unknown channel, and unverified candidate route pairs color with explicit Chinese/code labels and dashed or distinct stroke geometry.

## Typography

**Display & UI Font:** Self-hosted `Public Sans` variable webfont (`frontend/public/fonts/public-sans-latin*.woff2`) paired with CJK system stack (`PingFang SC`, `Microsoft YaHei`, `Noto Sans SC`, sans-serif)
**Monospace Data Font:** `JetBrains Mono`, `Cascadia Code`, `SFMono-Regular`, Consolas, monospace

**Character:** Calm, legible, high-scanability operational sans with strict `tabular-nums` alignment across every headcount, capacity figure, rate, and timestamp.

### Hierarchy
- **Display** (800, 36px, 1.05): Hero total crowd headcount (`ov-hero-number`) and focused hotspot count.
- **Headline** (700, 17px, 1.3): Active view heading in the topbar (`现场总览`, `事件与决策`, etc.).
- **Title** (700, 14.5px, 1.35): Card titles (`现场热力与疏散拓扑`, `总人数趋势`, `各区域人数与容量`).
- **Body** (400, 13px, 1.55): Primary lists, safety headlines, tables, and form controls.
- **Label** (600, 11.5px, 1.3): Tabular badges, status codes, and chart datum annotations.

### Named Rules
- **The No-Eyebrow Rule.** Card and page headings speak for themselves; never place uppercase kickers or eyebrows above headings.
- **The Tabular Telemetry Rule.** Every numeric count, occupancy percentage, rate, and timestamp uses `font-variant-numeric: tabular-nums`.

## Layout

Desktop command center uses a two-column outer shell (`204px` sticky left rail + fluid workspace) with a `62px` rounded topbar above the active view.

The primary `现场总览` view uses a 3-column desktop grid (`minmax(0, 1.52fr) 310px 272px`) with `14px` gutters:
1. **Center-Left Stage**: Dominant interactive venue heatmap (`1.48fr`) over a balanced 2-up split (`人最多区域热力聚焦` + `安全决策与校验`).
2. **Center-Right Telemetry**: Stacked `现场总人数` + `总人数趋势` (with dashed max capacity line) + `区域风险分布` donut.
3. **Far-Right Occupancy Ledger**: Full-height scrollable `各区域人数与容量` list synced to map focus.

Responsive collapse:
- `<= 1280px`: 2-column grid with `各区域人数与容量` spanning full width below (capped height with internal scroll).
- `<= 980px`: Left rail transforms into a compact horizontal scrollable top navigation strip; single-column content flow.
- `<= 720px`: Compact outer padding (`10px 12px`), single-column hotspot/gate splits, minimum `240px` map stage.

## Elevation & Depth

Tonal layering plus a single whisper-quiet ambient card shadow (`0 12px 30px -22px rgba(20, 44, 32, 0.22)`). Depth comes primarily from porcelain cards resting on an alabaster-sage canvas with crisp 1px botanical borders—never glowing neon shadows or zero-blur block offsets.

## Shapes

Deliberately softened geometry across every surface tier:
- Primary cards and topbar: `16px` radius
- Map viewport, hotspot stage, zone rows, active rail items: `12px` radius
- Buttons, selects, textareas, map tool controls: `10px` radius
- Status badges, risk chips, progress tracks: `999px` full pill
- SVG map region nodes: `14px` corner radius (clamped on compact boxes); exit tags `8px`

## Components

### Buttons
- **Shape:** Soft rounded rectangle (`10px` radius), `36px` minimum height.
- **Primary:** Civic Forest fill with porcelain text for the single primary action (`写入模拟观测`, `登记并确认事件`).
- **Secondary:** Porcelain fill with 1px botanical border, shifting to Mist Surface on hover.

### Cards / Containers
- **Corner Style:** `16px` outer radius, `16px` internal padding, `10px` vertical rhythm.
- **Border:** Full 1px `botanical-border`—never one-sided colored stripes on rounded cards.

### Navigation Rail
- **Style:** Full-height `204px` Civic Forest rail separating primary overview from secondary views (`事件与决策`, `协同与工单`, `感知回放`, `审计与演示`).
- **Active State:** Crisp Porcelain pill (`12px` radius) with Pine Ink bold text and subtle elevation.

### Signature Component: Unified Spatial Heatmap & Capacity Ledger
- Central SVG `NetworkMap` combines region topology, occupancy-scaled radial thermal density glows, and validated/candidate evacuation routes. Clicking any region on the map, hotspot focus lens, or right-hand occupancy list zooms to that zone while subtly dimming unselected regions (`opacity: 0.56`).

## Do's and Don'ts

### Do:
- **Do** keep the active venue map/heatmap as the largest visual anchor of `现场总览`.
- **Do** route secondary workflows (incidents, Agent/work orders, perception replay, audit) through left-rail views instead of stacking them below the overview.
- **Do** preserve `role="status"` strictly as a singleton on the topbar four-state safety badge.
- **Do** mark synthetic scenarios, uncalibrated sensors, and degraded states plainly without hiding provenance.

### Don't:
- **Don't** use sharp 90-degree corners (`border-radius: 0`) on cards, panels, or map region blocks.
- **Don't** add eyebrows/kickers above headings, gradient text, neon halos, or one-sided accent bars on rounded containers.
- **Don't** hardcode venue names or fabricate entrance/crowd counts—all numbers must come from scenario JSON and backend APIs.
- **Don't** render green/validated routes under `REJECT` or present stale `DEGRADED` observations as live.
