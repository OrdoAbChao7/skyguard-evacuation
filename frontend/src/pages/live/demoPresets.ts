/**
 * 五档演示梯度。数值经后端 SafetyDecisionService 实测校准（2026-11-29，44 区域场景）：
 *
 * A 常态     22,100 人 ·  84 路线 · NORMAL · 通过校验
 * B 轻微聚集 43,120 人 · 133 路线 · NORMAL · 通过校验
 * C 局部高危 60,800 人 · 204 路线 · NORMAL · 通过校验   ← 主线演示档
 * D 容量告急 87,320 人 · 185 路线 · REJECT · 未通过（黄线候选）
 * E 全域过载 448,640 人 · 195 路线 · REJECT · 未通过
 *
 * 中段 5 个滩顶平台：R_S04~R_S08 _L1_CREST。
 * 25% 是「仍可通过校验」的上界，26% 即 REJECT。
 *
 * 设计意图：让评委看到「压力逐步上升 → 系统持续重分配 → 突破容量边界才拒绝」的完整过程，
 * 而不是在「全绿」和「全红」两个极端之间跳变。
 */
export interface DemoPreset {
  id: string;
  label: string;
  /** 一句话说明这一档在演示什么 */
  description: string;
  /** 压力等级 0–4，用于渲染强度条 */
  level: 0 | 1 | 2 | 3 | 4;
  surges: Array<{ region_id: string; ratio: number }>;
  expected: {
    state: string;
    approxPersons: number;
    approxRoutes: number;
    validationPass: boolean;
    routeDisplay: 'validated' | 'candidate';
  };
}

export const MID_CREST = ['R_S04_L1_CREST', 'R_S05_L1_CREST', 'R_S06_L1_CREST', 'R_S07_L1_CREST', 'R_S08_L1_CREST'];

/** 场景全部 44 个区域（11 闸口广场 + 11 滩顶 + 11 耐水生态带 + 11 亲水步道）。 */
export const ALL_REGION_IDS = [
  'R_GATE_01_PLAZA', 'R_GATE_02_PLAZA', 'R_GATE_03_PLAZA', 'R_GATE_04_PLAZA', 'R_GATE_05_PLAZA',
  'R_GATE_06_PLAZA', 'R_GATE_07_PLAZA', 'R_GATE_08_PLAZA', 'R_GATE_09_PLAZA', 'R_GATE_10_PLAZA',
  'R_GATE_11_PLAZA',
  'R_S01_L1_CREST', 'R_S02_L1_CREST', 'R_S03_L1_CREST', 'R_S04_L1_CREST', 'R_S05_L1_CREST',
  'R_S06_L1_CREST', 'R_S07_L1_CREST', 'R_S08_L1_CREST', 'R_S09_L1_CREST', 'R_S10_L1_CREST', 'R_S11_L1_CREST',
  'R_S01_L2_ECO', 'R_S02_L2_ECO', 'R_S03_L2_ECO', 'R_S04_L2_ECO', 'R_S05_L2_ECO',
  'R_S06_L2_ECO', 'R_S07_L2_ECO', 'R_S08_L2_ECO', 'R_S09_L2_ECO', 'R_S10_L2_ECO', 'R_S11_L2_ECO',
  'R_S01_L3_RIVER', 'R_S02_L3_RIVER', 'R_S03_L3_RIVER', 'R_S04_L3_RIVER', 'R_S05_L3_RIVER',
  'R_S06_L3_RIVER', 'R_S07_L3_RIVER', 'R_S08_L3_RIVER', 'R_S09_L3_RIVER', 'R_S10_L3_RIVER', 'R_S11_L3_RIVER',
];

const surge = (ids: string[], ratio: number) => ids.map(region_id => ({ region_id, ratio }));

export const DEMO_PRESETS: DemoPreset[] = [
  {
    id: 'A_normal',
    label: 'A · 常态',
    description: '全部 44 个区域使用演示基线。系统常态运行，84 条已校验路线全部通过。',
    level: 0,
    surges: [],
    expected: { state: 'NORMAL', approxPersons: 22100, approxRoutes: 84, validationPass: true, routeDisplay: 'validated' },
  },
  {
    id: 'B_mild',
    label: 'B · 轻微聚集',
    description: '中段 5 个滩顶平台升至 15% 容量。人数翻近一倍，系统重新分配，路线增至 133 条，仍通过校验。',
    level: 1,
    surges: surge(MID_CREST, 0.15),
    expected: { state: 'NORMAL', approxPersons: 43120, approxRoutes: 133, validationPass: true, routeDisplay: 'validated' },
  },
  {
    id: 'C_high',
    label: 'C · 局部高危',
    description: '中段 5 个滩顶升至 25% 容量。人数是基线 2.75 倍，路线增至 204 条，系统仍在容量边界内通过校验。',
    level: 2,
    surges: surge(MID_CREST, 0.25),
    expected: { state: 'NORMAL', approxPersons: 60800, approxRoutes: 204, validationPass: true, routeDisplay: 'validated' },
  },
  {
    id: 'D_capacity',
    label: 'D · 容量告急',
    description: '中段 5 个滩顶升至 40% 容量。出口吞吐被打穿，系统拒绝发布（REJECT），但给出 185 条候选方案供比较。',
    level: 3,
    surges: surge(MID_CREST, 0.40),
    expected: { state: 'REJECT', approxPersons: 87320, approxRoutes: 185, validationPass: false, routeDisplay: 'candidate' },
  },
  {
    id: 'E_overload',
    label: 'E · 全域过载',
    description: '全部 44 个区域升至 80% 容量。全园约 44.9 万人，远超出口吞吐极限；系统拒绝发布（REJECT），并给出 195 条候选方案供比较。',
    level: 4,
    surges: surge(ALL_REGION_IDS, 0.80),
    expected: { state: 'REJECT', approxPersons: 448640, approxRoutes: 195, validationPass: false, routeDisplay: 'candidate' },
  },
];

