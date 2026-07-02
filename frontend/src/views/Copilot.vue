<template>
  <div style="max-width: 700px; margin: 0 auto;">
    <el-card shadow="never" style="display: flex; flex-direction: column; height: calc(100vh - 120px);">
      <!-- Header -->
      <template #header>
        <div style="display: flex; justify-content: space-between; align-items: center;">
          <div style="display: flex; align-items: center; gap: 8px;">
            <el-icon :size="16" color="var(--el-color-primary)"><ChatDotSquare /></el-icon>
            <span style="font-weight: 600;">AI 金融分析 Copilot</span>
            <el-tag size="small" effect="dark">DeepSeek</el-tag>
            <el-tag v-if="store.currentIntent" size="small" :type="intentTagType(store.currentIntent)" effect="dark">
              {{ intentLabel(store.currentIntent) }}
            </el-tag>
          </div>
          <el-button size="small" text @click="newConversation">+ 新对话</el-button>
        </div>
      </template>

      <!-- Context bar -->
      <div v-if="contextInfo" class="context-bar">
        <el-tag closable size="small" @close="clearContext" type="primary">
          {{ contextInfo }}
        </el-tag>
      </div>

      <!-- Offline mode banner -->
      <div v-if="isOffline" class="offline-banner" style="background: var(--el-color-warning-light-9); border: 1px solid var(--el-color-warning-light-7); border-radius: 6px; padding: 8px 12px; margin-bottom: 8px; display: flex; align-items: center; gap: 8px; font-size: 12px; color: var(--el-color-warning);">
        <el-icon><WarningFilled /></el-icon>
        <span>Copilot 处于离线模式 — DeepSeek API 不可达，部分功能受限</span>
        <el-button size="small" text type="warning" style="margin-left: auto;" @click="retryOnline">重试连接</el-button>
      </div>

      <!-- Messages area -->
      <div ref="messagesContainer" style="flex: 1; overflow-y: auto; padding: 12px 0;">
        <!-- Welcome: not logged in -->
        <div v-if="!authStore.isLoggedIn && store.activeMessages.length === 0 && !store.isStreaming" style="text-align: center; padding: 40px 16px;">
          <el-icon :size="40" color="var(--el-color-primary)"><ChatLineSquare /></el-icon>
          <p style="margin: 12px 0 4px; color: var(--el-text-color-primary);">AI 金融分析 Copilot</p>
          <p style="font-size: 12px; color: var(--el-text-color-secondary); margin-bottom: 16px;">登录后即可进行实时智能对话分析</p>
          <el-button type="primary" @click="$router.push('/login')">登录使用 Copilot</el-button>
        </div>

        <!-- Welcome: logged in -->
        <div v-else-if="authStore.isLoggedIn && store.activeMessages.length === 0 && !store.isStreaming" style="text-align: center; padding: 40px 16px;">
          <p style="color: var(--el-text-color-primary); margin-bottom: 8px;">您好！我是 AI 金融分析 Copilot</p>
          <p style="font-size: 12px; color: var(--el-text-color-secondary);">
            我可以帮您分析金融数据、评估风险、解读市场趋势。请直接提问开始分析。
          </p>
        </div>

        <!-- Messages -->
        <div v-for="msg in store.activeMessages" :key="msg.id" class="message-row" :class="msg.role === 'user' ? 'user' : 'assistant'">
          <div class="message-bubble">
            <div v-html="renderMarkdown(msg.content)" />
            <div v-if="msg.tool_calls?.length" style="margin-top: 8px;">
              <el-tag v-for="(tc, idx) in msg.tool_calls" :key="idx" size="small" :type="tc.status === 'completed' ? 'success' : 'warning'" style="margin-right: 4px; margin-bottom: 4px;">
                {{ tc.name }}: {{ tc.status }}
              </el-tag>
            </div>
            <div v-if="msg.chart" style="margin-top: 8px; height: 280px; width: 100%;" :ref="(el: any) => renderChart(el as HTMLElement, msg.id || '')" />
          </div>
        </div>

        <!-- Streaming indicator -->
        <div v-if="store.isStreaming" class="message-row assistant">
          <div class="message-bubble">
            <span v-html="renderMarkdown(streamingContent)"></span>
            <span class="streaming-cursor">▊</span>
          </div>
        </div>

        <!-- Suggestions -->
        <div v-if="store.activeMessages.length === 0 && !store.isStreaming" class="suggestion-grid" style="justify-content: center; margin-top: 20px;">
          <el-button v-for="s in suggestions" :key="s.text" @click="sendSuggestion(s.text)" text type="primary" size="small">
            {{ s.text }}
          </el-button>
        </div>
      </div>

      <!-- Input area -->
      <div style="border-top: 1px solid var(--el-border-color); padding-top: 12px;">
        <el-input
          v-model="inputText"
          type="textarea"
          :rows="2"
          :placeholder="authStore.isLoggedIn ? '输入您的问题... (Enter 发送，Shift+Enter 换行)' : '请先登录以使用 AI Copilot'"
          :disabled="store.isStreaming || !authStore.isLoggedIn"
          @keydown.enter.exact.prevent="send"
        />
        <div style="display: flex; justify-content: space-between; align-items: center; margin-top: 8px;">
          <span style="font-size: 10px; color: var(--el-text-color-placeholder);">Copilot 由 DeepSeek 驱动，回答仅供参考</span>
          <div style="display: flex; gap: 8px;">
            <el-button v-if="canSaveReport" size="small" text @click="saveAsReport">💾 保存为报告</el-button>
            <el-button v-if="authStore.isLoggedIn && !store.isStreaming" type="primary" :disabled="!inputText.trim()" @click="send">发送</el-button>
            <el-button v-if="store.isStreaming" type="danger" @click="stopStreaming">停止</el-button>
            <el-button v-if="!authStore.isLoggedIn" type="primary" @click="$router.push('/login')">登录</el-button>
          </div>
        </div>
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, onUnmounted, onMounted, nextTick } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { ChatDotSquare, ChatLineSquare, WarningFilled } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import { useCopilotStore } from '@/store/copilot'
import { useAuthStore } from '@/store/auth'
import { copilotApi } from '@/api/copilot'
import type { ChartData, ToolCallInfo } from '@/types/copilot'

const route = useRoute()
const router = useRouter()
const store = useCopilotStore()
const authStore = useAuthStore()

const inputText = ref('')
const messagesContainer = ref<HTMLElement | null>(null)
const streamingContent = ref('')
const isOffline = ref(false)
let abortController: AbortController | null = null
let chartInstances: Map<string, echarts.ECharts> = new Map()

const suggestions = [
  { text: '这个数据集有什么质量问题？' },
  { text: '帮我分析苹果公司近5年的股价走势' },
  { text: '我的投资组合风险敞口有多大？' },
  { text: '最近一个季度的财报有哪些值得关注的异常？' },
]

const routeContext = computed(() => {
  const ctx: any = {}
  const taskId = route.query.cleaning_task_id as string
  const symbol = route.query.symbol as string
  if (taskId) ctx.cleaning_task_id = taskId
  if (symbol) ctx.symbol = symbol
  return ctx
})

const contextInfo = computed(() => {
  const ctx = routeContext.value
  const parts: string[] = []
  if (ctx.cleaning_task_id) parts.push(`已关联清洗任务 ${ctx.cleaning_task_id.slice(0, 8)}`)
  if (ctx.symbol) parts.push(`已关联股票 ${ctx.symbol}`)
  return parts.join(' | ')
})

function clearContext() { router.replace({ path: '/copilot' }) }

const canSaveReport = computed(() => {
  if (store.isStreaming) return false
  const msgs = store.activeMessages
  if (msgs.length < 2) return false
  const last = msgs[msgs.length - 1]
  return last?.role === 'assistant' && (last.content?.length || 0) > 50 && !last.isStreaming
})

function intentTagType(intent: string) {
  const map: Record<string, any> = { cleaning: 'primary', analysis: 'success', risk: 'warning', chat: 'info' }
  return map[intent] || 'info'
}

function intentLabel(intent: string) {
  const map: Record<string, string> = { cleaning: '数据清洗', analysis: '金融分析', risk: '风控评估', chat: '通用对话' }
  return map[intent] || intent
}

function renderChart(el: HTMLElement | null, msgId: string) {
  if (!el || !msgId) return
  const msg = store.activeMessages.find(m => m.id === msgId)
  if (!msg?.chart) return
  nextTick(() => {
    if (chartInstances.has(msgId)) chartInstances.get(msgId)?.dispose()
    const chart = echarts.init(el, 'openbb')
    chartInstances.set(msgId, chart)
    chart.setOption(msg.chart as any)
  })
}

function renderMarkdown(content: string) {
  if (!content) return ''
  return content
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/```(\w*)\n([\s\S]*?)```/g, '<pre style="background:var(--el-fill-color);padding:12px;border-radius:4px;overflow-x:auto;font-size:12px;margin:8px 0;"><code>$2</code></pre>')
    .replace(/`([^`]+)`/g, '<code style="background:var(--el-fill-color);padding:2px 6px;border-radius:2px;font-size:12px;">$1</code>')
    .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
    .replace(/\n/g, '<br>')
}

function scrollToBottom() {
  nextTick(() => { if (messagesContainer.value) messagesContainer.value.scrollTop = messagesContainer.value.scrollHeight })
}

async function send() {
  if (!authStore.isLoggedIn) {
    ElMessage.warning('请先登录以使用 AI Copilot')
    router.push('/login')
    return
  }
  const text = inputText.value.trim()
  if (!text || store.isStreaming) return
  inputText.value = ''
  store.setStreaming(true)
  streamingContent.value = ''

  const userMsg: any = { id: crypto.randomUUID(), role: 'user', content: text, timestamp: new Date().toISOString() }
  store.addMessage(userMsg)

  const assistantMsg: any = { id: crypto.randomUUID(), role: 'assistant', content: '', timestamp: new Date().toISOString(), isStreaming: true }
  store.addMessage(assistantMsg)
  scrollToBottom()

  const toolCalls: ToolCallInfo[] = []
  abortController = copilotApi.streamChat(text, store.ensureConversation(store.activeConversationId || undefined), routeContext.value,
    (event: any) => {
      switch (event.event) {
        case 'intent': store.setIntent(event.data?.intent || null); break
        case 'mode':
          if (event.data?.mode === 'offline') {
            isOffline.value = true
          }
          break
        case 'content':
          streamingContent.value += event.data.delta
          store.updateLastAssistant(streamingContent.value, undefined, undefined)
          scrollToBottom()
          break
        case 'tool_call': {
          const { name, status } = event.data
          const existing = toolCalls.find(t => t.name === name && t.status === 'running')
          if (status === 'running') { if (!existing) toolCalls.push({ name, arguments: event.data.arguments, status: 'running' }) }
          else { if (existing) { existing.status = status; existing.result = event.data.result } }
          store.updateLastAssistant(undefined, undefined, [...toolCalls])
          break
        }
        case 'chart':
          try { assistantMsg.chart = event.data as ChartData; store.updateLastAssistant(undefined, event.data as ChartData, undefined) } catch {}
          scrollToBottom()
          break
        case 'done':
          store.setStreaming(false); assistantMsg.isStreaming = false; assistantMsg.content = streamingContent.value || event.data?.content || ''; streamingContent.value = ''
          break
        case 'error':
          store.setStreaming(false); assistantMsg.isStreaming = false
          ElMessage.error(event.data?.message || 'LLM 调用失败')
          break
      }
    },
    () => { store.setStreaming(false); assistantMsg.isStreaming = false },
    (error: string) => {
      store.setStreaming(false); assistantMsg.isStreaming = false
      ElMessage.error(error.includes('401') ? '登录已过期，请重新登录' : `连接失败：${error}`)
    },
  )
}

function sendSuggestion(text: string) { inputText.value = text; send() }

function stopStreaming() {
  abortController?.abort()
  store.setStreaming(false)
  streamingContent.value = ''
  const msgs = store.activeMessages
  const last = msgs[msgs.length - 1]
  if (last?.role === 'assistant') { last.isStreaming = false; if (!last.content) last.content = '（已停止生成）' }
}

function retryOnline() {
  isOffline.value = false
  ElMessage.info('正在重试连接 DeepSeek API...')
  // 重新初始化对话，下次发送会使用在线模式
}

function newConversation() {
  isOffline.value = false
  if (store.isStreaming) stopStreaming()
  store.ensureConversation(); store.setIntent(null)
  router.replace({ path: '/copilot' })
}

async function saveAsReport() {
  const msgs = store.activeMessages
  const lastAssistant = [...msgs].reverse().find(m => m.role === 'assistant')
  if (!lastAssistant) return
  try {
    await copilotApi.saveReport({ title: `Copilot 分析报告 - ${new Date().toLocaleDateString('zh-CN')}`, content: lastAssistant.content, cleaning_task_id: routeContext.value.cleaning_task_id, analysis_symbol: routeContext.value.symbol, risk_symbol: routeContext.value.symbol, tags: [store.currentIntent || 'chat'], chart_data: lastAssistant.chart || undefined })
    ElMessage.success('报告已保存')
  } catch (e: any) { ElMessage.error(`保存失败：${e.message || '未知错误'}`) }
}

onMounted(() => { store.ensureConversation() })
onUnmounted(() => { abortController?.abort(); store.setStreaming(false); chartInstances.forEach(c => c.dispose()) })
watch(() => store.isStreaming, (v) => { if (!v) streamingContent.value = '' })
</script>
