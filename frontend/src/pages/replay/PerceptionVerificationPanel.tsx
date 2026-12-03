/**
 * P3 决策回放页的「感知算法验证」区块（只读）。
 *
 * 数据性质：CityStreet C3 公开数据集派生回放，仅用于算法链路验证；
 * 不是汉口江滩实时画面，也不参与疏散规划、安全校验或容量配置。
 *
 * 左列数字来自 `perceptionBenchmark.ts` 的板端台架实测常量；
 * 中列复用现有 `PerceptionReplayPanel`，不在本组件内重做播放/渲染/统计；
 * 右列边界来自 `data/perception/citystreet-display/PROVENANCE.json`。
 */
import { useEffect, useState } from 'react';
import PerceptionReplayPanel from '../command-center/PerceptionReplayPanel';
import perceptionApi from '../../services/perceptionApi';
import { PERCEPTION_BENCHMARK } from './perceptionBenchmark';
import './PerceptionVerificationPanel.css';

const PACKAGE_ID = 'citystreet-display';

const SOURCE_ROWS = [
  ['数据集', 'CityStreet — Wide-Area Crowd Counting'],
  ['发布方', '香港城市大学 VISAL 团队'],
  ['机位', 'C3'],
  ['帧区间', '2280 – 2339（60 帧）'],
  ['派生方式', '头部检测 + 跟踪 + 单应近似地面投影'],
  ['检测模型', 'huggingface.co/Sharath33/Person'],
] as const;

const PROPERTY_ROWS = [
  ['用途', 'demo_only（仅用于链路验证）'],
  ['真值标注', '无'],
  ['许可状态', 'UNVERIFIED'],
  ['配准方式', '近似配准'],
] as const;

const KNOWN_ERRORS = [
  '东侧两处目视检查点偏差约 4.4 m 与 5.3 m',
  '单机位、无跨机位去重，遮挡与人群粘连导致人数为估计值',
  '过线流量与短时预测不在本数据包范围',
  '航拍底图坐标系 768 × 768 像素，与本场地 44 区域无对应关系',
] as const;

const PROHIBITED_CLAIMS = [
  '不得表述为真实场馆测绘或现场实时接入。',
  '不得用本数据包报告感知精度或人数准确率。',
  '不得把 13 个人流区域当作本场景的 zones/corridors/exits 容量配置。',
] as const;

type Availability = 'checking' | 'available' | 'unavailable';

function Metric({ label, value }: { label: string; value: string }) {
  return <div><dt>{label}</dt><dd>{value}</dd></div>;
}

export default function PerceptionVerificationPanel() {
  const [availability, setAvailability] = useState<Availability>('checking');

  useEffect(() => {
    let cancelled = false;
    setAvailability('checking');
    perceptionApi.display(PACKAGE_ID)
      .then(() => { if (!cancelled) setAvailability('available'); })
      .catch(() => { if (!cancelled) setAvailability('unavailable'); });
    return () => { cancelled = true; };
  }, []);

  const {
    frames,
    frame_ms: frameMs,
    fps,
    target_frame_budget_ms: targetMs,
    zones_per_frame: zonesPerFrame,
    model,
    distant_target: distant,
    source,
  } = PERCEPTION_BENCHMARK;
  const targetFps = Math.round(1000 / targetMs);

  return (
    <section className="replay-verification" aria-labelledby="perception-verification-title">
      <header className="replay-verification-head">
        <span>感知算法验证 · 公开数据集实测</span>
        <h2 id="perception-verification-title">CityStreet C3 机位 2280–2339 帧 · 香港路口 · 非本场地</h2>
      </header>

      <p className="replay-verification-warning">
        <span>⚠ 本区块展示的是算法在公开数据集上的实测结果，不是汉口江滩的实时画面。</span>
        <span>场地几何与容量参数来自自建江滩场景，两者通过区域映射解耦。</span>
      </p>

      <div className="replay-verification-grid">
        <section className="replay-verification-metrics" aria-labelledby="perception-metrics-title">
          <h3 id="perception-metrics-title">板端实测指标</h3>
          <h4>板端链路 · 香橙派 AI Pro 20T</h4>
          <dl className="replay-verification-list">
            <Metric label="架次帧号" value={`${frames.from} – ${frames.to}（${frames.count} 帧）`} />
            <Metric label="整帧耗时 P50" value={`${frameMs.p50} ms`} />
            <Metric label="整帧耗时 P95" value={`${frameMs.p95} ms`} />
            <Metric label="处理速度" value={`${fps.toFixed(2)} fps`} />
            <Metric label="目标预算" value={`${targetMs} ms/帧（${targetFps} fps）`} />
            <Metric label="每帧区域记录" value={`${zonesPerFrame} 个区`} />
          </dl>

          <h4>模型部署一致性</h4>
          <dl className="replay-verification-list">
            <Metric label="ONNX / OM" value={`${model.onnx_mb.toFixed(2)} MB / ${model.om_mb.toFixed(2)} MB`} />
            <Metric label="候选框对拍" value={`${model.candidate_pairs} 对一一匹配`} />
            <Metric label="最低 IoU" value={model.min_iou.toFixed(3)} />
          </dl>

          <h4>远处小目标增强（第 2300 帧）</h4>
          <dl className="replay-verification-list">
            <Metric label="人工头点" value={`${distant.annotated_heads} 个`} />
            <Metric label="四裁块匹配" value={`${distant.four_tiles_matched} 个`} />
            <Metric label="加远处裁块" value={`${distant.with_distant_tiles_matched} 个`} />
          </dl>

          <p className="replay-verification-caveat">
            ⚠ 以上均为台架短测结果，固定机位、单帧区间，不代表整机长期稳定性。
          </p>
          <p className="replay-verification-source-note">来源：{source}</p>
        </section>

        <section className="replay-verification-replay" aria-label="CityStreet 感知回放">
          {availability === 'available' ? (
            <div className="cc-root replay-perception-embed">
              <PerceptionReplayPanel packageId={PACKAGE_ID} />
            </div>
          ) : availability === 'unavailable' ? (
            <div className="replay-verification-unavailable" role="status">
              <p>感知回放数据包不可用（CityStreet 展示包未随运行数据分发）。</p>
              <p>请在部署环境补齐 <code>data/perception/citystreet-display/</code> 后刷新。</p>
            </div>
          ) : (
            <p className="replay-verification-loading">正在检查回放数据包…</p>
          )}
        </section>

        <section className="replay-verification-source" aria-labelledby="perception-source-title">
          <h3 id="perception-source-title">数据性质与边界</h3>

          <h4>数据来源</h4>
          <dl className="replay-verification-list">
            {SOURCE_ROWS.map(([label, value]) => <Metric key={label} label={label} value={value} />)}
          </dl>

          <h4>数据性质</h4>
          <dl className="replay-verification-list">
            {PROPERTY_ROWS.map(([label, value]) => <Metric key={label} label={label} value={value} />)}
          </dl>

          <h4>已知误差</h4>
          <ul className="replay-verification-notes">
            {KNOWN_ERRORS.map(item => <li key={item}>{item}</li>)}
          </ul>

          <h4>不得用于</h4>
          <ul className="replay-verification-notes replay-verification-prohibited">
            {PROHIBITED_CLAIMS.map(item => <li key={item}>{item}</li>)}
          </ul>
        </section>
      </div>
    </section>
  );
}
