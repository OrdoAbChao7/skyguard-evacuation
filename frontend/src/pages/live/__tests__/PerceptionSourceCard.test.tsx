import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import PerceptionSourceCard from '../components/PerceptionSourceCard';
import type { SafetyScenarioSummary, SafetyStatus, SafetyUavSummary } from '../../../services/safetyApi';

const scenario = {
  config: { max_observation_age_seconds: 90 },
} as unknown as SafetyScenarioSummary;

const uav = {
  units: [
    { id: 'UAV-1', status: 'available' },
    { id: 'UAV-2', status: 'available' },
    { id: 'UAV-3', status: 'maintenance' },
  ],
} as unknown as SafetyUavSummary;

function statusWith(lastValidAt: string | null, observations: number): SafetyStatus {
  return {
    last_valid_observation_at: lastValidAt,
    state: { last_valid_observation_at: lastValidAt },
    observations: Array.from({ length: observations }, (_, index) => ({
      id: `obs-${index}`,
      valid: true,
      source: 'simulation',
    })),
  } as unknown as SafetyStatus;
}

describe('PerceptionSourceCard 数据源边界', () => {
  it('无人机数取自 units；规划不依赖视频；展示真实接入端点与新鲜度', () => {
    render(
      <PerceptionSourceCard
        scenario={scenario}
        status={statusWith(new Date().toISOString(), 2)}
        uav={uav}
      />,
    );

    expect(screen.getByText('2 架可用 · 事件驱动 · 无在执行航次')).toBeInTheDocument();
    expect(screen.getByText('否（路线由区域人数观测驱动）')).toBeInTheDocument();
    expect(screen.getByText('演示基线 / 手动注入')).toBeInTheDocument();
    expect(screen.getByText(/✔ 在有效期内（剩余 \d+ 秒 \/ 上限 90 秒）/)).toBeInTheDocument();
    expect(screen.getByText('POST /api/v1/safety/observations')).toBeInTheDocument();
  });

  it('无观测时诚实显示无记录，不把空值当作实时状态', () => {
    render(
      <PerceptionSourceCard
        scenario={scenario}
        status={statusWith(null, 0)}
        uav={null}
      />,
    );

    expect(screen.getAllByText('无记录')).toHaveLength(2);
    expect(screen.getByText('暂无观测（等待演示注入）')).toBeInTheDocument();
  });
});