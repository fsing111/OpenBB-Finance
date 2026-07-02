/**
 * 数据清洗 API 封装
 *
 * 覆盖：
 *  - POST /cleaning/upload      文件上传
 *  - GET  /cleaning/status/:id   进度查询
 *  - GET  /cleaning/result/:id   结果查询
 *  - GET  /cleaning/download/:id 下载清洗后 CSV
 */

import apiClient from './index'
import type { CleaningConfig, CleaningReport, CleaningResponse } from '@/types/cleaning'

const WS_BASE = import.meta.env.VITE_WS_BASE || `${window.location.protocol === 'https:' ? 'wss' : 'ws'}://${window.location.host}`

export const cleaningApi = {
  /**
   * 上传文件并启动清洗任务
   */
  upload(file: File, config?: CleaningConfig): Promise<CleaningResponse> {
    const formData = new FormData()
    formData.append('file', file)
    if (config) {
      formData.append('config', JSON.stringify(config))
    }
    return apiClient
      .post('/cleaning/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
        timeout: 300000, // 5 min for large files
      })
      .then((r) => r.data)
  },

  /**
   * 查询清洗任务进度
   */
  getStatus(taskId: string): Promise<CleaningResponse> {
    return apiClient.get(`/cleaning/status/${taskId}`).then((r) => r.data)
  },

  /**
   * 获取清洗完成后的详细报告
   */
  getResult(taskId: string): Promise<CleaningReport> {
    return apiClient.get(`/cleaning/result/${taskId}`).then((r) => r.data)
  },

  /**
   * 获取清洗后 CSV 文件的下载 URL
   */
  getDownloadUrl(taskId: string): string {
    const token = localStorage.getItem('access_token') || ''
    return `${apiClient.defaults.baseURL}/cleaning/download/${taskId}?token=${encodeURIComponent(token)}`
  },

  /**
   * 构建 WebSocket 连接 URL（用于实时进度推送）
   */
  buildWsUrl(taskId: string): string {
    const token = localStorage.getItem('access_token') || ''
    return `${WS_BASE}/ws/cleaning/${taskId}?token=${encodeURIComponent(token)}`
  },
}
