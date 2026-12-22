/**
 * 后端 DTO → 前端视图模型的适配层。
 * 后端返回字段与《详细设计说明书 V3.0》命名不一致，统一在此转换，
 * 页面组件保持按设计文档的字段取值。
 */
import { http } from '@/api/request'

let courseNames: Promise<Map<number, string>> | null = null
export function courseNameMap(): Promise<Map<number, string>> {
  if (courseNames) return courseNames
  courseNames = http
    .get<{ items?: Array<Record<string, any>> }>('/admin/courses', { page: 1, page_size: 100 })
    .then((d) => {
      const m = new Map<number, string>()
      for (const c of d.items ?? []) m.set(c.id as number, c.course_name as string)
      return m
    })
    .catch(() => new Map<number, string>())
  return courseNames
}

let creationTitles: Promise<Map<number, string>> | null = null
export function creationTitleMap(): Promise<Map<number, string>> {
  if (creationTitles) return creationTitles
  creationTitles = http
    .get<{ items?: Array<Record<string, any>> }>('/admin/creations', { page: 1, page_size: 100 })
    .then((d) => {
      const m = new Map<number, string>()
      for (const c of d.items ?? []) m.set(c.id as number, c.title as string)
      return m
    })
    .catch(() => new Map<number, string>())
  return creationTitles
}

let studentsByUserId: Promise<Map<number, Record<string, any>>> | null = null
export function studentMap(): Promise<Map<number, Record<string, any>>> {
  if (studentsByUserId) return studentsByUserId
  studentsByUserId = http
    .get<{ items?: Array<Record<string, any>> }>('/admin/students', { page: 1, page_size: 100 })
    .then((d) => {
      const m = new Map<number, Record<string, any>>()
      for (const s of d.items ?? []) m.set(s.user_id as number, s)
      return m
    })
    .catch(() => new Map<number, Record<string, any>>())
  return studentsByUserId
}

/** 后端 bool → 前端 0/1 */
export const bit = (v: unknown): 0 | 1 => (v ? 1 : 0)

/** 后端 creation_task.status 字符串 → 0/1/2 */
export const creationStatusCode = (s: unknown): 0 | 1 | 2 =>
  s === 'published' ? 1 : s === 'closed' ? 2 : 0
