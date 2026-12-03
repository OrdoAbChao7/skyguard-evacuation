/**
 * SkyGuard 安全 API（独立于灵小禅游客/管理业务路由）。
 *
 * 认证约定：
 *  - 读接口开放（原型阶段，便于大屏轮询；生产需另加鉴权，见 LIMITATIONS.md）；
 *  - 所有写接口统一要求 JWT，且角色必须是 `admin` 或 `safety_operator`；
 *  - 关键状态变更（事件确认/解除、方案发布）都会写审计日志。
 */
import { Router, type NextFunction, type Request, type Response } from 'express';
import { z } from 'zod';
import { verifyToken } from './auth';
import { EvacuationPlanSchema, type Region } from '../../services/safety/types';
import { listScenarioFiles, getScenarioFileName } from '../../services/safety/scenario';
import { resetMvpServiceForTests } from '../../services/mvp';
import {
  getProviders,
  getSafetyService,
  getStreamRegistry,
  parseIncidentText,
  resetSafetyServiceForTests,
  sanitizeStreamText,
} from '../../services/safety';
import { ProviderUnavailableError, type CrowdInferenceProvider } from '../../services/safety/providers/types';
import { IncidentTransitionError } from '../../services/safety/incidents';
import { buildCongestionPreview, buildMpcPreview } from '../../services/v70/research';
import { shadowConfig, shadowComparisonsOf } from '../../services/safety/planning/v7-adapter';
import { securityConfig } from '../../config/security';
import { SafetyDecisionService } from '../../services/safety/decision-service';
import { buildObservation, ObservationStore } from '../../services/safety/observations';

export interface SafetyRouterOptions {
  /** 测试用：跳过 JWT（默认 false）。 */
  bypassAuth?: boolean;
}

/**
 * GET /api/v1/safety/uav 响应体。
 *
 * 只读接口：`units` 原样来自场景 `venue.uav_units`（5 个字段，不补字段）；
 * 后端没有航次数据，`sorties` 固定为空数组；无人机为事件驱动单次出动，
 * 不提供连续视频流。不得在这里生成后端不存在的航次/媒体字段。
 */
export interface SafetyUavSummaryResponse {
  units: Array<{ id: string; name: string; status: string; source: string; verified: boolean }>;
  sorties: Array<{ id: string; unit_id: string; region_id: string; started_at: string; ended_at: string | null }>;
  rules: Array<{ id: string; title: string; text: string }>;
  dispatch_policy: {
    mode: string;
    triggers: Array<{ id: string; label: string; detail: string }>;
    continuous_video: boolean;
    note: string;
  };
  observation: { max_age_seconds: number; last_valid_at: string | null };
}

const OPERATOR_ROLES = new Set(['admin', 'safety_operator']);

function actorOf(req: Request): { username: string; role: string } {
  const user = (req as Request & { user?: { username?: string; role?: string } }).user;
  return {
    username: user?.username ?? 'anonymous',
    role: user?.role ?? 'viewer',
  };
}

function requireOperator(options: SafetyRouterOptions) {
  return (req: Request, res: Response, next: NextFunction): void => {
    if (options.bypassAuth) {
      (req as Request & { user?: unknown }).user = { username: 'test-operator', role: 'safety_operator' };
      next();
      return;
    }
    const actor = actorOf(req);
    if (!OPERATOR_ROLES.has(actor.role)) {
      res.status(403).json({
        error: {
          code: 'FORBIDDEN',
          message: '当前身份无权执行安全关键操作，需要 admin 或 safety_operator 角色',
        },
      });
      return;
    }
    next();
  };
}

function fail(res: Response, status: number, code: string, message: string, detail?: unknown): void {
  res.status(status).json({ error: { code, message, detail } });
}

interface InferenceRouteInput {
  videoPath: string;
  maxFrames?: number;
  sampleEvery?: number;
  recompute?: boolean;
}

/**
 * 视频类推理的统一写观测路径。
 *
 * CPU 视频与昇腾 NPU 共用同一套可信度、时效、独立校验与四态链路；
 * provider 不可用时返回 503，不写 0 人观测冒充安全。
 */
async function runInferenceObservation(
  req: Request,
  res: Response,
  provider: CrowdInferenceProvider,
  region: Region,
  input: InferenceRouteInput,
  trigger: string,
): Promise<void> {
  const service = getSafetyService();
  try {
    const inference = await provider.infer({
      region,
      videoPath: input.videoPath,
      maxFrames: input.maxFrames,
      sampleEvery: input.sampleEvery,
    });
    service.setInferenceHealth(true);
    const observation = service.ingestObservation(
      {
        regionId: region.id,
        count: inference.count,
        confidence: inference.confidence,
        source: 'recorded_video',
        provider: inference.provider,
        modelVersion: inference.modelVersion,
        calibrationVersion: inference.calibrationVersion,
        evidence: { ...inference.evidence, warnings: inference.warnings },
      },
      actorOf(req),
    );
    const result = input.recompute === false ? undefined : service.recompute(actorOf(req), trigger);
    res.status(201).json({
      observation,
      inference,
      state: (result?.snapshot ?? service.getStatus().state).state,
      plan_id: result?.plan?.plan_id,
      validation_valid: result?.validation?.valid,
    });
  } catch (error) {
    if (error instanceof ProviderUnavailableError) {
      service.setInferenceHealth(false, error.message);
      fail(res, 503, 'PROVIDER_UNAVAILABLE', error.message, error.checks);
      return;
    }
    fail(res, 500, 'VIDEO_INFERENCE_FAILED', (error as Error).message);
  }
}

const ObservationBody = z.object({
  region_id: z.string().min(1),
  count: z.number().nonnegative(),
  confidence: z.number().min(0).max(1),
  source: z.enum(['simulation', 'recorded_video', 'live_video', 'csv_replay', 'field_report', 'uav_observation']),
  provider: z.string().min(1).default('manual'),
  model_version: z.string().min(1).default('manual'),
  calibration_version: z.string().min(1).optional(),
  observed_at: z.string().datetime({ offset: true }).optional(),
  valid: z.boolean().optional(),
  invalid_reason: z.string().optional(),
  recompute: z.boolean().optional(),
});

const SimulateBody = z.object({
  observations: z.record(
    z.object({ count: z.number().nonnegative(), confidence: z.number().min(0).max(1) }),
  ),
  recompute: z.boolean().optional(),
});

const VideoBody = z.object({
  region_id: z.string().min(1),
  video_path: z.string().min(1),
  max_frames: z.number().int().positive().max(2000).optional(),
  sample_every: z.number().int().positive().max(300).optional(),
  recompute: z.boolean().optional(),
});

const AscendBody = z.object({
  region_id: z.string().min(1),
  video_path: z.string().min(1),
  max_frames: z.number().int().positive().max(2000).optional(),
  recompute: z.boolean().optional(),
});

const StreamBody = z.object({
  /** 只接受服务端注册表中的 stream_id；不接受 URL。 */
  stream_id: z.string().min(1),
  max_frames: z.number().int().positive().max(600).optional(),
  sample_every: z.number().int().positive().max(60).optional(),
  max_seconds: z.number().positive().max(120).optional(),
  recompute: z.boolean().optional(),
});

const IncidentBody = z.object({
  type: z.enum(['fire', 'corridor_closure', 'crowd_surge', 'sensor_failure', 'other']),
  description: z.string().min(1),
  severity: z.enum(['low', 'medium', 'high', 'critical']),
  affected: z.object({
    region_ids: z.array(z.string()).default([]),
    corridor_ids: z.array(z.string()).default([]),
    exit_ids: z.array(z.string()).default([]),
  }),
  source: z.enum(['operator', 'natural_language', 'sensor', 'simulation']).default('operator'),
  raw_text: z.string().optional(),
  confirm_immediately: z.boolean().optional(),
  recompute: z.boolean().optional(),
});

const ParseBody = z.object({ text: z.string().min(1) });
const ResolveBody = z.object({ note: z.string().optional(), recompute: z.boolean().optional() });
const RecomputeBody = z.object({ trigger: z.string().optional() });
const PlanSimulateBody = z.object({
  disabled_exits: z.array(z.string().min(1)).default([]),
  /** 本次只读推演中临时开放的出口（用于建议措施：开放备用闸口）。 */
  opened_exits: z.array(z.string().min(1)).default([]),
  closed_regions: z.array(z.string().min(1)).default([]),
  /** 本次只读推演的规划时限（分钟）；覆盖场景默认值，参与求解。 */
  horizon_minutes: z.number().int().positive().max(360).optional(),
  scenario_name: z.string().min(1).max(200).optional(),
  /** 本次只读推演的总人数；按各区域 holding_capacity_persons 比例分摊为合成观测。 */
  estimated_persons: z.number().int().positive().max(10_000_000).optional(),
  /** 建议措施：单向管制折算的通道容量倍率；null 表示不覆盖。 */
  corridor_capacity_multiplier: z.number().min(1).max(2).optional(),
});

export function createSafetyRouter(options: SafetyRouterOptions = {}): Router {
  const router = Router();
  const operatorOnly = requireOperator(options);
  /** 写接口统一要求：有效 JWT + 运维角色。 */
  const writeGuard = options.bypassAuth
    ? [requireOperator(options)]
    : [(req: Request, res: Response, next: NextFunction) => verifyToken(req, res, next), requireOperator(options)];

  // ------------------------------------------------------------------ 读取
  router.get('/status', (_req, res) => {
    try {
      res.json(getSafetyService().getStatus());
    } catch (error) {
      fail(res, 500, 'STATUS_UNAVAILABLE', (error as Error).message);
    }
  });

  router.get('/scenario', (_req, res) => {
    const scenario = getSafetyService().getScenario();
    res.json({
      scenario_id: scenario.scenario_id,
      name: scenario.name,
      version: scenario.version,
      description: scenario.description,
      notice: scenario.notice,
      config: scenario.config,
      regions: scenario.regions,
      corridors: scenario.corridors,
      exits: scenario.exits,
      map: scenario.map ?? { landmarks: [] },
      simulation_baseline: scenario.simulation_baseline ?? null,
      demo_scenarios: scenario.demo_scenarios.map(demo => ({
        id: demo.id,
        label: demo.label,
        description: demo.description,
        expected_state: demo.expected_state,
      })),
    });
  });

  /** 列出 data/scenarios 下的候选场景文件（只读）。 */
  router.get('/scenarios', (_req, res) => {
    res.json({ active: getScenarioFileName(), files: listScenarioFiles() });
  });

  router.get('/plan', (_req, res) => {
    const service = getSafetyService();
    res.json({
      plan: service.getPlan() ?? null,
      candidate_plan: service.getCandidatePlan() ?? null,
      validation: service.getValidation() ?? null,
      exclusions: service.getExclusions(),
    });
  });

  router.get('/observations', (_req, res) => {
    res.json({ observations: getSafetyService().getStatus().observations });
  });

  router.get('/incidents', (_req, res) => {
    res.json({ incidents: getSafetyService().getIncidentStore().list() });
  });

  router.get('/audit', (req, res) => {
    const limit = Math.min(500, Math.max(1, Number(req.query.limit) || 100));
    res.json({ entries: getSafetyService().getAuditLog().list(limit) });
  });

  router.get('/traces', (_req, res) => {
    res.json({ traces: getSafetyService().getAuditLog().listTraces(20) });
  });

  router.get('/trace/:id', (req, res) => {
    const trace = getSafetyService().getAuditLog().getTrace(String(req.params.id));
    if (!trace) {
      fail(res, 404, 'TRACE_NOT_FOUND', 'Trace 不存在或已被淘汰');
      return;
    }
    res.json(trace);
  });

  router.get('/providers', async (_req, res) => {
    try {
      const { video, live, ascend } = getProviders();
      const service = getSafetyService();
      const [videoStatus, liveStatus, ascendStatus, simulationStatus] = await Promise.all([
        video.status(),
        live.status(),
        ascend.status(),
        service.simulationProvider.status(),
      ]);
      res.json({
        providers: [simulationStatus, videoStatus, liveStatus, ascendStatus],
        inference_health: service.getStatus().inference_health,
      });
    } catch (error) {
      fail(res, 500, 'PROVIDER_STATUS_FAILED', (error as Error).message);
    }
  });

  /** 实时流配置元数据；不返回完整 URL 或凭据。 */
  router.get('/streams', (_req, res) => {
    const registry = getStreamRegistry();
    const scenario = getSafetyService().getScenario();
    res.json({
      configured: registry.streams.length > 0,
      source: registry.source,
      streams: registry.streams.map(stream => {
        const region = scenario.regions.find(item => item.id === stream.regionId);
        return {
          id: stream.id,
          label: stream.label,
          region_id: stream.regionId,
          region_name: region?.name ?? null,
          enabled: stream.enabled,
          roi: stream.roi ?? null,
          calibration_version: region?.camera.calibration_version ?? null,
        };
      }),
      errors: registry.errors,
      note: '仅返回配置元数据；完整流地址与凭据只保存在服务端，不通过 API 返回。',
    });
  });

  /**
   * 无人机只读摘要。
   *
   * 数据全部来自场景 `venue` 与当前安全状态；后端没有航次或媒体数据，
   * 因此 `sorties` 固定返回空数组，卡片必须显示「无在执行航次」，
   * 不得由前端补造。
   */
  router.get('/uav', (_req, res) => {
    const service = getSafetyService();
    const scenario = service.getScenario();
    const status = service.getStatus();

    const allRules = scenario.venue?.rules ?? [];
    const stairRules = allRules.filter(rule => rule.id === 'RULE_STAIR_CROWD_CONTROL');
    const rules = (stairRules.length > 0 ? stairRules : allRules).map(rule => ({
      id: rule.id,
      title: rule.title,
      text: rule.text,
    }));

    const payload: SafetyUavSummaryResponse = {
      units: (scenario.venue?.uav_units ?? []).map(unit => ({
        id: unit.id,
        name: unit.name,
        status: unit.status,
        source: unit.source,
        verified: unit.verified,
      })),
      sorties: [],
      rules,
      dispatch_policy: {
        mode: 'event_driven',
        triggers: [
          {
            id: 'entry_inspection',
            label: '入场前闸口巡查',
            detail: '活动开始前检查各入口排队与闸机状态',
          },
          {
            id: 'exit_inspection',
            label: '散场前出口巡查',
            detail: '散场前 10 分钟检查出口外围滞留与通道畅通',
          },
          {
            id: 'reverse_flow',
            label: '流向反转时刻',
            detail: '入场→散场、或单向管制切换时出动',
          },
        ],
        continuous_video: false,
        note: '无人机为事件驱动单次出动，不提供连续视频流；采集结果以带时间戳的数据快照与单帧图像的形式进入观测库。',
      },
      observation: {
        max_age_seconds: scenario.config.max_observation_age_seconds,
        last_valid_at: status.last_valid_observation_at ?? null,
      },
    };

    res.json(payload);
  });

  // ------------------------------------------------------- V7 研究预览（只读）
  router.get('/v70/mpc-preview', (req, res) => {
    try {
      const booleanOf = (value: unknown, fallback: boolean): boolean => {
        if (value === undefined) return fallback;
        return value === '1' || value === 'true' || value === 'yes';
      };
      const numberParam = (value: unknown): number | undefined => {
        if (value === undefined) return undefined;
        const parsed = Number(value);
        return Number.isFinite(parsed) && parsed > 0 ? parsed : undefined;
      };
      const preview = buildMpcPreview(getSafetyService(), {
        controlIntervalMinutes: numberParam(req.query.control_interval),
        planningHorizonMinutes: numberParam(req.query.planning_horizon),
        useForecast: booleanOf(req.query.use_forecast, true),
        queueFeedback: booleanOf(req.query.queue_feedback, true),
        maxSteps: numberParam(req.query.max_steps),
      });
      res.json(preview);
    } catch (error) {
      fail(res, 500, 'V70_MPC_PREVIEW_FAILED', securityConfig().errorDetail ? (error as Error).message : '服务器内部错误');
    }
  });

  router.get('/v70/congestion-preview', (_req, res) => {
    try {
      res.json(buildCongestionPreview(getSafetyService()));
    } catch (error) {
      fail(res, 500, 'V70_CONGESTION_PREVIEW_FAILED', securityConfig().errorDetail ? (error as Error).message : '服务器内部错误');
    }
  });

  router.get('/v70/shadow', (_req, res) => {
    try {
      const config = shadowConfig();
      res.json({
        enabled: config.enabled,
        config,
        comparisons: shadowComparisonsOf(getSafetyService()),
        note: 'Shadow Mode 只读比较；V7 方案不会发布、审批或改变安全状态。',
      });
    } catch (error) {
      fail(res, 500, 'V70_SHADOW_READ_FAILED', securityConfig().errorDetail ? (error as Error).message : '服务器内部错误');
    }
  });

  // ------------------------------------------------------------------ 观测
  router.post('/observations', ...writeGuard, (req, res) => {
    const parsed = ObservationBody.safeParse(req.body);
    if (!parsed.success) {
      fail(res, 400, 'INVALID_INPUT', '观测参数不符合契约', parsed.error.issues.map(issue => issue.path.join('.')));
      return;
    }
    const service = getSafetyService();
    try {
      const observation = service.ingestObservation(
        {
          regionId: parsed.data.region_id,
          count: parsed.data.count,
          confidence: parsed.data.confidence,
          source: parsed.data.source,
          provider: parsed.data.provider,
          modelVersion: parsed.data.model_version,
          calibrationVersion: parsed.data.calibration_version,
          observedAt: parsed.data.observed_at ? new Date(parsed.data.observed_at) : undefined,
          valid: parsed.data.valid,
          invalidReason: parsed.data.invalid_reason,
        },
        actorOf(req),
      );
      const result = parsed.data.recompute === false ? undefined : service.recompute(actorOf(req), 'observation.ingest');
      res.status(201).json({
        observation,
        state: (result?.snapshot ?? service.getStatus().state).state,
        plan_id: result?.plan?.plan_id,
        validation_valid: result?.validation?.valid,
      });
    } catch (error) {
      fail(res, 400, 'OBSERVATION_REJECTED', (error as Error).message);
    }
  });

  router.post('/observations/simulate', ...writeGuard, (req, res) => {
    const parsed = SimulateBody.safeParse(req.body);
    if (!parsed.success) {
      fail(res, 400, 'INVALID_INPUT', '模拟观测参数不符合契约', parsed.error.issues.map(issue => issue.path.join('.')));
      return;
    }
    const service = getSafetyService();
    const scenario = service.getScenario();
    for (const regionId of Object.keys(parsed.data.observations)) {
      if (!scenario.regions.some(region => region.id === regionId)) {
        fail(res, 400, 'UNKNOWN_REGION', `区域不存在：${regionId}`);
        return;
      }
    }
    service.simulationProvider.updateSamples(parsed.data.observations);
    const created = Object.entries(parsed.data.observations).map(([regionId, sample]) =>
      service.ingestObservation(
        {
          regionId,
          count: sample.count,
          confidence: sample.confidence,
          source: 'simulation',
          provider: service.simulationProvider.id,
          modelVersion: 'simulation/1.0.0',
          evidence: { simulated: true, note: '演示脚本显式输入，非视频推理结果' },
        },
        actorOf(req),
      ),
    );
    const result =
      parsed.data.recompute === false ? undefined : service.recompute(actorOf(req), 'observation.simulate');
    res.status(201).json({
      observations: created,
      state: (result?.snapshot ?? service.getStatus().state).state,
      plan_id: result?.plan?.plan_id,
      validation_valid: result?.validation?.valid,
    });
  });

  router.post('/observations/video', ...writeGuard, async (req, res) => {
    const parsed = VideoBody.safeParse(req.body);
    if (!parsed.success) {
      fail(res, 400, 'INVALID_INPUT', '视频观测参数不符合契约', parsed.error.issues.map(issue => issue.path.join('.')));
      return;
    }
    const service = getSafetyService();
    const region = service.getScenario().regions.find(item => item.id === parsed.data.region_id);
    if (!region) {
      fail(res, 400, 'UNKNOWN_REGION', `区域不存在：${parsed.data.region_id}`);
      return;
    }
    const { video } = getProviders();
    await runInferenceObservation(req, res, video, region, {
      videoPath: parsed.data.video_path,
      maxFrames: parsed.data.max_frames,
      sampleEvery: parsed.data.sample_every,
      recompute: parsed.data.recompute,
    }, 'observation.video');
  });

  /**
   * 昇腾 NPU 推理观测。
   *
   * 调用 `SKYGUARD_ASCEND_CMD` 指定的外部推理程序处理视频；CANN、npu-smi、
   * 推理命令或 .om 模型任一缺失都会 fail-closed 返回 503，不写 0 人观测。
   * 推理结果仍走可信度、时效、独立校验与四态状态机，不因“用了 NPU”而提权。
   */
  router.post('/observations/ascend', ...writeGuard, async (req, res) => {
    const parsed = AscendBody.safeParse(req.body);
    if (!parsed.success) {
      fail(res, 400, 'INVALID_INPUT', '昇腾观测参数不符合契约', parsed.error.issues.map(issue => issue.path.join('.')));
      return;
    }
    const service = getSafetyService();
    const region = service.getScenario().regions.find(item => item.id === parsed.data.region_id);
    if (!region) {
      fail(res, 400, 'UNKNOWN_REGION', `区域不存在：${parsed.data.region_id}`);
      return;
    }
    const { ascend } = getProviders();
    await runInferenceObservation(req, res, ascend, region, {
      videoPath: parsed.data.video_path,
      maxFrames: parsed.data.max_frames,
      recompute: parsed.data.recompute,
    }, 'observation.ascend');
  });

  /**
   * 实时视频流观测。
   *
   * 调用方只提交 stream_id；URL 由服务端注册表解析，避免 SSRF 和凭据进入请求/日志。
   * 未配置、配置无效、流被禁用、流不可读都明确失败，不返回 0 人冒充安全。
   */
  router.post('/observations/stream', ...writeGuard, async (req, res) => {
    const parsed = StreamBody.safeParse(req.body);
    if (!parsed.success) {
      fail(res, 400, 'INVALID_INPUT', '实时流观测参数不符合契约', parsed.error.issues.map(issue => issue.path.join('.')));
      return;
    }

    const registry = getStreamRegistry();
    if (registry.errors.length > 0) {
      fail(res, 503, 'STREAM_CONFIG_INVALID', '实时流配置无效，已拒绝使用', registry.errors);
      return;
    }
    if (registry.streams.length === 0) {
      fail(res, 503, 'STREAM_NOT_CONFIGURED', '尚未配置实时视频流');
      return;
    }
    const stream = registry.streams.find(item => item.id === parsed.data.stream_id);
    if (!stream) {
      fail(res, 404, 'UNKNOWN_STREAM', `未配置该实时流：${parsed.data.stream_id}`);
      return;
    }
    if (!stream.enabled) {
      fail(res, 409, 'STREAM_DISABLED', `实时流已禁用：${stream.id}`);
      return;
    }

    const service = getSafetyService();
    const region = service.getScenario().regions.find(item => item.id === stream.regionId);
    if (!region) {
      fail(res, 400, 'UNKNOWN_REGION', `实时流绑定的区域不存在：${stream.regionId}`);
      return;
    }

    const { live } = getProviders();
    try {
      const inference = await live.infer({
        region,
        streamId: stream.id,
        streamUrl: stream.url,
        roi: stream.roi,
        maxFrames: parsed.data.max_frames ?? stream.maxFrames,
        sampleEvery: parsed.data.sample_every ?? stream.sampleEvery,
        maxSeconds: parsed.data.max_seconds ?? stream.maxSeconds,
        reconnectAttempts: 2,
      });
      service.setInferenceHealth(true);
      const observation = service.ingestObservation(
        {
          regionId: region.id,
          count: inference.count,
          confidence: inference.confidence,
          source: 'live_video',
          provider: inference.provider,
          modelVersion: inference.modelVersion,
          calibrationVersion: inference.calibrationVersion,
          evidence: { ...inference.evidence, warnings: inference.warnings },
        },
        actorOf(req),
      );
      const result = parsed.data.recompute === false ? undefined : service.recompute(actorOf(req), 'observation.stream');
      res.status(201).json({
        observation,
        inference,
        stream: { id: stream.id, label: stream.label, region_id: stream.regionId },
        state: (result?.snapshot ?? service.getStatus().state).state,
        plan_id: result?.plan?.plan_id,
        validation_valid: result?.validation?.valid,
      });
    } catch (error) {
      if (error instanceof ProviderUnavailableError) {
        service.setInferenceHealth(false, error.message);
        fail(res, 503, 'PROVIDER_UNAVAILABLE', error.message, error.checks);
        return;
      }
      fail(res, 500, 'STREAM_INFERENCE_FAILED', sanitizeStreamText((error as Error).message));
    }
  });

  /**
   * 清空观测历史。
   *
   * 演示注入必须先从「无观测」开始：ObservationStore 保留历史，历史上不同 provider
   * 的人数差超过相对阈值时会被判为 conflicting_observations，整机进入 DEGRADED。
   * 该接口只清空观测库并重算，不修改场景、约束、事件或已发布方案。
   */
  router.post('/observations/reset', ...writeGuard, (req, res) => {
    const service = getSafetyService();
    service.getObservationStore().reset();
    const result = service.recompute(actorOf(req), 'observation.reset');
    res.json({
      reset: true,
      observation_version: service.getObservationStore().getVersion(),
      state: result.snapshot.state,
      reason: '观测历史已清空；系统回到无观测状态，将进入 DEGRADED。',
    });
  });

  /**
   * 清除全部事件记录（演示复位）。
   *
   * 已确认事件会关闭其影响的出口/通道，四态判定至少进入 REROUTE（容量不足时 REJECT）。
   * 残留事件会让后续演示注入一直落在 REROUTE/REJECT，看起来像「注入没生效」。
   * 该接口清空事件库后立即重算，不修改场景、约束、观测或已发布方案；清除动作写审计。
   */
  router.post('/incidents/clear', ...writeGuard, (req, res) => {
    const service = getSafetyService();
    const actor = actorOf(req);
    const store = service.getIncidentStore();
    const before = store.list().length;
    // clear() 同时把事件库版本归零；随后 recompute 按「无事件」重建有效路网。
    store.clear();
    const activeAfter = service.getIncidentStore().confirmed().length;
    const result = service.recompute(actor, 'incident.clear');
    service.getAuditLog().record({
      actor: actor.username,
      role: actor.role,
      action: 'incident.clear',
      entity_type: 'incident',
      summary: `清除全部事件记录（${before} 条）；系统重新计算，四态为 ${result.snapshot.state}`,
      result: 'success',
      before: { incidents: before },
      after: { incidents: 0, active: activeAfter, state: result.snapshot.state },
      trace_id: result.trace?.trace_id,
    });
    res.json({
      cleared: before,
      active_after: activeAfter,
      state: result.snapshot.state,
      trace_id: result.trace?.trace_id,
      reason: '已清除全部事件记录；系统重新计算，事件不再影响路线与四态判定。',
    });
  });

  // ------------------------------------------------------------------ 事件
  router.post('/incidents/parse', ...writeGuard, (req, res) => {
    const parsed = ParseBody.safeParse(req.body);
    if (!parsed.success) {
      fail(res, 400, 'INVALID_INPUT', '需要 text 字段');
      return;
    }
    res.json({
      draft: parseIncidentText(parsed.data.text, getSafetyService().getScenario()),
      note: '该结果仅为待确认草稿，不会改变任何约束；必须经操作员确认后通过 POST /incidents 正式登记',
    });
  });

  router.post('/incidents', ...writeGuard, (req, res) => {
    const parsed = IncidentBody.safeParse(req.body);
    if (!parsed.success) {
      fail(res, 400, 'INVALID_INPUT', '事件参数不符合契约', parsed.error.issues.map(issue => issue.path.join('.')));
      return;
    }
    const service = getSafetyService();
    const actor = actorOf(req);
    try {
      const incident = service.createIncident({
        type: parsed.data.type,
        description: parsed.data.description,
        severity: parsed.data.severity,
        affected: parsed.data.affected,
        source: parsed.data.source,
        rawText: parsed.data.raw_text,
        actor: actor.username,
      });
      let confirmed;
      if (parsed.data.confirm_immediately) {
        confirmed = service.confirmIncident(incident.id, actor);
      }
      const result =
        parsed.data.recompute === false || (!confirmed && !parsed.data.recompute)
          ? undefined
          : service.recompute(actor, 'incident.create');
      res.status(201).json({
        incident: confirmed ?? incident,
        state: (result?.snapshot ?? service.getStatus().state).state,
        plan_id: result?.plan?.plan_id,
        validation_valid: result?.validation?.valid,
      });
    } catch (error) {
      fail(res, 400, 'INCIDENT_REJECTED', (error as Error).message);
    }
  });

  router.post('/incidents/:id/confirm', ...writeGuard, (req, res) => {
    const service = getSafetyService();
    const actor = actorOf(req);
    try {
      const incident = service.confirmIncident(String(req.params.id), actor);
      const result = service.recompute(actor, 'incident.confirm');
      res.json({
        incident,
        trace_id: result.trace.trace_id,
        state: result.snapshot.state,
        plan_id: result.plan?.plan_id,
        validation: result.validation,
      });
    } catch (error) {
      if (error instanceof IncidentTransitionError) {
        fail(res, 409, 'INVALID_TRANSITION', error.message);
        return;
      }
      fail(res, 400, 'INCIDENT_REJECTED', (error as Error).message);
    }
  });

  router.post('/incidents/:id/resolve', ...writeGuard, (req, res) => {
    const parsed = ResolveBody.safeParse(req.body ?? {});
    if (!parsed.success) {
      fail(res, 400, 'INVALID_INPUT', '参数不符合契约');
      return;
    }
    const service = getSafetyService();
    const actor = actorOf(req);
    try {
      const incident = service.resolveIncident(String(req.params.id), actor, parsed.data.note);
      const result = parsed.data.recompute === false ? undefined : service.recompute(actor, 'incident.resolve');
      res.json({
        incident,
        state: (result?.snapshot ?? service.getStatus().state).state,
        // 明确：解除事件不会恢复旧方案，必须重新规划
        note: '事件解除后旧方案已失效，系统已重新规划并重新校验',
        plan_id: result?.plan?.plan_id,
        validation: result?.validation ?? null,
      });
    } catch (error) {
      if (error instanceof IncidentTransitionError) {
        fail(res, 409, 'INVALID_TRANSITION', error.message);
        return;
      }
      fail(res, 400, 'INCIDENT_REJECTED', (error as Error).message);
    }
  });

  router.post('/incidents/:id/dismiss', ...writeGuard, (req, res) => {
    const parsed = ResolveBody.safeParse(req.body ?? {});
    if (!parsed.success) {
      fail(res, 400, 'INVALID_INPUT', '参数不符合契约');
      return;
    }
    try {
      const incident = getSafetyService().dismissIncident(String(req.params.id), actorOf(req), parsed.data.note);
      res.json({ incident, state: getSafetyService().getStatus().state.state });
    } catch (error) {
      if (error instanceof IncidentTransitionError) {
        fail(res, 409, 'INVALID_TRANSITION', error.message);
        return;
      }
      fail(res, 400, 'INCIDENT_REJECTED', (error as Error).message);
    }
  });

  // ------------------------------------------------------------------ 规划
  router.post('/plan/recompute', ...writeGuard, (req, res) => {
    const parsed = RecomputeBody.safeParse(req.body ?? {});
    const trigger = parsed.success && parsed.data.trigger ? parsed.data.trigger : 'manual';
    const result = getSafetyService().recompute(actorOf(req), trigger);
    res.json({
      trace_id: result.trace.trace_id,
      state: result.snapshot.state,
      reasons: result.snapshot.reasons,
      plan: result.plan ?? null,
      validation: result.validation ?? null,
      exclusions: result.exclusions,
    });
  });

  router.post('/plan/validate', ...writeGuard, (req, res) => {
    const parsed = EvacuationPlanSchema.safeParse(req.body?.plan ?? req.body);
    if (!parsed.success) {
      fail(res, 400, 'INVALID_INPUT', '候选方案不符合 EvacuationPlan 契约', parsed.error.issues.map(issue => issue.path.join('.')));
      return;
    }
    const validation = getSafetyService().validateCandidate(parsed.data, actorOf(req));
    res.json({ validation, publishable: validation.valid });
  });

  router.post('/plan/simulate', (req, res) => {
    const parsed = PlanSimulateBody.safeParse(req.body ?? {});
    if (!parsed.success) {
      fail(res, 400, 'INVALID_INPUT', '请求体不合法', parsed.error.issues);
      return;
    }

    const started = Date.now();
    try {
      const base = getSafetyService();
      const patched = structuredClone(base.getScenario());
      const exclusions: Array<{
        kind: 'exit' | 'region';
        id: string;
        reason: 'not_found' | 'disabled_by_simulation' | 'opened_by_simulation' | 'closed_by_simulation';
      }> = [];
      const updatedAt = new Date().toISOString();

      for (const id of parsed.data.disabled_exits) {
        const exit = patched.exits.find(item => item.id === id);
        if (!exit) {
          exclusions.push({ kind: 'exit', id, reason: 'not_found' });
          continue;
        }
        exit.status = 'closed';
        exit.status_source = 'simulation';
        exit.updated_at = updatedAt;
        exclusions.push({ kind: 'exit', id, reason: 'disabled_by_simulation' });
      }

      for (const id of parsed.data.opened_exits) {
        // 同一请求中同时关闭与开放的 ID 视为自相矛盾：保留关闭语义，避免静默放宽安全约束。
        if (parsed.data.disabled_exits.includes(id)) continue;
        const exit = patched.exits.find(item => item.id === id);
        if (!exit) {
          exclusions.push({ kind: 'exit', id, reason: 'not_found' });
          continue;
        }
        exit.status = 'open';
        exit.status_source = 'simulation';
        exit.updated_at = updatedAt;
        exclusions.push({ kind: 'exit', id, reason: 'opened_by_simulation' });
      }

      for (const id of parsed.data.closed_regions) {
        const region = patched.regions.find(item => item.id === id);
        if (!region) {
          exclusions.push({ kind: 'region', id, reason: 'not_found' });
          continue;
        }
        region.enabled = false;
        exclusions.push({ kind: 'region', id, reason: 'closed_by_simulation' });
      }

      // 推演时限参与求解：覆盖克隆场景的规划时限（不修改进程内真实场景）。
      if (parsed.data.horizon_minutes !== undefined) {
        patched.config.horizon_minutes = parsed.data.horizon_minutes;
      }

      // 建议措施「单向管制」：在只读推演中按倍率折算通道容量。
      // 该倍率是未标定启发式，只用于情景对比，不代表真实场馆测量值。
      if (parsed.data.corridor_capacity_multiplier !== undefined) {
        const multiplier = parsed.data.corridor_capacity_multiplier;
        for (const corridor of patched.corridors) {
          if (corridor.capacity_per_min === null) continue;
          corridor.capacity_per_min = Math.round(corridor.capacity_per_min * multiplier);
        }
      }

      // 若提供了预计人数，则按各区域 holding_capacity_persons 比例分摊为合成观测，
      // 使推演以该人数作为需求（只读推演，不写回真实观测，也不会污染当前运行状态）。
      // 使用最大余数法保证分摊后的人数合计精确等于 estimated_persons。
      let observationStore = base.getObservationStore();
      if (parsed.data.estimated_persons !== undefined) {
        const enabled = patched.regions.filter(region => region.enabled);
        const totalCapacity = enabled.reduce((sum, region) => sum + region.holding_capacity_persons, 0);
        observationStore = new ObservationStore();
        const estimateAt = new Date();
        if (totalCapacity > 0 && enabled.length > 0) {
          const total = parsed.data.estimated_persons;
          const shares = enabled.map(region => ({
            region,
            exact: total * region.holding_capacity_persons / totalCapacity,
          }));
          const counts = shares.map(item => Math.floor(item.exact));
          const assigned = counts.reduce((sum, value) => sum + value, 0);
          const order = shares
            .map((item, index) => ({ index, fraction: item.exact - counts[index] }))
            .sort((a, b) => b.fraction - a.fraction || a.index - b.index);
          for (let index = 0; index < total - assigned; index += 1) {
            counts[order[index % order.length].index] += 1;
          }
          shares.forEach((item, index) => {
            observationStore.ingest(buildObservation({
              region: item.region,
              count: counts[index],
              confidence: 0.9,
              source: 'simulation',
              provider: 'plan-simulate',
              modelVersion: 'estimated-persons/1.1.0',
              observedAt: estimateAt,
              receivedAt: estimateAt,
            }));
          });
        }
      }

      const temp = new SafetyDecisionService({
        scenario: patched,
        observationStore,
        incidentStore: base.getIncidentStore(),
        now: () => new Date(),
      });
      const result = temp.recompute(actorOf(req), 'plan:simulate');
      const stamp = new Date().toISOString().replace(/[-:.TZ]/g, '').slice(0, 15);

      res.json({
        simulation_id: `sim-${stamp}-${Math.random().toString(16).slice(2, 6)}`,
        scenario_name: parsed.data.scenario_name ?? '未命名情景',
        applied: {
          disabled_exits: parsed.data.disabled_exits,
          opened_exits: parsed.data.opened_exits,
          closed_regions: parsed.data.closed_regions,
          horizon_minutes: parsed.data.horizon_minutes ?? null,
          estimated_persons: parsed.data.estimated_persons ?? null,
          corridor_capacity_multiplier: parsed.data.corridor_capacity_multiplier ?? null,
        },
        state: result.snapshot,
        plan: result.plan ?? null,
        validation: result.validation ?? null,
        exclusions,
        solve_ms: Date.now() - started,
      });
    } catch (error) {
      fail(res, 500, 'SIMULATION_FAILED', '情景推演失败', (error as Error).message);
    }
  });

  // ------------------------------------------------------------------ 演示 / 运维
  router.post('/demo/:id/run', ...writeGuard, async (req, res) => {
    try {
      const result = await getSafetyService().runDemo(String(req.params.id), actorOf(req));
      res.json({
        demo_id: result.demo_id,
        expected_state: result.expected_state,
        actual_state: result.status.state.state,
        matched: result.status.state.state === result.expected_state,
        steps: result.steps,
        status: result.status,
      });
    } catch (error) {
      fail(res, 400, 'DEMO_FAILED', (error as Error).message);
    }
  });

  router.post('/reset', ...writeGuard, (req, res) => {
    getSafetyService().reset(actorOf(req));
    res.json({ status: 'ok', state: getSafetyService().getStatus().state.state });
  });

  const ReloadBody = z.object({ file: z.string().min(1).optional() });
  router.post('/admin/reload-scenario', ...writeGuard, (req, res) => {
    const parsed = ReloadBody.safeParse(req.body ?? {});
    if (!parsed.success) {
      fail(res, 400, 'INVALID_BODY', '场景文件名格式不正确', parsed.error.flatten());
      return;
    }
    if (parsed.data.file) process.env.SAFETY_SCENARIO_FILE = parsed.data.file;
    try {
      resetSafetyServiceForTests();
      // MVP 服务持有自己的场景/人员/预测实例，必须一起重载，避免 /safety 与 /mvp 场景分叉。
      resetMvpServiceForTests();
      const status = getSafetyService().getStatus();
      res.json({
        status: 'reloaded',
        scenario_id: status.scenario.id,
        scenario_version: status.scenario.version,
        active_file: getScenarioFileName(),
        state: status.state.state,
      });
    } catch (error) {
      fail(res, 400, 'SCENARIO_RELOAD_FAILED', '场景重载失败，已保持原场景不变', (error as Error).message);
      // 重新加载原场景，避免服务处于不可用状态
      process.env.SAFETY_SCENARIO_FILE = '';
      resetSafetyServiceForTests();
      resetMvpServiceForTests();
    }
  });

  return router;
}

export const safetyRouter = createSafetyRouter();
