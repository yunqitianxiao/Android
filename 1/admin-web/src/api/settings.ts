/** 系统设置：AI 配置与 Skill（5.9：仅超级管理员） */
import { http } from '@/api/request'

export interface AiConfigStatus {
  status: 'inactive' | 'active' | 'error'
  /** 脱敏后的 Key（绝不回显完整 Key） */
  masked_key: string | null
  base_url: string | null
  model_name: string | null
  last_check_at: string | null
  error_message?: string | null
}

export interface AiKeyTestResult {
  ok: boolean
  message: string
}

export const getAiStatus = () => http.get<AiConfigStatus>('/admin/ai/status')

/** 提交 Key：加密存储 → 连接测试 → 成功置 active，失败置 error 且不启用 */
export const submitAiKey = (data: { api_key: string; base_url?: string; model_name?: string }) =>
  http.post<AiKeyTestResult>('/admin/ai/apikey', data)

export interface SkillInfo {
  id: number
  name: string
  version: string
  file_path: string
  /** 当前生效版本 */
  active: 0 | 1
  loaded_at: string | null
  description?: string
}

/** 版本列表 /admin/skill/versions + 当前元数据 /admin/skill 合并 */
export const getSkillInfo = async (): Promise<SkillInfo[]> => {
  const [meta, versions] = await Promise.all([
    http.get<{ file_path?: string; rubric_version?: string; loaded_at?: string | null }>('/admin/skill'),
    http.get<Array<Record<string, any>>>('/admin/skill/versions'),
  ])
  if (!versions?.length) {
    return [{
      id: 0,
      name: 'xiaoxin',
      version: meta.rubric_version ?? '—',
      file_path: meta.file_path ?? '',
      active: 1,
      loaded_at: meta.loaded_at ?? null,
      description: '当前加载的 skill.md',
    }]
  }
  return versions.map((v) => ({
    id: v.id,
    name: 'xiaoxin',
    version: v.version,
    file_path: v.is_active ? (meta.file_path ?? '') : '',
    active: v.is_active ? 1 : 0,
    loaded_at: v.created_at ?? null,
    description: v.rubric_version ? `评分锚点 ${v.rubric_version}` : undefined,
  }))
}

/** 热重载 Skill（重新加载 skill.md） */
export const reloadSkill = () =>
  http.post<{ rubric_version: string; checksum: string; file_path: string }>('/admin/skill/reload')
