/**
 * 12 分区实时状态表（当前样例批次，只读）。
 *
 * 注意口径：这里是**密度（人/㎡）**，不是占用率；
 * 色阶与 OccupancyGrid 的四档一致（<0.4 正常 / 0.4–0.75 注意 / 0.75–0.85 高 / ≥0.85 建议疏散），
 * 但阈值用于密度而非容量占比，文案必须写「密度」。
 *
 * `observation_status = synthetic_ground_truth` 为仿真真值，不是视觉检测结果；
 * `quality = ok` 为仿真默认值，不代表真实遮挡/漏检质量。
 *
 * 变化高亮：当前批次 `inflow_count > 0 || outflow_count > 0` 的行标 `data-changing="true"`，
 * 左侧加一条强调色边并显示 `↑进 ↓出`。凌晨样例人数最少 25 人，只看人数看不出变化，
 * 有流量标记才能定位「哪个分区在动」。
 */
import type { SanyangBatch, SanyangZone } from '../../../services/sanyangApi';
import './RegionTable.css';

interface RegionTableProps {
  batch: SanyangBatch | null;
  zones: SanyangZone[] | null;
  loading: boolean;
  error: string | null;
}

function fmt(value: number): string {
  return value.toLocaleString('zh-CN', { maximumFractionDigits: 1 });
}

function densityLevel(density: number): { level: 0 | 1 | 2 | 3; label: string } {
  if (!Number.isFinite(density) || density < 0.4) return { level: 0, label: '正常' };
  if (density < 0.75) return { level: 1, label: '注意' };
  if (density < 0.85) return { level: 2, label: '高' };
  return { level: 3, label: '建议疏散' };
}

export default function RegionTable({ batch, zones, loading, error }: RegionTableProps) {
  const zoneMap = new Map((zones ?? []).map(zone => [zone.zone_id, zone]));
  const rows = [...(batch?.regions ?? [])].sort((a, b) => b.density_persons_m2 - a.density_persons_m2);

  return (
    <section className="sanyang-panel sy-region" aria-label="12 分区实时状态">
      <header className="sy-region-head">
        <div>
          <h2>12 分区实时状态</h2>
          <small>{batch ? `${batch.timestamp_bj.slice(11, 19)} · 按密度降序` : '当前批次'}</small>
        </div>
        <span className="sy-region-legend">密度 人/㎡ · 正常 &lt;0.4 · 注意 0.4–0.75 · 高 0.75–0.85 · 疏散 ≥0.85</span>
      </header>

      {error ? <p className="sanyang-block-missing">{error}</p> : null}
      {!batch && !error ? (
        <p className="sanyang-block-empty">{loading ? '正在加载分区状态…' : '暂无批次数据'}</p>
      ) : null}

      {batch ? (
        <div className="sy-region-scroll">
          <table className="sy-region-table">
            <thead>
              <tr>
                <th scope="col">分区</th>
                <th scope="col">人数</th>
                <th scope="col">面积㎡</th>
                <th scope="col">密度</th>
                <th scope="col">进/出</th>
                <th scope="col">均速</th>
                <th scope="col">数据性质</th>
              </tr>
            </thead>
            <tbody>
              {rows.map(region => {
                const tone = densityLevel(region.density_persons_m2);
                const zone = zoneMap.get(region.region_id);
                const changing = region.inflow_count > 0 || region.outflow_count > 0;
                return (
                  <tr
                    key={region.region_id}
                    data-level={tone.level}
                    data-region-id={region.region_id}
                    data-changing={changing ? 'true' : 'false'}
                  >
                    <td>
                      <strong>{region.region_id}</strong>
                      <small>{zone ? `${zone.zone_name} · ${zone.elevation_m} m` : '分区定义缺失'}</small>
                    </td>
                    <td>{fmt(region.people_count_estimated)}</td>
                    <td>{fmt(region.walkable_area_m2)}</td>
                    <td>
                      <span className="sy-region-density">{region.density_persons_m2.toFixed(3)}</span>
                      <small>{tone.label}</small>
                    </td>
                    <td>
                      {changing
                        ? <span className="sy-region-delta">{`↑${region.inflow_count} ↓${region.outflow_count}`}</span>
                        : <span className="sy-region-flow">{`${region.inflow_count}/${region.outflow_count}`}</span>}
                    </td>
                    <td>{region.mean_speed_mps.toFixed(2)}</td>
                    <td><small className="sy-region-synthetic">{region.observation_status}</small></td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      ) : null}

      <footer className="sy-region-foot">
        {batch ? `合计 ${rows.length} 区 · 在园 ${batch.total_people} 人 · 窗口 ${batch.window_seconds}s` : '—'}
        <br />
        Z12_RIVER_WALK_23M 标高 16.0m / 23.0m 未现场核实（unverified_16m_vs_23m）；全部密度均为仿真真值。
        <br />
        列宽不足时可横向滚动表格查看「数据性质」列。
      </footer>
    </section>
  );
}
