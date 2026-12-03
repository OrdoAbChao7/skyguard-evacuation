import type { SafetyStateName } from '../../../services/safetyApi';
import type { RouteDisplayMode } from '../commandCenterUtils';
import './MapLineAnnotations.css';

interface MapLineAnnotationsProps {
  mode: RouteDisplayMode;
  routeCount: number;
  state: SafetyStateName;
  /** 由占用率派生为 critical 的区域；由调用方传入，组件不自行推断。 */
  criticalRegionIds?: string[];
}

/**
 * 地图内贴线标注卡。
 *
 * 关键实现：它是 `.cc-map-wrap` 内的 HTML 绝对定位覆盖层，不参与 SVG
 * viewBox 变换，因此缩放、拖拽之后仍固定在左下角，不会随路线或底图漂移。
 * 这也是它比“贴在某根 SVG/PNG 线旁边”更可靠的原因。
 */
export default function MapLineAnnotations({ mode, routeCount, state, criticalRegionIds = [] }: MapLineAnnotationsProps) {
  const listedCritical = criticalRegionIds.slice(0, 8).join('、');
  const criticalSuffix = criticalRegionIds.length > 8 ? ` 等 ${criticalRegionIds.length} 个` : '';
  return <aside
    className="map-line-annotation"
    data-mode={mode}
    data-state={state}
    aria-label={`地图线路标注：${mode}，${routeCount} 条路线`}
  >
    {criticalRegionIds.length > 0 ? (
      <div className="map-line-annotation-critical" role="status">
        <strong>⚠ {criticalRegionIds.length} 个区域占用率 ≥85%：{listedCritical}{criticalSuffix}</strong>
        <p>这些区域在地图上标红；经过这些区域的路线仅供比较，方案不可直接发布。</p>
      </div>
    ) : null}
    {mode === 'validated' ? <>
      <div className="map-line-annotation-row">
        <i className="map-line-annotation-line" aria-hidden="true" />
        <strong>绿色实线：已通过独立校验的疏散路线</strong>
      </div>
      <p className="map-line-annotation-detail">（14 项检查全部通过，可执行）</p>
    </> : mode === 'candidate' ? <>
      <div className="map-line-annotation-row">
        <i className="map-line-annotation-line" aria-hidden="true" />
        <strong>黄橙虚线：候选方案，未通过校验</strong>
      </div>
      <p className="map-line-annotation-detail">⚠ 仅供比较，不得作为执行依据</p>
    </> : <>
      <p className="map-line-annotation-alert">
        {state === 'REJECT'
          ? '⛔ 当前为「安全拒绝」：系统不绘制任何疏散路线'
          : state === 'DEGRADED'
            ? '⛔ 当前为「感知降级」：观测缺失或过期，系统跳过规划，不绘制路线'
            : '当前无可展示路线'}
      </p>
      <p className="map-line-annotation-detail">
        {state === 'REJECT'
          ? '拒绝状态下给出路线属于误导性信息'
          : state === 'DEGRADED'
            ? '请重新铺底观测，或等待有效观测刷新'
            : '无已校验或候选方案时，不绘制路线'}
      </p>
      <p className="map-line-annotation-channel">──── 灰蓝/亮蓝/红虚线/黄点线 分别为 普通 / 占用 / 封闭 / 状态未知通道</p>
    </>}
    <p className="map-line-annotation-footer">箭头＝人员流动方向 · 线旁数字＝该出口分配人数 · 缩放拖拽不改变线型含义</p>
  </aside>;
}