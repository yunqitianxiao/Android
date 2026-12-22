/** 测评任务与题库（5.9：/admin/assessments、/admin/questions） */
import { http } from '@/api/request'
import type { PageData, PageQuery } from '@/utils/constants'
import { courseNameMap } from '@/api/adapt'

export interface Assessment {
  id: number
  course_id: number
  course_name?: string
  title: string
  file_id: number | null
  deadline: string
  total_score: number | null
  status: 0 | 1
  submit_count?: number
  student_count?: number
  created_at: string
}

export interface AssessmentGrade {
  student_id: string
  name: string
  class_name: string
  score: number | null
  submitted_at: string | null
}

export interface Question {
  id: number
  course_id: number | null
  type: 'single' | 'multiple' | 'judge' | 'essay'
  stem: string
  options: string[]
  answer: string
  score: number
  difficulty?: 1 | 2 | 3
}

export interface QuestionQuery extends PageQuery {
  course_id?: number
  type?: string
  keyword?: string
}

/** 测评任务 */
export const getAssessments = async (params?: PageQuery): Promise<PageData<Assessment>> => {
  const [d, names] = await Promise.all([
    http.get<{ total: number; items: Array<Record<string, any>> }>('/admin/assessments', params),
    courseNameMap(),
  ])
  return {
    total: d.total ?? 0,
    items: (d.items ?? []).map((a) => ({
      id: a.id,
      course_id: a.course_id,
      course_name: names.get(a.course_id) ?? '—',
      title: a.title,
      file_id: a.file_id ?? null,
      deadline: a.end_at ?? '',
      total_score: null,
      status: (a.status === 1 ? 1 : 0) as 0 | 1,
      created_at: a.start_at ?? '',
    })),
  }
}

export const createAssessment = async (
  data: { course_id: number; title: string; deadline: string; total_score: number; file?: File },
): Promise<{ assessment_id: number }> => {
  const payload: Record<string, unknown> = {
    course_id: data.course_id,
    title: data.title,
    end_at: data.deadline || null,
    status: 1,
  }
  if (data.file) {
    const uploaded = await http.upload<{ file_id: number }>('/admin/assessments/upload', data.file, {
      biz_ref_id: data.course_id,
    })
    payload.file_id = uploaded.file_id
  }
  return http.post<{ assessment_id: number }>('/admin/assessments', payload)
}

export const deleteAssessment = (id: number) => http.delete<null>(`/admin/assessments/${id}`)

export const getAssessmentGrades = (id: number) =>
  http.get<AssessmentGrade[]>(`/admin/assessments/${id}/grades`)

/** 题库 */
export const getQuestions = async (params: QuestionQuery): Promise<PageData<Question>> => {
  const d = await http.get<{ total: number; items: Array<Record<string, any>> }>('/admin/questions', params)
  return {
    total: d.total ?? 0,
    items: (d.items ?? []).map((q) => ({
      id: q.id,
      course_id: q.course_id,
      type: q.question_type ?? 'essay',
      stem: q.stem ?? '',
      options: (q.options ?? []).map((o: any) => (typeof o === 'string' ? o : o.text ?? '')),
      answer: q.answer ?? '',
      score: q.default_score ?? 0,
      difficulty: undefined,
    })),
  }
}

const questionPayload = (data: Partial<Question>) => {
  const payload: Record<string, unknown> = {}
  if (data.course_id !== undefined && data.course_id !== null) payload.course_id = data.course_id
  if (data.type !== undefined) payload.question_type = data.type
  if (data.stem !== undefined) payload.stem = data.stem
  if (data.score !== undefined) payload.default_score = data.score
  if (data.answer !== undefined) payload.answer = data.answer
  if (data.options !== undefined) {
    payload.options = data.options.map((text, index) => ({
      key: String.fromCharCode(65 + index),
      text,
    }))
  }
  return payload
}

export const createQuestion = (data: Omit<Question, 'id'>) =>
  http.post<Question>('/admin/questions', questionPayload(data))

export const updateQuestion = (id: number, data: Partial<Question>) =>
  http.put<Question>(`/admin/questions/${id}`, questionPayload(data))

export const deleteQuestion = (id: number) => http.delete<null>(`/admin/questions/${id}`)

/** 题目批量导入 */
export const importQuestions = (file: File) =>
  http.upload<{ ok_count: number; failed: Array<{ row: number; reason: string }> }>(
    '/admin/questions/import',
    file,
  )
