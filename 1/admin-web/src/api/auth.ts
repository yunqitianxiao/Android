/** 认证接口（5.2） */
import { http } from '@/api/request'
import type { AdminProfile } from '@/stores/user'
import type { RoleCode } from '@/utils/constants'

/* 后端返回：登录时 role 在 profile 内，/auth/me 时 role 在顶层 */
interface BackendProfile {
  id?: number
  username: string
  real_name?: string
  role?: string
}

interface BackendLoginResult {
  token: string
  expires_in: number
  profile: BackendProfile
  password_changed?: boolean
}

interface BackendMeResult {
  profile: BackendProfile
  role?: string
  password_changed?: boolean
}

const toAdminProfile = (p: BackendProfile, role?: string): AdminProfile => ({
  id: p.id ?? 0,
  username: p.username,
  name: p.real_name || p.username,
  roles: [(role ?? p.role ?? 'teacher') as RoleCode],
})

export interface AdminLoginResult {
  token: string
  expires_in: number
  profile: AdminProfile
  password_changed: boolean
}

/**
 * 后台登录。
 * 注：详细设计 5.2.1 仅给出学生端 POST /auth/login；
 * 管理端按 /auth/admin/login 对接（若后端实现不同仅需改此处）。
 */
export const adminLogin = async (data: { username: string; password: string }): Promise<AdminLoginResult> => {
  const res = await http.post<BackendLoginResult>('/auth/admin/login', data)
  return {
    token: res.token,
    expires_in: res.expires_in,
    profile: toAdminProfile(res.profile, res.profile.role),
    password_changed: res.password_changed !== false,
  }
}

export const logout = () => http.post<null>('/auth/logout')

export const getMe = async (): Promise<{ profile: AdminProfile; passwordChanged: boolean }> => {
  const res = await http.get<BackendMeResult>('/auth/me')
  return {
    profile: toAdminProfile(res.profile, res.role),
    passwordChanged: res.password_changed !== false,
  }
}

/** 首次登录改密与普通改密共用；后端返回新 Token，旧 Token 立即失效 */
export const changePassword = (data: {
  old_password: string
  new_password: string
  confirm_password: string
  mode: 'first' | 'normal'
}) =>
  http.put<{ password_changed: boolean; token: string }>('/auth/password', {
    ...data,
    client_token: crypto.randomUUID(),
  })
