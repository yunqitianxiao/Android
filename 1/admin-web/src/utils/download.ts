/** 通用鉴权文件下载（/files/{id}/download） */
import { http } from '@/api/request'

export const downloadFile = (fileId: number) =>
  http.download(`/files/${fileId}/download`)
