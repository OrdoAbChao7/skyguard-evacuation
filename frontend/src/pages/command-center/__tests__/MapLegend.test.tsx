import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import MapLegend from '../components/MapLegend';

describe('MapLegend', () => {
  it('默认折叠，validated 徽章可见，展开后显示 13 类图元', () => {
    render(<MapLegend state="NORMAL" mode="validated" routeCount={3} />);
    expect(screen.getByText('✔ 已校验路线 · 3 条')).toBeInTheDocument();
    expect(screen.queryByText('已通过独立校验的疏散路线')).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: '展开地图图例' }));
    expect(screen.getAllByRole('listitem')).toHaveLength(13);
    expect(screen.getByText('已通过独立校验的疏散路线')).toBeInTheDocument();
    expect(screen.getByText('人员流动方向 / 该出口分配人数')).toBeInTheDocument();
  });

  it('展开后按原因列出三种区域框，并注明结构性风险不染色', () => {
    render(<MapLegend state="NORMAL" mode="validated" routeCount={1} />);
    fireEvent.click(screen.getByRole('button', { name: '展开地图图例' }));
    expect(screen.getByText('容量告急（占用率 ≥85%）')).toBeInTheDocument();
    expect(screen.getByText('快满（占用率 75–85%）')).toBeInTheDocument();
    expect(screen.getByText('上升（占用率 50–75%）')).toBeInTheDocument();
    expect(screen.getByText('关注（占用率 25–50%）')).toBeInTheDocument();
    expect(screen.getByText('密度超阈（≥0.5 人/㎡）')).toBeInTheDocument();
    expect(screen.getByText(/结构性风险.*不染色/)).toBeInTheDocument();
  });

  it('折叠态只显示最高等级摘要，展开后隐藏', () => {
    const alerts = [
      { regionId: 'R-1', kind: 'capacity_attention' as const, occupancyRatio: 0.3, density: 0.1, structuralSignals: [], reasons: [] },
      { regionId: 'R-2', kind: 'capacity_attention' as const, occupancyRatio: 0.4, density: 0.1, structuralSignals: [], reasons: [] },
      { regionId: 'R-3', kind: 'capacity_high' as const, occupancyRatio: 0.8, density: 0.1, structuralSignals: [], reasons: [] },
    ];
    render(<MapLegend state="NORMAL" mode="validated" routeCount={1} alerts={alerts} />);
    expect(screen.getByText('⚠ 1 个区域 ≥75%')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: '展开地图图例' }));
    expect(screen.queryByText('⚠ 1 个区域 ≥75%')).not.toBeInTheDocument();
  });

  it('candidate 模式显示未通过校验徽章', () => {
    render(<MapLegend state="REJECT" mode="candidate" routeCount={2} />);
    expect(screen.getByText('⚠ 候选方案 · 2 条（未通过校验）')).toBeInTheDocument();
  });

  it('none 模式显示拒绝态徽章，展开后仍列出通道四色含义', () => {
    render(<MapLegend state="REJECT" mode="none" routeCount={0} />);
    expect(screen.getByText('⛔ 拒绝态 · 不绘制路线')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: '展开地图图例' }));
    expect(screen.getByText('普通通道，无流量压力')).toBeInTheDocument();
    expect(screen.getByText('通道状态未知')).toBeInTheDocument();
    expect(screen.getByText('被事件封闭的通道')).toBeInTheDocument();
  });
});