import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import MapLineAnnotations from '../components/MapLineAnnotations';

describe('MapLineAnnotations 无路线文案', () => {
  it('DEGRADED 明确说明感知降级、跳过规划，而不是安全拒绝', () => {
    render(<MapLineAnnotations mode="none" routeCount={0} state="DEGRADED" />);
    expect(screen.getByText('⛔ 当前为「感知降级」：观测缺失或过期，系统跳过规划，不绘制路线')).toBeInTheDocument();
    expect(screen.queryByText(/当前为「安全拒绝」/)).not.toBeInTheDocument();
  });

  it('REJECT 保留安全拒绝文案', () => {
    render(<MapLineAnnotations mode="none" routeCount={0} state="REJECT" />);
    expect(screen.getByText('⛔ 当前为「安全拒绝」：系统不绘制任何疏散路线')).toBeInTheDocument();
  });

  it('有占用率 critical 区域时显示数量、区域 ID 与不可发布提示', () => {
    render(<MapLineAnnotations
      mode="candidate"
      routeCount={5}
      state="REJECT"
      criticalRegionIds={['R_S05_L1_CREST', 'R_S06_L1_CREST', 'R_S07_L1_CREST']}
    />);
    expect(screen.getByText(/3 个区域占用率 ≥85%/)).toBeInTheDocument();
    expect(screen.getByText(/R_S05_L1_CREST、R_S06_L1_CREST、R_S07_L1_CREST/)).toBeInTheDocument();
    expect(screen.getByText(/方案不可直接发布/)).toBeInTheDocument();
  });

  it('没有 critical 区域时不显示占用率提示条', () => {
    render(<MapLineAnnotations mode="validated" routeCount={2} state="NORMAL" criticalRegionIds={[]} />);
    expect(screen.queryByText(/个区域占用率 ≥85%/)).not.toBeInTheDocument();
  });

  it('其它无路线态使用中性文案；validated / candidate 标明线型', () => {
    const { rerender } = render(<MapLineAnnotations mode="none" routeCount={0} state="NORMAL" />);
    expect(screen.getByText('当前无可展示路线')).toBeInTheDocument();

    rerender(<MapLineAnnotations mode="validated" routeCount={3} state="NORMAL" />);
    expect(screen.getByText('绿色实线：已通过独立校验的疏散路线')).toBeInTheDocument();

    rerender(<MapLineAnnotations mode="candidate" routeCount={2} state="REROUTE" />);
    expect(screen.getByText('黄橙虚线：候选方案，未通过校验')).toBeInTheDocument();
  });
});