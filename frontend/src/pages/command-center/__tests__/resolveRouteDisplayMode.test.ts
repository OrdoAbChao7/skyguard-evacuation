import { describe, expect, it } from 'vitest';
import type { SafetyStatus } from '../../../services/safetyApi';
import { resolveRouteDisplayMode } from '../commandCenterUtils';

function status(overrides: {
  state?: string;
  validated?: boolean;
  candidate?: boolean;
  plan?: boolean;
  candidatePlan?: boolean;
}): SafetyStatus {
  return {
    state: {
      state: overrides.state ?? 'NORMAL',
      validated_route_display_allowed: overrides.validated ?? true,
      candidate_route_display_allowed: overrides.candidate ?? false,
    },
    plan: overrides.plan ? { routes: [] } : null,
    candidate_plan: overrides.candidatePlan ? { routes: [] } : null,
  } as unknown as SafetyStatus;
}

describe('resolveRouteDisplayMode', () => {
  it('没有状态或禁止显示路线时返回 none', () => {
    expect(resolveRouteDisplayMode(null, true)).toBe('none');
    expect(resolveRouteDisplayMode(status({ plan: true }), false)).toBe('none');
  });

  it('可发布的已验证方案返回 validated', () => {
    expect(resolveRouteDisplayMode(status({ plan: true }), true)).toBe('validated');
  });

  it('已验证路线不可显示但候选方案允许时返回 candidate', () => {
    expect(resolveRouteDisplayMode(status({
      validated: false,
      candidate: true,
      plan: true,
      candidatePlan: true,
    }), true)).toBe('candidate');
  });

  it('REJECT 态即使带有已验证标记也不显示绿色路线', () => {
    expect(resolveRouteDisplayMode(status({
      state: 'REJECT',
      validated: true,
      plan: true,
    }), true)).toBe('none');
  });
});