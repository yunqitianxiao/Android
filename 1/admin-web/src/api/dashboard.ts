/** 仪表盘（5.9：GET /admin/dashboard 学生数、账号数、AI 状态、画像数、创作与互评进度） */
import { http } from '@/api/request'
import { getClassAnalytics } from '@/api/portraits'

export interface DashboardData {
  student_count: number
  admin_count: number
  ai_status: 'inactive' | 'active' | 'error'
  portrait_count: number
  /** submitted 为 null 表示后端未给出提交比例 */
  creation: { total: number; submitted: number | null }
  review: { total: number; completed: number }
  /** 班级画像均分（用于图表） */
  class_dimension_avg?: Array<{ class_name: string; dimensions: Record<string, number | null> }>
  /** 最近动态 */
  recent?: Array<{ time: string; type: string; text: string }>
}

export const getDashboard = async (): Promise<DashboardData> => {
  const [d, analytics] = await Promise.all([
    http.get<Record<string, any>>('/admin/dashboard'),
    getClassAnalytics(),
  ])
  const cp = d.creation_progress ?? {}
  const rp = d.review_progress ?? {}
  const pct: number | null = typeof cp.submitted_percent === 'number' ? cp.submitted_percent : null
  return {
    student_count: d.students ?? 0,
    admin_count: d.accounts ?? 0,
    ai_status: d.ai_status ?? 'inactive',
    portrait_count: d.portraits ?? 0,
    creation: {
      total: cp.total ?? 0,
      submitted: pct === null ? null : Math.round(((cp.total ?? 0) * pct) / 100),
    },
    review: { total: rp.total ?? 0, completed: rp.published ?? 0 },
    class_dimension_avg: analytics.map((c) => ({
      class_name: c.class_name,
      dimensions: c.dimension_avg,
    })),
    recent: (d.recent_activities ?? []).map((r: Record<string, any>) => ({
      time: r.time ?? r.created_at ?? '',
      type: r.type ?? '',
      text: r.text ?? r.content ?? '',
    })),
  }
}
