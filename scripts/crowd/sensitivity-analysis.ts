/**
 * SkyGuard Hankou Marshland Crowd Differential Model Parameter Sensitivity Analysis
 * 
 * Conducts:
 *   1. Local One-At-a-Time (OAT) sensitivity sweeps (+/-10%, +/-20%, +/-30%)
 *   2. Elasticity sensitivity coefficients S_p = (Delta Metric / Metric_0) / (Delta p / p_0)
 *   3. Multi-parameter Latin-hypercube/Monte-Carlo sampling for parameter importance ranking
 * 
 * Outputs:
 *   - evaluation/realworld_hankou/sensitivity-results.json
 */

import * as fs from 'node:fs';
import * as path from 'node:path';
import {
  CrowdDifferentialModel,
  DEFAULT_PARAMETERS,
  ModelParameters,
  createHankouMarshlandRegions,
  createHankouMarshlandCorridors,
  createHankouMarshlandGates,
  buildStressTestScenarios,
} from './differential-model';

export interface SensitivityMetric {
  parameter_name: string;
  baseline_value: number;
  perturbed_value: number;
  perturbation_ratio: number; // e.g. -0.2, -0.1, +0.1, +0.2
  t50_minute: number;
  t90_minute: number;
  tct_minute: number; // Total Clearance Time (< 1% remaining)
  peak_density_p_m2: number;
  elasticity_tct: number;
  elasticity_t90: number;
}

export interface MonteCarloRun {
  run_id: number;
  params: ModelParameters;
  t50: number;
  t90: number;
  tct: number;
  peak_density: number;
}

export interface SensitivityAnalysisReport {
  timestamp: string;
  baseline_metrics: {
    t50: number;
    t90: number;
    tct: number;
    peak_density: number;
  };
  oat_results: SensitivityMetric[];
  parameter_ranking: { parameter: string; max_abs_elasticity: number; impact_tier: 'HIGH' | 'MEDIUM' | 'LOW' }[];
  monte_carlo_summary: {
    total_runs: number;
    tct_mean: number;
    tct_std: number;
    tct_min: number;
    tct_max: number;
    peak_density_mean: number;
    peak_density_max: number;
  };
}

/**
 * Run ST-03 Surge Evacuation with custom parameters and measure clearance times
 */
function evaluateEvacuation(
  customParams: ModelParameters,
  gateScale: number = 1.0,
  durationMinutes: number = 60,
  dtMinutes: number = 0.05
): { t50: number; t90: number; tct: number; peak_density: number } {
  const configs = buildStressTestScenarios();
  const st03 = configs.find(c => c.scenario_id === 'ST-03')!;

  const regions = createHankouMarshlandRegions();
  for (const r of regions) {
    if (st03.initial_populations[r.id] !== undefined) {
      r.initial_population = st03.initial_populations[r.id];
    }
  }

  const corridors = createHankouMarshlandCorridors(customParams);
  const gates = createHankouMarshlandGates();
  if (gateScale !== 1.0) {
    for (const g of gates) {
      g.width_m *= gateScale;
      g.capacity_per_min = Math.round(g.capacity_per_min * gateScale);
    }
  }

  const model = new CrowdDifferentialModel(regions, corridors, gates, customParams, st03.inflow_profile);

  const totalInitial = Array.from(model.regions.values()).reduce((a, b) => a + b.initial_population, 0);
  const sim = model.simulate(durationMinutes, dtMinutes, 0.2); // fine snapshot resolution (0.2 min)

  let t50 = durationMinutes;
  let t90 = durationMinutes;
  let tct = durationMinutes;
  let peakDensity = 0;

  for (const snap of sim.snapshots) {
    if (snap.max_density > peakDensity) {
      peakDensity = snap.max_density;
    }
    const evacuatedRatio = snap.total_evacuated / totalInitial;
    if (evacuatedRatio >= 0.50 && t50 === durationMinutes) {
      t50 = snap.time_minute;
    }
    if (evacuatedRatio >= 0.90 && t90 === durationMinutes) {
      t90 = snap.time_minute;
    }
    if (evacuatedRatio >= 0.99 && tct === durationMinutes) {
      tct = snap.time_minute;
    }
  }

  return { t50, t90, tct, peak_density: peakDensity };
}

export function runSensitivityAnalysis(): SensitivityAnalysisReport {
  console.log('[SensitivityAnalysis] Starting One-At-a-Time (OAT) & Monte-Carlo sensitivity sweeps...');

  // 1. Baseline Run
  const baseline = evaluateEvacuation(DEFAULT_PARAMETERS);
  console.log(`[SensitivityAnalysis] Baseline ST-03: T50=${baseline.t50}m, T90=${baseline.t90}m, TCT=${baseline.tct}m, MaxDensity=${baseline.peak_density.toFixed(2)} p/m2`);

  const oatResults: SensitivityMetric[] = [];

  // Parameters to perturb
  const perturbTargets: { key: keyof ModelParameters; name: string }[] = [
    { key: 'v0_flat', name: '平地自由流速 (v0_flat)' },
    { key: 'v0_stair_up', name: '上行楼梯速度 (v0_stair_up)' },
    { key: 'q_max_flat', name: '平地比流量 (q_max_flat)' },
    { key: 'q_max_stair', name: '楼梯比流量 (q_max_stair)' },
    { key: 'rho_jam', name: '阻塞密度 (rho_jam)' },
    { key: 'rho_crit', name: '反压临界密度 (rho_crit)' },
    { key: 'alpha', name: '速度衰减指数 (alpha)' },
  ];

  const perturbationRatios = [-0.20, -0.10, 0.10, 0.20];

  for (const target of perturbTargets) {
    const baseVal = DEFAULT_PARAMETERS[target.key];

    for (const deltaRatio of perturbationRatios) {
      const perturbedParams = { ...DEFAULT_PARAMETERS };
      const perturbedVal = baseVal * (1.0 + deltaRatio);
      perturbedParams[target.key] = perturbedVal;

      const res = evaluateEvacuation(perturbedParams);

      const elasticityTct = deltaRatio !== 0 ? ((res.tct - baseline.tct) / baseline.tct) / deltaRatio : 0;
      const elasticityT90 = deltaRatio !== 0 ? ((res.t90 - baseline.t90) / baseline.t90) / deltaRatio : 0;

      oatResults.push({
        parameter_name: target.name,
        baseline_value: baseVal,
        perturbed_value: Number(perturbedVal.toFixed(3)),
        perturbation_ratio: deltaRatio,
        t50_minute: res.t50,
        t90_minute: res.t90,
        tct_minute: res.tct,
        peak_density_p_m2: Number(res.peak_density.toFixed(4)),
        elasticity_tct: Number(elasticityTct.toFixed(4)),
        elasticity_t90: Number(elasticityT90.toFixed(4)),
      });
    }
  }

  // Also test Gate Width scaling (W_gate)
  const gateTarget = { name: '防洪闸口开敞有效宽度 (W_gate)' };
  for (const deltaRatio of perturbationRatios) {
    const gateScale = 1.0 + deltaRatio;
    const res = evaluateEvacuation(DEFAULT_PARAMETERS, gateScale);
    const elasticityTct = deltaRatio !== 0 ? ((res.tct - baseline.tct) / baseline.tct) / deltaRatio : 0;
    const elasticityT90 = deltaRatio !== 0 ? ((res.t90 - baseline.t90) / baseline.t90) / deltaRatio : 0;

    oatResults.push({
      parameter_name: gateTarget.name,
      baseline_value: 1.0,
      perturbed_value: Number(gateScale.toFixed(2)),
      perturbation_ratio: deltaRatio,
      t50_minute: res.t50,
      t90_minute: res.t90,
      tct_minute: res.tct,
      peak_density_p_m2: Number(res.peak_density.toFixed(4)),
      elasticity_tct: Number(elasticityTct.toFixed(4)),
      elasticity_t90: Number(elasticityT90.toFixed(4)),
    });
  }

  // 2. Parameter Ranking based on maximum absolute elasticity
  const paramMap = new Map<string, number>();
  for (const r of oatResults) {
    const curr = paramMap.get(r.parameter_name) || 0;
    if (Math.abs(r.elasticity_tct) > curr) {
      paramMap.set(r.parameter_name, Math.abs(r.elasticity_tct));
    }
  }

  const parameterRanking = Array.from(paramMap.entries())
    .map(([param, maxEla]) => {
      let impactTier: 'HIGH' | 'MEDIUM' | 'LOW' = 'LOW';
      if (maxEla >= 0.40) impactTier = 'HIGH';
      else if (maxEla >= 0.15) impactTier = 'MEDIUM';
      return {
        parameter: param,
        max_abs_elasticity: Number(maxEla.toFixed(4)),
        impact_tier: impactTier,
      };
    })
    .sort((a, b) => b.max_abs_elasticity - a.max_abs_elasticity);

  // 3. Monte-Carlo Latin Hypercube-style Sampling (30 runs across hypercube)
  console.log('[SensitivityAnalysis] Conducting 30 Monte Carlo multi-parameter sample runs...');
  const mcRuns: MonteCarloRun[] = [];

  // Seeded pseudo-random generator for reproducibility
  let seed = 42;
  const pseudoRandom = () => {
    seed = (seed * 9301 + 49297) % 233280;
    return seed / 233280;
  };

  const tctList: number[] = [];
  const peakDensityList: number[] = [];

  for (let i = 1; i <= 30; i++) {
    const p: ModelParameters = {
      v0_flat: 60.0 + pseudoRandom() * 30.0,       // 60 ~ 90 m/min
      v0_stair_up: 28.0 + pseudoRandom() * 16.0,   // 28 ~ 44 m/min
      v0_stair_down: 40.0 + pseudoRandom() * 20.0, // 40 ~ 60 m/min
      v0_ramp: 45.0 + pseudoRandom() * 18.0,       // 45 ~ 63 m/min
      rho_crit: 1.6 + pseudoRandom() * 0.8,        // 1.6 ~ 2.4 p/m2
      rho_jam: 4.0 + pseudoRandom() * 1.0,         // 4.0 ~ 5.0 p/m2
      alpha: 0.8 + pseudoRandom() * 0.5,           // 0.8 ~ 1.3
      q_max_flat: 65.0 + pseudoRandom() * 30.0,    // 65 ~ 95 p/(m*min)
      q_max_stair: 38.0 + pseudoRandom() * 20.0,   // 38 ~ 58 p/(m*min)
    };

    const gateScale = 0.85 + pseudoRandom() * 0.30; // 0.85 ~ 1.15

    const res = evaluateEvacuation(p, gateScale);
    mcRuns.push({
      run_id: i,
      params: p,
      t50: res.t50,
      t90: res.t90,
      tct: res.tct,
      peak_density: Number(res.peak_density.toFixed(4)),
    });
    tctList.push(res.tct);
    peakDensityList.push(res.peak_density);
  }

  const tctMean = tctList.reduce((a, b) => a + b, 0) / tctList.length;
  const tctVar = tctList.reduce((a, b) => a + Math.pow(b - tctMean, 2), 0) / tctList.length;
  const tctStd = Math.sqrt(tctVar);

  const report: SensitivityAnalysisReport = {
    timestamp: new Date().toISOString(),
    baseline_metrics: {
      t50: baseline.t50,
      t90: baseline.t90,
      tct: baseline.tct,
      peak_density: Number(baseline.peak_density.toFixed(4)),
    },
    oat_results: oatResults,
    parameter_ranking: parameterRanking,
    monte_carlo_summary: {
      total_runs: mcRuns.length,
      tct_mean: Number(tctMean.toFixed(2)),
      tct_std: Number(tctStd.toFixed(2)),
      tct_min: Number(Math.min(...tctList).toFixed(2)),
      tct_max: Number(Math.max(...tctList).toFixed(2)),
      peak_density_mean: Number((peakDensityList.reduce((a, b) => a + b, 0) / peakDensityList.length).toFixed(4)),
      peak_density_max: Number(Math.max(...peakDensityList).toFixed(4)),
    },
  };

  const outDir = path.resolve(__dirname, '../../evaluation/realworld_hankou');
  if (!fs.existsSync(outDir)) {
    fs.mkdirSync(outDir, { recursive: true });
  }

  const outPath = path.join(outDir, 'sensitivity-results.json');
  fs.writeFileSync(outPath, JSON.stringify(report, null, 2), 'utf-8');
  console.log(`[SensitivityAnalysis] Report successfully written to: ${outPath}`);

  return report;
}

if (require.main === module || (typeof process !== 'undefined' && process.argv[1]?.includes('sensitivity-analysis'))) {
  const report = runSensitivityAnalysis();
  console.log('\n=== Parameter Importance Ranking (by |Elasticity|) ===');
  console.table(report.parameter_ranking);
  console.log('\n=== Monte Carlo Summary (30 runs) ===');
  console.table(report.monte_carlo_summary);
}
