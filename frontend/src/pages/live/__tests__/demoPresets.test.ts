import { describe, expect, it } from 'vitest';
import { ALL_REGION_IDS, DEMO_PRESETS, MID_CREST } from '../demoPresets';

describe('demoPresets 五档梯度', () => {
  it('恰好 5 档，level 依次 0–4，档位 id 与顺序固定', () => {
    expect(DEMO_PRESETS.map(preset => preset.id)).toEqual([
      'A_normal', 'B_mild', 'C_high', 'D_capacity', 'E_overload',
    ]);
    expect(DEMO_PRESETS.map(preset => preset.level)).toEqual([0, 1, 2, 3, 4]);
  });

  it('ALL_REGION_IDS 恰好 44 个且不重复（与场景 region 数一致），E 档全部覆盖', () => {
    expect(ALL_REGION_IDS).toHaveLength(44);
    expect(new Set(ALL_REGION_IDS).size).toBe(44);
    expect(DEMO_PRESETS[4].surges.map(item => item.region_id)).toEqual(ALL_REGION_IDS);
  });

  it('A 只铺底；B/C/D 加压中段 5 个滩顶（15% / 25% / 40%）', () => {
    expect(DEMO_PRESETS[0].surges).toHaveLength(0);
    const cases = [[1, 0.15], [2, 0.25], [3, 0.4]] as const;
    for (const [index, ratio] of cases) {
      expect(DEMO_PRESETS[index].surges.map(item => item.region_id)).toEqual(MID_CREST);
      expect(DEMO_PRESETS[index].surges.map(item => item.ratio)).toEqual([ratio, ratio, ratio, ratio, ratio]);
    }
  });

  it('预期数值与后端实测一致：A/B/C 通过校验，D/E 拒绝且路线取候选方案', () => {
    expect(DEMO_PRESETS[0].expected).toEqual({
      state: 'NORMAL', approxPersons: 22100, approxRoutes: 84, validationPass: true, routeDisplay: 'validated',
    });
    expect(DEMO_PRESETS[1].expected).toEqual({
      state: 'NORMAL', approxPersons: 43120, approxRoutes: 133, validationPass: true, routeDisplay: 'validated',
    });
    expect(DEMO_PRESETS[2].expected).toEqual({
      state: 'NORMAL', approxPersons: 60800, approxRoutes: 204, validationPass: true, routeDisplay: 'validated',
    });
    expect(DEMO_PRESETS[3].expected).toEqual({
      state: 'REJECT', approxPersons: 87320, approxRoutes: 185, validationPass: false, routeDisplay: 'candidate',
    });
    expect(DEMO_PRESETS[4].expected).toEqual({
      state: 'REJECT', approxPersons: 448640, approxRoutes: 195, validationPass: false, routeDisplay: 'candidate',
    });
  });
});
