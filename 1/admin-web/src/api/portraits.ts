/** 学生画像与班级统计（5.9：/admin/portraits、/admin/analytics/class） */
import { http } from '@/api/request'
import type { PageData, PageQuery } from '@/utils/constants'

export interface PortraitDimension {
  key: string
  score: number | null
  status: 'evaluated' | 'provisional' | 'insufficient_evidence' | 'pending'
  performance?: string
  evidence_summary?: string
  strengths?: string
  improvements?: string
  suggestion?: string
  confidence?: number
}

export interface StudentPortrait {
  /** 用户表主键，详情/修正接口使用；student_id 是学号 */
  user_id: number
  student_id: string
  name: string
  class_name: string
  status: 'sufficient' | 'provisional' | 'insufficient'
  updated_at: string
  evidence_count: number
  dimensions: PortraitDimension[]
  history?: Array<{ time: string; text: string }>
}

export interface PortraitQuery extends PageQuery {
  keyword?: string
  class_name?: string
  status?: string
}

export interface ClassAnalytics {
  class_name: string
  student_count: number
  portrait_count: number
  /** 五维班级均分；score=null 表示数据不足，严禁当 0 处理 */
  dimension_avg: Record<string, number | null>
}

export const getPortraits = async (params: PortraitQuery): Promise<PageData<StudentPortrait>> => {
  const d = await http.get<{ total: number; items: Array<Record<string, any>> }>('/admin/portraits', params)
  return {
    total: d.total ?? 0,
    items: (d.items ?? []).map((p) => ({
      user_id: p.user_id,
      student_id: p.student_id,
      name: p.name,
      class_name: p.class_name,
      status: (p.overall_status ?? 'insufficient') as StudentPortrait['status'],
      updated_at: p.updated_at ?? '',
      evidence_count: p.evidence_count ?? 0,
      dimensions: [],
    })),
  }
}

/** 画像详情：后端 dimensions 是 {维度key: {...}}，这里转成数组并补齐列表字段 */
export const getPortraitDetail = async (
  userId: number,
  base?: Pick<StudentPortrait, 'student_id' | 'name' | 'class_name'>,
): Promise<StudentPortrait> => {
  const d = await http.get<Record<string, any>>(`/admin/portraits/${userId}`)
  const dims = (d.dimensions ?? {}) as Record<string, Record<string, any>>
  return {
    user_id: d.user_id ?? userId,
    student_id: base?.student_id ?? '',
    name: base?.name ?? '',
    class_name: base?.class_name ?? '',
    status: (d.overall_status ?? 'insufficient') as StudentPortrait['status'],
    updated_at: d.updated_at ?? '',
    evidence_count: d.evidence_count ?? 0,
    dimensions: Object.entries(dims).map(([key, item]) => ({
      key,
      score: item.score ?? null,
      status: (item.status ?? 'insufficient_evidence') as PortraitDimension['status'],
      performance: item.performance,
      evidence_summary: item.evidence_summary,
      strengths: item.strengths,
      improvements: item.improvements,
      suggestion: item.suggestion,
      confidence: item.confidence,
    })),
  }
}

/** 画像人工修正（追加教师修正记录，生成新版本） */
export const revisePortrait = (
  userId: number,
  data: { dimension_key: string; score: number; note: string },
) =>
  http.put<null>(`/admin/portraits/${userId}/correction`, {
    dimensions: { [data.dimension_key]: { score: data.score } },
    change_note: data.note,
    client_token: crypto.randomUUID(),
  })

/** 班级画像统计 */
export const getClassAnalytics = async (params?: { course_id?: number }): Promise<ClassAnalytics[]> => {
  const d = await http.get<{ items?: ClassAnalytics[] }>('/admin/analytics/class', params)
  return d.items ?? []
}
