/** 课程 / 章节 / 课程资料（5.9：/admin/courses、POST /admin/materials/upload） */
import { http } from '@/api/request'
import type { PageData, PageQuery } from '@/utils/constants'

export interface Course {
  id: number
  name: string
  code: string
  semester: string
  teacher_name: string
  major?: string
  student_count?: number | string
  status: number
}

export interface Chapter {
  id: number
  course_id: number
  title: string
  sort_order: number
}

export interface CourseMaterial {
  id: number
  course_id: number
  chapter_id: number | null
  title: string
  file_name: string
  file_id: number
  file_size: number
  visible_range: string
  created_at: string
}

export interface MaterialQuery extends PageQuery {
  course_id?: number
  chapter_id?: number
  keyword?: string
}

export const getCourses = async (params?: PageQuery): Promise<PageData<Course>> => {
  const d = await http.get<{ total: number; items: Array<Record<string, any>> }>('/admin/courses', params)
  return {
    total: d.total ?? 0,
    items: (d.items ?? []).map((c) => ({
      id: c.id,
      name: c.course_name ?? '—',
      code: c.course_code ?? '',
      semester: '—',
      teacher_name: '—',
      student_count: '—',
      status: c.status,
    })),
  }
}

/** 表单字段 → 后端合同字段；后端没有学期/授课教师列，由教师账号本身确定 */
export const createCourse = (data: { name: string; code: string; semester?: string; teacher_name?: string; major?: string }) =>
  http.post<Course>('/admin/courses', {
    course_code: data.code,
    course_name: data.name,
    major: data.major ?? '未设置',
    status: 1,
  })

export const updateCourse = (id: number, data: Partial<Course>) => {
  const payload: Record<string, unknown> = {}
  if (data.name !== undefined) payload.course_name = data.name
  if (data.code !== undefined) payload.course_code = data.code
  if (data.major !== undefined) payload.major = data.major
  if (data.status !== undefined) payload.status = data.status
  return http.put<Course>(`/admin/courses/${id}`, payload)
}

export const deleteCourse = (id: number) => http.delete<null>(`/admin/courses/${id}`)

/** 章节 */
export const getChapters = async (courseId: number): Promise<Chapter[]> => {
  const d = await http.get<{ items: Array<Record<string, any>> }>(
    `/admin/courses/${courseId}/chapters`,
  )
  return (d.items ?? []).map((c) => ({
    id: c.id,
    course_id: c.course_id,
    title: c.title ?? '',
    sort_order: c.chapter_no ?? 0,
  }))
}

export const createChapter = (courseId: number, data: { title: string; sort_order: number }) =>
  http.post<Chapter>(`/admin/courses/${courseId}/chapters`, {
    chapter_no: data.sort_order,
    title: data.title,
  })

export const updateChapter = (chapterId: number, data: Partial<Chapter>) => {
  const payload: Record<string, unknown> = {}
  if (data.title !== undefined) payload.title = data.title
  if (data.sort_order !== undefined) payload.chapter_no = data.sort_order
  return http.put<Chapter>(`/admin/chapters/${chapterId}`, payload)
}

export const deleteChapter = (chapterId: number) =>
  http.delete<null>(`/admin/chapters/${chapterId}`)

/** 课程资料 */
export const getMaterials = (params: MaterialQuery) =>
  http.get<PageData<CourseMaterial>>('/admin/materials', params)

/** multipart 上传；visible_scope 控制可见范围 */
export const uploadMaterial = (
  file: File,
  extra: { course_id: number; chapter_id?: number; title: string; visible_scope: string },
) =>
  http.upload<CourseMaterial>('/admin/materials/upload', file, {
    biz_ref_id: extra.course_id,
    biz_ref_type: 'course_material',
  })

export const deleteMaterial = (id: number) => http.delete<null>(`/admin/materials/${id}`)

/** 资料下载（走鉴权下载，禁止静态直链） */
export const downloadMaterial = (fileId: number) =>
  http.download(`/files/${fileId}/download`)
