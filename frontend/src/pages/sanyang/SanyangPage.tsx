/**
 * 三阳广场仿真演示页（`/sanyang`，只读）。
 *
 * 独立演示场景：12 分区（Z01–Z12）/ 14 闸口（G01–G14）/ 28 机位。
 * 与现有 safety 基线（44 区域 / 11 出口 / 78 走廊）编号与口径不同，
 * 本页数据不参与安全判定、规划、校验或工单；全部为合成模拟（seed=20261115）。
 *
 * 三列：全天客流曲线（summary.metrics）· 三阳广场地图（geojson + 机位 FOV）·
 * 样例片段回放（60 条 5s 批次）+ 12 分区实时状态表。
 */
import { useMemo, useState } from 'react';
import TopBar from '../../components/TopBar';
import DayCurvePanel from './components/DayCurvePanel';
import SanyangMap from './components/SanyangMap';
import SamplePlaybackPanel from './components/SamplePlaybackPanel';
import RegionTable from './components/RegionTable';
import { useSanyangData } from './useSanyangData';
import './SanyangPage.css';

export default function SanyangPage() {
  const data = useSanyangData();
  const [index, setIndex] = useState(0);
  const current = data.batches[index] ?? null;

  /** 凌晨样例均值：只用于全天曲线的 0 点 / 24 点端点参考，不代表全天水平。 */
  const overnightPersons = useMemo(() => {
    if (data.batches.length === 0) return null;
    const sum = data.batches.reduce((total, batch) => total + batch.total_people, 0);
    return Math.round((sum / data.batches.length) * 10) / 10;
  }, [data.batches]);

  /**
   * 全天两个高峰：来自后端 summary.metrics（不写死在前端）。
   * 缺失时回放面板不写具体峰值，只说「见左列全天客流曲线」。
   */
  const playbackPeaks = useMemo(() => {
    const metrics = data.summary?.metrics;
    if (!metrics) return null;
    return {
      chrysanthemumTime: metrics.afternoon_peak_time_bj,
      chrysanthemum: metrics.afternoon_chrysanthemum_peak,
      eveningTime: metrics.evening_peak_time_bj,
      evening: metrics.evening_all_day_peak,
    };
  }, [data.summary]);

  return (
    <div className="sanyang-page">
      <TopBar />
      <main className="sanyang-content">
        <header className="sanyang-head">
          <div>
            <h1>三阳广场 · 仿真演示场景</h1>
            <p>12 分区（Z01–Z12）/ 14 闸口（G01–G14）/ 28 机位 · 独立于现有 44 区域主基线</p>
            <p>
              底图为汉口江滩全段路网（约 2.1km × 3.3km），28 台机位只分布在约 470m × 640m 的三阳核心段，
              因此地图默认聚焦核心段，可切换「全段」查看 G07–G12 六个闸口。
            </p>
          </div>
          <span className="sanyang-demo-tag">独立演示场景 · 合成数据</span>
        </header>

        <p className="sanyang-warning" role="note">
          ⚠ 本页为三阳广场仿真场景（合成模拟，非真实摄录）。种子 20261115，场景日 2026-11-15。
          <br />
          28 台机位均为虚拟机位，UAV-01 未接入真实无人机。数据问题请见 data/sanyang/PROVENANCE.md。
        </p>

        <div className="sanyang-grid">
          <DayCurvePanel
            summary={data.summary}
            overnightPersons={overnightPersons}
            loading={data.loading}
            error={data.errors.summary ?? null}
          />
          <SanyangMap
            map={data.map}
            cameras={data.cameras}
            gates={data.gates}
            batch={current}
            loading={data.loading}
            mapError={data.errors.map ?? null}
            camerasError={data.errors.cameras ?? null}
            gatesError={data.errors.gates ?? null}
          />
          <div className="sanyang-right">
            <SamplePlaybackPanel
              batches={data.batches}
              total={data.batchTotal}
              index={index}
              onChange={setIndex}
              loading={data.loading}
              error={data.errors.batches ?? null}
              peaks={playbackPeaks}
            />
            <RegionTable
              batch={current}
              zones={data.summary?.zones ?? null}
              loading={data.loading}
              error={data.errors.batches ?? null}
            />
          </div>
        </div>

        <footer className="sanyang-notice">
          <span>
            本页为独立演示场景：编号与口径（12 分区 / 14 闸口 / 28 机位）不同于现有 safety 基线
            （44 区域 / 11 出口 / 78 走廊），不参与安全判定、规划或校验。全部人流、机位观测与密度均为合成模拟（seed 20261115）。
          </span>
          <button type="button" onClick={data.reload} disabled={data.loading}>
            {data.loading ? '正在加载…' : '重新加载数据'}
          </button>
        </footer>
      </main>
    </div>
  );
}
