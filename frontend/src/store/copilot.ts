/**
 * Copilot 对话状态管理（Pinia Store）
 *
 * 仅前端内存存储，不持久化。刷新页面后对话历史丢失。
 */
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import type { CopilotMessage, ChartData, ToolCallInfo } from '@/types/copilot'

export const useCopilotStore = defineStore('copilot', () => {
  // ── 状态 ──────────────────────────────────────────────────────────────────
  const conversations = ref<Record<string, CopilotMessage[]>>({})
  const activeConversationId = ref('')
  const isStreaming = ref(false)
  const currentIntent = ref<string | null>(null)

  // ── 计算属性 ──────────────────────────────────────────────────────────────
  const activeMessages = computed(() =>
    conversations.value[activeConversationId.value] || []
  )

  // ── 对话管理 ──────────────────────────────────────────────────────────────

  /** 确保对话存在，返回 conversation_id */
  function ensureConversation(id?: string): string {
    const cid = id || crypto.randomUUID()
    activeConversationId.value = cid
    if (!conversations.value[cid]) {
      conversations.value[cid] = []
    }
    return cid
  }

  /** 添加一条消息 */
  function addMessage(msg: CopilotMessage) {
    if (!conversations.value[activeConversationId.value]) {
      conversations.value[activeConversationId.value] = []
    }
    conversations.value[activeConversationId.value].push(msg)
  }

  /** 更新最后一条 assistant 消息（流式输出时追加内容） */
  function updateLastAssistant(
    content?: string,
    chart?: ChartData | null,
    toolCalls?: ToolCallInfo[] | null,
  ) {
    const msgs = conversations.value[activeConversationId.value]
    if (!msgs) return
    const last = msgs[msgs.length - 1]
    if (last?.role === 'assistant') {
      if (content !== undefined) last.content = content
      if (chart !== undefined) last.chart = chart
      if (toolCalls !== undefined) last.toolCalls = toolCalls
    }
  }

  /** 清除某个对话 */
  function clearConversation(id?: string) {
    const cid = id || activeConversationId.value
    delete conversations.value[cid]
    if (activeConversationId.value === cid) {
      activeConversationId.value = ''
    }
  }

  /** 设置流式状态 */
  function setStreaming(val: boolean) {
    isStreaming.value = val
  }

  /** 设置当前意图 */
  function setIntent(intent: string | null) {
    currentIntent.value = intent
  }

  return {
    conversations,
    activeConversationId,
    isStreaming,
    currentIntent,
    activeMessages,
    ensureConversation,
    addMessage,
    updateLastAssistant,
    clearConversation,
    setStreaming,
    setIntent,
  }
})
