import type { MatrixScenarioParams } from './planAdvice';

/**
 * 8 个固定推演情景。
 *
 * 情景只描述「关闭哪些出口 / 封控哪些区域」，不含人数与时限：
 * 这两个参数来自活动参数表单，每次运行统一注入。
 *
 * 这些情景由矩阵固定展示，左侧不再提供勾选；固定极端假设沿用只读推演口径。
 */
export const matrixScenarios: MatrixScenarioParams[] = [
  { name: '全部正常（当前基线）', disabled_exits: [], closed_regions: [] },
  { name: 'GATE_02_G02 失效', disabled_exits: ['GATE_02_G02'], closed_regions: [] },
  { name: 'GATE_09_G09 失效', disabled_exits: ['GATE_09_G09'], closed_regions: [] },
  { name: 'GATE_02+G09 同时失效', disabled_exits: ['GATE_02_G02', 'GATE_09_G09'], closed_regions: [] },
  { name: '北段全失效', disabled_exits: ['GATE_01_G01', 'GATE_02_G02', 'GATE_03_G03'], closed_regions: [] },
  { name: '中段全失效', disabled_exits: ['GATE_04_G04', 'GATE_05_G05', 'GATE_06_G06'], closed_regions: [] },
  { name: 'G02 失效 + 门区封控', disabled_exits: ['GATE_02_G02'], closed_regions: ['R_GATE_01_PLAZA'] },
  { name: 'GATE_01_G01 失效', disabled_exits: ['GATE_01_G01'], closed_regions: [] },
];