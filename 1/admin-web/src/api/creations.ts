/** 实训创作管理（5.9：/admin/creations，作品查看与反馈） */
import { http } from '@/api/request'
import { bit, courseNameMap, creationStatusCode } from '@/api/adapt'
import type { PageData, PageQuery } from '@/utils/constants'

export interface CreationTask {
  id: number
  course_id: number
  course_name?: string
  title: string
  requirements: string
  deadline: string
  /** 0 草稿 / 1 发布 / 2 关闭 */
  status: 0 | 1 | 2
  ai_assist_enabled: 0 | 1
  max_submit_count?: number
  work_count?: number
  submitted_count?: number
  created_at: string
}

export interface CreationWork {
  id: number
  task_id: number
  student_id: string
  name: string
  class_name: string
  title: string
  content: string
  file_id: number | null
  file_name?: string
  /** draft / submitted / returned / closed */
  status: 'draft' | 'submitted' | 'returned' | 'closed'
  submit_count: number
  submitted_at: string | null
  teacher_comment: string | null
  /** AI 参与声明 */
  ai_involved: 0 | 1
}

export interface AiAssistLog {
  id: number
  work_id: number
  assist_type: 'topic' | 'structure' | 'polish' | 'ethics_check'
  created_at: string
}

export const getCreationTasks = async (params?: PageQuery): Promise<PageData<CreationTask>> => {
  const [d, names] = await Promise.all([
    http.get<{ total: number; items: Array<Record<string, any>> }>('/admin/creations', params),
    courseNameMap(),
  ])
  return {
    total: d.total ?? 0,
    items: (d.items ?? []).map((c) => ({
      id: c.id,
      course_id: c.course_id,
      course_name: names.get(c.course_id) ?? '—',
      title: c.title,
      requirements: c.requirement ?? '',
      deadline: c.end_at ?? '',
      status: creationStatusCode(c.status),
      ai_assist_enabled: bit(c.ai_assist_enabled),
      max_submit_count: c.max_submit_count ?? 0,
      work_count: c.work_count ?? 0,
      submitted_count: c.submitted_count ?? 0,
      created_at: c.start_at ?? '',
    })),
  }
}

const taskPayload = (data: Partial<CreationTask>) => {
  const payload: Record<string, unknown> = {}
  if (data.course_id !== undefined) payload.course_id = data.course_id
  if (data.title !== undefined) payload.title = data.title
  if (data.requirements !== undefined) payload.requirement = data.requirements
  if (data.deadline !== undefined) payload.end_at = data.deadline || null
  if (data.ai_assist_enabled !== undefined) {
    payload.ai_assist_enabled = Boolean(data.ai_assist_enabled)
  }
  if (data.max_submit_count !== undefined) payload.max_submit_count = data.max_submit_count
  if (data.status !== undefined) payload.status = data.status
  return payload
}

export const createCreationTask = (data: Omit<CreationTask, 'id' | 'status' | 'course_name' | 'work_count' | 'submitted_count' | 'created_at'>) =>
  http.post<CreationTask>('/admin/creations', { ...taskPayload(data), status: 1 })

export const updateCreationTask = (id: number, data: Partial<CreationTask>) =>
  http.put<CreationTask>(`/admin/creations/${id}`, taskPayload(data))

export const deleteCreationTask = (id: number) =>
  http.delete<null>(`/admin/creations/${id}`)

/** 发布 / 关闭任务（状态机 0 → 1 → 2） */
export const setCreationTaskStatus = (id: number, status: 0 | 1 | 2) =>
  http.put<null>(`/admin/creations/${id}`, { status })

export const getCreationWorks = (taskId: number, params?: PageQuery) =>
  http.get<PageData<CreationWork>>(`/admin/creations/${taskId}/works`, params)

/** 教师反馈：通过 或 退回（退回后学生可修改重提，受提交次数上限约束） */
export const feedbackWork = (
  workId: number,
  data: { action: 'approve' | 'return'; comment: string },
) => http.post<null>(`/admin/creations/works/${workId}/feedback`, data)

/** 作品附件下载（鉴权下载） */
export const downloadWorkFile = (fileId: number) =>
  http.download(`/files/${fileId}/download`)

/** 作品 AI 辅助记录 */
export const getWorkAssistLogs = async (workId: number): Promise<AiAssistLog[]> => {
  const d = await http.get<{ items?: AiAssistLog[] }>(`/admin/creations/works/${workId}/assist-logs`)
  return d.items ?? []
}
