/**
 * LLM Copilot API 封装
 *
 * 覆盖：
 *  - POST /copilot/chat/stream      SSE 流式聊天
 *  - GET  /copilot/history/:id       加载对话历史
 *  - DELETE /copilot/history/:id     清除对话历史
 *  - POST /copilot/reports           保存报告
 *  - GET  /copilot/reports           报告列表
 *  - GET  /copilot/reports/:id       报告详情
 *  - DELETE /copilot/reports/:id     删除报告
 */

import apiClient from './index'
import type { CopilotMessage, CopilotReport, CopilotStreamEvent } from '@/types/copilot'
import axios from 'axios'


const BASE_URL = apiClient.defaults.baseURL as string

/**
 * 确保 access_token 有效，过期则自动刷新。
 * 复用与 index.ts 拦截器相同的刷新逻辑。
 * 返回有效的 access_token，刷新失败时返回空字符串。
 */
async function ensureValidToken(): Promise<string> {
  const token = localStorage.getItem('access_token')
  if (!token) return ''

  // 简单解码 JWT payload 检查 exp（JWT 由三部分组成，payload 是 base64 编码）
  try {
    const payload = JSON.parse(atob(token.split('.')[1]))
    const exp = payload.exp * 1000  // exp 是秒级，转为毫秒
    // 如果 token 还有 60 秒以上有效期，直接返回
    if (exp > Date.now() + 60_000) return token
  } catch {
    // 解码失败，当作无效 token 处理
  }

  // Token 已过期或即将过期，尝试刷新
  const refreshToken = localStorage.getItem('refresh_token')
  if (!refreshToken) return ''

  try {
    const res = await axios.post(`${BASE_URL}/auth/refresh`, { refresh_token: refreshToken })
    const newToken = res.data.access_token
    localStorage.setItem('access_token', newToken)
    if (res.data.refresh_token) localStorage.setItem('refresh_token', res.data.refresh_token)
    return newToken
  } catch { return '' }
}

export const copilotApi = {
  /**
   * SSE 流式聊天。
   * 使用原生 fetch + ReadableStream（SSE 需要 POST + Authorization header，
   * EventSource 不支持自定义 header，所以不能用它）。
   *
   * @returns AbortController 用于取消流式请求
   */
  streamChat(
    message: string,
    conversationId: string,
    context?: { cleaning_task_id?: string; symbol?: string },
    onEvent?: (event: CopilotStreamEvent) => void,
    onDone?: (conversationId: string) => void,
    onError?: (error: string) => void,
  ): AbortController {
    const controller = new AbortController()
    const token = localStorage.getItem('access_token') || ''
    let currentToken = token
    let retries = 0
    const MAX_RETRIES = 3

    // 启动时异步刷新 token（不阻塞返回 controller）
    ensureValidToken().then(t => { if (t) currentToken = t }).catch(() => {})

    const doFetch = (): Promise<void> => {
      return fetch(`${BASE_URL}/copilot/chat/stream`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${currentToken}`,
        },
        body: JSON.stringify({
          message,
          conversation_id: conversationId,
          context: context || {},
          stream: true,
        }),
        signal: controller.signal,
      })
        .then(async (response) => {
          if (!response.ok) {
            // 401 未授权：尝试刷新 token 后重试
            if (response.status === 401 && retries < MAX_RETRIES) {
              retries++
              const newToken = await ensureValidToken()
              if (newToken) {
                currentToken = newToken
                const delay = Math.min(1000 * Math.pow(2, retries), 8000)
                await new Promise(r => setTimeout(r, delay))
                return doFetch()
              }
            }
            // 5xx 错误可以重试
            if (response.status >= 500 && retries < MAX_RETRIES) {
              retries++
              const delay = Math.min(1000 * Math.pow(2, retries), 8000)
              await new Promise(r => setTimeout(r, delay))
              return doFetch()
            }
            const errorText = await response.text().catch(() => 'Unknown error')
            onError?.(`HTTP ${response.status}: ${errorText}`)
            return
          }

          // 从 response header 获取实际的 conversation_id
          const respConvId =
            response.headers.get('X-Conversation-Id') || conversationId

          const reader = response.body?.getReader()
          if (!reader) {
            onError?.('无法读取响应流')
            return
          }

          const decoder = new TextDecoder()
          let buffer = ''

          while (true) {
            try {
              const { done, value } = await reader.read()
              if (done) {
                onDone?.(respConvId)
                break
              }
              buffer += decoder.decode(value, { stream: true })

              // 解析 SSE 行：按 \n 分割，处理 "data: {...}" 格式
              const lines = buffer.split('\n')
              buffer = lines.pop() || '' // 保留未完成的行

              for (const line of lines) {
                const trimmed = line.trim()
                if (trimmed.startsWith('data: ')) {
                  try {
                    const event: CopilotStreamEvent = JSON.parse(trimmed.slice(6))
                    onEvent?.(event)
                  } catch {
                    // 忽略非 JSON 行
                  }
                }
              }
            } catch (err: any) {
              if (err.name !== 'AbortError') {
                // 网络读取错误，尝试重试
                if (retries < MAX_RETRIES) {
                  retries++
                  const delay = Math.min(1000 * Math.pow(2, retries), 8000)
                  await new Promise(r => setTimeout(r, delay))
                  return doFetch()
                }
                onError?.(err.message)
              }
              break
            }
          }
        })
        .catch((err) => {
          if (err.name !== 'AbortError') {
            // 网络连接错误，尝试重试
            if (retries < MAX_RETRIES) {
              retries++
              const delay = Math.min(1000 * Math.pow(2, retries), 8000)
              return new Promise<void>(resolve => setTimeout(() => resolve(doFetch()), delay))
            }
            onError?.(err.message)
          }
        })
    }

    doFetch()
    return controller
  },

  /** 获取对话历史 */
  getHistory(conversationId: string): Promise<{ conversation_id: string; messages: CopilotMessage[] }> {
    return apiClient.get(`/copilot/history/${conversationId}`).then((r) => r.data)
  },

  /** 清除对话历史 */
  deleteHistory(conversationId: string): Promise<void> {
    return apiClient.delete(`/copilot/history/${conversationId}`).then((r) => r.data)
  },

  /** 保存报告 */
  saveReport(data: {
    title: string
    content: string
    summary?: string
    cleaning_task_id?: string
    analysis_symbol?: string
    risk_symbol?: string
    tags?: string[]
    chart_data?: Record<string, any>
  }): Promise<CopilotReport> {
    return apiClient.post('/copilot/reports', data).then((r) => r.data)
  },

  /** 获取报告列表 */
  getReports(skip = 0, limit = 20): Promise<{ reports: CopilotReport[]; total: number }> {
    return apiClient
      .get('/copilot/reports', { params: { skip, limit } })
      .then((r) => r.data)
  },

  /** 获取单个报告 */
  getReport(id: string): Promise<CopilotReport> {
    return apiClient.get(`/copilot/reports/${id}`).then((r) => r.data)
  },

  /** 删除报告 */
  deleteReport(id: string): Promise<void> {
    return apiClient.delete(`/copilot/reports/${id}`).then((r) => r.data)
  },
}
