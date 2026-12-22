/** 授权会话查看（5.9：GET /admin/conversations，授权过滤） */
import { http } from '@/api/request'
import { studentMap } from '@/api/adapt'
import type { PageData, PageQuery } from '@/utils/constants'

export interface Conversation {
  id: number
  student_id: string
  student_name: string
  class_name: string
  course_id: number | null
  course_name?: string | null
  message_count: number
  updated_at: string
  created_at: string
}

export interface ChatMessage {
  id: number
  conversation_id: number
  /** user / assistant / system */
  role: 'user' | 'assistant' | 'system'
  content: string
  model_status?: 'success' | 'failed' | 'timeout' | null
  created_at: string
}

export interface ConversationQuery extends PageQuery {
  keyword?: string
  course_id?: number
  class_name?: string
}

export const getConversations = async (params: ConversationQuery): Promise<PageData<Conversation>> => {
  const [d, students] = await Promise.all([
    http.get<{ total: number; items: Array<Record<string, any>> }>('/admin/conversations', params),
    studentMap(),
  ])
  return {
    total: d.total ?? 0,
    items: (d.items ?? []).map((c) => {
      const s = students.get(c.user_id) ?? {}
      return {
        id: c.id,
        student_id: s.student_id ?? '—',
        student_name: s.name ?? '—',
        class_name: s.class_name ?? '—',
        course_id: null,
        course_name: null,
        message_count: c.message_count ?? 0,
        updated_at: c.last_message_at ?? '',
        created_at: c.last_message_at ?? '',
      }
    }),
  }
}

/** 会话消息明细（仅授权课程范围内可查） */
export const getConversationMessages = async (id: number): Promise<ChatMessage[]> => {
  const d = await http.get<{ items?: Array<Record<string, any>> }>(`/admin/conversations/${id}`)
  return (d.items ?? []).map((m) => ({
    id: m.message_id,
    conversation_id: id,
    role: m.role,
    content: m.content ?? '',
    model_status: m.status === 'failed'
      ? (m.error_type === 'timeout' ? 'timeout' : 'failed')
      : (m.status === 'success' ? 'success' : null),
    created_at: m.created_at ?? '',
  }))
}
