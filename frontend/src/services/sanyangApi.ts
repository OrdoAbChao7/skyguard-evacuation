/**
 * 三阳广场独立演示数据 API 客户端（只读）。
 *
 * 与 safetyApi / mvpApi / perceptionApi 完全独立：这里的三阳类型只描述
 * `data/sanyang/` 仿真数据包（12 分区 / 14 闸口 / 28 机位），
 * 与 `data/scenarios/*.json` 的 44 区域场景契约没有任何映射关系，
 * 不得把本文件的类型传给规划、校验或工单相关代码。
 *
 * 数据性质：全部为合成模拟（seed=20261115），不是真实摄录；
 * 详见 data/sanyang/PROVENANCE.md。
 */
import axios from 'axios';

const client = axios.create({
  baseURL: '/api/v1/sanyang',
  timeout: 20000,
});

export type SanyangLonLat = [number, number];

export interface SanyangZone {
  zone_id: string;
  zone_name: string;
  elevation_m: number;
  walkable_area_m2: number;
}

export interface SanyangMetrics {
  total_unique_persons: number;
  morning_peak: number;
  lunch_valley_min: number;
  afternoon_chrysanthemum_peak: number;
  afternoon_peak_time_bj: string;
  evening_all_day_peak: number;
  evening_peak_time_bj: string;
  trajectories_24h_30s_rows: number;
}

export interface SanyangPeakSlice {
  label: string;
  window_bj: string;
  unique_persons: number;
  trajectory_rows_1hz: number;
  camera_track_rows_1hz: number;
}

export interface SanyangLowestTierProvenance {
  zone_id: string;
  declared_elevation_m: number;
  source_elevation_m: number;
  status: string;
  policy: string;
  included: boolean;
  walkable_area_m2: number;
  vertical_links: string[];
  note: string;
}

export interface SanyangSummary {
  scene_id: string;
  sim_date_bj: string;
  seed: number;
  crs_metric: string;
  crs_geographic: string;
  total_walkable_area_m2: number;
  total_walkable_area_m2_excluding_lowest_tier: number;
  lowest_tier_provenance: SanyangLowestTierProvenance;
  zones: SanyangZone[];
  cameras_count: number;
  metrics: SanyangMetrics;
  peak_1hz_slices: {
    chrysanthemum: SanyangPeakSlice;
    evening: SanyangPeakSlice;
  };
}

export interface SanyangCamera {
  camera_id: string;
  name: string;
  camera_type: string;
  mount_type: string;
  is_simulated: boolean;
  elevation_tier_m: number;
  mount_height_m: number;
  lon: number;
  lat: number;
  x_local: number;
  y_local: number;
  yaw_deg_true_north: number;
  pitch_deg: number;
  hfov_deg: number;
  effective_range_m: number;
  water_level_linked: boolean;
  primary_zones: string[];
  note: string;
  fov_polygon_wgs84: SanyangLonLat[];
}

export interface SanyangCameraResponse {
  schema_version?: string;
  total_cameras: number;
  cameras: SanyangCamera[];
}

export interface SanyangGate {
  physical_gate_id: string;
  teammate_segment_id: string | null;
  name: string;
  official_pile: string | null;
  official_structural_width_m: number | null;
  estimated_ped_opening_m: number | null;
  status: string;
  mapped_lonlat: SanyangLonLat;
}

export interface SanyangGateResponse {
  schema_version: string;
  authority_policy: string;
  physical_order_south_to_north: string[];
  gates: SanyangGate[];
}

export type SanyangGeometry =
  | { type: 'Point'; coordinates: SanyangLonLat }
  | { type: 'LineString'; coordinates: SanyangLonLat[] }
  | { type: 'Polygon'; coordinates: SanyangLonLat[][] }
  | { type: 'MultiPolygon'; coordinates: SanyangLonLat[][][] };

export interface SanyangFeature {
  type: 'Feature';
  geometry: SanyangGeometry | null;
  properties: {
    class?: string;
    id?: string;
    label?: string;
    node_id?: string;
    [key: string]: unknown;
  };
}

export interface SanyangFeatureCollection {
  type: 'FeatureCollection';
  features: SanyangFeature[];
}

export interface SanyangRegionState {
  region_id: string;
  walkable_area_m2: number;
  people_count_observed: number;
  people_count_estimated: number;
  density_persons_m2: number;
  inflow_count: number;
  outflow_count: number;
  mean_speed_mps: number;
  mean_velocity_xy_mps: SanyangLonLat;
  valid_track_count: number;
  observation_status: string;
  quality: string;
}

export interface SanyangBatch {
  schema_version: string;
  scene_id: string;
  camera_id: string;
  timestamp_utc: string;
  timestamp_bj: string;
  window_seconds: number;
  coordinate_frame_id?: string;
  calibration_version?: string;
  total_people: number;
  regions: SanyangRegionState[];
}

export interface SanyangBatchPage {
  total: number;
  from: number;
  limit: number;
  returned: number;
  next_from: number | null;
  batches: SanyangBatch[];
}

const api = {
  async summary(): Promise<SanyangSummary> {
    const response = await client.get<SanyangSummary>('/summary');
    return response.data;
  },

  async cameras(): Promise<SanyangCameraResponse> {
    const response = await client.get<SanyangCameraResponse>('/cameras');
    return response.data;
  },

  async gates(): Promise<SanyangGateResponse> {
    const response = await client.get<SanyangGateResponse>('/gates');
    return response.data;
  },

  async map(): Promise<SanyangFeatureCollection> {
    const response = await client.get<SanyangFeatureCollection>('/map');
    return response.data;
  },

  async batches(limit = 60): Promise<SanyangBatchPage> {
    const response = await client.get<SanyangBatchPage>('/batches', { params: { limit } });
    return response.data;
  },
};

export default api;
