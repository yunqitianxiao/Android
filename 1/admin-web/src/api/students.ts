/** 学生账号管理（5.9：/admin/students 系列，含批量导入 / 重置密码） */
import { http } from '@/api/request'
import type { PageData, PageQuery } from '@/utils/constants'

export interface Student {
  id: number
  student_id: string
  name: string
  major: string
  class_name: string
  status: 0 | 1
  password_changed: 0 | 1
  created_at: string
}

export interface StudentImportResult {
  ok_count: number
  failed: Array<{ row: number; reason: string }>
  /** 账号分配清单下载地址 */
  export_url: string
}

export interface StudentQuery extends PageQuery {
  keyword?: string
  class_name?: string
  status?: number
}

export const getStudents = async (params: StudentQuery): Promise<PageData<Student>> => {
  const d = await http.get<{ total: number; items: Array<Record<string, any>> }>('/admin/students', params)
  return {
    total: d.total ?? 0,
    items: (d.items ?? []).map((s) => ({
      id: s.user_id,
      student_id: s.student_id,
      name: s.name,
      major: s.major ?? '',
      class_name: s.class_name ?? '',
      status: (s.status === 1 ? 1 : 0) as 0 | 1,
      password_changed: (s.password_changed ? 1 : 0) as 0 | 1,
      created_at: s.created_at ?? '',
    })),
  }
}

export const createStudent = (data: { student_id: string; name: string; major: string; class_name: string }) =>
  http.post<Student>('/admin/students', data)

export const updateStudent = (id: number, data: Partial<Student>) =>
  http.put<Student>(`/admin/students/${id}`, data)

export const deleteStudent = (id: number) => http.delete<null>(`/admin/students/${id}`)

/** 学号批量导入：Excel 列 student_id、name、major、class_name；初始密码统一 123456 */
export const importStudents = (file: File) =>
  http.upload<StudentImportResult>('/admin/students/import', file)

/** 重置密码为 123456（password_changed=0） */
export const resetStudentPassword = (user_id: number) =>
  http.post<null>('/admin/students/reset-password', {
    user_id,
    client_token: crypto.randomUUID(),
  })

/** 账号分配清单下载；后端返回带 /api/v1 的绝对路径，避免与 baseURL 重复拼接 */
export const downloadImportResult = (export_url: string) =>
  http.download(export_url.replace(/^\/api\/v1/, ''))
