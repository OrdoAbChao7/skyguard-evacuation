/**
 * 板端实测指标，来源：硬件组《SkyGuard 机载人流感知技术文档》第四章。
 * 台架短测，固定机位，单帧区间；不代表整机长期稳定性。
 */
export const PERCEPTION_BENCHMARK = {
  frames: { from: 2320, to: 2327, count: 8 },
  frame_ms: { p50: 762, p95: 815 },
  fps: 1.30,
  target_frame_budget_ms: 250,
  zones_per_frame: 13,
  model: { onnx_mb: 37.85, om_mb: 20.48, candidate_pairs: 42, min_iou: 0.903 },
  distant_target: { annotated_heads: 31, four_tiles_matched: 1, with_distant_tiles_matched: 18 },
  sample_frame: { frame_id: 2327, zone_id: 'W', estimated_people: 9, median_speed_mps: 1.137, speed_sample_count: 6 },
  source: '硬件组《SkyGuard 机载人流感知技术文档》第四章',
} as const;
