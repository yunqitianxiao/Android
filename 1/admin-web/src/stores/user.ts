/**
 * useUserStore —— 登录态与角色
 * token / profile / roles
 */
import { defineStore } from 'pinia'
import { TOKEN_KEY, http } from '@/api/request'
import { getMe } from '@/api/auth'
import type { RoleCode } from '@/utils/constants'

export interface AdminProfile {
  id: number
  username: string
  name: string
  roles: RoleCode[]
}

interface UserState {
  token: string
  profile: AdminProfile | null
  /** false = 仍在用初始密码，除改密外所有接口会被后端拦截 */
  passwordChanged: boolean | null
}

export const useUserStore = defineStore('user', {
  state: (): UserState => ({
    token: localStorage.getItem(TOKEN_KEY) ?? '',
    profile: null,
    passwordChanged: null,
  }),
  getters: {
    isLoggedIn: (s) => !!s.token,
    roles: (s) => s.profile?.roles ?? [],
    isSuperAdmin(): boolean {
      return this.roles.includes('super_admin')
    },
    displayName: (s) => s.profile?.name || s.profile?.username || '未登录',
  },
  actions: {
    setToken(token: string) {
      this.token = token
      localStorage.setItem(TOKEN_KEY, token)
    },
    setProfile(profile: AdminProfile | null) {
      this.profile = profile
    },
    setPasswordChanged(value: boolean | null) {
      this.passwordChanged = value
    },
    async fetchProfile() {
      const data = await getMe()
      this.setProfile(data.profile)
      this.setPasswordChanged(data.passwordChanged)
    },
    async logout() {
      try {
        await http.post('/auth/logout')
      } catch {
        // 登出失败不阻塞本地清理
      }
      this.token = ''
      this.profile = null
      this.passwordChanged = null
      localStorage.removeItem(TOKEN_KEY)
    },
  },
})
