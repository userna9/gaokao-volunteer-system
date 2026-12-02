export interface Meta {
  key: string
  label: string
  province: string
  source: string
  mode: string
  colleges: number
  groups: number
  admissions: number
  years: number[]
  rank_coverage: number
  metric: 'rank' | 'score'
  available: boolean
  issue?: string
  quality_note?: string
  max_score: number
}

export interface Item {
  index: number
  tier: '冲' | '稳' | '保'
  group_id: string
  college: string
  group_name: string
  province: string
  city: string
  level: string
  prob: number
  low: number
  high: number
  sample: number
  years: number[]
  min_ranks: number[]
  min_scores: number[]
  reference_year?: number
  reference_score?: number
  reference_rank?: number
  category?: string
  evidence_note?: string
}

export interface Risk {
  kind: string
  severity: '高' | '中' | '低'
  message: string
}

export interface Scheme {
  name: string
  items: Item[]
  tiers: Record<string, number>
  risks: Risk[]
}

export interface Trend {
  years: number[]
  series: { name: string; data: (number | null)[] }[]
}

export interface Prob {
  note?: string
  points: [number, number][]
  mark?: [number, number] | null
  metric?: 'rank' | 'score'
  group_id?: string
  name?: string
}

export interface Similar {
  group_id: string
  college: string
  group_name: string
  subject_req: string
  similarity: number
}

export interface Plan {
  matching: {
    basis: 'rank' | 'score'
    year: number
    category: string
    rank_origin: string
    official_rank?: { low: number; high: number; source_url: string } | null
    warnings: string[]
  }
  data_notice: string
  filtered_details: { group_id: string; college: string; group_name: string; reason: string }[]
  meta: Meta
  dataset: string
  mode: 'rank' | 'score'
  candidate: {
    rank: number
    score: number
    subjects: string[]
    batch: string
    physical: string
    province: string
  }
  eligible: number
  filtered: number
  schemes: Scheme[]
  charts: { trend?: Trend; probability?: Prob }
  similar?: Similar[]
}

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, init)
  if (!res.ok) {
    let msg = res.statusText
    const raw = await res.text()
    try {
      const body = JSON.parse(raw)
      const detail = body.detail || body.message
      msg = Array.isArray(detail) ? detail.map((e: { msg?: string }) => e.msg || '输入不正确').join('；') : detail || msg
    } catch {
      msg = raw.slice(0, 300) || msg
    }
    throw new Error(msg)
  }
  return res.json() as Promise<T>
}

export const fetchDatasets = () => req<{ items: Meta[]; default_key: string }>('/api/datasets')

export const fetchMeta = (key: string) =>
  req<Meta>('/api/meta?dataset=' + encodeURIComponent(key))

export const fetchPlan = (body: unknown) =>
  req<Plan>('/api/plan', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body)
  })

export const fetchSimilar = (gid: string, dataset: string) =>
  req<{ items: Similar[] }>(
    `/api/similar/${encodeURIComponent(gid)}?dataset=${encodeURIComponent(dataset)}`)

export const fetchProbability = (
  gid: string, dataset: string, rank: number, score: number, basis?: string, year?: number
) =>
  req<Prob>(
    `/api/probability/${encodeURIComponent(gid)}?dataset=${encodeURIComponent(dataset)}&rank=${rank}&score=${score}${basis ? '&basis=' + basis : ''}${year ? '&exam_year=' + year : ''}`)

export type DataKind = 'plans' | 'admissions' | 'institutions' | 'majors' | 'score-rank' | 'offerings'
export interface DataScope { province: string; year: number; category: string; rows: number }
export interface DataOptions {
  provinces: string[]
  scopes: { plans: DataScope[]; admissions: DataScope[]; score_rank: DataScope[]; offerings: { institution_name: string; year: number; rows: number }[] }
  note: string
}
export interface DataResult {
  items: Record<string, unknown>[]
  total?: number
  note?: string
  source?: string
  coverage?: string
}
export interface DataStatus {
  undergraduate_institutions: number
  official_plan_rows: number
  professional_admission_rows: number
  official_segment_rows: number
}
export const fetchDataOptions = () => req<DataOptions>('/api/data/options')
export const fetchDataStatus = () => req<DataStatus>('/api/data/status')
export function fetchData(kind: DataKind, params: Record<string, string | number>, signal?: AbortSignal) {
  const query = new URLSearchParams(Object.entries(params).map(([k, v]) => [k, String(v)]))
  return req<DataResult>(`/api/data/${kind}?${query}`, { signal })
}
