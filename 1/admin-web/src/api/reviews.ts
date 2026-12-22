/** 作品互评管理（5.9：POST /admin/reviews、GET /{id}/statistics、POST /{id}/publish） */
import { http } from '@/api/request'
import { bit, creationTitleMap } from '@/api/adapt'
import type { PageData, PageQuery, ReviewDimension } from '@/utils/constants'

export interface ReviewTask {
  id: number
  creation_task_id: number
  creation_title?: string
  course_id: number
  /** random / class / manual */
  assign_mode: 'random' | 'class' | 'manual'
  review_count: number
  anonymous: 0 | 1
  comment_min_length: number
  score_range: [number, number]
  dimensions: ReviewDimension[]
  deadline: string
  /** 0 / 1 未发布 / 已发布 */
  published: 0 | 1
  created_at: string
}

export interface ReviewRuleForm {
  creation_task_id: number
  title: string
  assign_mode: 'random' | 'class' | 'manual'
  review_count: number
  anonymous: boolean
  comment_min_length: number
  score_range: [number, number]
  dimensions: ReviewDimension[]
  deadline: string
}

export interface ReviewStatistics {
  assignment_total: number
  completed: number
  pending: number
  completion_rate: number
  /** 维度均分 */
  dimension_avg: Record<string, number | null>
  weighted_avg: number | null
  /** 被退回（学生标记不当评语）数 */
  rejected: number
}

export interface ReviewScoreDetail {
  id: number
  work_id: number
  work_title: string
  /** 匿名模式下作者字段由服务端裁剪 */
  author_name?: string | null
  reviewer_name?: string | null
  scores: Record<string, number>
  comment: string
  weighted_avg: number
  status: 'pending' | 'completed' | 'rejected'
  created_at: string
}

export interface ReviewAppeal {
  id: number
  score_id: number
  work_title: string
  student_name: string
  reason: string
  status: 'none' | 'pending' | 'resolved'
  created_at: string
  resolved_comment?: string | null
}

export const getReviewTasks = async (params?: PageQuery): Promise<PageData<ReviewTask>> => {
  const [d, titles] = await Promise.all([
    http.get<{ total: number; items: Array<Record<string, any>> }>('/admin/reviews', params),
    creationTitleMap(),
  ])
  return {
    total: d.total ?? 0,
    items: (d.items ?? []).map((r) => ({
      id: r.id,
      creation_task_id: r.creation_task_id,
      creation_title: titles.get(r.creation_task_id) ?? '—',
      course_id: r.course_id ?? 0,
      assign_mode: (r.assign_mode ?? 'random') as ReviewTask['assign_mode'],
      review_count: r.review_count ?? 0,
      anonymous: bit(r.anonymous),
      comment_min_length: r.comment_min_length ?? 0,
      score_range: (r.score_range ?? [1, 5]) as [number, number],
      dimensions: (r.dimensions ?? []) as ReviewTask['dimensions'],
      deadline: r.deadline || r.end_at || '',
      published: bit(r.published),
      created_at: r.created_at ?? '',
    })),
  }
}

/** 创建互评规则；作品数量不足返回 40005 */
export const createReviewTask = (data: ReviewRuleForm) =>
  http.post<{ review_task_id: number }>('/admin/reviews', {
    creation_task_id: data.creation_task_id,
    title: data.title,
    anonymous: data.anonymous,
    assign_mode: data.assign_mode,
    reviews_per_student: data.review_count,
    dimensions: data.dimensions,
    comment_min_length: data.comment_min_length,
    end_at: data.deadline,
  })

export const getReviewStatistics = (id: number) =>
  http.get<ReviewStatistics>(`/admin/reviews/${id}/statistics`)

export const getReviewScores = (id: number, params?: PageQuery) =>
  http.get<PageData<ReviewScoreDetail>>(`/admin/reviews/${id}/scores`, params)

/** 发布互评结果（published=1 后学生可见汇总） */
export const publishReviewTask = (id: number) =>
  http.post<null>(`/admin/reviews/${id}/publish`)

/** 申诉列表 */
export const getReviewAppeals = (reviewTaskId: number) =>
  http.get<ReviewAppeal[]>(`/admin/reviews/${reviewTaskId}/appeals`)

/** 仲裁申诉 */
export const resolveAppeal = (
  appealId: number,
  data: { result: 'uphold' | 'dismiss'; comment: string },
) => http.post<null>(`/admin/reviews/appeals/${appealId}/resolve`, data)
