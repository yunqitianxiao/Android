/**
 * useAppStore —— 全局配置
 * aiAvailable / noticeCount / dict
 */
import { defineStore } from 'pinia'
import { http } from '@/api/request'

interface AppState {
  /** AI 服务状态：inactive / active / error */
  aiStatus: string
  noticeCount: number
  /** 枚举字典缓存（由后端下发的可选项） */
  dict: Record<string, Array<{ label: string; value: string | number }>>
}

export const useAppStore = defineStore('app', {
  state: (): AppState => ({
    aiStatus: 'inactive',
    noticeCount: 0,
    dict: {},
  }),
  getters: {
    aiAvailable: (s) => s.aiStatus === 'active',
  },
  actions: {
    async refreshAiStatus() {
      try {
        const data = await http.get<{ status: string }>('/admin/ai/status')
        this.aiStatus = data.status
      } catch {
        this.aiStatus = 'inactive'
      }
    },
  },
})
