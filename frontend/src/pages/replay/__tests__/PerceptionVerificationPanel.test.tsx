import { render, screen } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import PerceptionVerificationPanel from '../PerceptionVerificationPanel';

const mocks = vi.hoisted(() => ({
  display: vi.fn(),
}));

vi.mock('../../../services/perceptionApi', () => ({ default: { display: mocks.display } }));

vi.mock('../../command-center/PerceptionReplayPanel', () => ({
  default: ({ packageId }: { packageId: string }) => (
    <div data-testid="perception-replay-child" data-package-id={packageId} />
  ),
}));

beforeEach(() => {
  mocks.display.mockResolvedValue({});
});

describe('PerceptionVerificationPanel', () => {
  it('渲染指定标题、警示条与全部板端实测指标', async () => {
    render(<PerceptionVerificationPanel />);

    expect(await screen.findByTestId('perception-replay-child')).toHaveAttribute(
      'data-package-id',
      'citystreet-display',
    );
    expect(screen.getByText('感知算法验证 · 公开数据集实测')).toBeInTheDocument();
    expect(screen.getByRole('heading', {
      name: 'CityStreet C3 机位 2280–2339 帧 · 香港路口 · 非本场地',
    })).toBeInTheDocument();
    expect(screen.getByText(/不是汉口江滩的实时画面/)).toBeInTheDocument();
    expect(screen.getByText(/两者通过区域映射解耦/)).toBeInTheDocument();

    expect(screen.getByText('2320 – 2327（8 帧）')).toBeInTheDocument();
    expect(screen.getByText('762 ms')).toBeInTheDocument();
    expect(screen.getByText('815 ms')).toBeInTheDocument();
    expect(screen.getByText('1.30 fps')).toBeInTheDocument();
    expect(screen.getByText('250 ms/帧（4 fps）')).toBeInTheDocument();
    expect(screen.getByText('13 个区')).toBeInTheDocument();
    expect(screen.getByText('37.85 MB / 20.48 MB')).toBeInTheDocument();
    expect(screen.getByText('42 对一一匹配')).toBeInTheDocument();
    expect(screen.getByText('0.903')).toBeInTheDocument();
    expect(screen.getByText('31 个')).toBeInTheDocument();
    expect(screen.getByText('1 个')).toBeInTheDocument();
    expect(screen.getByText('18 个')).toBeInTheDocument();
    expect(screen.getByText(/不代表整机长期稳定性/)).toBeInTheDocument();

    expect(screen.getByText('香港城市大学 VISAL 团队')).toBeInTheDocument();
    expect(screen.getByText('UNVERIFIED')).toBeInTheDocument();
    expect(screen.getByText(/不得把 13 个人流区域当作本场景/)).toBeInTheDocument();
  });

  it('回放包不可用时显示指定降级文案，右列与左列照常渲染', async () => {
    mocks.display.mockRejectedValue(new Error('展示包不存在'));
    render(<PerceptionVerificationPanel />);

    expect(await screen.findByText(/感知回放数据包不可用/)).toBeInTheDocument();
    expect(screen.getByText(/请在部署环境补齐/)).toBeInTheDocument();
    expect(screen.getByText('data/perception/citystreet-display/')).toBeInTheDocument();
    expect(screen.queryByTestId('perception-replay-child')).toBeNull();

    expect(screen.getByText('板端实测指标')).toBeInTheDocument();
    expect(screen.getByText('数据性质与边界')).toBeInTheDocument();
    expect(screen.getByText(/不得用本数据包报告感知精度/)).toBeInTheDocument();
  });
});