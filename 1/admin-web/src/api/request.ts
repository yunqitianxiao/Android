/**
 * Axios 请求封装
 * 依据《详细设计说明书 V3.0》2.6 前端状态管理与请求封装：
 * - baseURL=/api/v1，超时 30 秒
 * - 请求拦截自动注入 Authorization: Bearer <token>
 * - 响应拦截 code!=200 统一弹出 message；401xx 清除登录态并跳登录页
 * - 502xx 展示「AI 服务暂不可用」降级话术
 * - 文件下载 responseType=blob，按 Content-Disposition 取文件名
 */
import axios, { AxiosError, type AxiosRequestConfig, type AxiosResponse } from 'axios'
import { ElMessage } from 'element-plus'
import { ERROR_MESSAGES, isAiErrorCode, type ApiResult } from '@/utils/constants'

export const TOKEN_KEY = 'xiaoxin_admin_token'

const service = axios.create({
  baseURL: '/api/v1',
  timeout: 30_000,
})

service.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_KEY)
  if (token) {
    config.headers = config.headers ?? {}
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

function clearLogin() {
  localStorage.removeItem(TOKEN_KEY)
  // 避免与 router 循环依赖，直接跳转
  if (!location.pathname.startsWith('/login')) {
    location.href = '/login'
  }
}

service.interceptors.response.use(
  (res: AxiosResponse) => {
    // 文件流：原样返回，由 downloadFile 处理
    if (res.config.responseType === 'blob') return res
    const body = res.data as ApiResult
    if (body && body.code === 200) {
      return body.data as never // 直接返回 data，调用方拿到的就是业务数据
    }
    const code = body?.code ?? 50000
    // 401xx：登录态失效
    if (code >= 40100 && code < 40200) {
      ElMessage.error(ERROR_MESSAGES[code] ?? '登录已过期，请重新登录')
      clearLogin()
      return Promise.reject(body)
    }
    // 502xx：AI 服务降级话术
    const msg = isAiErrorCode(code)
      ? (ERROR_MESSAGES[code] ?? 'AI 服务暂不可用，请稍后重试')
      : (ERROR_MESSAGES[code] ?? body?.message ?? '请求失败')
    ElMessage.error(msg)
    return Promise.reject(body)
  },
  (err: AxiosError<ApiResult>) => {
    // HTTP 层异常（网络断开 / 代理不通 / 后端 5xx 直出）
    if (err.code === 'ECONNABORTED') {
      ElMessage.error('请求超时，请稍后重试')
    } else if (!err.response) {
      ElMessage.error('网络异常，请检查后端服务是否启动')
    } else {
      const body = err.response.data as ApiResult | undefined
      const code = body?.code ?? 50000
      if (code >= 40100 && code < 40200) {
        ElMessage.error(ERROR_MESSAGES[code] ?? '登录已过期，请重新登录')
        clearLogin()
      } else {
        ElMessage.error(ERROR_MESSAGES[code] ?? body?.message ?? `服务异常（HTTP ${err.response.status}）`)
      }
    }
    return Promise.reject(err)
  },
)

/** 通用请求方法：返回值即业务 data */
export const http = {
  get<T = unknown>(url: string, params?: Record<string, unknown>, config?: AxiosRequestConfig): Promise<T> {
    return service.get(url, { params, ...config }) as Promise<T>
  },
  post<T = unknown>(url: string, data?: unknown, config?: AxiosRequestConfig): Promise<T> {
    return service.post(url, data, config) as Promise<T>
  },
  put<T = unknown>(url: string, data?: unknown, config?: AxiosRequestConfig): Promise<T> {
    return service.put(url, data, config) as Promise<T>
  },
  delete<T = unknown>(url: string, config?: AxiosRequestConfig): Promise<T> {
    return service.delete(url, config) as Promise<T>
  },
  /** multipart 文件上传 */
  upload<T = unknown>(url: string, file: File, extra: Record<string, unknown> = {}): Promise<T> {
    const form = new FormData()
    form.append('file', file)
    Object.entries(extra).forEach(([k, v]) => {
      form.append(k, typeof v === 'string' ? v : JSON.stringify(v))
    })
    return service.post(url, form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    }) as Promise<T>
  },
  /** 文件下载：blob + Content-Disposition 文件名 */
  async download(url: string, params?: Record<string, unknown>): Promise<void> {
    const res = await service.get(url, { responseType: 'blob', params })
    const blob = res.data as Blob
    // 未登录/无权限时后端仍回 200 + JSON 业务体，不能把它当文件存下来
    if ((blob.type || '').includes('application/json')) {
      const body = JSON.parse((await blob.text()) || '{}')
      ElMessage.error(body?.message ?? '下载失败，请重新登录')
      return
    }
    const disposition = (res.headers?.['content-disposition'] as string | undefined) ?? ''
    let filename = 'download'
    const star = disposition.match(/filename\*=(?:UTF-8'')?([^;]+)/i)
    if (star) {
      try { filename = decodeURIComponent(star[1].replace(/"/g, '')) } catch { /* keep default */ }
    } else {
      const plain = disposition.match(/filename="?([^";]+)"?/i)
      if (plain) filename = plain[1]
    }
    const blobUrl = URL.createObjectURL(res.data as Blob)
    const a = document.createElement('a')
    a.href = blobUrl
    a.download = filename
    document.body.appendChild(a)
    a.click()
    a.remove()
    URL.revokeObjectURL(blobUrl)
  },
}

export default service
