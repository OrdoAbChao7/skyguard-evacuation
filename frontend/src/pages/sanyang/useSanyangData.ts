/**
 * 三阳广场数据加载 hook（只读）。
 *
 * 5 个只读接口用 Promise.allSettled 并行加载：单个接口失败只影响对应区块，
 * 其余区块照常展示。任一块缺失时保留 null，由组件显示
 * `数据未提供（GET /api/v1/sanyang/xxx 返回 <status>）`，不得填假数据。
 */
import { useCallback, useEffect, useRef, useState } from 'react';
import sanyangApi, {
  type SanyangBatch,
  type SanyangBatchPage,
  type SanyangCameraResponse,
  type SanyangFeatureCollection,
  type SanyangGateResponse,
  type SanyangSummary,
} from '../../services/sanyangApi';

export type SanyangDataKey = 'summary' | 'cameras' | 'gates' | 'map' | 'batches';

export interface SanyangData {
  summary: SanyangSummary | null;
  cameras: SanyangCameraResponse | null;
  gates: SanyangGateResponse | null;
  map: SanyangFeatureCollection | null;
  batches: SanyangBatch[];
  batchTotal: number;
  loading: boolean;
  errors: Partial<Record<SanyangDataKey, string>>;
  reload: () => void;
}

const ENDPOINTS: Record<SanyangDataKey, string> = {
  summary: 'summary',
  cameras: 'cameras',
  gates: 'gates',
  map: 'map',
  batches: 'batches?limit=60',
};

function errorText(key: SanyangDataKey, reason: unknown): string {
  const value = reason as { response?: { status?: number }; message?: string };
  const endpoint = ENDPOINTS[key];
  if (typeof value.response?.status === 'number') {
    return `数据未提供（GET /api/v1/sanyang/${endpoint} 返回 ${value.response.status}）`;
  }
  return `数据未提供（GET /api/v1/sanyang/${endpoint} 请求失败：${value.message ?? '未知错误'}）`;
}

export function useSanyangData(): SanyangData {
  const [summary, setSummary] = useState<SanyangSummary | null>(null);
  const [cameras, setCameras] = useState<SanyangCameraResponse | null>(null);
  const [gates, setGates] = useState<SanyangGateResponse | null>(null);
  const [map, setMap] = useState<SanyangFeatureCollection | null>(null);
  const [batches, setBatches] = useState<SanyangBatch[]>([]);
  const [batchTotal, setBatchTotal] = useState(0);
  const [errors, setErrors] = useState<Partial<Record<SanyangDataKey, string>>>({});
  const [loading, setLoading] = useState(true);
  const mounted = useRef(true);

  const load = useCallback(async () => {
    setLoading(true);
    const [summaryResult, camerasResult, gatesResult, mapResult, batchesResult] = await Promise.allSettled([
      sanyangApi.summary(),
      sanyangApi.cameras(),
      sanyangApi.gates(),
      sanyangApi.map(),
      sanyangApi.batches(60),
    ]);
    if (!mounted.current) return;

    const nextErrors: Partial<Record<SanyangDataKey, string>> = {};
    if (summaryResult.status === 'fulfilled') setSummary(summaryResult.value);
    else { setSummary(null); nextErrors.summary = errorText('summary', summaryResult.reason); }

    if (camerasResult.status === 'fulfilled') setCameras(camerasResult.value);
    else { setCameras(null); nextErrors.cameras = errorText('cameras', camerasResult.reason); }

    if (gatesResult.status === 'fulfilled') setGates(gatesResult.value);
    else { setGates(null); nextErrors.gates = errorText('gates', gatesResult.reason); }

    if (mapResult.status === 'fulfilled') setMap(mapResult.value);
    else { setMap(null); nextErrors.map = errorText('map', mapResult.reason); }

    if (batchesResult.status === 'fulfilled') {
      const page: SanyangBatchPage = batchesResult.value;
      setBatches(Array.isArray(page.batches) ? page.batches : []);
      setBatchTotal(typeof page.total === 'number' ? page.total : 0);
    } else {
      setBatches([]);
      setBatchTotal(0);
      nextErrors.batches = errorText('batches', batchesResult.reason);
    }

    setErrors(nextErrors);
    setLoading(false);
  }, []);

  useEffect(() => {
    mounted.current = true;
    void load();
    return () => { mounted.current = false; };
  }, [load]);

  return {
    summary,
    cameras,
    gates,
    map,
    batches,
    batchTotal,
    loading,
    errors,
    reload: () => { void load(); },
  };
}
