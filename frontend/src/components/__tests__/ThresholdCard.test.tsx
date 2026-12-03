import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import ThresholdCard from '../ThresholdCard';
import type { RegionRisk, SafetyObservation, SafetyRegion } from '../../services/safetyApi';

function region(id: string, capacity = 100): SafetyRegion {
  return {
    id,
    name: `区域 ${id}`,
    area_m2: 100,
    area_provenance: 'synthetic',
    geometry: { x: 0, y: 0, width: 10, height: 10 },
    holding_capacity_persons: capacity,
    enabled: true,
    camera: { camera_id: `CAM-${id}`, calibration_status: 'surveyed', calibration_version: 'v1' },
  };
}

function observation(regionId: string, count: number, density: number): SafetyObservation {
  return {
    id: `obs-${regionId}`,
    region_id: regionId,
    observed_at: '2026-11-27T10:00:00.000Z',
    estimated_count: count,
    estimated_density: density,
    confidence: 0.9,
    source: 'simulation',
    provider: 'test',
    model_version: 'v1',
    valid: true,
  };
}

function risk(regionId: string, signals: Array<{ code: string; message: string }> = []): RegionRisk {
  return {
    regionId,
    level: 'high',
    count: null,
    density: null,
    confidence: 0.9,
    observedAt: '2026-11-27T10:00:00.000Z',
    ageSeconds: 1,
    trusted: true,
    signals,
    thresholdsSource: 'test',
  };
}

describe('ThresholdCard 三分组', () => {
  it('容量组按占用率降序，最多展示 4 条，可展开全部', () => {
    const regions = Array.from({ length: 6 }, (_, index) => region(`R-${index + 1}`));
    const observations = [76, 78, 80, 85, 90, 100].map((count, index) => observation(`R-${index + 1}`, count, 0.1));
    const risks = regions.map(item => risk(item.id));
    const { container } = render(<ThresholdCard risks={risks} incidents={[]} regions={regions} observations={observations} />);

    const capacityGroup = container.querySelectorAll('.thr-group')[0];
    expect(capacityGroup.querySelectorAll('.thr-item')).toHaveLength(4);
    expect(capacityGroup.querySelector('.thr-item-title strong')).toHaveTextContent('区域 R-6');
    expect(screen.getByRole('button', { name: '展开全部 6 条' })).toHaveAttribute('aria-expanded', 'false');

    fireEvent.click(screen.getByRole('button', { name: '展开全部 6 条' }));
    expect(capacityGroup.querySelectorAll('.thr-item')).toHaveLength(6);
    expect(screen.getByRole('button', { name: '收起（仅显示前 4 条）' })).toHaveAttribute('aria-expanded', 'true');
  });

  it('每行写明「高风险原因」，容量行显示占用率与人数', () => {
    render(<ThresholdCard
      risks={[risk('R-A')]}
      incidents={[]}
      regions={[region('R-A', 6750)]}
      observations={[observation('R-A', 18000, 0.1)]}
    />);
    expect(screen.getByText('容量告急', { selector: '[data-level="critical"]' })).toBeInTheDocument();
    expect(screen.getByText('高风险原因：')).toBeInTheDocument();
    const reason = screen.getByText(/18,000 \/ 6,750 人/);
    expect(reason).toHaveClass('thr-reason');
    expect(reason).toHaveTextContent('占用率 267%');
  });

  it('结构性风险默认折叠、不在地图染色，展开后才列出', () => {
    const { container } = render(<ThresholdCard
      risks={[risk('R_S01_L1_CREST', [{ code: 'no_local_exit', message: '无本地出口' }])]}
      incidents={[]}
      regions={[region('R_S01_L1_CREST', 20000)]}
      observations={[observation('R_S01_L1_CREST', 2000, 0.04)]}
    />);
    const groups = container.querySelectorAll('.thr-group');
    expect(groups).toHaveLength(3);
    expect(groups[0].querySelector('.thr-group-empty')).toHaveTextContent('无区域容量告警（≥25%）');
    expect(groups[1].querySelector('.thr-group-empty')).toHaveTextContent('无区域密度超阈');
    expect(groups[2].querySelectorAll('.thr-item')).toHaveLength(0);
    expect(screen.getByRole('button', { name: '展开 1 条结构性风险' })).toHaveAttribute('aria-expanded', 'false');

    fireEvent.click(screen.getByRole('button', { name: '展开 1 条结构性风险' }));
    expect(groups[2].querySelectorAll('.thr-item')).toHaveLength(1);
    expect(screen.getByText(/结构性风险，与人数无关/)).toBeInTheDocument();
  });

  it('密度超阈行说明阈值；点击「在地图定位」回传区域 id', () => {
    let located: string | null = null;
    render(<ThresholdCard
      risks={[risk('R-D')]}
      incidents={[]}
      regions={[region('R-D', 1000)]}
      observations={[observation('R-D', 100, 0.62)]}
      onLocate={regionId => { located = regionId; }}
    />);
    expect(screen.getByText('密度超阈', { selector: '[data-level="watch"]' })).toBeInTheDocument();
    expect(screen.getByText('密度 0.62 人/㎡ 超过阈值 0.5 人/㎡')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: '在地图定位' }));
    expect(located).toBe('R-D');
  });

  it('容量组按四档排序（告急 → 偏高 → 上升 → 关注），表头分别计数', () => {
    const regions = [region('R-30'), region('R-60'), region('R-80'), region('R-90')];
    const observations = [
      observation('R-30', 30, 0.05),
      observation('R-60', 60, 0.05),
      observation('R-80', 80, 0.05),
      observation('R-90', 90, 0.05),
    ];
    const risks = regions.map(item => risk(item.id));
    const { container } = render(<ThresholdCard risks={risks} incidents={[]} regions={regions} observations={observations} />);

    const capacityGroup = container.querySelectorAll('.thr-group')[0];
    const titles = [...capacityGroup.querySelectorAll('.thr-item-title span[data-level]')].map(span => span.textContent);
    expect(titles).toEqual(['容量告急', '容量偏高', '容量上升', '容量关注']);
    expect(screen.getByText(/需疏散 1 · 高 1 · 上升 1 · 关注 1 · 结构 0/)).toBeInTheDocument();
    expect(screen.getByText('容量上升', { selector: '[data-level="elevated"]' })).toBeInTheDocument();
    expect(screen.getByText('容量关注', { selector: '[data-level="attention"]' })).toBeInTheDocument();
  });

  it('无任何告警时三个分组都显示空态，且不会出现「展开 0 条」按钮', () => {
    const { container } = render(<ThresholdCard
      risks={[risk('R-OK')]}
      incidents={[]}
      regions={[region('R-OK', 1000)]}
      observations={[observation('R-OK', 10, 0.01)]}
    />);
    const groups = container.querySelectorAll('.thr-group');
    expect(groups).toHaveLength(3);
    groups.forEach(group => expect(group.querySelector('.thr-group-empty')).toBeTruthy());
    expect(container.querySelector('.thr-more')).toBeNull();
    expect(screen.getByText('暂无阈值告警')).toBeInTheDocument();
  });
});

