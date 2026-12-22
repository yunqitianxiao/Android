/**
 * 全局常量与枚举字典
 * 依据《详细设计说明书 V3.0》第七章（枚举、状态与错误码）
 */

/** 统一响应体 */
export interface ApiResult<T = unknown> {
  code: number
  message: string
  data: T
  request_id: string
}

/** 分页参数 */
export interface PageQuery {
  page?: number
  page_size?: number
  [key: string]: unknown
}

/** 分页响应 data 结构：{ total, items } */
export interface PageData<T> {
  total: number
  items: T[]
}

/* ---------------- 角色 ---------------- */

export type RoleCode = 'super_admin' | 'teacher' | 'admin'

export const ROLE_LABELS: Record<RoleCode, string> = {
  super_admin: '超级管理员',
  teacher: '教师',
  admin: '管理员',
}

/* ---------------- 学生账号 ---------------- */

export const USER_STATUS_LABELS: Record<number, { text: string; type: 'success' | 'danger' }> = {
  1: { text: '正常', type: 'success' },
  0: { text: '禁用', type: 'danger' },
}

export const DEFAULT_STUDENT_PASSWORD = '123456'

/** 单文件默认上传上限（MB），任务可覆盖 */
export const MAX_UPLOAD_MB = 50

/* ---------------- 创作任务 / 作品 ---------------- */

/** creation_task.status 0/1/2 草稿/发布/关闭 */
export const CREATION_TASK_STATUS: Record<number, { text: string; type: 'info' | 'success' | 'warning' }> = {
  0: { text: '草稿', type: 'info' },
  1: { text: '已发布', type: 'success' },
  2: { text: '已关闭', type: 'warning' },
}

/** creation_work.status */
export const CREATION_WORK_STATUS: Record<string, { text: string; type: 'info' | 'success' | 'warning' | 'danger' }> = {
  draft: { text: '草稿', type: 'info' },
  submitted: { text: '已提交', type: 'success' },
  returned: { text: '已退回', type: 'danger' },
  closed: { text: '已关闭', type: 'warning' },
}

/** assist_type AI 辅助类型 */
export const ASSIST_TYPE_LABELS: Record<string, string> = {
  topic: '选题建议',
  structure: '结构梳理',
  polish: '润色优化',
  ethics_check: '伦理审查',
}

/* ---------------- 互评 ---------------- */

/** review.assign_mode 随机/班内/手动 */
export const ASSIGN_MODE_OPTIONS = [
  { value: 'random', label: '随机分配' },
  { value: 'class', label: '班内分配' },
  { value: 'manual', label: '手动分配' },
]

export const REVIEW_DEFAULT_COUNT = 3
export const COMMENT_MIN_LENGTH = 15

/** 互评维度与权重默认模板（7.3 示例） */
export interface ReviewDimension {
  key: string
  name: string
  weight: number
}

export const REVIEW_DIMENSION_TEMPLATE: ReviewDimension[] = [
  { key: 'theme', name: '主题与立意', weight: 0.25 },
  { key: 'creativity', name: '内容创意', weight: 0.25 },
  { key: 'media_fit', name: '媒介适配', weight: 0.2 },
  { key: 'norm', name: '专业规范', weight: 0.15 },
  { key: 'ethics', name: '传播伦理', weight: 0.15 },
]

export const APPEAL_STATUS_LABELS: Record<string, { text: string; type: 'info' | 'warning' | 'success' }> = {
  none: { text: '无申诉', type: 'info' },
  pending: { text: '待仲裁', type: 'warning' },
  resolved: { text: '已处理', type: 'success' },
}

/* ---------------- 题库 ---------------- */

/** question_type 单选/多选/判断/简答 */
export const QUESTION_TYPE_OPTIONS = [
  { value: 'single', label: '单选题' },
  { value: 'multiple', label: '多选题' },
  { value: 'judge', label: '判断题' },
  { value: 'essay', label: '简答题' },
]

export const QUESTION_TYPE_LABELS: Record<string, string> = {
  single: '单选题',
  multiple: '多选题',
  judge: '判断题',
  essay: '简答题',
}

/* ---------------- 画像 ---------------- */

/** portrait.status */
export const PORTRAIT_STATUS: Record<string, { text: string; type: 'success' | 'warning' | 'info' }> = {
  sufficient: { text: '证据充分', type: 'success' },
  provisional: { text: '初步画像', type: 'warning' },
  insufficient: { text: '待观察', type: 'info' },
}

/** dimension.status */
export const DIMENSION_STATUS: Record<string, { text: string; type: 'success' | 'warning' | 'info' | 'primary' }> = {
  evaluated: { text: '已评估', type: 'success' },
  provisional: { text: '初步', type: 'warning' },
  insufficient_evidence: { text: '数据不足', type: 'info' },
  pending: { text: '待观察', type: 'primary' },
}

/** 五维画像维度键名（7.2） */
export const PORTRAIT_DIMENSIONS = [
  { key: 'information_acquisition', name: '信息获取能力' },
  { key: 'information_identification', name: '信息辨别能力' },
  { key: 'media_cognition', name: '媒介认知能力' },
  { key: 'content_comprehension', name: '内容理解与表达能力' },
  { key: 'media_ethics', name: '媒介伦理意识' },
] as const

/* ---------------- AI 配置 ---------------- */

/** ai_config.status */
export const AI_STATUS: Record<string, { text: string; type: 'info' | 'success' | 'danger' }> = {
  inactive: { text: '未配置', type: 'info' },
  active: { text: '可用', type: 'success' },
  error: { text: '异常', type: 'danger' },
}

/* ---------------- 错误码 → 前端提示（7.4） ---------------- */

export const ERROR_MESSAGES: Record<number, string> = {
  40001: '请输入正确的学号',
  40002: '文件格式或大小不符合要求',
  40003: '请完成所有维度评分',
  40004: `评语至少需要 ${COMMENT_MIN_LENGTH} 个字`,
  40005: '作品数量不足，暂无法发布互评',
  40101: '学号或密码错误',
  40102: '登录已过期，请重新登录',
  40103: '账号已被禁用，请联系教师',
  40301: '没有操作权限',
  40302: '无权查看该课程数据',
  40401: '内容不存在或已删除',
  40901: '任务已截止，无法提交',
  40902: '已达到最大提交次数',
  40903: '互评已截止',
  40904: '请勿重复提交评分',
  42901: '操作太频繁，请稍后再试',
  50201: 'AI 服务暂不可用，请稍后重试',
  50202: 'AI 服务响应超时，请稍后重试',
  50000: '系统繁忙，请稍后再试',
}

/** AI 降级提示前缀段（502xx） */
export const isAiErrorCode = (code: number) => code >= 50200 && code < 50300
