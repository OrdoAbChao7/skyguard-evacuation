/**
 * SkyGuard Hankou Marshland Dynamic Crowd Continuous Differential Flow Model
 * 
 * Mathematical Formulation:
 *   dN_i(t)/dt = Lambda_i(t) - E_i(t) + sum_{j in In(i)} Q_ji(t) - sum_{k in Out(i)} Q_ik(t)
 * 
 * Flow-Density Coupling:
 *   v_i(rho_i) = v_0 * max(0, 1 - (rho_i / rho_jam)^alpha)
 *   Psi_k(t) = max(0, min(1, (rho_jam - rho_k(t)) / (rho_jam - rho_crit)))
 * 
 * Strict Mass Conservation:
 *   sum_i N_i(t) + N_evac(t) == sum_i N_i(0) + int_0^t sum_i Lambda_i(s) ds
 */

import * as fs from 'node:fs';
import * as path from 'node:path';

export interface RegionDefinition {
  id: string;
  name: string;
  section: 'S1' | 'S2' | 'S3' | 'S4' | 'S5';
  level: 'L1' | 'L2' | 'L3';
  elevation_m: number;
  area_m2: number;
  initial_population: number;
  v0_m_per_min: number; // default free flow speed in this region
}

export type CorridorType = 'flat' | 'stair_up' | 'stair_down' | 'ramp';
export type ComponentStatus = 'open' | 'closed' | 'unknown';

export interface CorridorDefinition {
  id: string;
  source: string;
  target: string;
  corridor_type: CorridorType;
  length_m: number;
  width_m: number;
  capacity_per_min: number | null; // null if unknown
  status: ComponentStatus;
  weight: number; // preference weight for routing split
}

export interface GateDefinition {
  id: string;
  name: string;
  region_id: string; // Gates are attached to L1 Crest Terrace
  width_m: number;
  capacity_per_min: number;
  status: ComponentStatus;
}

export interface ModelParameters {
  v0_flat: number;        // m/min (e.g. 75 m/min = 1.25 m/s)
  v0_stair_up: number;    // m/min (e.g. 36 m/min = 0.60 m/s)
  v0_stair_down: number;  // m/min (e.g. 51 m/min = 0.85 m/s)
  v0_ramp: number;        // m/min (e.g. 54 m/min = 0.90 m/s)
  rho_crit: number;       // critical density (persons/m^2, e.g. 2.0)
  rho_jam: number;        // jam density (persons/m^2, e.g. 4.5)
  alpha: number;          // velocity decay exponent (e.g. 1.0 or 1.2)
  q_max_flat: number;     // persons/(m*min), e.g. 80 persons/(m*min)
  q_max_stair: number;    // persons/(m*min), e.g. 48 persons/(m*min)
}

export const DEFAULT_PARAMETERS: ModelParameters = {
  v0_flat: 75.0,        // 1.25 m/s
  v0_stair_up: 36.0,    // 0.60 m/s
  v0_stair_down: 51.0,  // 0.85 m/s
  v0_ramp: 54.0,        // 0.90 m/s
  rho_crit: 2.0,        // Fruin Level of Service E threshold
  rho_jam: 4.5,         // Physical pedestrian jam stop threshold
  alpha: 1.0,           // Standard Greenshields linear decay
  q_max_flat: 80.0,     // 1.33 persons/(m*s) * 60
  q_max_stair: 48.0,    // 0.80 persons/(m*s) * 60 (stair climbing reduction ~40%)
};

/**
 * 15 canonical regions in Hankou Marshland (3.6 km core riverfront)
 * 5 longitudinal sections x 3 vertical terraces
 */
export function createHankouMarshlandRegions(): RegionDefinition[] {
  return [
    // Section S1: Wuhan Customs / Jianghan Gate (400m along river, width ~160m total)
    { id: 'R_S1_L1', name: '江汉关段-滩顶大平台', section: 'S1', level: 'L1', elevation_m: 28.8, area_m2: 24000, initial_population: 0, v0_m_per_min: 75 },
    { id: 'R_S1_L2', name: '江汉关段-耐水生态平台', section: 'S1', level: 'L2', elevation_m: 25.0, area_m2: 8000, initial_population: 0, v0_m_per_min: 75 },
    { id: 'R_S1_L3', name: '江汉关段-常年亲水台阶', section: 'S1', level: 'L3', elevation_m: 16.0, area_m2: 3000, initial_population: 0, v0_m_per_min: 60 },

    // Section S2: Lanling / Lihuangpi / Yuehan Wharf (800m along river)
    { id: 'R_S2_L1', name: '兰陵洞庭段-滩顶大平台', section: 'S2', level: 'L1', elevation_m: 28.8, area_m2: 48000, initial_population: 0, v0_m_per_min: 75 },
    { id: 'R_S2_L2', name: '兰陵洞庭段-耐水生态平台', section: 'S2', level: 'L2', elevation_m: 25.0, area_m2: 16000, initial_population: 0, v0_m_per_min: 75 },
    { id: 'R_S2_L3', name: '兰陵洞庭段-常年亲水台阶', section: 'S2', level: 'L3', elevation_m: 16.0, area_m2: 6000, initial_population: 0, v0_m_per_min: 60 },

    // Section S3: Sanyang Plaza Core Gathering (1000m along river, widest plaza)
    { id: 'R_S3_L1', name: '三阳广场段-滩顶大平台', section: 'S3', level: 'L1', elevation_m: 28.8, area_m2: 65000, initial_population: 0, v0_m_per_min: 75 },
    { id: 'R_S3_L2', name: '三阳广场段-耐水生态平台', section: 'S3', level: 'L2', elevation_m: 25.0, area_m2: 20000, initial_population: 0, v0_m_per_min: 75 },
    { id: 'R_S3_L3', name: '三阳广场段-常年亲水台阶', section: 'S3', level: 'L3', elevation_m: 16.0, area_m2: 8000, initial_population: 0, v0_m_per_min: 60 },

    // Section S4: Yongqing / Wuhan Tiandi Commercial (800m along river)
    { id: 'R_S4_L1', name: '永清商圈段-滩顶大平台', section: 'S4', level: 'L1', elevation_m: 28.8, area_m2: 45000, initial_population: 0, v0_m_per_min: 75 },
    { id: 'R_S4_L2', name: '永清商圈段-耐水生态平台', section: 'S4', level: 'L2', elevation_m: 25.0, area_m2: 15000, initial_population: 0, v0_m_per_min: 75 },
    { id: 'R_S4_L3', name: '永清商圈段-常年亲水台阶', section: 'S4', level: 'L3', elevation_m: 16.0, area_m2: 5000, initial_population: 0, v0_m_per_min: 60 },

    // Section S5: Huangpu / Second Yangtze Bridge (600m along river)
    { id: 'R_S5_L1', name: '黄浦二桥段-滩顶大平台', section: 'S5', level: 'L1', elevation_m: 28.8, area_m2: 35000, initial_population: 0, v0_m_per_min: 75 },
    { id: 'R_S5_L2', name: '黄浦二桥段-耐水生态平台', section: 'S5', level: 'L2', elevation_m: 25.0, area_m2: 12000, initial_population: 0, v0_m_per_min: 75 },
    { id: 'R_S5_L3', name: '黄浦二桥段-常年亲水台阶', section: 'S5', level: 'L3', elevation_m: 16.0, area_m2: 4000, initial_population: 0, v0_m_per_min: 60 },
  ];
}

/**
 * 11 Flood Defense Gates (Exits from L1 Crest Terrace to Yanjiang Avenue)
 */
export function createHankouMarshlandGates(): GateDefinition[] {
  return [
    { id: 'G01', name: '江汉门(武汉关门)', region_id: 'R_S1_L1', width_m: 10.5, capacity_per_min: Math.round(10.5 * 80), status: 'open' },
    { id: 'G02', name: '华清门', region_id: 'R_S1_L1', width_m: 4.8, capacity_per_min: Math.round(4.8 * 80), status: 'open' },
    { id: 'G03', name: '兰陵门', region_id: 'R_S2_L1', width_m: 6.2, capacity_per_min: Math.round(6.2 * 80), status: 'open' },
    { id: 'G04', name: '洞庭门(黎黄陂门)', region_id: 'R_S2_L1', width_m: 8.0, capacity_per_min: Math.round(8.0 * 80), status: 'open' },
    { id: 'G05', name: '粤汉码头闸口', region_id: 'R_S2_L1', width_m: 12.0, capacity_per_min: Math.round(12.0 * 80), status: 'open' },
    { id: 'G06', name: '一元门', region_id: 'R_S3_L1', width_m: 6.5, capacity_per_min: Math.round(6.5 * 80), status: 'open' },
    { id: 'G07', name: '三阳门(核心枢纽门)', region_id: 'R_S3_L1', width_m: 18.0, capacity_per_min: Math.round(18.0 * 80), status: 'open' },
    { id: 'G08', name: '五福门', region_id: 'R_S4_L1', width_m: 5.5, capacity_per_min: Math.round(5.5 * 80), status: 'open' },
    { id: 'G09', name: '四唯门', region_id: 'R_S4_L1', width_m: 5.0, capacity_per_min: Math.round(5.0 * 80), status: 'open' },
    { id: 'G10', name: '永清门(武汉天地门)', region_id: 'R_S4_L1', width_m: 14.0, capacity_per_min: Math.round(14.0 * 80), status: 'open' },
    { id: 'G11', name: '黄浦门(二桥交通枢纽)', region_id: 'R_S5_L1', width_m: 10.0, capacity_per_min: Math.round(10.0 * 80), status: 'open' },
  ];
}

/**
 * Corridors connecting regions:
 * 1. Horizontal corridors along the same terrace
 * 2. Vertical staircases / ramps between L3 -> L2 and L2 -> L1
 * 3. Includes 1 unknown-status corridor for strict boundary test
 */
export function createHankouMarshlandCorridors(params: ModelParameters = DEFAULT_PARAMETERS): CorridorDefinition[] {
  const corridors: CorridorDefinition[] = [];

  // 1. Horizontal corridors along L1 (wide promenade, width 12m)
  const l1Sections = ['S1', 'S2', 'S3', 'S4', 'S5'];
  const l1Distances = [400, 800, 1000, 800]; // S1-S2, S2-S3, S3-S4, S4-S5
  for (let i = 0; i < l1Sections.length - 1; i++) {
    const sA = l1Sections[i];
    const sB = l1Sections[i + 1];
    const len = l1Distances[i];
    const cap = Math.round(12.0 * params.q_max_flat); // 960 persons/min
    corridors.push({
      id: `C_L1_${sA}_${sB}`,
      source: `R_${sA}_L1`,
      target: `R_${sB}_L1`,
      corridor_type: 'flat',
      length_m: len,
      width_m: 12.0,
      capacity_per_min: cap,
      status: 'open',
      weight: 1.0,
    });
    corridors.push({
      id: `C_L1_${sB}_${sA}`,
      source: `R_${sB}_L1`,
      target: `R_${sA}_L1`,
      corridor_type: 'flat',
      length_m: len,
      width_m: 12.0,
      capacity_per_min: cap,
      status: 'open',
      weight: 1.0,
    });
  }

  // 2. Horizontal corridors along L2 (eco walkway, width 4.5m)
  for (let i = 0; i < l1Sections.length - 1; i++) {
    const sA = l1Sections[i];
    const sB = l1Sections[i + 1];
    const len = l1Distances[i];
    const cap = Math.round(4.5 * params.q_max_flat); // 360 persons/min
    corridors.push({
      id: `C_L2_${sA}_${sB}`,
      source: `R_${sA}_L2`,
      target: `R_${sB}_L2`,
      corridor_type: 'flat',
      length_m: len,
      width_m: 4.5,
      capacity_per_min: cap,
      status: 'open',
      weight: 0.8,
    });
    corridors.push({
      id: `C_L2_${sB}_${sA}`,
      source: `R_${sB}_L2`,
      target: `R_${sA}_L2`,
      corridor_type: 'flat',
      length_m: len,
      width_m: 4.5,
      capacity_per_min: cap,
      status: 'open',
      weight: 0.8,
    });
  }

  // 3. Horizontal corridors along L3 (waterfront stone steps, width 3.0m)
  for (let i = 0; i < l1Sections.length - 1; i++) {
    const sA = l1Sections[i];
    const sB = l1Sections[i + 1];
    const len = l1Distances[i];
    const cap = Math.round(3.0 * params.q_max_flat); // 240 persons/min
    corridors.push({
      id: `C_L3_${sA}_${sB}`,
      source: `R_${sA}_L3`,
      target: `R_${sB}_L3`,
      corridor_type: 'flat',
      length_m: len,
      width_m: 3.0,
      capacity_per_min: cap,
      status: 'open',
      weight: 0.6,
    });
    corridors.push({
      id: `C_L3_${sB}_${sA}`,
      source: `R_${sB}_L3`,
      target: `R_${sA}_L3`,
      corridor_type: 'flat',
      length_m: len,
      width_m: 3.0,
      capacity_per_min: cap,
      status: 'open',
      weight: 0.6,
    });
  }

  // 4. Vertical Upward Staircases from L3 to L2 (stone stairs, height diff ~9.0m, length ~25m)
  const stairL3L2Widths: Record<string, number> = { S1: 4.0, S2: 6.0, S3: 10.0, S4: 6.0, S5: 5.0 };
  for (const s of l1Sections) {
    const w = stairL3L2Widths[s];
    const cap = Math.round(w * params.q_max_stair);
    corridors.push({
      id: `C_UP_L3_L2_${s}`,
      source: `R_${s}_L3`,
      target: `R_${s}_L2`,
      corridor_type: 'stair_up',
      length_m: 25.0,
      width_m: w,
      capacity_per_min: cap,
      status: 'open',
      weight: 2.0, // High priority to evacuate upward away from water
    });
  }

  // 5. Vertical Upward Staircases & Ramps from L2 to L1 (landscape ramps/stairs, height diff ~3.8m, length ~20m)
  const stairL2L1Widths: Record<string, number> = { S1: 6.0, S2: 8.0, S3: 16.0, S4: 10.0, S5: 8.0 };
  for (const s of l1Sections) {
    const w = stairL2L1Widths[s];
    const cap = Math.round(w * params.q_max_stair);
    corridors.push({
      id: `C_UP_L2_L1_${s}`,
      source: `R_${s}_L2`,
      target: `R_${s}_L1`,
      corridor_type: 'stair_up',
      length_m: 20.0,
      width_m: w,
      capacity_per_min: cap,
      status: 'open',
      weight: 2.5, // High priority to reach L1 gates
    });
  }

  // 6. Unknown Corridor: Unverified flood escape path for strict boundary enforcement
  corridors.push({
    id: 'C_FLOOD_ESCAPE_UNKNOWN',
    source: 'R_S3_L3',
    target: 'R_S3_L1',
    corridor_type: 'stair_up',
    length_m: 40.0,
    width_m: 3.0,
    capacity_per_min: null, // Unknown is unusable!
    status: 'unknown',
    weight: 0.0,
  });

  return corridors;
}

/**
 * Crowd Dynamic Flow Model Engine
 */
export class CrowdDifferentialModel {
  public regions: Map<string, RegionDefinition>;
  public corridors: CorridorDefinition[];
  public gates: GateDefinition[];
  public params: ModelParameters;

  // Inflow function: Lambda_i(t) in persons/minute
  public externalInflows: (t: number) => Map<string, number>;

  // Routing preferences: route_split[source_region_id][target_id]
  public routingWeights: Map<string, Map<string, number>>;

  constructor(
    regions: RegionDefinition[],
    corridors: CorridorDefinition[],
    gates: GateDefinition[],
    params: ModelParameters = DEFAULT_PARAMETERS,
    inflowFn?: (t: number) => Map<string, number>
  ) {
    this.regions = new Map(regions.map(r => [r.id, { ...r }]));
    this.corridors = corridors.map(c => ({ ...c }));
    this.gates = gates.map(g => ({ ...g }));
    this.params = { ...params };
    this.externalInflows = inflowFn || (() => new Map<string, number>());
    this.routingWeights = new Map();
    this.buildDefaultRoutingWeights();
  }

  /**
   * Automatically compute split weights favoring upward movement and nearest open gates
   */
  public buildDefaultRoutingWeights(): void {
    this.routingWeights.clear();

    for (const [rId, region] of this.regions.entries()) {
      const weights = new Map<string, number>();

      // Outgoing corridors
      const outgoing = this.corridors.filter(c => c.source === rId && c.status === 'open' && c.capacity_per_min !== null);
      for (const corr of outgoing) {
        let baseWeight = corr.weight;
        // If moving up towards L1 or towards Sanyang Plaza (S3)
        if (corr.corridor_type === 'stair_up') baseWeight *= 2.0;
        weights.set(`corr:${corr.id}`, baseWeight);
      }

      // Attached gates (only on L1)
      const attachedGates = this.gates.filter(g => g.region_id === rId && g.status === 'open');
      for (const gate of attachedGates) {
        // Direct exit weight
        weights.set(`gate:${gate.id}`, 3.5);
      }

      // Normalize weights
      let total = 0;
      for (const w of weights.values()) total += w;
      if (total > 0) {
        for (const [k, w] of weights.entries()) {
          weights.set(k, w / total);
        }
      }

      this.routingWeights.set(rId, weights);
    }
  }

  /**
   * Greenshields-Weidmann flow-density velocity decay:
   * v(rho) = v0 * max(0, 1 - (rho / rho_jam)^alpha)
   */
  public calculateVelocity(v0: number, rho: number): number {
    if (rho >= this.params.rho_jam) return 0.0;
    const factor = Math.max(0, 1.0 - Math.pow(rho / this.params.rho_jam, this.params.alpha));
    return v0 * factor;
  }

  /**
   * Downstream backpressure factor:
   * Psi_k(t) = max(0, min(1, (rho_jam - rho_k) / (rho_jam - rho_crit)))
   */
  public calculateBackpressure(rhoTarget: number): number {
    if (rhoTarget <= this.params.rho_crit) return 1.0;
    if (rhoTarget >= this.params.rho_jam) return 0.0;
    return (this.params.rho_jam - rhoTarget) / (this.params.rho_jam - this.params.rho_crit);
  }

  /**
   * Compute derivative vector dN/dt and dN_evac/dt given state N and time t
   */
  public computeDerivatives(
    t: number,
    populations: Map<string, number>
  ): {
    dPopulations: Map<string, number>;
    dEvacuated: number;
    dInflow: number;
    flows: Map<string, number>;
    gateFlows: Map<string, number>;
  } {
    const dPop = new Map<string, number>();
    for (const id of this.regions.keys()) {
      dPop.set(id, 0);
    }

    const flows = new Map<string, number>();
    const gateFlows = new Map<string, number>();
    let dEvac = 0;
    let dInflow = 0;

    // Current densities
    const densities = new Map<string, number>();
    for (const [id, pop] of populations.entries()) {
      const reg = this.regions.get(id)!;
      densities.set(id, Math.max(0, pop / reg.area_m2));
    }

    // 1. External Inflows: Lambda_i(t) modulated by downstream backpressure Psi_i(rho_i)
    const ext = this.externalInflows(t);
    for (const [id, inflow] of ext.entries()) {
      if (dPop.has(id) && inflow > 0) {
        const rho = densities.get(id) || 0;
        const psi = this.calculateBackpressure(rho);
        const admittedInflow = inflow * psi;
        dPop.set(id, dPop.get(id)! + admittedInflow);
        dInflow += admittedInflow;
      }
    }

    // 2. Corridor Flows: Q_ik(t)
    for (const corr of this.corridors) {
      if (corr.status !== 'open' || corr.capacity_per_min === null) {
        flows.set(corr.id, 0);
        continue;
      }

      const popSrc = populations.get(corr.source) || 0;
      const rhoSrc = densities.get(corr.source) || 0;
      const rhoTgt = densities.get(corr.target) || 0;

      if (popSrc <= 0.001 || rhoSrc >= this.params.rho_jam) {
        flows.set(corr.id, 0);
        continue;
      }

      // Base speed for this corridor type
      let v0 = this.params.v0_flat;
      if (corr.corridor_type === 'stair_up') v0 = this.params.v0_stair_up;
      else if (corr.corridor_type === 'stair_down') v0 = this.params.v0_stair_down;
      else if (corr.corridor_type === 'ramp') v0 = this.params.v0_ramp;

      const v = this.calculateVelocity(v0, rhoSrc);
      const tau = corr.length_m / Math.max(0.1, v); // minutes

      // Split weight
      const splitWeights = this.routingWeights.get(corr.source);
      const omega = splitWeights?.get(`corr:${corr.id}`) || 0;

      if (omega <= 0 || v <= 0) {
        flows.set(corr.id, 0);
        continue;
      }

      // Supply rate from source
      const supplyRate = (popSrc / tau) * omega;

      // Downstream backpressure
      const psi = this.calculateBackpressure(rhoTgt);

      // Velocity decay factor on capacity
      const speedFactor = Math.max(0, 1.0 - rhoSrc / this.params.rho_jam);
      const maxCap = corr.capacity_per_min * speedFactor;

      // Actual flow rate
      const flow = Math.max(0, Math.min(supplyRate, maxCap, corr.capacity_per_min * psi));
      flows.set(corr.id, flow);

      // Apply to derivatives
      dPop.set(corr.source, dPop.get(corr.source)! - flow);
      dPop.set(corr.target, dPop.get(corr.target)! + flow);
    }

    // 3. Exit Gates: E_i(t)
    for (const gate of this.gates) {
      if (gate.status !== 'open') {
        gateFlows.set(gate.id, 0);
        continue;
      }

      const pop = populations.get(gate.region_id) || 0;
      const rho = densities.get(gate.region_id) || 0;

      if (pop <= 0.001) {
        gateFlows.set(gate.id, 0);
        continue;
      }

      const splitWeights = this.routingWeights.get(gate.region_id);
      const omega = splitWeights?.get(`gate:${gate.id}`) || 0;

      // Exit gate speed factor: at free flow (rho <= rho_crit), full capacity.
      // At extreme jam density, residual arching egress floor (0.10) ensures gates do not permanently deadlock.
      const speedFactor = Math.max(0.1, 1.0 - rho / this.params.rho_jam);
      const maxGateCap = gate.capacity_per_min * speedFactor;

      // Outflow rate through this gate
      const exitFlow = Math.max(0, Math.min(pop * omega, maxGateCap));
      gateFlows.set(gate.id, exitFlow);

      dPop.set(gate.region_id, dPop.get(gate.region_id)! - exitFlow);
      dEvac += exitFlow;
    }

    return { dPopulations: dPop, dEvacuated: dEvac, dInflow, flows, gateFlows };
  }

  /**
   * Run continuous simulation with Runge-Kutta 4th order (RK4)
   * Records time-series snapshots at outputIntervalMinutes
   */
  public simulate(
    durationMinutes: number,
    dtMinutes: number = 0.05, // 3 seconds sub-step
    outputIntervalMinutes: number = 1.0
  ): SimulationResult {
    let t = 0;
    const populations = new Map<string, number>();
    for (const [id, reg] of this.regions.entries()) {
      populations.set(id, reg.initial_population);
    }
    let evacuated = 0;
    let totalInflowCum = 0;

    const initialTotal = Array.from(populations.values()).reduce((a, b) => a + b, 0);

    const snapshots: TimeSnapshot[] = [];

    // Helper to evaluate RK4 derivative step
    const evalDeriv = (currT: number, currPops: Map<string, number>) => {
      return this.computeDerivatives(currT, currPops);
    };

    let nextRecordTime = 0;

    while (t <= durationMinutes + 1e-6) {
      // Record snapshot
      if (t >= nextRecordTime - 1e-6) {
        const snap = this.recordSnapshot(t, populations, evacuated);
        snapshots.push(snap);
        nextRecordTime += outputIntervalMinutes;
      }

      // RK4 integration
      // k1
      const k1 = evalDeriv(t, populations);

      // k2
      const popK2 = new Map<string, number>();
      for (const [id, p] of populations.entries()) {
        popK2.set(id, Math.max(0, p + 0.5 * dtMinutes * (k1.dPopulations.get(id) || 0)));
      }
      const k2 = evalDeriv(t + 0.5 * dtMinutes, popK2);

      // k3
      const popK3 = new Map<string, number>();
      for (const [id, p] of populations.entries()) {
        popK3.set(id, Math.max(0, p + 0.5 * dtMinutes * (k2.dPopulations.get(id) || 0)));
      }
      const k3 = evalDeriv(t + 0.5 * dtMinutes, popK3);

      // k4
      const popK4 = new Map<string, number>();
      for (const [id, p] of populations.entries()) {
        popK4.set(id, Math.max(0, p + dtMinutes * (k3.dPopulations.get(id) || 0)));
      }
      const k4 = evalDeriv(t + dtMinutes, popK4);

      // Update state
      for (const [id, p] of populations.entries()) {
        const dp = (dtMinutes / 6.0) * (
          (k1.dPopulations.get(id) || 0) +
          2.0 * (k2.dPopulations.get(id) || 0) +
          2.0 * (k3.dPopulations.get(id) || 0) +
          (k4.dPopulations.get(id) || 0)
        );
        populations.set(id, Math.max(0, p + dp));
      }

      const dEvacMean = (dtMinutes / 6.0) * (k1.dEvacuated + 2.0 * k2.dEvacuated + 2.0 * k3.dEvacuated + k4.dEvacuated);
      evacuated += Math.max(0, dEvacMean);

      // External inflow accumulation via Simpson's rule consistent with RK4 continuous states
      const dInflowMean = (dtMinutes / 6.0) * (k1.dInflow + 2.0 * k2.dInflow + 2.0 * k3.dInflow + k4.dInflow);
      totalInflowCum += Math.max(0, dInflowMean);

      t += dtMinutes;
    }

    const finalPresent = Array.from(populations.values()).reduce((a, b) => a + b, 0);
    const expectedMass = initialTotal + totalInflowCum;
    const actualMass = finalPresent + evacuated;
    const massDiscrepancy = Math.abs(actualMass - expectedMass);
    const massConservationError = expectedMass > 0 ? massDiscrepancy / expectedMass : 0;

    return {
      durationMinutes,
      initialTotal,
      finalPresent,
      totalEvacuated: evacuated,
      totalInflowCumulative: totalInflowCum,
      massConservationError,
      snapshots,
    };
  }

  private recordSnapshot(t: number, populations: Map<string, number>, evacuated: number): TimeSnapshot {
    const regMetrics: Record<string, { population: number; density: number; elevation_m: number }> = {};
    let totalPresent = 0;
    let maxDensity = 0;
    let maxDensityRegion = '';

    for (const [id, pop] of populations.entries()) {
      const reg = this.regions.get(id)!;
      const rho = pop / reg.area_m2;
      totalPresent += pop;
      regMetrics[id] = {
        population: Math.round(pop),
        density: Number(rho.toFixed(4)),
        elevation_m: reg.elevation_m,
      };
      if (rho > maxDensity) {
        maxDensity = rho;
        maxDensityRegion = id;
      }
    }

    return {
      time_minute: Number(t.toFixed(2)),
      total_present: Math.round(totalPresent),
      total_evacuated: Math.round(evacuated),
      max_density: Number(maxDensity.toFixed(4)),
      max_density_region: maxDensityRegion,
      regions: regMetrics,
    };
  }
}

export interface TimeSnapshot {
  time_minute: number;
  total_present: number;
  total_evacuated: number;
  max_density: number;
  max_density_region: string;
  regions: Record<string, { population: number; density: number; elevation_m: number }>;
}

export interface SimulationResult {
  durationMinutes: number;
  initialTotal: number;
  finalPresent: number;
  totalEvacuated: number;
  totalInflowCumulative: number;
  massConservationError: number;
  snapshots: TimeSnapshot[];
}

export interface StressScenarioConfig {
  scenario_id: string;
  name: string;
  description: string;
  realworld_analogy: string;
  expected_state: 'NORMAL' | 'REROUTE' | 'REJECT' | 'DEGRADED';
  duration_minutes: number;
  dt_minutes: number;
  initial_populations: Record<string, number>;
  inflow_profile: (t: number) => Map<string, number>;
  incident_modifications?: (model: CrowdDifferentialModel, t: number) => void;
}

/**
 * Configure the 5 benchmark stress test scenarios: ST-01 to ST-05
 */
export function buildStressTestScenarios(): StressScenarioConfig[] {
  return [
    // ST-01: Baseline Daily Evening (日常晚间平稳休闲)
    {
      scenario_id: 'ST-01',
      name: '日常晚间平稳休闲 (Baseline Daily Leisure)',
      description: '夏秋季工作日晚间江滩散步休闲，客流密度极低，无拥堵和排队',
      realworld_analogy: '工作日常态晚间 18:30~20:00 纳凉休闲 (15,000人)',
      expected_state: 'NORMAL',
      duration_minutes: 60,
      dt_minutes: 0.05,
      initial_populations: {
        'R_S1_L1': 2000, 'R_S1_L2': 1000, 'R_S1_L3': 500,
        'R_S2_L1': 2500, 'R_S2_L2': 1000, 'R_S2_L3': 500,
        'R_S3_L1': 3500, 'R_S3_L2': 1500, 'R_S3_L3': 800,
        'R_S4_L1': 800,  'R_S4_L2': 400,  'R_S4_L3': 200,
        'R_S5_L1': 400,  'R_S5_L2': 150,  'R_S5_L3': 50,
      },
      inflow_profile: (t: number) => {
        const inf = new Map<string, number>();
        // Mild inflow during first 20 minutes, then decaying to 0
        if (t <= 20) {
          inf.set('R_S1_L1', 50);
          inf.set('R_S3_L1', 80);
        }
        return inf;
      },
    },

    // ST-02: Holiday Peak Gathering (节假日高峰平稳流)
    {
      scenario_id: 'ST-02',
      name: '节假日高峰平稳流 (Holiday Peak Flow)',
      description: '国庆节黄金周或渡江节傍晚高峰游园，三阳广场与江汉关集中聚集，中度排队与动态分流',
      realworld_analogy: '国庆两江四岸灯光秀前夕 19:00~20:30 (45,000人)',
      expected_state: 'NORMAL',
      duration_minutes: 75,
      dt_minutes: 0.05,
      initial_populations: {
        'R_S1_L1': 7000,  'R_S1_L2': 2500, 'R_S1_L3': 1000,
        'R_S2_L1': 6000,  'R_S2_L2': 2500, 'R_S2_L3': 1200,
        'R_S3_L1': 14000, 'R_S3_L2': 4000, 'R_S3_L3': 2000,
        'R_S4_L1': 2500,  'R_S4_L2': 1000, 'R_S4_L3': 500,
        'R_S5_L1': 600,   'R_S5_L2': 150,  'R_S5_L3': 50,
      },
      inflow_profile: (t: number) => {
        const inf = new Map<string, number>();
        // Continuous inflow into S1 and S3 for first 15 mins
        if (t <= 15) {
          inf.set('R_S1_L1', 120);
          inf.set('R_S3_L1', 200);
        }
        return inf;
      },
    },

    // ST-03: Sudden Surge Evacuation (突发激增散场)
    {
      scenario_id: 'ST-03',
      name: '突发激增散场 (Surge Evacuation)',
      description: '灯光秀熄灯或跨年倒计时结束瞬间，40,000人同时发起向防洪闸口的疏散撤离，台阶与闸口形成强冲击波',
      realworld_analogy: '长江灯光秀 21:00 熄灯瞬时撤离 / 跨年零点散场冲击',
      expected_state: 'REROUTE',
      duration_minutes: 60,
      dt_minutes: 0.05,
      initial_populations: {
        'R_S1_L1': 6000,  'R_S1_L2': 2500, 'R_S1_L3': 1500,
        'R_S2_L1': 5000,  'R_S2_L2': 2500, 'R_S2_L3': 1200,
        'R_S3_L1': 12000, 'R_S3_L2': 4000, 'R_S3_L3': 2500,
        'R_S4_L1': 1800,  'R_S4_L2': 700,  'R_S4_L3': 300,
        'R_S5_L1': 0,     'R_S5_L2': 0,    'R_S5_L3': 0,
      },
      inflow_profile: () => new Map<string, number>(), // Zero inflow: Pure evacuation
    },

    // ST-04: Flood Level Rise & Sanyang Gate Closure (防汛封控与闸口阻断)
    {
      scenario_id: 'ST-04',
      name: '防汛封控与闸口阻断 (Flood Rise & Gate Closure)',
      description: '长江水位突涨淹没亲水平台，亲水台阶封闭；同时三阳门(G07)突发结构故障紧急关闭，流量向两侧粤汉门与永清门分流',
      realworld_analogy: '夏季长江超警戒水位行洪切断L3+L2平台，三阳门紧急关闭',
      expected_state: 'REROUTE',
      duration_minutes: 60,
      dt_minutes: 0.05,
      initial_populations: {
        'R_S1_L1': 4000,  'R_S1_L2': 2000, 'R_S1_L3': 1000,
        'R_S2_L1': 5000,  'R_S2_L2': 2000, 'R_S2_L3': 1000,
        'R_S3_L1': 10000, 'R_S3_L2': 3000, 'R_S3_L3': 2000,
        'R_S4_L1': 3000,  'R_S4_L2': 1200, 'R_S4_L3': 600,
        'R_S5_L1': 200,   'R_S5_L2': 0,    'R_S5_L3': 0,
      },
      inflow_profile: () => new Map<string, number>(),
      incident_modifications: (model: CrowdDifferentialModel, t: number) => {
        // At t >= 5 min, flood closes all L3 stairs, and G07 gate is closed
        if (t >= 5) {
          for (const c of model.corridors) {
            if (c.source.includes('L3') || c.target.includes('L3')) {
              c.status = 'closed';
            }
          }
          for (const g of model.gates) {
            if (g.id === 'G07') {
              g.status = 'closed';
            }
          }
          model.buildDefaultRoutingWeights();
        }
      },
    },

    // ST-05: Sensor Perception Degradation (感知异常与多区域降级)
    {
      scenario_id: 'ST-05',
      name: '感知异常与多区域降级 (Perception Anomaly)',
      description: '关键监控摄像机出现逆光失真与网络丢包，S1和S3区域置信度跌至0.40(低于安全阈值0.60)，状态机严守DEGRADED底线',
      realworld_analogy: '核心枢纽摄像机断电/失步，触发VoI主动无人机调查',
      expected_state: 'DEGRADED',
      duration_minutes: 50,
      dt_minutes: 0.05,
      initial_populations: {
        'R_S1_L1': 5000, 'R_S1_L2': 1500, 'R_S1_L3': 500,
        'R_S2_L1': 4000, 'R_S2_L2': 1500, 'R_S2_L3': 500,
        'R_S3_L1': 9000, 'R_S3_L2': 2500, 'R_S3_L3': 1000,
        'R_S4_L1': 3000, 'R_S4_L2': 1000, 'R_S4_L3': 300,
        'R_S5_L1': 200,  'R_S5_L2': 0,    'R_S5_L3': 0,
      },
      inflow_profile: (t: number) => {
        const inf = new Map<string, number>();
        if (t <= 10) {
          inf.set('R_S1_L1', 80);
          inf.set('R_S3_L1', 100);
        }
        return inf;
      },
    },
  ];
}

/**
 * Execute simulation across all stress scenarios and export to JSON
 */
export function runAndExportStressScenarios(outputPath?: string): Record<string, unknown> {
  const configs = buildStressTestScenarios();
  const scenarioResults: Record<string, unknown>[] = [];

  for (const cfg of configs) {
    const regions = createHankouMarshlandRegions();
    for (const r of regions) {
      if (cfg.initial_populations[r.id] !== undefined) {
        r.initial_population = cfg.initial_populations[r.id];
      }
    }

    const corridors = createHankouMarshlandCorridors();
    const gates = createHankouMarshlandGates();

    const model = new CrowdDifferentialModel(regions, corridors, gates, DEFAULT_PARAMETERS, cfg.inflow_profile);

    // If there is an incident modification, we can apply dynamic step hooks
    if (cfg.incident_modifications) {
      // Apply initial setup
      cfg.incident_modifications(model, 0);
    }

    const sim = model.simulate(cfg.duration_minutes, cfg.dt_minutes, 1.0);

    // Calculate aggregate metrics
    let peakDensity = 0;
    let peakDensityRegion = '';
    let peakPresent = 0;

    for (const snap of sim.snapshots) {
      if (snap.max_density > peakDensity) {
        peakDensity = snap.max_density;
        peakDensityRegion = snap.max_density_region;
      }
      if (snap.total_present > peakPresent) {
        peakPresent = snap.total_present;
      }
    }

    scenarioResults.push({
      scenario_id: cfg.scenario_id,
      name: cfg.name,
      description: cfg.description,
      realworld_analogy: cfg.realworld_analogy,
      expected_state: cfg.expected_state,
      duration_minutes: cfg.duration_minutes,
      initial_total_persons: sim.initialTotal,
      peak_present_persons: peakPresent,
      total_evacuated_persons: Math.round(sim.totalEvacuated),
      final_remaining_persons: Math.round(sim.finalPresent),
      peak_density_p_m2: Number(peakDensity.toFixed(4)),
      peak_density_region: peakDensityRegion,
      mass_conservation_relative_error: Number(sim.massConservationError.toExponential(4)),
      snapshots_count: sim.snapshots.length,
      sample_snapshots: [
        sim.snapshots[0],
        sim.snapshots[Math.floor(sim.snapshots.length * 0.25)],
        sim.snapshots[Math.floor(sim.snapshots.length * 0.50)],
        sim.snapshots[Math.floor(sim.snapshots.length * 0.75)],
        sim.snapshots[sim.snapshots.length - 1],
      ],
      all_snapshots: sim.snapshots,
    });
  }

  const exportData = {
    metadata: {
      generated_at: new Date().toISOString(),
      model: 'Continuous Regional Differential Flow (Greenshields-Weidmann + Backpressure)',
      governing_equations: {
        continuity: 'dN_i/dt = Lambda_i(t) * Psi_i(rho_i) - E_i(t) + sum_j Q_ji(t) - sum_k Q_ik(t)',
        velocity_decay: 'v(rho) = v0 * max(0, 1 - (rho / rho_jam)^alpha)',
        backpressure: 'Psi_k = max(0, min(1, (rho_jam - rho_k) / (rho_jam - rho_crit)))',
      },
      parameters: DEFAULT_PARAMETERS,
      total_scenarios: scenarioResults.length,
    },
    scenarios: scenarioResults,
  };

  const targetPath = outputPath || path.resolve(__dirname, '../../data/crowd/stress-scenarios.json');
  const targetDir = path.dirname(targetPath);
  if (!fs.existsSync(targetDir)) {
    fs.mkdirSync(targetDir, { recursive: true });
  }

  fs.writeFileSync(targetPath, JSON.stringify(exportData, null, 2), 'utf-8');
  console.log(`[DifferentialModel] Successfully generated stress test profiles at: ${targetPath}`);

  return exportData;
}

// Run immediately if invoked as main script
if (require.main === module || (typeof process !== 'undefined' && process.argv[1]?.includes('differential-model'))) {
  runAndExportStressScenarios();
}
